"""Windows DPAPI-backed persistent cache for Microsoft MSAL."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import win32crypt
from msal import SerializableTokenCache


DEFAULT_CACHE_PATH = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "msal_cache.dpapi"
)

DESCRIPTION = "Sechurplets Studio Microsoft Authentication Cache"


class DpapiTokenCache:
    """Persist an MSAL cache encrypted with the current Windows user DPAPI."""

    def __init__(self, path: Path | str = DEFAULT_CACHE_PATH):
        if os.name != "nt":
            raise OSError("DPAPI token storage requires Windows.")

        self.path = Path(path)
        self.cache = SerializableTokenCache()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._load()

    def _load(self) -> None:
        if not self.path.exists():
            return

        encrypted = self.path.read_bytes()

        if not encrypted:
            raise RuntimeError("The encrypted MSAL cache file is empty.")

        try:
            _description, plaintext = win32crypt.CryptUnprotectData(
                encrypted,
                None,
                None,
                None,
                0,
            )
            serialized = plaintext.decode("utf-8")
            self.cache.deserialize(serialized)
        except Exception as exc:
            raise RuntimeError(
                "Unable to decrypt or deserialize the MSAL cache. "
                "The existing cache was preserved."
            ) from exc

    def save(self) -> bool:
        """Encrypt and atomically persist changes. Return True if saved."""

        if not self.cache.has_state_changed:
            return False

        serialized = self.cache.serialize().encode("utf-8")

        encrypted = win32crypt.CryptProtectData(
            serialized,
            DESCRIPTION,
            None,
            None,
            None,
            0,
        )

        temporary_path = None

        try:
            file_descriptor, temporary_name = tempfile.mkstemp(
                prefix=".msal-cache-",
                suffix=".tmp",
                dir=str(self.path.parent),
            )
            temporary_path = Path(temporary_name)

            with os.fdopen(file_descriptor, "wb") as temporary_file:
                temporary_file.write(encrypted)
                temporary_file.flush()
                os.fsync(temporary_file.fileno())

            os.replace(temporary_path, self.path)
            self.cache.has_state_changed = False
            return True

        finally:
            if temporary_path is not None and temporary_path.exists():
                temporary_path.unlink()
