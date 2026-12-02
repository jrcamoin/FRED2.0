# Purchased-parts compatibility audit

Reviewed 2026-11-17 against the supplied 22-line purchase list, repository,
and sources below. **Assembly compatibility is not yet verified.** No physical
robot, dimensioned CAD, wiring diagram, or bench measurements were available.
Received status is the user's inventory status, not an electrical approval.
Quantities are purchased units/packs, not necessarily individual pieces.

## Findings that affect the build

- The linked carrier appears to be **Waveshare CM5-IO-BASE-A**, not the official
  Raspberry Pi CM5IO. Verify its silkscreen/revision. Waveshare specifies 5 V / 5 A
  USB-C power and two HDMI outputs, one through an FFC connector. Use the
  carrier-specific HDMI1 adapter and ribbon pinout; do not copy official-board
  jumper locations. [Waveshare product](https://www.waveshare.com/cm5-io-base-a.htm?sku=30489),
  [carrier manual](https://www.waveshare.com/wiki/CM5-IO-BASE-A).
- **CM5104000 is wireless, 4 GB RAM, Lite (no eMMC).** Provide a boot microSD
  card and cooling; neither is in this list. Confirm the module label before
  choosing the boot procedure. [Raspberry Pi CM5 datasheet](https://pip-assets.raspberrypi.com/categories/944-raspberry-pi-compute-module-5/documents/RP-008180-DS-7-cm5-datasheet.pdf).
- The purchased buck is provisionally identified as an **LM2596 module**; its
  Amazon page was unavailable during review. If that identification is correct,
  it is unsuitable as the specified 5 A computer supply: TI rates the IC at 3 A,
  and an assembled module can have lower continuous capacity. It is also not
  approved for both servos without their combined stall-current requirement and
  module thermal data. Multiple modules in a pack do not make a parallelable
  supply. [TI LM2596](https://www.ti.com/product/LM2596).
- The item named **“DSI to HDMI” is not established as an active DSI converter**.
  Its linked title describes a straight HDMI connector. Treat it as an unverified
  HDMI FFC adapter, never as a DSI bridge. Similar ribbon connectors do not imply
  matching protocols or pinouts. For two HDMI LCDs, use HDMI0 and the documented
  Waveshare HDMI1 FFC adapter path. A DSI display instead needs its exact panel
  driver and a compatible DSI cable.
- If the supply label confirms **GST120A12-R7B**, the manufacturer rating is
  **12 V, 8.5 A, 102 W**, despite the series name GST120A. Confirm the delivered
  unit and R7B connector pinout; do not assume a barrel-plug adapter fits.
  [MEAN WELL datasheet](https://www.meanwell.com/Upload/PDF/GST120A/GST120A-SPEC.PDF).

## Every purchased item

Each link preserves the supplied ASIN. Unless a manufacturer identification is
explicitly stated above, dimensions and ratings remain unverified; search terms
in purchase URLs are not specifications.

| Item / purchase link | Qty | Received | Compatibility and required action |
|---|---:|:---:|---|
| [Perf board](https://www.amazon.com/dp/B0D8VSYQCW) | 1 | Yes | Suitable for prototyping signals after pitch/clearance checks. Do not route combined servo or computer supply current through unqualified pads/tracks. |
| [JST connectors](https://www.amazon.com/dp/B0BZDCGJ32) | 1 | Yes | Confirm series, pitch, mating halves, wire gauge, contact rating and polarity. “JST” alone does not establish interchangeability or power capacity. |
| [Raspberry Pi camera](https://www.amazon.com/dp/B0C9PYCV9S) | 1 | Yes | Appears to be Arducam B0312 IMX708 Camera Module 3. Confirm label and CSI cable. Test sensor detection and then browser capture separately; see below. |
| [Compute I/O board](https://www.amazon.com/dp/B0DXZXH2H6) | 1 | Yes | Appears to be CM5-IO-BASE-A; compatible CM5 carrier family. Verify revision, HDMI1 adapter, cooling and 5 V / 5 A power path. |
| [Compute Module](https://www.amazon.com/dp/B0DV395M66) | 1 | Yes | CM5104000 per supplied title: supported by existing software; requires boot storage for Lite variant. |
| [M2.5 inserts](https://www.amazon.com/dp/B0CS6YVJYD) | 1 | Yes | Match thread pitch, insert outside diameter/length, printed pilot hole and boss wall thickness. Correct M2.5 screws and lengths are not listed. |
| [Servos](https://www.amazon.com/dp/B07HNTKSZT) | 2 | Yes | Two PWM channels already exist on Pico GP18/GP19. Confirm delivered model, positional rather than continuous operation, voltage, signal threshold, stall current, spline and pulse endpoints. PWM remains disabled pending calibration. |
| [Universal joints](https://www.amazon.com/dp/B0CRVKP2YQ) | 1 | Yes | Measure both bores, shaft fit, attachment method and articulation range. A servo spline needs a matching horn/coupling; a smooth shaft joint is not automatically compatible. |
| [Axles](https://www.amazon.com/dp/B0DWSNNRV8) | 1 | Yes | Measure diameter, length, straightness and usable bearing surface. Verify against joint bore and bushing ID; the URL's “3mm” search is not a measurement. |
| [Bushings](https://www.amazon.com/dp/B0FH4PMPGJ) | 1 | Yes | Confirm ID/OD/length, shaft running clearance, housing fit and axial support. Test free motion after installation. |
| [Clevis pins](https://www.amazon.com/dp/B0816LRVYH) | 3 | Yes | Match diameter and usable grip length to linkage plus washers; measure retaining-hole diameter. |
| [M6 inserts](https://www.amazon.com/dp/B0CS6YCWHD) | 1 | Yes | Match thread pitch to screws and insert OD/length to printed bosses; establish pull-out strength for the loaded neck/frame. |
| [Cotter pin assortment](https://www.amazon.com/dp/B08NDQHZW6) | 1 | Yes | Select a retainer that fits each clevis hole and cannot escape through full motion. Shield exposed ends. |
| [Washers](https://www.amazon.com/dp/B0CBJZNDN4) | 1 | Yes | Check actual ID/OD/thickness for each joint and screw; include thickness in pin grip and screw engagement. |
| [M6 × 20 screws](https://www.amazon.com/dp/B0HC31QDPT) | 1 | Yes | Check pitch, head clearance, effective engagement after washers/parts, and bottoming in inserts. Length alone does not prove fit. |
| [12 V supply](https://www.amazon.com/dp/B0DG511KRP) | 1 | Yes | Upstream supply only; conditional 8.5 A / 102 W rating as above. Verify connector, polarity, branch protection and total power budget. Never connect 12 V to CM5 USB-C, Pico USB, or unverified servo power. |
| [Pins with e-clips](https://www.amazon.com/dp/B0CTMT1N2F) | 1 | Yes | Measure shaft/grip length, groove diameter/width and matching clip. Alternative to clevis retention only where dimensions fit; check clip seating and axial play. |
| [Buck converter](https://www.amazon.com/dp/B0DBVYP91F) | 1 | Yes | Provisionally LM2596; blocked for the 5 A CM5 rail. Verify module markings and continuous output rating before allocating any smaller load. |
| [RPi display cable](https://www.amazon.com/dp/B0D12N6TLW) | 1 | Yes | Confirm endpoint pin counts, pitch, contact orientation and display model. DSI cable is not automatically a CSI or HDMI1 FFC cable. |
| [Item labeled DSI to HDMI](https://www.amazon.com/dp/B01M0A9H62) | 1 | No | Ordered, not received. Conversion unsupported; confirm exact HDMI adapter pinout against Waveshare before connecting. |
| [USB-A breakout](https://www.amazon.com/dp/B0BJ7JTN52) | 1 | No | Ordered, not received. A passive connector breakout is not a USB hub or power regulator. Verify VBUS/GND/D+/D− and host/device direction; do not connect two host VBUS sources. |
| [Micro-USB breakout](https://www.amazon.com/dp/B079Z8RTSM) | 1 | Yes | Verify connector gender, pinout, ID pin and both data lines for Pico serial. Not an approved 5 A CM5 power path. Prefer an intact USB data cable for bring-up. |

## Integration and acceptance

The Python diagnostics already recognize CM5, check two displays and query
`rpicam-hello`. The firmware already supports two calibrated positional PWM
servos at 50 Hz. No software setting can establish connector ratings, joint
fit, power capacity or a missing signal converter.

1. **Power:** use a validated 5 V / 5 A USB-C supply for the carrier initially.
   Later, a suitably rated 12-to-5 V converter may feed its documented power
   entry. Use a separate servo regulator at the actual servo-rated voltage.
   Join signal grounds, keep positive rails separate, and prevent USB backfeed.
   Budget upstream current as `sum(Vout × Iout / efficiency) / 12`, including
   displays, audio, USB, fan and simultaneous servo peaks. Check voltage at loads,
   transient droop, wire/connector temperature and regulator thermal performance.
2. **Video:** HDMI0 → one HDMI LCD; HDMI1 FFC → verified Waveshare-compatible
   adapter → second HDMI LCD. Alternatively use a supported DSI panel. Connect
   the camera to a documented CSI-capable port. Power off before inserting FFCs.
   Verify both displays with `wlr-randr`; use the actual connector names in
   `deploy/pi5/labwc-window-rules.xml`.
3. **Camera:** confirm B0312 label, follow the
   [Arducam IMX708 instructions](https://docs.arducam.com/Raspberry-Pi-Camera/Native-camera/12MP-IMX708/),
   and run `rpicam-hello --list-cameras`. The manufacturer's
   [B0312 specification](https://www.arducam.com/arducam-12mp-imx708-autofocus-camera-module-with-hdr-pdaf-for-raspberry-pi.html)
   describes a native CSI/libcamera sensor. That does not establish Chromium
   `getUserMedia` support: separately test the head preview and tracking. A
   compatible camera bridge/publisher remains necessary if browser capture fails.
4. **Mechanics:** record caliper measurements for every fit above and compare
   with CAD before changing printed parts. Verify unpowered travel, cable slack,
   retention and head-load torque. Size torque using mass × gravity × lever arm
   with allowance for acceleration and friction. No CAD fit is certified here.
5. **Motion:** obtain servo manufacturer stall data; do not deliberately lock
   an unknown servo. Verify current with controlled, current-limited load testing.
   Calibrate pulses with horn detached, then mechanical endpoints with linkage
   installed. Fill `SERVO_CALIBRATION` before setting `SERVO_OUTPUT_ENABLED`.
   Disabled PWM is not a physical power disconnect. Recheck under final head load.
6. **Full system:** run `dementia-care-robot hardware-check`, test audio, touch,
   camera, Pico reconnect and two displays concurrently, then repeat during
   controlled motion. Passing diagnostics is not certification of the power or
   mechanics; record measured results before declaring the assembly compatible.

Still absent from this purchase list: Pico/RP2040 controller required by current
firmware, exact LCDs, microphone, speakers/amplifier, LED ring, switches, boot
storage, cooling, validated main/servo regulation, required cables/adapters and
branch protection. These may already exist, but their models/ratings must be
added to the build record. The two unreceived items cannot be bench-verified yet.
