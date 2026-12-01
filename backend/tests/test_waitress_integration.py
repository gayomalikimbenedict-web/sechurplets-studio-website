import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from waitress import create_server

from backend.app.wsgi import create_app
from backend.services.inquiry_store import InquiryStore


class FakeTurnstileVerifier:
    def __init__(self):
        self.received_remote_ip = None

    def verify(self, token, remote_ip=None):
        self.received_remote_ip = remote_ip
        return token == "test-valid-token"


class WaitressIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temp_dir.name) / "test-contact.db"

        self.store = InquiryStore(database_path=self.database_path)
        self.store.initialize()

        self.turnstile = FakeTurnstileVerifier()
        self.application = create_app(self.store, self.turnstile)

        self.server = create_server(
            self.application,
            host="127.0.0.1",
            port=0,
            threads=2,
            connection_limit=10,
            channel_timeout=10,
            max_request_header_size=16384,
            max_request_body_size=16384,
            expose_tracebacks=False,
            _start=False,
        )

        self.port = self.server.effective_port
        self.server.accept_connections()

        self.server_thread = threading.Thread(
            target=self.server.run,
            daemon=True,
        )
        self.server_thread.start()

    def tearDown(self):
        self.server.close()
        self.server.task_dispatcher.shutdown(timeout=5)
        self.server_thread.join(timeout=5)
        self.temp_dir.cleanup()

        self.assertFalse(
            self.server_thread.is_alive(),
            "Waitress server thread did not stop cleanly.",
        )

    def test_valid_contact_request_through_waitress(self):
        payload = {
            "full_name": "Test Visitor",
            "email": "visitor@example.com",
            "message": "This is a Waitress integration test inquiry.",
            "turnstile_token": "test-valid-token",
        }

        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/contact",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Origin": "https://sechurplets-studio-website.vercel.app",
                "CF-Connecting-IP": "203.0.113.25",
            },
            method="POST",
        )

        with urllib.request.urlopen(request, timeout=5) as response:
            response_body = json.loads(response.read().decode("utf-8"))

            self.assertEqual(response.status, 201)
            self.assertEqual(
                self.turnstile.received_remote_ip,
                "203.0.113.25",
            )
            self.assertIn("received", response_body.get("message", "").lower())

        self.assertTrue(self.database_path.exists())

        with self.store._connect() as connection:
            row = connection.execute(
                "SELECT full_name, email, message FROM inquiries"
            ).fetchone()

        self.assertIsNotNone(row)
        self.assertEqual(row["full_name"], "Test Visitor")
        self.assertEqual(row["email"], "visitor@example.com")


if __name__ == "__main__":
    unittest.main()
