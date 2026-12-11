"""Run the shipped MicroPython command loop with simulated pins and a USB stream."""

import ast
import io
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


class BenchComplete(Exception):
    pass


class PicoTrackingFirmwareTests(unittest.TestCase):
    def run_firmware(self, enabled, commands, calibration=None, uart_mode=False):
        firmware = Path(__file__).resolve().parents[1] / "firmware/pico/main.py"
        program = ast.parse(firmware.read_text(), filename=str(firmware))
        overrides = {"SERVO_OUTPUT_ENABLED": enabled}
        if uart_mode:
            overrides["UART_PINS"] = (0, 0, 1)
        if calibration is not None:
            overrides["SERVO_CALIBRATION"] = calibration
        for node in program.body:
            if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
                name = node.targets[0].id
                if name in overrides:
                    node.value = ast.parse(repr(overrides[name]), mode="eval").body

        class Pin:
            OUT, IN, PULL_UP = range(3)

            def __init__(self, number, *_):
                self.number = number

            def value(self):
                return 1

        serial = io.StringIO("" if uart_mode else commands)
        wire = io.BytesIO(commands.encode())
        uart = Mock(any=lambda: min(3, len(commands) - wire.tell()), read=wire.read)
        output = io.StringIO()
        millis = 0

        def sleep_ms(duration):
            nonlocal millis
            millis += duration
            if millis > 1200:
                raise BenchComplete

        pwm = Mock(side_effect=lambda pin: Mock(pin=pin))
        modules = {
            "machine": SimpleNamespace(Pin=Pin, PWM=pwm, UART=Mock(return_value=uart)),
            "neopixel": SimpleNamespace(NeoPixel=Mock()),
            "uselect": SimpleNamespace(POLLIN=1, poll=lambda: SimpleNamespace(
                register=Mock(), poll=lambda _: serial.tell() < len(commands),
            )),
            "time": SimpleNamespace(ticks_ms=lambda: millis, ticks_diff=lambda a, b: a - b,
                                    sleep_ms=sleep_ms),
        }
        scope = {}
        with patch.dict(sys.modules, modules), patch.object(sys, "stdin", serial), patch.object(sys, "stdout", output):
            with self.assertRaises(BenchComplete):
                exec(compile(ast.fix_missing_locations(program), str(firmware), "exec"), scope)
        return scope["neck"], pwm, (b"".join(call.args[0] for call in uart.write.call_args_list).decode() if uart_mode else output.getvalue())

    def test_uncalibrated_build_reports_unavailable_and_keeps_pwm_off(self):
        state, pwm, output = self.run_firmware(False, "NECK_STATUS\nTRACK 2 -2\n")
        self.assertIn("NECK_READY 0", output)
        pwm.assert_not_called()
        self.assertEqual((state["pan"], state["tilt"]), (0, 0))

    def test_calibrated_firmware_slews_and_clamps_both_axes(self):
        calibration = {
            "pan": dict(min_deg=-1, max_deg=1, min_us=1250, center_us=1500, max_us=1750),
            "tilt": dict(min_deg=-1, max_deg=1, min_us=1750, center_us=1500, max_us=1250),
        }
        state, pwm, output = self.run_firmware(True, "NECK_STATUS\nTRACK 2 -2\n", calibration)
        self.assertIn("NECK_READY 1", output)
        self.assertEqual([call.args[0].number for call in pwm.call_args_list], [18, 19])
        self.assertEqual((state["pan"], state["tilt"], state["speed"]), (1, -1, 12))

        held, _, _ = self.run_firmware(True, "TRACK 2 -2\nTRACK_HOLD\n", calibration)
        self.assertAlmostEqual(held["pan"], 0.12)
        self.assertAlmostEqual(held["tilt"], -0.12)
        self.assertEqual((held["pan"], held["tilt"]), (held["target_pan"], held["target_tilt"]))

    def test_gpio_uart_accepts_fragmented_commands_and_discards_overlong_lines(self):
        calibration = {
            axis: dict(min_deg=-2, max_deg=2, min_us=1250, center_us=1500, max_us=1750)
            for axis in ("pan", "tilt")
        }
        state, _, output = self.run_firmware(
            True, "NECK_STATUS\r\n" + ("X" * 65) + "TRACK 2 2\nTRACK 1 -1\n",
            calibration, uart_mode=True,
        )
        self.assertEqual(output, "NECK_READY 1\n")
        self.assertEqual((state["pan"], state["tilt"]), (1, -1))
