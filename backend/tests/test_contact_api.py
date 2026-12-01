import json
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import Mock

from http.server import ThreadingHTTPServer

from backend.app import server as api
from backend.services.inquiry_store import InquiryStore


class ContactAPIHTTPTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        database_path = Path(self.temp_dir.name) / "test_contact.db"

        self.previous_store = api.store
        self.previous_turnstile = api.turnstile
        self.previous_rate_limiter = api.rate_limiter

        api.store = InquiryStore(database_path)
        api.store.initialize()

        api.turnstile = Mock()
        api.turnstile.verify.return_value = True
        api.rate_limiter = api.RateLimiter()

        self.http_server = ThreadingHTTPServer(
            ("127.0.0.1", 0),
            api.ContactRequestHandler,
        )

        self.server_thread = threading.Thread(
            target=self.http_server.serve_forever,
            daemon=True,
        )
        self.server_thread.start()

        self.connection = HTTPConnection(
            "127.0.0.1",
            self.http_server.server_address[1],
            timeout=5,
        )

    def tearDown(self):
        self.connection.close()
        self.http_server.shutdown()
        self.http_server.server_close()
        self.server_thread.join(timeout=5)

        api.store = self.previous_store
        api.turnstile = self.previous_turnstile
        api.rate_limiter = self.previous_rate_limiter

        self.temp_dir.cleanup()

    def post_contact(self, payload, origin=None):
        headers = {"Content-Type": "application/json"}

        if origin is not None:
            headers["Origin"] = origin

        self.connection.request(
            "POST",
            "/api/contact",
            body=json.dumps(payload),
            headers=headers,
        )

        response = self.connection.getresponse()
        body = response.read()

        return response.status, json.loads(body) if body else None

    def valid_payload(self):
        return {
            "full_name": "Test Visitor",
            "email": "visitor@example.com",
            "message": "I would like to discuss a project.",
            "turnstile_token": "test-token",
        }

    def test_health_endpoint(self):
        self.connection.request("GET", "/api/health")
        response = self.connection.getresponse()

        self.assertEqual(response.status, 200)
        self.assertEqual(json.loads(response.read())["status"], "ok")

    def test_valid_contact_is_stored(self):
        status, body = self.post_contact(
            self.valid_payload(),
            api.ALLOWED_ORIGIN,
        )

        self.assertEqual(status, 201)
        self.assertEqual(body["status"], "received")
        api.turnstile.verify.assert_called_once()

    def test_unauthorized_origin_is_rejected(self):
        status, body = self.post_contact(
            self.valid_payload(),
            "https://untrusted.example",
        )

        self.assertEqual(status, 403)
        self.assertIn("error", body)
        api.turnstile.verify.assert_not_called()

    def test_invalid_captcha_is_rejected(self):
        api.turnstile.verify.side_effect = api.TurnstileVerificationError(
            "Invalid test token"
        )

        status, body = self.post_contact(
            self.valid_payload(),
            api.ALLOWED_ORIGIN,
        )

        self.assertEqual(status, 400)
        self.assertIn("error", body)

    def test_unknown_route_is_rejected(self):
        self.connection.request("GET", "/unknown")
        response = self.connection.getresponse()

        self.assertEqual(response.status, 404)
        response.read()


if __name__ == "__main__":
    unittest.main()
