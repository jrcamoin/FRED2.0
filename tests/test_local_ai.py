import base64
import json
import os
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from dementia_care_robot.conversation import OpenAICompatibleModel
from dementia_care_robot.web import RobotApplication, make_handler


def request(handler, path, payload=None):
    class Socket:
        output = b""

        def makefile(self, *args):
            return BytesIO(headers + body)

        def sendall(self, data):
            self.output += data

    body = json.dumps(payload).encode() if payload is not None else b""
    method = "POST" if payload is not None else "GET"
    headers = f"{method} {path} HTTP/1.1\r\nHost: localhost\r\nContent-Length: {len(body)}\r\n\r\n".encode()
    socket = Socket()
    handler(socket, ("127.0.0.1", 1234), None)
    return socket.output.split(b"\r\n\r\n", 1)


class LocalAITests(unittest.TestCase):
    def test_local_voice_round_trip_on_head_and_companion(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(
            os.environ, {"ROBOT_LOCAL_AI": "1", "ROBOT_LLM_API_KEY": "unused"}, clear=True,
        ):
            app = RobotApplication(Path(directory))
            with patch.object(app.local_voice, "transcribe", return_value="Hello FRED") as transcribe, patch.object(
                app.conversation.model, "_opener",
            ) as ollama, patch.object(app.local_voice, "synthesize", return_value=b"RIFF wave") as synthesize:
                ollama.open.return_value = BytesIO(b'{"choices":[{"message":{"content":"Hello there."}}]}')
                handler = make_handler(app, head_only=True)
                headers, audio = request(handler, "/api/speech", {"text": "Hello there."})
                self.assertIn(b"Content-Type: audio/wav", headers)
                self.assertEqual(audio, b"RIFF wave")
                synthesize.assert_called_once_with("Hello there.")
                _, body = request(handler, "/api/voice", {
                    "audio": base64.b64encode(b"recording").decode(), "content_type": "audio/mp4",
                })
                self.assertEqual(json.loads(body)["reply"], "Hello there.")
                self.assertEqual(json.loads(body)["transcript"], "Hello FRED")
                transcribe.assert_called_once_with(b"recording", "audio/mp4")
                self.assertEqual(ollama.open.call_args.args[0].host, "127.0.0.1:11434")
                _, head = request(handler, "/")
                self.assertIn(b'data-local-ai="true"', head)
                self.assertIn(b'id="wakeToggle" type="button" hidden', head)
            _, companion = request(make_handler(app), "/app")
            self.assertIn(b'data-local-ai="true"', companion)
            self.assertIn(b'data-server-transcription="true"', companion)
            headers, _ = request(make_handler(app), "/api/speech", {"text": "Hello"})
            self.assertIn(b"503 Service Unavailable", headers)

    def test_local_chat_rejects_remote_endpoint_and_cloud_model(self):
        for config in (
            {"ROBOT_LOCAL_ENDPOINT": "http://localhost.example.com/v1/chat/completions"},
            {"ROBOT_LOCAL_MODEL": "example:cloud"},
        ):
            with self.subTest(config=config), patch.dict(
                os.environ, {"ROBOT_LOCAL_AI": "true", **config}, clear=True,
            ):
                with self.assertRaises(ValueError):
                    OpenAICompatibleModel.from_environment()

    def test_offline_demo_takes_precedence(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(
            os.environ, {"ROBOT_LOCAL_AI": "1", "ROBOT_OFFLINE_MODE": "1"}, clear=True,
        ):
            app = RobotApplication(Path(directory))
            self.assertEqual(app.response_mode, "offline")
            self.assertIsNone(app.transcriber)
            headers, _ = request(make_handler(app), "/api/speech", {"text": "Hello"})
            self.assertIn(b"404 Not Found", headers)
