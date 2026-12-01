"""Microsoft Graph delegated authentication using MSAL Device Code Flow."""

from __future__ import annotations

from pathlib import Path

from dotenv import dotenv_values
from msal import PublicClientApplication

from backend.security.token_cache import DpapiTokenCache


ENV_PATH = Path(__file__).resolve().parents[1] / ".env"


class MicrosoftAuthenticationError(RuntimeError):
    """Raised when Microsoft authentication cannot be completed."""


class MicrosoftAuth:
    """Manage delegated Microsoft authentication for the local backend."""

    def __init__(self):
        config = dotenv_values(ENV_PATH)

        self.client_id = config.get("MICROSOFT_CLIENT_ID")
        self.authority = config.get("MICROSOFT_AUTHORITY")
        raw_scopes = config.get("MICROSOFT_SCOPES", "")

        if not self.client_id:
            raise MicrosoftAuthenticationError(
                "MICROSOFT_CLIENT_ID is missing."
            )

        if not self.authority:
            raise MicrosoftAuthenticationError(
                "MICROSOFT_AUTHORITY is missing."
            )

        self.scopes = raw_scopes.split()

        if not self.scopes:
            raise MicrosoftAuthenticationError(
                "MICROSOFT_SCOPES is missing."
            )

        self.token_cache = DpapiTokenCache()

        self.application = PublicClientApplication(
            client_id=self.client_id,
            authority=self.authority,
            token_cache=self.token_cache.cache,
        )

    def get_cached_access_token(self) -> str | None:
        """Acquire a token silently. Never initiate interactive login."""

        accounts = self.application.get_accounts()

        if not accounts:
            return None

        if len(accounts) > 1:
            raise MicrosoftAuthenticationError(
                "Multiple Microsoft accounts are cached. "
                "Account selection is required."
            )

        result = self.application.acquire_token_silent(
            self.scopes,
            account=accounts[0],
        )

        self.token_cache.save()

        if result and result.get("access_token"):
            return result["access_token"]

        return None

    def authenticate_interactively(self) -> str:
        """Start Device Code Flow when explicitly requested by the operator."""

        flow = self.application.initiate_device_flow(
            scopes=self.scopes
        )

        if "user_code" not in flow:
            error = flow.get("error", "unknown_error")
            raise MicrosoftAuthenticationError(
                f"Unable to initiate Device Code Flow: {error}"
            )

        print(flow["message"], flush=True)

        result = self.application.acquire_token_by_device_flow(flow)

        if not result or not result.get("access_token"):
            error = result.get("error", "authentication_failed")
            description = result.get(
                "error_description",
                "Microsoft authentication was unsuccessful.",
            )

            raise MicrosoftAuthenticationError(
                f"{error}: {description}"
            )

        self.token_cache.save()

        return result["access_token"]
