import json
import socket
import tempfile
import time
import unittest
from io import BytesIO
from pathlib import Path
from threading import Event

from dementia_care_robot.hardware import PicoBridge
from dementia_care_robot.local_neck import LocalNeckReceiver
from dementia_care_robot.web import _head_page


class LocalNeckTests(unittest.TestCase):
    def test_socket_filters_commands_and_sends_hold(self):
        stopped = Event()

        class ObservedBridge(PicoBridge):
            def hold_neck(self):
                super().hold_neck()
                stopped.set()

        with tempfile.TemporaryDirectory() as directory, socket.socket(
            socket.AF_UNIX, socket.SOCK_DGRAM
        ) as sender:
            stream = BytesIO()
            bridge = ObservedBridge("test", lambda *_: None, stream)
            receiver = LocalNeckReceiver(Path(directory), bridge)
            try:
                destination = str(receiver.path)
                now = time.monotonic()
                for packet in (
                    b"bad json",
                    json.dumps([now - 1, 50, 0, 20]).encode(),
                    json.dumps([now, 61, 0, 20]).encode(),
                    json.dumps([now, 10, -5, 20]).encode(),
                    json.dumps([now, 11, -5, 20]).encode(),
                    json.dumps([time.monotonic(), 10, -5, 0]).encode(),
                ):
                    sender.sendto(packet, destination)
                self.assertTrue(stopped.wait(1))
                self.assertEqual(stream.getvalue(), b"TRACK 10.00 -5.00 20\nHOLD\n")
            finally:
                receiver.close()
            self.assertFalse(receiver.path.exists())

    def test_local_head_loads_ros_gaze(self):
        self.assertIn(b"hri-gaze.js", _head_page(ros_tracking=True))
        self.assertNotIn(b"head-tracking.js", _head_page(ros_tracking=True))
        self.assertIn(b"head-tracking.js", _head_page())
