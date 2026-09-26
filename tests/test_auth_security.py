import unittest
from unittest.mock import patch

from config import security
from controllers import auth_controller
from services.auth_attempt_limiter import AuthAttemptLimiter


class MutableClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


class AuthAttemptLimiterTests(unittest.TestCase):
    def test_blocks_fifth_failure_then_recovers_after_lockout(self):
        clock = MutableClock()
        limiter = AuthAttemptLimiter(
            max_attempts=5,
            window_seconds=300,
            lockout_seconds=900,
            clock=clock,
        )

        for _ in range(4):
            self.assertTrue(limiter.record_failure("User@Example.test").allowed)
        blocked = limiter.record_failure(" user@example.test ")
        self.assertFalse(blocked.allowed)
        self.assertEqual(blocked.retry_after_seconds, 900)

        clock.now += 901
        self.assertTrue(limiter.check("USER@example.test").allowed)

    def test_success_clears_failures_and_identifiers_are_hashed(self):
        limiter = AuthAttemptLimiter(max_attempts=2)
        limiter.record_failure("private@example.test")
        self.assertNotIn("private@example.test", str(limiter._states))
        limiter.record_success("PRIVATE@example.test")
        self.assertTrue(limiter.check("private@example.test").allowed)


class LoginSecurityTests(unittest.TestCase):
    def setUp(self):
        auth_controller.LOGIN_ATTEMPT_LIMITER.reset()

    def tearDown(self):
        auth_controller.LOGIN_ATTEMPT_LIMITER.reset()

    @patch.object(auth_controller, "show_message")
    @patch.object(auth_controller.USER_REPOSITORY, "get_by_email", return_value=None)
    def test_repeated_unknown_user_is_blocked_before_repository_lookup(
        self, get_by_email, show_message
    ):
        for _ in range(5):
            self.assertIsNone(
                auth_controller.login_user("unknown@example.test", "not-a-password")
            )

        self.assertIsNone(
            auth_controller.login_user("unknown@example.test", "not-a-password")
        )
        self.assertEqual(get_by_email.call_count, 5)
        show_message.assert_called_once()

    @patch.object(auth_controller, "log_event")
    @patch.object(auth_controller, "show_message")
    @patch.object(
        auth_controller.USER_REPOSITORY,
        "get_by_email",
        side_effect=RuntimeError("sensitive database detail"),
    )
    def test_repository_failure_logs_only_exception_type(
        self, _get_by_email, show_message, log_event
    ):
        self.assertIsNone(auth_controller.login_user("user@example.test", "secret"))

        logged = log_event.call_args
        self.assertEqual(logged.kwargs["exception_type"], "RuntimeError")
        self.assertNotIn("sensitive", str(logged))
        show_message.assert_called_once()


class AdminAccessSecurityTests(unittest.TestCase):
    def setUp(self):
        security.ADMIN_ACCESS_ATTEMPT_LIMITER.reset()

    def tearDown(self):
        security.ADMIN_ACCESS_ATTEMPT_LIMITER.reset()

    def test_admin_access_gate_blocks_repeated_failures(self):
        environment = {security.ADMIN_ACCESS_CODE_ENV: "configured-test-code"}
        with patch.dict("os.environ", environment):
            for _ in range(5):
                self.assertFalse(security.verify_admin_access_code("wrong-code"))
            self.assertFalse(
                security.verify_admin_access_code("configured-test-code")
            )

        security.ADMIN_ACCESS_ATTEMPT_LIMITER.reset()
        with patch.dict("os.environ", environment):
            self.assertTrue(
                security.verify_admin_access_code("configured-test-code")
            )


if __name__ == "__main__":
    unittest.main()
