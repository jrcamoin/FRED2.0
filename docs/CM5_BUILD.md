# Compute Module 5 build integration

The current purchase baseline is the [22-item compatibility audit](PARTS_COMPATIBILITY.md),
reviewed 2026-11-17. It supersedes earlier assumptions about the official CM5IO
and separate fixed 5 V / 6 V regulators. The linked carrier appears to be
Waveshare CM5-IO-BASE-A; confirm its silkscreen and revision before wiring.
The supplied list contains one buck-converter purchase, not two verified rails.

## Power decision before connecting anything

The identified Waveshare CM5-IO-BASE-A specifies **5 V / 5 A USB-C power**.
Its second HDMI output uses an FFC adapter; it is not a second full-size socket.
Do not apply 12 V to the carrier USB-C input or GPIO. Use the
[Waveshare carrier documentation](https://www.waveshare.com/wiki/CM5-IO-BASE-A),
not official CM5IO jumper locations. The purchased LM2596-type buck is not
approved for the computer's 5 A supply or the two-servo rail.

Initial bring-up uses a suitable standalone 5 V USB-C supply for the Waveshare carrier.
Keep the new 12 V supply disconnected from the computer. A later integrated
power design may use the 12 V supply as an upstream bus **only after** the
regulators' input ranges, output current, protection, thermal performance, and
the I/O board's power-entry method are confirmed. The proposed branches are:

```text
12 V supply (future, after ratings and protection are verified)
  ├── 5 V regulator → rated 5 V loads, possibly the carrier via a validated USB-C power path
  └── 6 V regulator → servo power, if the actual servos specify 6 V

Pico PWM signals → servo signal pins (only after calibration)
Pico GND ↔ servo supply GND (shared signal reference)
```

The 5 V and 6 V outputs must not be tied together. Do not use the perf board,
an unidentified JST connector, or thin signal wire as an unverified main
power bus. Size conductors, fuses, connectors, and regulators using measured
peak load and servo **stall** current, not idle current. Check polarity with
a meter before attaching the CM5, Pico, camera, displays, or servos.
Verify whether the carrier revision uses a 1.8 V or 3.3 V GPIO reference; check its selected
setting before any direct GPIO connection to the 3.3 V Pico or another part.
The current Pi-to-Pico connection is USB, so it does not require a direct
GPIO signal wire.

## CSI camera bring-up

With all power disconnected, attach the camera to a compatible CAM/DISP port
using the correct 22-pin adapter/ribbon. Use the Waveshare revision-specific camera configuration. Do not apply
official CM5IO J6 jumper instructions to this carrier. See [Raspberry Pi camera connection](https://www.raspberrypi.com/documentation/accessories/camera.html)
and [Compute Module camera setup](https://www.raspberrypi.com/documentation/computers/compute-module.html).

After boot:

```bash
rpicam-hello --list-cameras
dementia-care-robot hardware-check
```

`/dev/video*` alone is not proof that a CSI camera is usable: Pi systems also
expose codec and ISP nodes. The hardware check now queries `rpicam-hello`.
Only after it identifies the sensor should the head Chromium page be tested
for camera permission and preview. The current head code uses browser
`getUserMedia`; CSI-to-browser exposure still needs validation on the actual
CM5 image. The ROS camera path also needs a compatible camera publisher for
the selected sensor. See [Raspberry Pi camera software](https://www.raspberrypi.com/documentation/computers/camera_software.html).

## Neck assembly and servo bring-up

1. Assemble axles, bushings, universal joints, washers, and retaining pins
   without servos or power. Check full travel by hand for binding, pinch
   points, loose shafts, and cable snagging.
2. Mount one servo and verify its model and rail voltage. Obtain manufacturer stall-current data and verify
   current under controlled, current-limited loading; do not lock an unknown
   servo. Confirm the regulator and connectors cover both servos together.
3. With the horn detached, determine safe center and pulse endpoints. Record
   the mechanical angle limits with the horn and linkage installed.
4. Fill `SERVO_CALIBRATION` in [`firmware/pico/main.py`](../firmware/pico/main.py)
   for both axes. The firmware ships with `SERVO_OUTPUT_ENABLED = False` and
   refuses to enable outputs while calibration fields are missing.
5. Enable one axis at a time at low speed, with a power disconnect within
   reach. Recheck the limits after the full head, camera cable, and LCD loads
   are attached. The current control path commands position but has no
   measured servo feedback or mechanical end-stop sensing.

Do not infer servo voltage, torque, or PWM pulse range from the purchase list;
those depend on the exact model.

## Build record to fill in

| Item | Exact model / rating / measured result |
|---|---|
| I/O board and CM5 RAM/storage variant | Pending |
| Carrier GPIO reference setting | Pending |
| Camera model, cable, and chosen CAM/DISP port | Pending |
| Head and body LCD models, power draw, and audio/USB paths | Pending |
| Servo models, quantity, voltage, stall current, pulse range | Pending |
| 5 V regulator input/output/current rating | Pending |
| 6 V regulator input/output/current rating | Pending |
| 12 V supply rated current and connector polarity | Pending |
| JST connector series, pin count, and current rating | Pending |
| LED ring type/count and measured current | Pending |
| Pico/RP2040 model and serial connection | Pending |

## First powered milestone

Power only the identified carrier from its validated 5 V USB-C supply. Confirm both LCDs,
audio, and the CSI camera. Then connect the Pico over USB with servo output
disabled. Test the HELP and ACTION switches. Add the separate servo rail and
one calibrated actuator only after the power and mechanical records above are
complete. The [Pi startup guide](../deploy/pi5/README.md) covers boot and
audio checks.
