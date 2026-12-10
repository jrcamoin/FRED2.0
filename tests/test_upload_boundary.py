from http.cookies import SimpleCookie
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from urllib.parse import urlencode

from dementia_care_robot.models import FamiliarMedia
from dementia_care_robot.security import DeviceSecrets
from dementia_care_robot.web import RobotApplication, make_handler


class Connection:
    def __init__(self, request):
        self.input = BytesIO(request)
        self.output = b""

    def makefile(self, *_):
        return self.input

    def sendall(self, data):
        self.output += data


class UploadBoundaryTests(TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.app = RobotApplication(Path(directory))
        self.addCleanup(self.app.close)
        self.local = make_handler(self.app)
        self.portal = make_handler(self.app, upload_host="192.168.5.12")
        self.local_host, self.portal_host = "localhost:8000", "192.168.5.12:8443"
        self.app.store.set_setting("caregiver_password_hash", DeviceSecrets.hash_password("test-only password"))
        (self.app.media_dir / "garden.png.enc").write_bytes(self.app.secrets.encrypt_bytes(b"private-photo-bytes"))
        self.app.store.add_media(FamiliarMedia("1", "Private family photo", "/local-media/garden.png"))

    def request(self, handler, path, *, method="GET", host=None, peer="127.0.0.1", headers=None, body=b""):
        fields = {"Host": host or self.local_host, "Content-Length": str(len(body)), **(headers or {})}
        raw = f"{method} {path} HTTP/1.1\r\n" + "".join(f"{key}: {value}\r\n" for key, value in fields.items())
        sock = Connection(raw.encode() + b"\r\n" + body)
        handler(sock, (peer, 1234), None)
        return sock.output

    def test_robot_local_photos_and_session_are_not_available_to_lan_peers(self):
        body = b'{"command":"start"}'
        self.assertIn(b"200 OK", self.request(self.local, "/head"))
        self.assertIn(b"200 OK", self.request(self.local, "/activities"))
        self.assertIn(b"private-photo-bytes", self.request(self.local, "/local-media/garden.png"))
        self.assertIn(b"Private family photo", self.request(self.local, "/api/reminiscence", method="POST", body=body))
        for path in ("/app", "/activities", "/head", "/reminiscence", "/api/reminiscence", "/local-media/garden.png", "/api/humanframe/camera.mjpg"):
            response = self.request(self.local, path, peer="192.168.5.66")
            self.assertIn(b"403 Forbidden", response)
            self.assertNotIn(b"Private family photo", response)
        self.assertIn(b"403 Forbidden", self.request(self.local, "/api/reminiscence", method="POST", body=body, peer="192.168.5.66"))
        self.assertIn(b"403 Forbidden", self.request(self.local, "/app", host="other-device.example"))
        self.assertIn(b"403 Forbidden", self.request(self.local, "/app", headers={"X-Forwarded-For": "192.168.5.66"}))

    def test_caregiver_login_allows_upload_but_cannot_read_private_routes(self):
        headers = {"Origin": "https://" + self.portal_host}
        common = {"host": self.portal_host, "peer": "192.168.5.66"}
        self.assertIn(b"401 Unauthorized", self.request(self.portal, "/upload", method="POST", headers=headers, **common))
        self.assertIn(b"404 Not Found", self.request(self.portal, "/onboarding", method="POST", headers=headers, **common))
        login = self.request(self.portal, "/login", method="POST", headers=headers, **common,
                             body=urlencode({"password": "test-only password"}).encode())
        self.assertIn(b"303 See Other", login)
        cookie_line = next(line for line in login.split(b"\r\n") if line.startswith(b"Set-Cookie: "))
        self.assertIn(b"Secure; SameSite=Strict", cookie_line)
        cookie = SimpleCookie(cookie_line.split(b": ", 1)[1].decode())
        token = cookie["fred_upload_session"].value
        self.assertFalse(self.app.secrets.valid_session(token))
        headers["Cookie"] = "fred_upload_session=" + token
        for path in ("/app", "/head", "/activities", "/reminiscence", "/api/reminiscence", "/local-media/garden.png", "/api/humanframe/camera.mjpg"):
            response = self.request(self.portal, path, headers=headers, **common)
            self.assertIn(b"404 Not Found", response)
            self.assertNotIn(b"Private family photo", response)
        self.assertIn(b"404 Not Found", self.request(self.portal, "/api/reminiscence", method="POST", headers=headers, **common))
        body = (b'--photo\r\nContent-Disposition: form-data; name="title"\r\n\r\nNew photo\r\n'
                b'--photo\r\nContent-Disposition: form-data; name="file"; filename="new.png"\r\n'
                b'Content-Type: image/png\r\n\r\nnew-photo-bytes\r\n--photo--\r\n')
        headers["Content-Type"] = "multipart/form-data; boundary=photo"
        self.assertIn(b"403 Forbidden", self.request(self.portal, "/upload", method="POST", body=body, headers={**headers, "Origin": "https://elsewhere.example"}, **common))
        self.assertIn(b"303 See Other", self.request(self.portal, "/upload", method="POST", body=body, headers=headers, **common))
        new = next(photo for photo in self.app.store.list_media() if photo.title == "New photo")
        self.assertIn(b"new-photo-bytes", self.request(self.local, new.uri))
        self.assertIn(b"404 Not Found", self.request(self.portal, new.uri, headers=headers, **common))
