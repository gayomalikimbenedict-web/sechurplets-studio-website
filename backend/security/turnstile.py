"""Server-side Cloudflare Turnstile verification."""

from __future__ import annotations

from pathlib import Path

import requests
from dotenv import dotenv_values


ENV_PATH = Path(__file__).resolve().parents[1] / ".env"
SITEVERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"


class TurnstileVerificationError(RuntimeError):
    """Raised when Turnstile verification fails."""


class TurnstileServiceUnavailable(TurnstileVerificationError):
    """Raised when the verification service cannot be reached or trusted."""


class TurnstileVerifier:
    """Verify website CAPTCHA tokens using Cloudflare Siteverify."""

    def __init__(self):
        config = dotenv_values(ENV_PATH)

        self.secret_key = config.get("TURNSTILE_SECRET_KEY")
        self.expected_hostname = config.get(
            "TURNSTILE_EXPECTED_HOSTNAME",
            "sechurplets-studio-website.vercel.app",
        )

        if not self.secret_key:
            raise TurnstileVerificationError(
                "Turnstile secret configuration is missing."
            )

        if not self.expected_hostname:
            raise TurnstileVerificationError(
                "Turnstile hostname configuration is missing."
            )

    def verify(self, token: str, remote_ip: str | None = None) -> bool:
        """Verify one single-use Turnstile response token."""

        if not isinstance(token, str) or not token.strip():
            raise TurnstileVerificationError(
                "Turnstile response token is required."
            )

        if len(token) > 2048:
            raise TurnstileVerificationError(
                "Turnstile response token exceeds the size limit."
            )

        payload = {
            "secret": self.secret_key,
            "response": token.strip(),
        }

        if remote_ip:
            payload["remoteip"] = remote_ip

        try:
            response = requests.post(
                SITEVERIFY_URL,
                data=payload,
                timeout=10,
            )
            response.raise_for_status()
            result = response.json()
        except (requests.RequestException, ValueError) as exc:
            raise TurnstileServiceUnavailable(
                "Cloudflare verification service is unavailable."
            ) from exc

        if not isinstance(result, dict) or result.get("success") is not True:
            raise TurnstileVerificationError(
                "CAPTCHA verification was unsuccessful."
            )

        if result.get("hostname") != self.expected_hostname:
            raise TurnstileVerificationError(
                "CAPTCHA hostname validation failed."
            )

        return True
