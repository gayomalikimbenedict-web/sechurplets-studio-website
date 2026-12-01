"""Coordinate independent email delivery for stored contact inquiries."""

from __future__ import annotations

import logging

from backend.services.microsoft_mailer import MicrosoftMailer


logger = logging.getLogger("sechurplets.contact.delivery")

STUDIO_EMAIL = "sechurplets.studio@outlook.com"


class ContactDeliveryService:
    """Send inquiry notifications and visitor acknowledgments."""

    def __init__(
        self,
        mailer: MicrosoftMailer,
        inquiry_store,
        *,
        studio_email: str = STUDIO_EMAIL,
        dry_run: bool = True,
    ):
        self.mailer = mailer
        self.store = inquiry_store
        self.studio_email = studio_email
        self.dry_run = dry_run

    @staticmethod
    def _notification_content(inquiry_id, full_name, email, message):
        subject = f"New website inquiry #{inquiry_id}"

        body = (
            "A new inquiry was submitted through the Sechurplets Studio website.\n\n"
            f"Inquiry ID: {inquiry_id}\n"
            f"Full name: {full_name}\n"
            f"Email address: {email}\n\n"
            "Inquiry message:\n"
            f"{message}\n"
        )

        return subject, body

    @staticmethod
    def _acknowledgment_content(full_name):
        subject = "We received your inquiry | Sechurplets Studio"

        body = (
            f"Hello {full_name},\n\n"
            "Thank you for contacting Sechurplets Studio.\n\n"
            "We have successfully received your inquiry. "
            "Our team will review your message and get back to you "
            "when possible.\n\n"
            "This is an automatic acknowledgment. "
            "Please do not reply directly to this message.\n\n"
            "Sechurplets Studio"
        )

        return subject, body

    def _send(self, recipient, subject, body, inquiry_id, delivery_type):
        try:
            result = self.mailer.send_mail(
                recipient=recipient,
                subject=subject,
                text_body=body,
                dry_run=self.dry_run,
            )

            if not isinstance(result, dict):
                raise ValueError("Mailer returned an invalid response.")

            result_status = result.get("status")

            if result_status == "accepted":
                status = "accepted"
            elif result_status == "dry_run" and self.dry_run:
                status = "pending"
            else:
                raise ValueError(
                    "Mailer returned an unexpected delivery status."
                )

            if status == "pending":
                logger.info(
                    "%s email remains pending in dry-run mode. Inquiry ID: %s",
                    delivery_type,
                    inquiry_id,
                )

            return status

        except Exception:
            logger.exception(
                "%s email delivery failed. Inquiry ID: %s",
                delivery_type,
                inquiry_id,
            )
            return "failed"

    def deliver(self, inquiry_id, full_name, email, message):
        """Attempt both emails independently and persist their outcomes."""

        notification_subject, notification_body = (
            self._notification_content(
                inquiry_id,
                full_name,
                email,
                message,
            )
        )

        acknowledgment_subject, acknowledgment_body = (
            self._acknowledgment_content(full_name)
        )

        notification_status = self._send(
            self.studio_email,
            notification_subject,
            notification_body,
            inquiry_id,
            "Notification",
        )

        acknowledgment_status = self._send(
            email,
            acknowledgment_subject,
            acknowledgment_body,
            inquiry_id,
            "Acknowledgment",
        )

        status_persisted = False

        try:
            self.store.update_delivery_status(
                inquiry_id,
                notification_status=notification_status,
                acknowledgment_status=acknowledgment_status,
            )
            status_persisted = True
        except Exception:
            logger.exception(
                "Unable to persist email delivery statuses. Inquiry ID: %s",
                inquiry_id,
            )

        return {
            "notification_status": notification_status,
            "acknowledgment_status": acknowledgment_status,
            "dry_run": self.dry_run,
            "status_persisted": status_persisted,
        }
