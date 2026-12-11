# FRED hardware integration

## Recommended roles

| Part | Role |
|---|---|
| Raspberry Pi Compute Module 5 and I/O board | Runs the Python server, two Chromium windows, CSI camera/audio, storage, and AI integrations |
| Raspberry Pi Pico / RP2040 | Owns LED timing, neck servo trajectories, and physical switches over USB serial |
| Head LCD | Displays `/head`: expressive face, local camera gaze, and behavior state |
| Body LCD | Displays `/app`: conversation, reminders, photos, and touch controls |
| Raspberry Pi Camera | CSI camera on the I/O board; detect with `rpicam-hello --list-cameras` |
| Microphone | Prefer a USB microphone or USB audio adapter connected to the device running the browser |
| Speakers | Use the head LCD's HDMI audio output or a Pi USB audio adapter |
| Addressable LED ring | Connect to Pico; shows idle, listening, thinking, speaking, and alert states |
| Switches | Connect to Pico as HELP and ACTION inputs |

The current voice UI records through the browser. If Chromium runs in kiosk mode on the Pi, it uses the Pi's selected microphone and speakers. If the page runs on a tablet, it uses the tablet's microphone and speakers. HDMI can carry speaker audio to an LCD, but a microphone attached to the LCD needs a separate USB data path back to the Pi. CM5IO has no analog audio jack; use HDMI or USB audio output. See the [CM5 parts and power record](CM5_BUILD.md) before connecting the new regulators or servos.

## Pico default wiring

The defaults are at the top of `firmware/pico/main.py` and can be changed there.

| Function | Pico connection |
|---|---|
| LED ring data | GP16 through a suitable logic-level shifter when the ring is powered at 5 V |
| HELP switch | GP14 to switch, other switch terminal to GND |
| ACTION switch | GP15 to switch, other switch terminal to GND |
| Pan servo signal | GP18, disabled until the servo and mechanical limits are calibrated |
| Tilt servo signal | GP19, disabled until the servo and mechanical limits are calibrated |
| Pi communication | Pico USB data port to a Pi USB port; FRED discovers it automatically |

The switches use internal pull-ups and are active-low. Firmware debounce is included.
`SERVO_OUTPUT_ENABLED` is `False` in the Pico firmware. Fill every calibration
field and validate the separate servo supply before enabling PWM output.

Important electrical constraints:

- Confirm that the ring is a WS2812/NeoPixel-compatible part before using this firmware.
- Do not power an LED ring from a Pi or Pico 3.3 V GPIO pin.
- Use an appropriately rated external supply for the ring, sized for its LED count and maximum brightness.
- Join the Pico ground and LED-supply ground. Never join two positive supply rails.
- Add the capacitor and data-line resistor recommended by the LED-ring manufacturer.
- The official CM5IO can select 1.8 V or 3.3 V GPIO reference. Verify its
  setting before connecting any GPIO signal. The Pico uses 3.3 V logic; add
  appropriate level shifting if the carrier is set to 1.8 V. Never apply
  5 V directly to either GPIO input.
- Verify polarity and pin labels against the exact board and ring datasheets before applying power.

## Install the Pico firmware

1. Install MicroPython on the Pico.
2. Edit `LED_COUNT` and pin constants in `firmware/pico/main.py` to match the actual hardware.
3. Copy that file to the Pico as `main.py` using Thonny or `mpremote`.
4. Connect the Pico's data-capable USB port to the Pi, then run the diagnostic:

```bash
dementia-care-robot hardware-check
```

The Pico protocol is deliberately small:

```text
Pi -> Pico: LED idle|listening|thinking|speaking|alert|off
Pi -> Pico: NECK pan_degrees tilt_degrees speed_degrees_per_second
Pico -> Pi: SWITCH HELP PRESS
Pico -> Pi: SWITCH HELP RELEASE
```

Pressing HELP invokes the existing urgent caregiver-notification path. At present that notifier only logs to the Pi console; it is not an emergency service.

## Run on the Pi and LCD

Install 64-bit Raspberry Pi OS Desktop on the Compute Module 5 and attach both LCDs before boot so the desktop detects their layout. Raspberry Pi OS includes Python 3 and the desktop image includes Chromium. On the official CM5 I/O board, use its specified 5 V USB-C input; the newly purchased 12 V supply is not a direct input to that board. See the official [Compute Module hardware guide](https://www.raspberrypi.com/documentation/computers/compute-module.html).

```bash
sudo apt update
sudo apt install python3-venv python3-cryptography chromium alsa-utils pipewire-bin curl speech-dispatcher speech-dispatcher-espeak-ng
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
python -m pip install --no-deps -e .
export ROBOT_LLM_API_KEY="your-key"
dementia-care-robot hardware-check
dementia-care-robot web --host 127.0.0.1 --pico auto
```

Using Raspberry Pi OS's `python3-cryptography` package avoids building that dependency during device setup. Verify the install before configuring startup:

```bash
python -c "from cryptography.fernet import Fernet; print('cryptography OK')"
python -m unittest discover -s tests -v
```

For current Raspberry Pi OS Desktop with labwc, follow the [CM5 two-screen startup guide](../deploy/pi5/README.md). It includes audio routing, window rules for both LCDs, graphical autostart, and a reboot check. The head is served on port 8081, while the main app stays on port 8080; `--head-port` changes the head port. Both share one robot state. First verify the CSI sensor with `rpicam-hello --list-cameras`, then test whether Chromium exposes that sensor to the head page. The current browser tracking uses `getUserMedia`; a camera reported by `rpicam-hello` is not proof that Chromium can capture it. Grant the head profile camera and microphone permission during setup, then tap **Enable Hey FRED** once. Tap **Show tracking** to see the live camera and a green box around the face FRED follows. Browser speech recognition requires Chromium support and may use an online provider; check the visible head status if speech or playback fails.

Chromium on Linux needs its speech-dispatcher launch flag for browser text-to-speech. If FRED shows a reply but speech playback fails, test `spd-say "Hello from FRED"` in the Pi desktop terminal. If that is silent, check the default output with `wpctl status` and select the head speakers. Close every Chromium window using the head profile before restarting it with `--enable-speech-dispatcher`; a new command may reuse an already running browser without applying a new flag.

If **Enable Hey FRED** reports a speech recognition `network` error despite working Pi internet, use **Tap to speak** on the head display. Tap once to start recording and again to send the question. This uses FRED's configured transcription endpoint instead of Chromium's speech recognition service, so set `ROBOT_LLM_API_KEY` on the Pi and run without `--offline` or `--local-ai`. Audio is sent to the configured transcription provider after the second tap. The wake phrase remains unavailable until Chromium speech recognition works or a local wake engine is added.

For an appliance-style installation, copy the repository to `/opt/fred`, create a dedicated `fred` system user, create `/var/lib/fred` owned by that user, install into `/opt/fred/.venv`, and install `deploy/fred.service` as `/etc/systemd/system/fred.service`. The supplied unit grants the standard `dialout`, `video`, and `audio` supplementary groups. Review the unit paths before starting it.

The supplied service uses automatic Pico discovery and prefers `/dev/serial/by-id/...` before trying `/dev/ttyACM*`. If more than one USB serial device is connected, set the Pico's stable path explicitly in `/opt/fred/.env`:

```bash
ls -l /dev/serial/by-id/
printf 'ROBOT_PICO_DEVICE=/dev/serial/by-id/YOUR_PICO_DEVICE\n' | sudo tee -a /opt/fred/.env
sudo systemctl daemon-reload
sudo systemctl enable --now fred
sudo systemctl status fred
```

If `hardware-check` reports `Pico access: permission denied`, verify that the running account has the `dialout` group, then sign out or restart the service so the new group is applied. If it reports no microphone or speaker, use `arecord -l` and `aplay -l` to confirm ALSA sees the USB audio device. A charge-only USB cable will power a Pico but will never create a serial device.

The caregiver dashboard reports network reachability, free storage, uptime, Pico connection, last resident check-in, and Raspberry Pi under-voltage/throttling when `vcgencmd` is installed. Treat an under-voltage warning as a power-supply or cable fault; do not hide it in production.

The resident ACTION switch acknowledges the currently displayed reminder. The HELP switch creates an urgent alert through configured SMS/push contacts. Test the entire notification chain—including a deliberately disconnected network—before every supervised pilot.

## Before final wiring

Record the exact model or a clear photo of each LCD, microphone, speaker/amplifier, LED ring, switch, power supply, and Pico board. In particular, LED type, LED count, voltage, speaker amplification, microphone interface, and LCD input determine the final wiring and power design.

## Camera-guided neck tracking on HumanFrame

The team's [Purchase Items BOM](https://docs.google.com/spreadsheets/d/1AEMzJIMFx_HHfB2AypdnCez1nd1Cz7StFRUyzgmbNI8/edit#gid=142151505)
lists a CM5 and carrier, an Arducam autofocus camera, a Raspberry Pi Pico,
two Miuzei digital servos, and 7-inch GeeekPi and 10-inch Hosyond displays
listed at 1024×600. Confirm the installed carrier and panel modes on the Pi.
The launcher and FRED use the display's reported viewport.

Use the camera on the moving head and verify its view turns with the neck.
The Pi runs face detection through HumanFrame. The Pico applies the calibrated
travel limits and moves at up to 12 degrees per second for automatic tracking.
A fresh detection can request up to two degrees per axis. Centered, missing,
and stale targets cause FRED to hold its current pose. The eye display keeps
the gaze centered while the neck follows.

Automatic tracking requires the Pico firmware in this repository and Core
camera responses that provide `frame_id` and `frame_age_ms`. Older firmware
continues to support manual neck commands, LEDs, and switches. With tracking
unavailable, the display can still follow using the eyes.

Before enabling motion, measure the usable pan and tilt ranges on the assembled
neck, check travel and cable clearance, and validate the servo supply and
independent power cutoff. Program these measured ranges into the Pico and
confirm the two response directions at low travel. Then set
`FRED_PICO_DEVICE` to the Pico's stable USB path, `FRED_NECK_TRACKING=1`, and
`FRED_NECK_PAN_SIGN` and `FRED_NECK_TILT_SIGN` to the verified sign (`1` or
`-1`) for the camera and mounting. Use the installed app's `fred.env`.
Confirm tracking from both sides and then cover the camera, disconnect Pico
USB, and stop FRED. In each case confirm no further commanded travel after
the current correction. Repeat with both LCDs and the actual touch mapping.

## Local photo session

In **Activities → Familiar photos**, open **Start a photo session**. Upload
photos through the existing caregiver interface first. FRED shows one photo
at a time and reads a prepared prompt. Use the on-screen buttons or tap to
speak and say “next,” “repeat,” or “stop.” Voice commands are processed locally
and their transcripts are discarded. The same camera and Pico tracking loop
runs independently of the two displays.

Set `ROBOT_OFFLINE_MODE=1` in FRED's `fred.env` and enable Core's
`llm.offline_only` setting for the local-only configuration. In this mode Help
alerts remain in the caregiver dashboard. SMS and external webhook delivery
are unavailable. Wi-Fi setup and the existing local photo upload path can
still be used.

### Caregiver photo uploads over Wi-Fi

The robot displays and resident APIs listen on loopback. Do not proxy these
ports onto Wi-Fi. For photo uploads, create the caregiver password on the
robot and enable the separate HTTPS listener in `fred.env`:

```text
FRED_UPLOAD_ADDRESS=<Pi's private Wi-Fi IPv4 address>
FRED_UPLOAD_PORT=8443
FRED_UPLOAD_CERT=<TLS certificate file>
FRED_UPLOAD_KEY=<TLS private key file>
```

Use a certificate the caregiver's browser trusts, with the configured IP
address listed in its subject alternative names. Open the configured HTTPS
address on the caregiver device. This listener accepts photos after sign-in
and cannot retrieve photos or reach the resident screens, session APIs, or
sensors. If the listener cannot start because the Wi-Fi address or TLS files
are unavailable, both local screens continue to work. Start with a trusted
local network and keep the private key readable only by the service account.

### New distribution board with GPIO UART

| Connector | Board function | Software impact |
| --- | --- | --- |
| 1 | 12 V output to the body display buck converter | Verify the buck output against the body screen's input rating. The body display still uses its video and touch links. |
| 2 | Raspberry Pi 5 power | Use the Pi's intended power path and verify the supply under load. |
| 3 | Head display power | Confirm the screen voltage and keep its video/data connection. |
| 4 | Pi-to-Pico GPIO UART | Configure both ends for 115200 baud, 8 data bits, no parity, one stop bit, no flow control. |
| 5 | Amplifier speaker outputs | Select the Pi audio device that physically feeds the amplifier input as Core's ALSA playback device. |
| Two unnumbered three-pin headers | Pan and tilt servo power, ground and signal | Verify the signal GPIO for each header. Firmware starts with servo PWM disabled. |

The photo and connector labels do not establish pad order, output voltages,
Pico GPIO numbers, or which servo header is pan. Confirm these by tracing the
board before connecting it. UART connects TX to RX in each direction with a
common ground and 3.3 V logic. The Pi and Pico each use their intended power
connections.

For a Pi 5 wired to GPIO14/15 on the 40-pin header, verify the active
header UART on the installed Raspberry Pi OS. The default `/dev/serial0`
can point at the separate debug connector. Disable the serial console and
any getty on the chosen hardware UART and give the FRED service user access.
See the official [Pi UART configuration](https://www.raspberrypi.com/documentation/computers/configuration.html#configuring-uarts)
and [Pico UART pin groups](https://docs.micropython.org/en/latest/rp2/quickref.html#uart-serial-bus).

- In Pico firmware set `UART_PINS` to the verified `(UART id, TX GPIO, RX GPIO)`.
  Verify `PAN_SERVO_PIN` and `TILT_SERVO_PIN` independently. The existing GP18/GP19
  defaults apply only if those signals match the new board. Leave PWM disabled
  for the initial communications check.
- In HumanFrame FRED set `FRED_PICO_UART_DEVICE` to the verified Linux tty in
  `fred.env`. With this option absent, FRED continues to use `FRED_PICO_DEVICE`
  or `ROBOT_PICO_DEVICE` for the original USB connection. The Pico firmware
  selects only one transport at a time.
- Verify the Pico responds to `NECK_STATUS` with `NECK_READY 0` with PWM disabled.
  Check switches and LEDs, then verify both LCDs and ALSA speaker playback.
  Calibrate both servo axes before enabling tracking.

Camera frames and face detection stay on the Pi. Connector 4 carries only
the small pan/tilt corrections, hold, status, LED, and switch messages.
If UART status replies stop, FRED stops issuing tracking commands and
returns to eye-only gaze.
