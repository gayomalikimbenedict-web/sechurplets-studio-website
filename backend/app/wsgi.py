"""Waitress-compatible WSGI application for website contact inquiries."""

from __future__ import annotations

import ipaddress
import json
import logging
from http import HTTPStatus
from urllib.parse import urlparse

from backend.app.server import (
    ALLOWED_ORIGIN,
    MAX_BODY_BYTES,
    RateLimiter,
    TurnstileServiceUnavailable,
    TurnstileVerificationError,
)
from backend.services.microsoft_mailer import MicrosoftMailer


logger = logging.getLogger("sechurplets.contact.wsgi")


class UnsupportedMediaType(Exception):
    """Raised when a request does not use JSON."""


def resolve_client_ip(environ: dict) -> str:
    """Trust CF-Connecting-IP only when the immediate peer is loopback."""

    peer = environ.get("REMOTE_ADDR", "").strip()

    try:
        peer_address = ipaddress.ip_address(peer)
    except ValueError:
        return "unknown"

    if not peer_address.is_loopback:
        return str(peer_address)

    candidate = environ.get("HTTP_CF_CONNECTING_IP", "").strip()

    if candidate:
        try:
            return str(ipaddress.ip_address(candidate))
        except ValueError:
            logger.warning("Invalid Cloudflare connecting-IP header ignored.")

    return str(peer_address)


class ContactWSGIApplication:
    """Handle website contact requests through the WSGI interface."""

    def __init__(
        self,
        inquiry_store,
        turnstile_verifier,
        rate_limiter=None,
        delivery_service=None,
    ):
        self.store = inquiry_store
        self.turnstile = turnstile_verifier
        self.rate_limiter = rate_limiter or RateLimiter()
        self.delivery_service = delivery_service

    @staticmethod
    def _response(start_response, status, payload, origin=None, extra_headers=None):
        body = json.dumps(payload).encode("utf-8")

        headers = [
            ("Content-Type", "application/json; charset=utf-8"),
            ("Content-Length", str(len(body))),
            ("Cache-Control", "no-store"),
            ("X-Content-Type-Options", "nosniff"),
            ("Referrer-Policy", "no-referrer"),
        ]

        if origin == ALLOWED_ORIGIN:
            headers.extend([
                ("Access-Control-Allow-Origin", ALLOWED_ORIGIN),
                ("Vary", "Origin"),
            ])

        if extra_headers:
            headers.extend(extra_headers)

        phrase = HTTPStatus(status).phrase
        start_response(f"{status} {phrase}", headers)
        return [body]

    @staticmethod
    def _read_json(environ):
        content_type = environ.get("CONTENT_TYPE", "")
        content_type = content_type.split(";", 1)[0].strip().lower()

        if content_type != "application/json":
            raise UnsupportedMediaType("Unsupported content type.")

        try:
            content_length = int(environ.get("CONTENT_LENGTH") or "0")
        except (TypeError, ValueError):
            raise ValueError("Invalid request length.")

        if content_length <= 0 or content_length > MAX_BODY_BYTES:
            raise OverflowError("Request size is invalid.")

        raw_body = environ["wsgi.input"].read(content_length)

        if len(raw_body) != content_length:
            raise ValueError("Incomplete request body.")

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

        return data

    def __call__(self, environ, start_response):
        method = environ.get("REQUEST_METHOD", "GET").upper()
        path = urlparse(environ.get("PATH_INFO", "/")).path
        origin = environ.get("HTTP_ORIGIN")

        if method == "OPTIONS":
            if path != "/api/contact":
                return self._response(start_response, 404, {"error": "Not found."})

            if origin != ALLOWED_ORIGIN:
                return self._response(
                    start_response,
                    403,
                    {"error": "Origin not permitted."},
                )

            start_response("204 No Content", [
                ("Access-Control-Allow-Origin", ALLOWED_ORIGIN),
                ("Access-Control-Allow-Methods", "POST, OPTIONS"),
                ("Access-Control-Allow-Headers", "Content-Type"),
                ("Access-Control-Max-Age", "600"),
                ("Vary", "Origin"),
                ("Content-Length", "0"),
                ("Cache-Control", "no-store"),
            ])
            return [b""]

        if method == "GET" and path == "/api/health":
            return self._response(start_response, 200, {"status": "ok"})

        if method != "POST" or path != "/api/contact":
            return self._response(start_response, 404, {"error": "Not found."})

        if origin != ALLOWED_ORIGIN:
            return self._response(
                start_response,
                403,
                {"error": "Origin not permitted."},
            )

        client_ip = resolve_client_ip(environ)

        if not self.rate_limiter.allow(client_ip):
            return self._response(
                start_response,
                429,
                {"error": "Too many requests. Please try again later."},
                origin,
            )

        try:
            data = self._read_json(environ)

            full_name = data["full_name"]
            email = data["email"]
            message = data["message"]
            token = data["turnstile_token"]

            if not isinstance(full_name, str) or not 2 <= len(full_name.strip()) <= 100:
                raise ValueError("Invalid full name.")

            email = MicrosoftMailer._validate_email(email)

            if not isinstance(message, str) or not 10 <= len(message.strip()) <= 5000:
                raise ValueError("Invalid message.")

            if not isinstance(token, str) or not token.strip():
                raise ValueError("CAPTCHA verification is required.")

        except UnsupportedMediaType:
            return self._response(
                start_response,
                415,
                {"error": "JSON content is required."},
                origin,
            )
        except OverflowError:
            return self._response(
                start_response,
                413,
                {"error": "Request size is invalid."},
                origin,
            )
        except (ValueError, TypeError, KeyError, json.JSONDecodeError):
            return self._response(
                start_response,
                400,
                {"error": "Please check your inquiry details."},
                origin,
            )

        try:
            self.turnstile.verify(token, remote_ip=client_ip)
        except TurnstileServiceUnavailable:
            logger.warning("CAPTCHA verification service is unavailable.")
            return self._response(
                start_response,
                503,
                {"error": "CAPTCHA verification is temporarily unavailable. Please try again later."},
                origin,
            )
        except TurnstileVerificationError:
            return self._response(
                start_response,
                400,
                {"error": "CAPTCHA verification failed. Please try again."},
                origin,
            )
        except Exception:
            logger.exception("Unexpected CAPTCHA verification error.")
            return self._response(
                start_response,
                503,
                {"error": "CAPTCHA verification is temporarily unavailable. Please try again later."},
                origin,
            )

        try:
            inquiry_id = self.store.create_inquiry(
                full_name=full_name.strip(),
                email=email,
                message=message.strip(),
            )
        except Exception:
            logger.exception("Inquiry storage operation failed.")
            return self._response(
                start_response,
                500,
                {"error": "Unable to save your inquiry. Please try again."},
                origin,
            )

        logger.info("Inquiry stored successfully. Record ID: %s", inquiry_id)

        delivery = {
            "notification_status": "pending",
            "acknowledgment_status": "pending",
            "dry_run": True,
            "status_persisted": False,
        }

        if self.delivery_service is not None:
            try:
                delivery = self.delivery_service.deliver(
                    inquiry_id=inquiry_id,
                    full_name=full_name.strip(),
                    email=email,
                    message=message.strip(),
                )
            except Exception:
                logger.exception(
                    "Unexpected contact delivery orchestration failure. "
                    "Inquiry ID: %s",
                    inquiry_id,
                )

        return self._response(
            start_response,
            201,
            {
                "status": "received",
                "message": "Your inquiry has been received.",
                "delivery": delivery,
            },
            origin,
        )


def create_app(
    inquiry_store,
    turnstile_verifier,
    rate_limiter=None,
    delivery_service=None,
):
    """Create a WSGI application with safe dry-run delivery by default."""

    if delivery_service is None:
        from backend.services.contact_delivery import ContactDeliveryService

        delivery_service = ContactDeliveryService(
            mailer=MicrosoftMailer(),
            inquiry_store=inquiry_store,
            dry_run=True,
        )

    return ContactWSGIApplication(
        inquiry_store,
        turnstile_verifier,
        rate_limiter,
        delivery_service,
    )
