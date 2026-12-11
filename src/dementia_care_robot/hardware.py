"""Raspberry Pi diagnostics and the USB or GPIO UART bridge to Pico firmware."""

import os
import platform
import re
import select
import shutil
import subprocess
import sys
import threading
import termios
import time
import tty
from collections.abc import Callable
from pathlib import Path
from typing import BinaryIO


def discover_pico_device(dev_root: Path = Path("/dev")) -> str | None:
    """Find a Pico USB CDC device, preferring stable by-id names."""
    by_id = dev_root / "serial" / "by-id"
    stable = sorted(by_id.glob("*")) if by_id.is_dir() else []
    likely = [path for path in stable if any(word in path.name.lower() for word in ("pico", "rp2", "micropython"))]
    candidates = likely + [path for path in stable if path not in likely] + sorted(dev_root.glob("ttyACM*"))
    return str(candidates[0]) if candidates else None


def hardware_report(pico_device: str = "auto") -> list[tuple[str, bool, str]]:
    """Return Raspberry Pi hardware readiness checks without changing hardware."""
    model_path = Path("/proc/device-tree/model")
    model = model_path.read_text(errors="replace").rstrip("\x00\n") if model_path.is_file() else platform.platform()
    device = discover_pico_device() if pico_device == "auto" else pico_device
    pico_found = bool(device and Path(device).exists())
    pico_access = bool(pico_found and os.access(device, os.R_OK | os.W_OK))
    drm_connectors = [path for path in Path("/sys/class/drm").glob("card*-*/status") if "Writeback" not in path.parent.name]
    connected_displays = sum(1 for path in drm_connectors if path.read_text(errors="replace").strip() == "connected")
    display = Path("/dev/fb0").exists() or Path("/dev/dri/card0").exists()
    camera_found, camera_detail = _camera_report()
    playback, capture = _command_has_device("aplay"), _command_has_device("arecord")
    checks = [
        ("Model", _supported_pi_model(model), model),
        ("Python", sys.version_info >= (3, 11), platform.python_version()),
        ("Pico", pico_found, device or "not found; connect the Pico with a data-capable USB cable"),
        ("Pico access", pico_access, "read/write available" if pico_access else "device not found" if not pico_found else "permission denied; add the service user to dialout"),
        ("Displays", connected_displays >= 2, f"{connected_displays} connected display outputs" if drm_connectors else "DRM connector status unavailable" if display else "no framebuffer or DRM display detected"),
        ("Camera", camera_found, camera_detail),
        ("Audio output", playback, "ALSA playback device detected" if playback else "no ALSA playback device detected; run aplay -l"),
        ("Microphone", capture, "ALSA capture device detected" if capture else "no ALSA capture device detected; run arecord -l"),
    ]
    if shutil.which("vcgencmd"):
        try:
            value = subprocess.run(["vcgencmd", "get_throttled"], capture_output=True, text=True, timeout=2).stdout.strip()
            checks.append(("Power", value == "throttled=0x0", value or "unable to read throttling status"))
        except (OSError, subprocess.SubprocessError):
            checks.append(("Power", False, "vcgencmd failed"))
    return checks


def _supported_pi_model(model: str) -> bool:
    return "Raspberry Pi 5" in model or "Raspberry Pi Compute Module 5" in model


def _camera_report() -> tuple[bool, str]:
    """Ask the Raspberry Pi camera stack; video nodes alone may be codecs."""
    if not shutil.which("rpicam-hello"):
        return False, "rpicam-hello unavailable; install rpicam-apps and run rpicam-hello --list-cameras"
    try:
        result = subprocess.run(["rpicam-hello", "--list-cameras"], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError) as error:
        return False, f"camera query failed: {error}"
    output = result.stdout + result.stderr
    cameras = re.findall(r"^\s*\d+\s*:\s*([^\n]+)", output, flags=re.MULTILINE)
    if result.returncode == 0 and cameras:
        return True, "; ".join(camera.strip() for camera in cameras)
    return False, "no CSI camera reported by rpicam-hello --list-cameras"


def _command_has_device(command: str) -> bool:
    if not shutil.which(command):
        return False
    try:
        result = subprocess.run([command, "-l"], capture_output=True, text=True, timeout=3)
        return result.returncode == 0 and "card " in result.stdout.lower()
    except (OSError, subprocess.SubprocessError):
        return False


class PicoBridge:
    """Line-oriented bridge to the Pico hardware controller."""

    VALID_STATES = {"idle", "listening", "thinking", "speaking", "alert", "off"}

    def __init__(self, device: str, on_event: Callable[[str, str], None], stream: BinaryIO | None = None, *, gpio_uart: bool = False) -> None:
        self.device, self.on_event = device, on_event
        if gpio_uart and (device == "auto" or not Path(device).is_absolute()):
            raise ValueError("GPIO UART requires the explicit /dev path for the wired port")
        self.gpio_uart = gpio_uart
        self._last_reply = None
        self._stream = stream
        self._owns_stream = stream is None
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._connected = threading.Event()
        self._tracking_ready = threading.Event()
        self._write_lock = threading.Lock()
        self._terminal_settings = None
        self.resolved_device: str | None = None
        self.last_error = ""

    @property
    def connected(self) -> bool:
        return self._connected.is_set() and (
            not self.gpio_uart or (
                self._last_reply is not None and time.monotonic() - self._last_reply < 2.5
            )
        )

    @property
    def tracking_ready(self) -> bool:
        return self.connected and self._tracking_ready.is_set()

    def request_neck_status(self) -> None:
        self._write(b"NECK_STATUS\n")

    def track_neck(self, pan: float, tilt: float) -> None:
        if self.tracking_ready:
            self._write(f"TRACK {pan:.2f} {tilt:.2f}\n".encode())

    def hold_tracking(self) -> None:
        if self.tracking_ready:
            self._write(b"TRACK_HOLD\n")

    def start(self) -> None:
        target = self._connection_loop if self._owns_stream else self._read_loop
        if not self._owns_stream:
            self._connected.set()
        self._thread = threading.Thread(target=target, name="pico-bridge", daemon=True)
        self._thread.start()

    def close(self) -> None:
        self._stop.set()
        self._close_stream()
        if self._thread:
            self._thread.join(timeout=1)

    def _configure_uart(self, fd):
        settings = termios.tcgetattr(fd)
        settings[2] &= ~(termios.PARENB | termios.CSTOPB | termios.CSIZE | getattr(termios, "CRTSCTS", 0))
        settings[2] |= termios.CS8 | termios.CLOCAL | termios.CREAD
        settings[4:6] = [termios.B115200, termios.B115200]
        termios.tcsetattr(fd, termios.TCSANOW, settings)
        termios.tcflush(fd, termios.TCIFLUSH)

    def _connection_loop(self) -> None:
        """Reconnect indefinitely so unplugging the Pico does not stop FRED."""
        while not self._stop.is_set():
            try:
                resolved = discover_pico_device() if self.device == "auto" else self.device
                if not resolved:
                    raise FileNotFoundError("No Pico USB serial device found")
                self.resolved_device = resolved
                self._stream = Path(resolved).open("r+b", buffering=0)
                if self._stream.isatty():
                    self._terminal_settings = termios.tcgetattr(self._stream.fileno())
                    tty.setraw(self._stream.fileno())
                    if self.gpio_uart:
                        self._configure_uart(self._stream.fileno())
                elif self.gpio_uart:
                    raise ValueError("GPIO UART device is not a tty")
                self._connected.set()
                self.last_error = ""
                self.set_led("idle")
                (self._read_uart if self.gpio_uart else self._read_loop)()
            except (OSError, ValueError) as error:
                self.last_error = str(error)
            finally:
                self._close_stream()
            self._stop.wait(2)

    def _close_stream(self) -> None:
        with self._write_lock:
            stream, self._stream = self._stream, None
            self._connected.clear()
            self._tracking_ready.clear()
            self._last_reply = None
            if not self._owns_stream or not stream:
                return
            try:
                if self._terminal_settings is not None:
                    termios.tcsetattr(stream.fileno(), termios.TCSANOW, self._terminal_settings)
                stream.close()
            except (OSError, ValueError, termios.error):
                pass
            finally:
                self._terminal_settings = None

    def set_led(self, state: str) -> None:
        if state not in self.VALID_STATES:
            raise ValueError(f"Unknown LED state: {state}")
        self._write(f"LED {state}\n".encode())

    def move_neck(self, pan: float, tilt: float, speed: int = 90) -> None:
        """Request a bounded neck pose; trajectory generation stays on the MCU."""
        pan = max(-60.0, min(60.0, float(pan)))
        tilt = max(-25.0, min(25.0, float(tilt)))
        speed = max(10, min(180, int(speed)))
        if not self.gpio_uart or self.connected:
            self._write(f"NECK {pan:.1f} {tilt:.1f} {speed}\n".encode())

    def _write(self, data: bytes) -> None:
        try:
            with self._write_lock:
                if not self._stream:
                    return
                self._stream.write(data)
        except (OSError, ValueError):
            self._connected.clear()
            self._tracking_ready.clear()

    def _read_uart(self) -> None:
        stream = self._stream
        assert stream is not None
        pending = bytearray()
        dropping = False
        next_probe = 0.0
        while not self._stop.is_set() and self._connected.is_set():
            now = time.monotonic()
            if now >= next_probe:
                self.request_neck_status()
                next_probe = now + 1
            if not select.select([stream], [], [], .25)[0]:
                continue
            data = stream.read(64)
            if not data:
                break
            for byte in data:
                if byte == 10:
                    if not dropping:
                        self.handle_line(pending.decode(errors="replace"))
                    pending.clear()
                    dropping = False
                elif not dropping:
                    if len(pending) < 64:
                        pending.append(byte)
                    else:
                        dropping = True

    def _read_loop(self) -> None:
        stream = self._stream
        assert stream is not None
        while not self._stop.is_set():
            try:
                line = stream.readline()
            except (OSError, ValueError):
                break
            if not line:
                break
            self.handle_line(line.decode(errors="replace"))

    def handle_line(self, line: str) -> None:
        """Parse the deliberately small `SWITCH name action` Pico protocol."""
        parts = line.strip().split()
        if parts in (["NECK_READY", "1"], ["NECK_READY", "0"]):
            self._last_reply = time.monotonic()
        if parts == ["NECK_READY", "1"]:
            self._tracking_ready.set()
        elif parts == ["NECK_READY", "0"]:
            self._tracking_ready.clear()
        elif len(parts) == 3 and parts[0] == "SWITCH" and parts[2] in {"PRESS", "RELEASE"}:
            self.on_event(parts[1].lower(), parts[2].lower())
