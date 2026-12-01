import io
import json
import unittest
from unittest.mock import Mock

from backend.app import server
from backend.app.wsgi import create_app, resolve_client_ip


class ClientIPResolutionTests(unittest.TestCase):

    def test_loopback_peer_accepts_valid_cloudflare_ip(self):
        environ = {
            "REMOTE_ADDR": "127.0.0.1",
            "HTTP_CF_CONNECTING_IP": "198.51.100.25",
        }
        self.assertEqual(resolve_client_ip(environ), "198.51.100.25")

    def test_non_loopback_peer_cannot_spoof_cloudflare_ip(self):
        environ = {
            "REMOTE_ADDR": "192.0.2.50",
            "HTTP_CF_CONNECTING_IP": "198.51.100.25",
        }
        self.assertEqual(resolve_client_ip(environ), "192.0.2.50")

    def test_invalid_cloudflare_ip_falls_back_to_loopback_peer(self):
        environ = {
            "REMOTE_ADDR": "127.0.0.1",
            "HTTP_CF_CONNECTING_IP": "not-an-ip",
        }
        self.assertEqual(resolve_client_ip(environ), "127.0.0.1")

    def test_invalid_peer_returns_unknown(self):
        environ = {
            "REMOTE_ADDR": "invalid-peer",
            "HTTP_CF_CONNECTING_IP": "198.51.100.25",
        }
        self.assertEqual(resolve_client_ip(environ), "unknown")


class WSGIApplicationTestMixin:

    def setUp(self):
        self.store = Mock()
        self.store.create_inquiry.return_value = 42

        self.turnstile = Mock()
        self.turnstile.verify.return_value = True

        self.app = create_app(self.store, self.turnstile)

    def request(self, method="GET", path="/api/health", payload=None,
                origin=None, content_type="application/json",
                remote_addr="127.0.0.1", extra_environ=None):

        body = json.dumps(payload).encode("utf-8") if payload is not None else b""

        environ = {
            "REQUEST_METHOD": method,
            "PATH_INFO": path,
            "CONTENT_TYPE": content_type,
            "CONTENT_LENGTH": str(len(body)) if body else "0",
            "wsgi.input": io.BytesIO(body),
            "REMOTE_ADDR": remote_addr,
        }

        if origin is not None:
            environ["HTTP_ORIGIN"] = origin

        if extra_environ:
            environ.update(extra_environ)

        captured = {}

        def start_response(status, headers):
            captured["status"] = int(status.split(" ", 1)[0])
            captured["headers"] = dict(headers)

        response = b"".join(self.app(environ, start_response))

        return captured, json.loads(response) if response else None

    def valid_payload(self):
        return {
            "full_name": "Test Visitor",
            "email": "visitor@example.com",
            "message": "I would like to discuss a project.",
            "turnstile_token": "test-token",
        }

    def test_health_endpoint(self):
        response, body = self.request()

        self.assertEqual(response["status"], 200)
        self.assertEqual(body["status"], "ok")

    def test_valid_contact_is_stored(self):
        response, body = self.request(
            method="POST",
            path="/api/contact",
            payload=self.valid_payload(),
            origin=server.ALLOWED_ORIGIN,
            extra_environ={"HTTP_CF_CONNECTING_IP": "198.51.100.25"},
        )

        self.assertEqual(response["status"], 201)
        self.assertEqual(body["status"], "received")
        self.store.create_inquiry.assert_called_once()
        self.turnstile.verify.assert_called_once_with(
            "test-token",
            remote_ip="198.51.100.25",
        )

    def test_partial_delivery_failure_keeps_received_response(self):
        delivery = Mock()
        delivery.deliver.return_value = {
            "notification_status": "failed",
            "acknowledgment_status": "accepted",
            "dry_run": False,
            "status_persisted": True,
        }

        self.app = create_app(
            self.store,
            self.turnstile,
            delivery_service=delivery,
        )

        response, body = self.request(
            method="POST",
            path="/api/contact",
            payload=self.valid_payload(),
            origin=server.ALLOWED_ORIGIN,
        )

        self.assertEqual(response["status"], 201)
        self.assertEqual(body["status"], "received")
        self.assertEqual(body["delivery"]["notification_status"], "failed")
        self.assertEqual(body["delivery"]["acknowledgment_status"], "accepted")
        self.assertTrue(body["delivery"]["status_persisted"])
        delivery.deliver.assert_called_once()

    def test_unexpected_delivery_exception_keeps_received_response(self):
        delivery = Mock()
        delivery.deliver.side_effect = RuntimeError(
            "Unexpected orchestration failure"
        )

        self.app = create_app(
            self.store,
            self.turnstile,
            delivery_service=delivery,
        )

        response, body = self.request(
            method="POST",
            path="/api/contact",
            payload=self.valid_payload(),
            origin=server.ALLOWED_ORIGIN,
        )

        self.assertEqual(response["status"], 201)
        self.assertEqual(body["status"], "received")
        self.assertEqual(body["delivery"]["notification_status"], "pending")
        self.assertEqual(body["delivery"]["acknowledgment_status"], "pending")
        self.assertTrue(body["delivery"]["dry_run"])
        self.assertFalse(body["delivery"]["status_persisted"])
        self.store.create_inquiry.assert_called_once()
        delivery.deliver.assert_called_once()


    def test_unauthorized_origin_is_rejected(self):
        response, body = self.request(
            method="POST",
            path="/api/contact",
            payload=self.valid_payload(),
            origin="https://untrusted.example",
        )

        self.assertEqual(response["status"], 403)
        self.assertIn("error", body)
        self.turnstile.verify.assert_not_called()
        self.store.create_inquiry.assert_not_called()

    def test_non_json_content_type_returns_415(self):
        response, body = self.request(
            method="POST",
            path="/api/contact",
            payload=self.valid_payload(),
            origin=server.ALLOWED_ORIGIN,
            content_type="text/plain",
        )

        self.assertEqual(response["status"], 415)
        self.assertIn("error", body)

    def test_invalid_captcha_is_rejected(self):
        self.turnstile.verify.side_effect = server.TurnstileVerificationError(
            "Invalid test token"
        )

        response, body = self.request(
            method="POST",
            path="/api/contact",
            payload=self.valid_payload(),
            origin=server.ALLOWED_ORIGIN,
        )

        self.assertEqual(response["status"], 400)
        self.assertIn("error", body)
        self.store.create_inquiry.assert_not_called()

    def test_contact_preflight(self):
        response, body = self.request(
            method="OPTIONS",
            path="/api/contact",
            origin=server.ALLOWED_ORIGIN,
        )

        self.assertEqual(response["status"], 204)
        self.assertIsNone(body)
        self.assertEqual(
            response["headers"]["Access-Control-Allow-Methods"],
            "POST, OPTIONS",
        )


class WSGIApplicationTests(WSGIApplicationTestMixin, unittest.TestCase):
    pass


class WSGIFailurePathTests(unittest.TestCase):

    def setUp(self):
        self.store = Mock()
        self.store.create_inquiry.return_value = 42
        self.turnstile = Mock()
        self.turnstile.verify.return_value = True
        self.app = create_app(self.store, self.turnstile)

    def valid_payload(self):
        return {
            "full_name": "Test Visitor",
            "email": "visitor@example.com",
            "message": "I would like to discuss a project.",
            "turnstile_token": "test-token",
        }

    def request(self, method="GET", path="/api/health", payload=None,
                origin=None, content_type="application/json",
                remote_addr="127.0.0.1", extra_environ=None):
        body = json.dumps(payload).encode("utf-8") if payload is not None else b""
        environ = {
            "REQUEST_METHOD": method,
            "PATH_INFO": path,
            "CONTENT_TYPE": content_type,
            "CONTENT_LENGTH": str(len(body)) if body else "0",
            "wsgi.input": io.BytesIO(body),
            "REMOTE_ADDR": remote_addr,
        }
        if origin is not None:
            environ["HTTP_ORIGIN"] = origin
        if extra_environ:
            environ.update(extra_environ)

        captured = {}

        def start_response(status, headers):
            captured["status"] = int(status.split(" ", 1)[0])
            captured["headers"] = dict(headers)

        response = b"".join(self.app(environ, start_response))
        return captured, json.loads(response) if response else None

    def test_oversized_request_returns_413(self):
        environ = {
            "REQUEST_METHOD": "POST",
            "PATH_INFO": "/api/contact",
            "CONTENT_TYPE": "application/json",
            "CONTENT_LENGTH": "20000",
            "wsgi.input": io.BytesIO(b"x" * 20000),
            "REMOTE_ADDR": "127.0.0.1",
            "HTTP_ORIGIN": server.ALLOWED_ORIGIN,
        }

        captured = {}

        def start_response(status, headers):
            captured["status"] = int(status.split(" ", 1)[0])

        response = b"".join(self.app(environ, start_response))

        self.assertEqual(captured["status"], 413)
        self.assertIn(b"error", response)

    def test_malformed_json_returns_400(self):
        environ = {
            "REQUEST_METHOD": "POST",
            "PATH_INFO": "/api/contact",
            "CONTENT_TYPE": "application/json",
            "CONTENT_LENGTH": "1",
            "wsgi.input": io.BytesIO(b"{"),
            "REMOTE_ADDR": "127.0.0.1",
            "HTTP_ORIGIN": server.ALLOWED_ORIGIN,
        }

        captured = {}

        def start_response(status, headers):
            captured["status"] = int(status.split(" ", 1)[0])

        b"".join(self.app(environ, start_response))
        self.assertEqual(captured["status"], 400)

    def test_turnstile_service_unavailable_returns_503(self):
        self.turnstile.verify.side_effect = server.TurnstileServiceUnavailable(
            "Test service outage"
        )

        response, body = self.request(
            method="POST",
            path="/api/contact",
            payload=self.valid_payload(),
            origin=server.ALLOWED_ORIGIN,
        )

        self.assertEqual(response["status"], 503)
        self.assertIn("error", body)
        self.store.create_inquiry.assert_not_called()

    def test_storage_failure_returns_500(self):
        self.store.create_inquiry.side_effect = RuntimeError("Test storage failure")

        response, body = self.request(
            method="POST",
            path="/api/contact",
            payload=self.valid_payload(),
            origin=server.ALLOWED_ORIGIN,
        )

        self.assertEqual(response["status"], 500)
        self.assertIn("error", body)

    def test_rate_limit_returns_429(self):
        for _ in range(5):
            self.app.rate_limiter.allow("127.0.0.1")

        response, body = self.request(
            method="POST",
            path="/api/contact",
            payload=self.valid_payload(),
            origin=server.ALLOWED_ORIGIN,
        )

        self.assertEqual(response["status"], 429)
        self.assertIn("error", body)
        self.turnstile.verify.assert_not_called()
        self.store.create_inquiry.assert_not_called()


if __name__ == "__main__":
    unittest.main()
