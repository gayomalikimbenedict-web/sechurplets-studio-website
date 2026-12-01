"""Microsoft Graph email delivery with explicit safety controls."""

from __future__ import annotations

import re
from email.utils import parseaddr
from pathlib import Path

import requests
from dotenv import dotenv_values

from backend.services.microsoft_auth import MicrosoftAuth


ENV_PATH = Path(__file__).resolve().parents[1] / ".env"
GRAPH_SEND_MAIL_URL = "https://graph.microsoft.com/v1.0/me/sendMail"


class MicrosoftMailError(RuntimeError):
    """Raised when Microsoft Graph email delivery fails."""


class EmailDeliveryDisabledError(MicrosoftMailError):
    """Raised when live delivery has not been explicitly enabled."""


class MicrosoftMailer:
    """Send email through the authenticated Microsoft mailbox."""

    def __init__(self, authentication: MicrosoftAuth | None = None):
        self.authentication = authentication or MicrosoftAuth()
        config = dotenv_values(ENV_PATH)

        self.delivery_enabled = (
            config.get("ENABLE_EMAIL_DELIVERY", "false").lower() == "true"
        )

    @staticmethod
    def _validate_email(address: str) -> str:
        if not isinstance(address, str):
            raise ValueError("Recipient must be an email address.")

        address = address.strip()
        display_name, parsed_address = parseaddr(address)

        if display_name or parsed_address != address:
            raise ValueError("Recipient must be a plain email address.")

        if (
            len(address) > 254
            or "\r" in address
            or "\n" in address
            or not re.fullmatch(
                r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@"
                r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
                r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+",
                address,
            )
        ):
            raise ValueError("Recipient email address is invalid.")

        return address

    @staticmethod
    def _validate_content(subject: str, text_body: str, html_body: str | None):
        if not isinstance(subject, str) or not subject.strip():
            raise ValueError("Email subject is required.")

        if len(subject) > 255 or "\r" in subject or "\n" in subject:
            raise ValueError("Email subject is invalid.")

        if not isinstance(text_body, str) or not text_body.strip():
            raise ValueError("Plain-text email body is required.")

        if len(text_body) > 100_000:
            raise ValueError("Plain-text email body exceeds the size limit.")

        if html_body is not None:
            if not isinstance(html_body, str) or not html_body.strip():
                raise ValueError("HTML body must be a non-empty string.")

            if len(html_body) > 200_000:
                raise ValueError("HTML email body exceeds the size limit.")

    def send_mail(
        self,
        recipient: str,
        subject: str,
        text_body: str,
        html_body: str | None = None,
        *,
        dry_run: bool = True,
    ) -> dict:
        """Validate and optionally send one email.

        Live delivery requires both dry_run=False and
        ENABLE_EMAIL_DELIVERY=true in backend/.env.
        """

        recipient = self._validate_email(recipient)
        self._validate_content(subject, text_body, html_body)

        if dry_run:
            return {
                "status": "dry_run",
                "recipient": recipient,
                "subject": subject.strip(),
                "delivery_initiated": False,
            }

        if not self.delivery_enabled:
            raise EmailDeliveryDisabledError(
                "Live email delivery is disabled in backend/.env."
            )

        access_token = self.authentication.get_cached_access_token()

        if not access_token:
            raise MicrosoftMailError(
                "No valid cached Microsoft access token. "
                "Operator authentication is required."
            )

        body = (
            {"contentType": "HTML", "content": html_body}
            if html_body is not None
            else {"contentType": "Text", "content": text_body}
        )

        payload = {
            "message": {
                "subject": subject.strip(),
                "body": body,
                "toRecipients": [
                    {"emailAddress": {"address": recipient}}
                ],
            },
            "saveToSentItems": True,
        }

        try:
            response = requests.post(
                GRAPH_SEND_MAIL_URL,
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=20,
            )
        except requests.RequestException as exc:
            raise MicrosoftMailError(
                "Unable to reach Microsoft Graph."
            ) from exc

        if response.status_code != 202:
            try:
                error_data = response.json().get("error", {})
                error_code = error_data.get("code", "unknown_error")
                error_message = error_data.get(
                    "message", "Microsoft Graph rejected the request."
                )
            except (ValueError, AttributeError):
                error_code = "http_error"
                error_message = "Microsoft Graph returned an unexpected response."

            raise MicrosoftMailError(
                f"Microsoft Graph delivery failed "
                f"({response.status_code}, {error_code}): {error_message}"
            )

        return {
            "status": "accepted",
            "recipient": recipient,
            "subject": subject.strip(),
            "delivery_initiated": True,
            "http_status": response.status_code,
        }
