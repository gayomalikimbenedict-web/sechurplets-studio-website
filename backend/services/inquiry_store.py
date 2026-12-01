"""Local SQLite storage for Sechurplets Studio contact inquiries."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parents[1]
DATABASE_PATH = BACKEND_DIR / "data" / "contact.db"


class InquiryStore:
    """Manage locally stored website contact inquiries."""

    def __init__(self, database_path: Path = DATABASE_PATH):
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def _connect(self):
        connection = sqlite3.connect(
            self.database_path,
            timeout=10,
        )
        connection.row_factory = sqlite3.Row

        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def initialize(self) -> None:
        """Create the inquiry table if it does not already exist."""

        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS inquiries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    full_name TEXT NOT NULL,
                    email TEXT NOT NULL,
                    message TEXT NOT NULL,
                    created_at_utc TEXT NOT NULL,
                    notification_status TEXT NOT NULL DEFAULT 'pending',
                    acknowledgment_status TEXT NOT NULL DEFAULT 'pending'
                )
                """
            )

    def create_inquiry(
        self,
        full_name: str,
        email: str,
        message: str,
    ) -> int:
        """Store one validated inquiry and return its local record ID."""

        values = (full_name, email, message)

        if not all(isinstance(value, str) and value.strip() for value in values):
            raise ValueError("All inquiry fields are required.")

        created_at = datetime.now(timezone.utc).isoformat()

        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO inquiries (
                    full_name,
                    email,
                    message,
                    created_at_utc
                )
                VALUES (?, ?, ?, ?)
                """,
                (
                    full_name.strip(),
                    email.strip(),
                    message.strip(),
                    created_at,
                ),
            )

            return int(cursor.lastrowid)

    def update_delivery_status(
        self,
        inquiry_id: int,
        *,
        notification_status: str | None = None,
        acknowledgment_status: str | None = None,
    ) -> None:
        """Update delivery status without changing inquiry content."""

        allowed_statuses = {"pending", "accepted", "failed"}

        updates = {}

        if notification_status is not None:
            if notification_status not in allowed_statuses:
                raise ValueError("Invalid notification status.")
            updates["notification_status"] = notification_status

        if acknowledgment_status is not None:
            if acknowledgment_status not in allowed_statuses:
                raise ValueError("Invalid acknowledgment status.")
            updates["acknowledgment_status"] = acknowledgment_status

        if not updates:
            return

        assignments = ", ".join(
            f"{column} = ?" for column in updates
        )

        values = list(updates.values()) + [inquiry_id]

        with self._connect() as connection:
            connection.execute(
                f"UPDATE inquiries SET {assignments} WHERE id = ?",
                values,
            )
