import unittest
from unittest.mock import patch

from backend.app import server


class RateLimiterTests(unittest.TestCase):

    def test_allows_five_requests_and_rejects_sixth(self):
        limiter = server.RateLimiter()

        for _ in range(5):
            self.assertTrue(limiter.allow("192.0.2.10"))

        self.assertFalse(limiter.allow("192.0.2.10"))

    def test_expired_requests_no_longer_count(self):
        limiter = server.RateLimiter()

        with patch.object(server, "RATE_LIMIT_WINDOW_SECONDS", 0):
            self.assertTrue(limiter.allow("192.0.2.11"))
            self.assertTrue(limiter.allow("192.0.2.11"))

    def test_client_tracking_limit_is_enforced(self):
        limiter = server.RateLimiter()

        with patch.object(server, "MAX_TRACKED_CLIENTS", 1):
            self.assertTrue(limiter.allow("192.0.2.12"))
            self.assertFalse(limiter.allow("192.0.2.13"))


if __name__ == "__main__":
    unittest.main()
