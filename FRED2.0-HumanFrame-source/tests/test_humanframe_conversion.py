"""HumanFrame integration contracts (run with PYTHONPATH=src)."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from dementia_care_robot.humanframe_integration import HumanFrameIntegration
from dementia_care_robot.web import RobotApplication, _page, make_handler


class HumanFrameConversionTests(unittest.TestCase):
    def test_record_wav_uses_sdk_without_application_file_access(self):
        sdk = Mock()
        sdk.audio.record_wav.return_value = b'RIFF' + b'\0' * 40
        bridge = HumanFrameIntegration(sdk)
        self.assertEqual(bridge.record_wav(3)[:4], b'RIFF')
        sdk.audio.record_wav.assert_called_once_with(duration=3)
        sdk.audio.record.assert_not_called()

    def test_head_uses_runtime_microphone_in_humanframe_mode(self):
        from dementia_care_robot.web import _head_page
        with patch.dict(os.environ, {'ROBOT_HUMANFRAME_MODE': '1'}):
            self.assertIn(b'data-humanframe="1"', _head_page())
        with patch.dict(os.environ, {'ROBOT_HUMANFRAME_MODE': '0'}):
            self.assertIn(b'data-humanframe="0"', _head_page())

    def test_wav_transcription_filename_is_wav(self):
        from dementia_care_robot.speech import OpenAITranscriber
        import io
        with patch('dementia_care_robot.speech.urlopen') as urlopen:
            urlopen.return_value.__enter__.return_value = io.BytesIO(b'{"text":"hello"}')
            transcriber = OpenAITranscriber('dummy')
            self.assertEqual(transcriber.transcribe(b'RIFF' + b'\0'*40, 'audio/wav'), 'hello')
            request = urlopen.call_args.args[0]
            self.assertIn(b'filename="recording.wav"', request.data)

    def test_old_core_tracking_has_actionable_update_error(self):
        sdk = Mock()
        sdk.status.return_value = {"capabilities": {}}
        bridge = HumanFrameIntegration(sdk)
        with self.assertRaisesRegex(RuntimeError, "Update HumanFrame Core"):
            bridge.track()
        sdk.camera.track.assert_not_called()

    def test_camera_preview_stream_uses_authorized_core_sdk(self):
        sdk = Mock()
        sdk.status.return_value = {"capabilities": {"camera_tracking": True}}
        sdk.camera.stream.return_value = "stream-response"
        bridge = HumanFrameIntegration(sdk)
        self.assertEqual(bridge.camera_stream(), "stream-response")
        sdk.camera.stream.assert_called_once_with()

    def test_duration_is_bounded(self):
        bridge = HumanFrameIntegration(Mock())
        for duration in (0, 11, -1):
            with self.assertRaises(ValueError):
                bridge.record_wav(duration)

    def test_humanframe_resident_mic_button_is_explicit(self):
        with tempfile.TemporaryDirectory() as td:
            with patch.dict(os.environ, {'ROBOT_HUMANFRAME_MODE':'1', 'ROBOT_OFFLINE_MODE':'1'}, clear=True), patch('dementia_care_robot.web.HumanFrameIntegration', return_value=Mock()):
                app = RobotApplication(Path(td))
                page = _page(app).decode()
                self.assertNotIn('id="robotMicButton"', page, 'No transcription credentials means no robot microphone button')
                self.assertIn('humanframe-voice.js', page)
