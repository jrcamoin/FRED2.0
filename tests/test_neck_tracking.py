import io
import unittest
from unittest.mock import Mock

from dementia_care_robot.hardware import PicoBridge
from dementia_care_robot.neck_tracking import NeckTracking


class NeckTrackingTests(unittest.TestCase):
    def test_commands_once_per_fresh_frame_and_holds_when_target_lost(self):
        pico = Mock()
        tracking = NeckTracking(None, pico, (-1, 1))
        sample = {"frame_id": 1, "frame_age_ms": 10, "boxes": [{}], "u": 1, "v": -1}
        tracking.update(sample)
        tracking.update(sample)
        pico.track_neck.assert_called_once_with(-2, -2)
        self.assertTrue(tracking.has_target)
        tracking.update({**sample, "frame_age_ms": 2000})
        tracking.update(None)
        pico.hold_tracking.assert_called_once()
        self.assertFalse(tracking.has_target)

    def test_center_and_missing_metadata_do_not_move_neck(self):
        pico = Mock()
        tracking = NeckTracking(None, pico, (1, 1))
        sample = {"frame_id": 1, "frame_age_ms": 0, "boxes": [{}], "u": 0.01, "v": 0}
        tracking.update(sample)
        self.assertTrue(tracking.has_target)
        tracking.update({"u": 1, "v": 1, "boxes": [{}]})
        self.assertFalse(tracking.has_target)
        pico.track_neck.assert_not_called()

    def test_bridge_preserves_legacy_protocol_and_requires_ready_reply(self):
        stream = io.BytesIO()
        bridge = PicoBridge("test", Mock(), stream)
        bridge._connected.set()
        bridge.track_neck(2, 0)
        bridge.move_neck(3, 4)
        bridge.handle_line("NECK_READY 1")
        bridge.track_neck(2, 0)
        bridge.hold_tracking()
        bridge.handle_line("NECK_READY 0")
        bridge.track_neck(2, 0)
        self.assertEqual(stream.getvalue(), b"NECK 3.0 4.0 90\nTRACK 2.00 0.00\nTRACK_HOLD\n")
