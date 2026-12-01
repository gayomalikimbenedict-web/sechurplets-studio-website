import unittest
from unittest.mock import Mock, call

from backend.services.contact_delivery import ContactDeliveryService


class ContactDeliveryServiceTests(unittest.TestCase):

    def setUp(self):
        self.mailer = Mock()
        self.store = Mock()

        self.service = ContactDeliveryService(
            mailer=self.mailer,
            inquiry_store=self.store,
            dry_run=False,
        )

    def deliver(self):
        return self.service.deliver(
            inquiry_id=42,
            full_name="Test Visitor",
            email="visitor@example.com",
            message="I would like to discuss a project.",
        )

    def test_both_emails_accepted(self):
        self.mailer.send_mail.return_value = {"status": "accepted"}

        result = self.deliver()

        self.assertEqual(result["notification_status"], "accepted")
        self.assertEqual(result["acknowledgment_status"], "accepted")
        self.assertFalse(result["dry_run"])
        self.assertTrue(result["status_persisted"])
        self.assertEqual(self.mailer.send_mail.call_count, 2)

        self.store.update_delivery_status.assert_called_once_with(
            42,
            notification_status="accepted",
            acknowledgment_status="accepted",
        )

    def test_notification_failure_does_not_prevent_acknowledgment(self):
        self.mailer.send_mail.side_effect = [
            RuntimeError("Notification failure"),
            {"status": "accepted"},
        ]

        result = self.deliver()

        self.assertEqual(result["notification_status"], "failed")
        self.assertEqual(result["acknowledgment_status"], "accepted")
        self.assertEqual(self.mailer.send_mail.call_count, 2)

        self.store.update_delivery_status.assert_called_once_with(
            42,
            notification_status="failed",
            acknowledgment_status="accepted",
        )

    def test_acknowledgment_failure_does_not_reverse_notification(self):
        self.mailer.send_mail.side_effect = [
            {"status": "accepted"},
            RuntimeError("Acknowledgment failure"),
        ]

        result = self.deliver()

        self.assertEqual(result["notification_status"], "accepted")
        self.assertEqual(result["acknowledgment_status"], "failed")

        self.store.update_delivery_status.assert_called_once_with(
            42,
            notification_status="accepted",
            acknowledgment_status="failed",
        )

    def test_both_emails_fail(self):
        self.mailer.send_mail.side_effect = RuntimeError("Delivery failure")

        result = self.deliver()

        self.assertEqual(result["notification_status"], "failed")
        self.assertEqual(result["acknowledgment_status"], "failed")
        self.assertEqual(self.mailer.send_mail.call_count, 2)

    def test_dry_run_keeps_statuses_pending(self):
        service = ContactDeliveryService(
            mailer=self.mailer,
            inquiry_store=self.store,
            dry_run=True,
        )

        self.mailer.send_mail.return_value = {
            "status": "dry_run",
            "delivery_initiated": False,
        }

        result = service.deliver(
            42,
            "Test Visitor",
            "visitor@example.com",
            "I would like to discuss a project.",
        )

        self.assertEqual(result["notification_status"], "pending")
        self.assertEqual(result["acknowledgment_status"], "pending")
        self.assertTrue(result["dry_run"])
        self.assertTrue(result["status_persisted"])

        for mail_call in self.mailer.send_mail.call_args_list:
            self.assertTrue(mail_call.kwargs["dry_run"])

    def test_status_persistence_failure_does_not_erase_inquiry(self):
        self.mailer.send_mail.return_value = {"status": "accepted"}
        self.store.update_delivery_status.side_effect = RuntimeError(
            "Database update failure"
        )

        result = self.deliver()

        self.assertEqual(result["notification_status"], "accepted")
        self.assertEqual(result["acknowledgment_status"], "accepted")
        self.assertFalse(result["status_persisted"])
        self.store.update_delivery_status.assert_called_once()


    def test_unexpected_mailer_status_is_marked_failed(self):
        self.mailer.send_mail.return_value = {"status": "pending"}

        result = self.deliver()

        self.assertEqual(result["notification_status"], "failed")
        self.assertEqual(result["acknowledgment_status"], "failed")
        self.assertTrue(result["status_persisted"])
        self.assertEqual(self.mailer.send_mail.call_count, 2)

    def test_invalid_mailer_response_is_marked_failed(self):
        self.mailer.send_mail.return_value = None

        result = self.deliver()

        self.assertEqual(result["notification_status"], "failed")
        self.assertEqual(result["acknowledgment_status"], "failed")
        self.assertTrue(result["status_persisted"])


if __name__ == "__main__":
    unittest.main()
