"""Convert fresh Core camera detections to small, bounded Pico corrections."""

import logging
import math
import os
import threading

LOG = logging.getLogger(__name__)


def configured_directions():
    if os.environ.get("FRED_NECK_TRACKING") != "1":
        return None
    directions = tuple(os.environ.get(f"FRED_NECK_{axis}_SIGN") for axis in ("PAN", "TILT"))
    if any(sign not in {"1", "-1"} for sign in directions):
        LOG.warning("Automatic neck tracking needs explicit pan and tilt directions")
        return None
    return tuple(map(int, directions))


class NeckTracking:
    def __init__(self, camera, pico, directions):
        self.camera = camera
        self.pico = pico
        self.directions = directions
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self.run, name="fred-neck-tracking", daemon=True)
        self.frame = None
        self.following = False
        self.has_target = False

    def run(self):
        try:
            while not self.stop.is_set():
                if self.pico.tracking_ready:
                    try:
                        sample = self.camera.track()
                    except Exception:
                        sample = None
                    if not self.stop.is_set() and self.pico.tracking_ready:
                        self.update(sample)
                else:
                    self.has_target = False
                    if self.pico.connected:
                        self.pico.request_neck_status()
                self.stop.wait(0.25 if self.pico.tracking_ready else 1)
        finally:
            self.pico.hold_tracking()

    def update(self, sample):
        if not isinstance(sample, dict):
            sample = {}
        frame = sample.get("frame_id")
        age = sample.get("frame_age_ms")
        coords = (sample.get("u"), sample.get("v"))
        fresh = (
            type(frame) is int and frame > 0
            and type(age) in (int, float) and 0 <= age <= 1200
            and sample.get("boxes")
            and all(type(value) in (int, float) and math.isfinite(value) and abs(value) <= 1
                    for value in coords)
        )
        self.has_target = bool(fresh)
        if not fresh:
            if self.following:
                self.pico.hold_tracking()
            self.following = False
            return
        if self.frame == frame:
            return
        self.frame = frame
        pan, tilt = (
            sign * math.copysign(min(2, 4 * max(0, abs(value) - 0.08)), value)
            for sign, value in zip(self.directions, coords)
        )
        if pan or tilt:
            self.pico.track_neck(pan, tilt)
            self.following = True
        elif self.following:
            self.pico.hold_tracking()
            self.following = False

    def close(self):
        self.stop.set()
        self.pico.hold_tracking()
        self.thread.join(timeout=1)
