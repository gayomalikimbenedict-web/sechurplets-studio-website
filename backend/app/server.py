"""Local HTTP API for Sechurplets Studio website inquiries."""

from __future__ import annotations

import ipaddress
import json
import logging
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from backend.security.turnstile import (
    TurnstileVerifier,
    TurnstileVerificationError,
    TurnstileServiceUnavailable,
)
from backend.services.inquiry_store import InquiryStore
from backend.services.microsoft_mailer import MicrosoftMailer


HOST = "127.0.0.1"
PORT = 8000
MAX_BODY_BYTES = 16_384
ALLOWED_ORIGIN = "https://sechurplets-studio-website.vercel.app"

RATE_LIMIT_REQUESTS = 5
RATE_LIMIT_WINDOW_SECONDS = 900

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("sechurplets.contact")


MAX_TRACKED_CLIENTS = 10_000


class RateLimiter:
    """Bounded in-memory per-client rate limiter with periodic cleanup."""

    CLEANUP_INTERVAL_SECONDS = 60

    def __init__(self):
        self._requests = {}
        self._lock = threading.Lock()
        self._next_cleanup = 0.0

    def _cleanup_expired(self, cutoff: float) -> None:
        for address, timestamps in list(self._requests.items()):
            while timestamps and timestamps[0] <= cutoff:
                timestamps.popleft()

            if not timestamps:
                del self._requests[address]

    def allow(self, client_ip: str) -> bool:
        now = time.monotonic()
        cutoff = now - RATE_LIMIT_WINDOW_SECONDS

        with self._lock:
            if now >= self._next_cleanup:
                self._cleanup_expired(cutoff)
                self._next_cleanup = now + self.CLEANUP_INTERVAL_SECONDS

            timestamps = self._requests.get(client_ip)

            if timestamps is None:
                if len(self._requests) >= MAX_TRACKED_CLIENTS:
                    return False

                timestamps = deque()
                self._requests[client_ip] = timestamps

            while timestamps and timestamps[0] <= cutoff:
                timestamps.popleft()

            if len(timestamps) >= RATE_LIMIT_REQUESTS:
                return False

            timestamps.append(now)
            return True


store = None
turnstile = None
rate_limiter = RateLimiter()


class ContactRequestHandler(BaseHTTPRequestHandler):
    """Handle public website contact requests."""

    server_version = "SechurpletsContactAPI"
    sys_version = ""

    def log_message(self, format_string, *args):
        logger.info(
            "%s - %s",
            self.client_address[0],
            format_string % args,
        )

    def _send_json(self, status: int, payload: dict):
        body = json.dumps(payload).encode("utf-8")

        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")

        if self.headers.get("Origin") == ALLOWED_ORIGIN:
            self.send_header("Access-Control-Allow-Origin", ALLOWED_ORIGIN)
            self.send_header("Vary", "Origin")

        self.end_headers()
        self.wfile.write(body)

    def _check_origin(self) -> bool:
        return self.headers.get("Origin") == ALLOWED_ORIGIN

    def _client_ip(self) -> str:
        """Use Cloudflare's connecting-IP header, with local fallback."""

        candidate = self.headers.get("CF-Connecting-IP", "").strip()

        if not candidate:
            candidate = self.client_address[0]

        try:
            return str(ipaddress.ip_address(candidate))
        except ValueError:
            return "unknown"

    def do_OPTIONS(self):
        if urlparse(self.path).path != "/api/contact":
            self._send_json(404, {"error": "Not found."})
            return

        if not self._check_origin():
            self._send_json(403, {"error": "Origin not permitted."})
            return

        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", ALLOWED_ORIGIN)
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Max-Age", "600")
        self.send_header("Vary", "Origin")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        if urlparse(self.path).path != "/api/health":
            self._send_json(404, {"error": "Not found."})
            return

        self._send_json(200, {"status": "ok"})

    def do_POST(self):
        if urlparse(self.path).path != "/api/contact":
            self._send_json(404, {"error": "Not found."})
            return

        if not self._check_origin():
            self._send_json(403, {"error": "Origin not permitted."})
            return

        content_type = self.headers.get("Content-Type", "").split(";")[0].strip().lower()

        if content_type != "application/json":
            self._send_json(415, {"error": "JSON content is required."})
            return

        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._send_json(400, {"error": "Invalid request length."})
            return

        if content_length <= 0 or content_length > MAX_BODY_BYTES:
            self._send_json(413, {"error": "Request size is invalid."})
            return

        client_ip = self._client_ip()

        if not rate_limiter.allow(client_ip):
            self._send_json(429, {"error": "Too many requests. Please try again later."})
            return

        try:
            raw_body = self.rfile.read(content_length)
            data = json.loads(raw_body)

            if not isinstance(data, dict):
                raise ValueError("Request body must be an object.")

            if set(data) != {
                "full_name",
                "email",
                "message",
                "turnstile_token",
            }:
                raise ValueError("Unexpected or missing form fields.")

            full_name = data["full_name"]
            email = data["email"]
            message = data["message"]
            token = data["turnstile_token"]

            if not isinstance(full_name, str) or not 2 <= len(full_name.strip()) <= 100:
                raise ValueError("Full name must contain 2 to 100 characters.")

            email = MicrosoftMailer._validate_email(email)

            if not isinstance(message, str) or not 10 <= len(message.strip()) <= 5000:
                raise ValueError("Message must contain 10 to 5000 characters.")

            if not isinstance(token, str) or not token.strip():
                raise ValueError("CAPTCHA verification is required.")

        except (ValueError, TypeError, KeyError, json.JSONDecodeError):
            self._send_json(400, {"error": "Please check your inquiry details."})
            return

        try:
            turnstile.verify(token, remote_ip=client_ip)
        except TurnstileServiceUnavailable:
            logger.warning("CAPTCHA verification service is unavailable.")
            self._send_json(
                503,
                {"error": "CAPTCHA verification is temporarily unavailable. Please try again later."},
            )
            return
        except TurnstileVerificationError:
            self._send_json(
                400,
                {"error": "CAPTCHA verification failed. Please try again."},
            )
            return
        except Exception:
            logger.exception("Unexpected CAPTCHA verification error.")
            self._send_json(
                503,
                {"error": "CAPTCHA verification is temporarily unavailable. Please try again later."},
            )
            return

        try:
            inquiry_id = store.create_inquiry(
                full_name=full_name.strip(),
                email=email,
                message=message.strip(),
            )
        except Exception:
            logger.exception("Inquiry storage operation failed.")
            self._send_json(500, {"error": "Unable to save your inquiry. Please try again."})
            return

        logger.info("Inquiry stored successfully. Record ID: %s", inquiry_id)

        self._send_json(
            201,
            {
                "status": "received",
                "message": "Your inquiry has been received.",
            },
        )


def main():
    global store, turnstile

    store = InquiryStore()
    store.initialize()
    turnstile = TurnstileVerifier()

    server = ThreadingHTTPServer((HOST, PORT), ContactRequestHandler)
    server.daemon_threads = True

    logger.info("Contact API listening on %s:%s", HOST, PORT)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info("Contact API shutdown requested.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
