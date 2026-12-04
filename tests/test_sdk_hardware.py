import json
import os
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import Mock, patch

from dementia_care_robot.web import RobotApplication, make_handler, _head_page, _page
from dementia_care_robot.humanframe_integration import HumanFrameIntegration


class Socket:
    def __init__(self, path, data, origin=None):
        body = json.dumps(data).encode()
        headers = f'POST {path} HTTP/1.1\r\nHost: localhost\r\nContent-Length: {len(body)}\r\n'
        if origin:
            headers += f'Origin: {origin}\r\n'
        self.input = BytesIO(headers.encode() + b'\r\n' + body)
        self.output = b''
    def makefile(self, *args):
        return self.input
    def sendall(self, data):
        self.output += data
    def json(self):
        return json.loads(self.output.split(b'\r\n\r\n', 1)[1])


class SDKHardwareTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.environment = patch.dict(os.environ, {'ROBOT_HUMANFRAME_MODE': '1'}, clear=True)
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.sdk = Mock()
        self.sdk.status.return_value = {'capabilities': {'audio_transcription': True, 'camera_tracking': True}}
        self.sdk.audio.record_wav.return_value = b'RIFF audio'
        self.sdk.audio.transcribe.return_value = {'success': True, 'text': 'Hello FRED'}
        self.sdk.llm.chat.return_value = {'success': True, 'text': 'Hello there.'}
        self.sdk.audio.speak.return_value = {'success': True, 'playing': True, 'simulated': False}
        self.sdk.audio.status.return_value = {'success': True, 'playing': True, 'error': None}
        bridge = HumanFrameIntegration(self.sdk)
        with patch('dementia_care_robot.web.HumanFrameIntegration', return_value=bridge):
            self.app = RobotApplication(Path(self.temp.name))
        self.addCleanup(self.app.close)
        self.handler = make_handler(self.app)

    def post(self, path, data=None, **kwargs):
        sock = Socket(path, data or {}, **kwargs)
        self.handler(sock, ('127.0.0.1', 1234), None)
        return sock

    def test_record_transcribe_reply_and_speak_use_sdk(self):
        response = self.post('/api/humanframe/voice', {'duration': 3})
        self.assertIn(b'200 OK', response.output)
        self.assertEqual(response.json()['reply'], 'Hello there.')
        self.assertEqual(response.json()['speech']['backend'], 'humanframe')
        self.sdk.audio.record_wav.assert_called_once_with(duration=3)
        self.sdk.audio.transcribe.assert_called_once_with(b'RIFF audio', content_type='audio/wav')
        self.sdk.llm.chat.assert_called_once()
        self.sdk.audio.speak.assert_called_once_with('Hello there.', wait=False, replace=True)
        self.assertNotIn('ROBOT_LLM_API_KEY', os.environ)

    def test_typed_reply_speaks_and_preserves_text_on_speaker_failure(self):
        self.sdk.audio.speak.side_effect = RuntimeError('Local TTS unavailable; install espeak-ng')
        response = self.post('/api/conversation', {'message': 'Hello'})
        self.assertIn(b'200 OK', response.output)
        self.assertEqual(response.json()['reply'], 'Hello there.')
        self.assertIn('espeak-ng', response.json()['speech']['error'])

    def test_tracking_forwards_only_to_sdk_and_never_moves_motors(self):
        self.sdk.camera.track.return_value = {'success': True, 'boxes': [], 'u': .2, 'v': -.1}
        response = self.post('/api/humanframe/tracking', {'preview': True})
        self.assertEqual(response.json()['u'], .2)
        self.sdk.camera.track.assert_called_once_with(preview=True)
        self.assertEqual(self.app.robot_state()['pan'], 0)

    def test_hardware_permission_errors_reach_the_ui(self):
        self.sdk.camera.track.side_effect = RuntimeError('Not authorized for camera')
        response = self.post('/api/humanframe/tracking')
        self.assertIn(b'503', response.output)
        self.assertEqual(response.json()['error'], 'Not authorized for camera')
        self.sdk.audio.record_wav.side_effect = RuntimeError('Microphone recording failed; check device configuration and permissions')
        response = self.post('/api/humanframe/voice')
        self.assertIn('Microphone recording failed', response.json()['error'])
        self.assertEqual(self.app.robot_state()['state'], 'idle')

    def test_cross_origin_requests_never_access_hardware(self):
        response = self.post('/api/humanframe/tracking', origin='https://untrusted.invalid')
        self.assertIn(b'403', response.output)
        self.sdk.camera.track.assert_not_called()

    def test_robot_pages_do_not_load_browser_speech_or_detector(self):
        from dementia_care_robot.website import public_asset
        self.assertIsNotNone(public_asset('/static/site/robot-voice.js'))
        head = _head_page().decode()
        resident = _page(self.app).decode()
        self.assertIn('/static/site/robot-voice.js', head)
        for page in (head, resident):
            self.assertNotIn('/static/site/wake-voice.js', page)
            self.assertNotIn('SpeechRecognition', page)
            self.assertNotIn('speechSynthesis', page)
        tracker = Path('src/dementia_care_robot/static/site/head-tracking.js').read_text()
        self.assertNotIn('getUserMedia', tracker)
        self.assertNotIn('FaceDetector', tracker)
        self.assertNotIn('cdn.jsdelivr', tracker)

    def test_native_runtime_uses_endpointed_recording_and_native_camera(self):
        self.sdk.status.return_value['capabilities'].update(
            record_utterance=True, native_face_tracking=True)
        self.sdk.audio.record_utterance.return_value = b'RIFF audio'
        self.sdk.camera.track.return_value = {'u': 0, 'v': 0, 'boxes': []}
        self.assertIn(b'200 OK', self.post('/api/humanframe/voice', {'duration': 6}).output)
        self.sdk.audio.record_utterance.assert_called_once_with(max_seconds=6)
        self.assertIn(b'200 OK', self.post('/api/humanframe/tracking').output)
        self.sdk.camera.track.assert_called_once_with(preview=False, autonomous=True)

    def test_offline_voice_requires_private_sdk_request(self):
        self.sdk.status.return_value['capabilities']['transcription_local_only'] = True
        bridge = HumanFrameIntegration(self.sdk)
        with patch.dict(os.environ, {'ROBOT_OFFLINE_MODE': '1'}):
            self.assertEqual(bridge.transcribe(b'clip'), 'Hello FRED')
        self.sdk.audio.transcribe.assert_called_once_with(b'clip', content_type='audio/wav', local_only=True)
