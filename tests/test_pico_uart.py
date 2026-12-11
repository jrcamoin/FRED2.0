import os
import pty
import select
import termios
import time
import unittest

from dementia_care_robot.hardware import PicoBridge


class PicoUARTTests(unittest.TestCase):
    def test_gpio_uart_configures_tty_and_expires_when_pico_stops_replying(self):
        master, slave = pty.openpty()
        self.addCleanup(os.close, master)
        self.addCleanup(os.close, slave)
        bridge = PicoBridge(os.ttyname(slave), lambda *_: None, gpio_uart=True)
        bridge.start()
        self.addCleanup(bridge.close)
        data = b""
        deadline = time.monotonic() + 3
        while b"NECK_STATUS\n" not in data and time.monotonic() < deadline:
            if select.select([master], [], [], .1)[0]:
                data += os.read(master, 256)
        self.assertIn(b"NECK_STATUS\n", data)
        self.assertEqual(termios.tcgetattr(slave)[4:6], [termios.B115200, termios.B115200])
        self.assertFalse(bridge.connected)
        os.write(master, b"NECK_RE")
        os.write(master, b"ADY 1\r\n")
        deadline = time.monotonic() + 1
        while not bridge.tracking_ready and time.monotonic() < deadline:
            time.sleep(.01)
        self.assertTrue(bridge.tracking_ready)
        bridge.track_neck(1, -1)
        deadline = time.monotonic() + 1
        while b"TRACK 1.00 -1.00\n" not in data and time.monotonic() < deadline:
            if select.select([master], [], [], .1)[0]:
                data += os.read(master, 256)
        self.assertIn(b"TRACK 1.00 -1.00\n", data)
        deadline = time.monotonic() + 3
        while bridge.tracking_ready and time.monotonic() < deadline:
            time.sleep(.05)
        self.assertFalse(bridge.connected)
        self.assertFalse(bridge.tracking_ready)
