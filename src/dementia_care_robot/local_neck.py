"""On-device command receiver. The application keeps sole ownership of the Pico."""

import fcntl
import json
import math
import socket
import threading
import time
from pathlib import Path


class LocalNeckReceiver:
    def __init__(self, data_dir: Path, pico):
        directory = data_dir / "neck"
        directory.mkdir(mode=0o700, exist_ok=True)
        if directory.is_symlink() or directory.stat().st_mode & 0o077:
            raise PermissionError("The neck socket directory must be private")
        self.path = directory / "commands.sock"
        self.pico = pico
        self.stop = threading.Event()
        self.lock = (directory / "receiver.lock").open("a")
        self.socket = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if self.path.is_socket():
                self.path.unlink()
            self.socket.bind(str(self.path))
            self.socket.settimeout(0.1)
        except BaseException:
            self.socket.close()
            self.lock.close()
            raise
        self.thread = threading.Thread(target=self.receive, name="local-neck", daemon=True)
        self.thread.start()

    def receive(self):
        last_stamp = 0.0
        while not self.stop.is_set():
            try:
                packet = self.socket.recv(257)
            except TimeoutError:
                continue
            if len(packet) > 256:
                continue
            try:
                stamp, pan, tilt, speed = json.loads(packet)
                if not all(type(value) in (int, float) and math.isfinite(value)
                           for value in (stamp, pan, tilt, speed)):
                    continue
                if stamp <= last_stamp or not 0 <= time.monotonic() - stamp < 0.15:
                    continue
                if not (-60 <= pan <= 60 and -25 <= tilt <= 25 and 0 <= speed <= 45):
                    continue
            except (ValueError, TypeError, OverflowError):
                continue
            last_stamp = stamp
            if speed:
                self.pico.move_neck(pan, tilt, max(1, round(speed)), tracking=True)
            else:
                self.pico.hold_neck()

    def close(self):
        self.stop.set()
        self.thread.join()
        self.pico.hold_neck()
        self.socket.close()
        self.path.unlink(missing_ok=True)
        self.lock.close()
