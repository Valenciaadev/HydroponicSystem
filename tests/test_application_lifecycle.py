import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from services.application_lifecycle import ApplicationInstanceLock


class ApplicationInstanceLockTests(unittest.TestCase):
    def test_second_lock_is_rejected_until_first_releases(self):
        with tempfile.TemporaryDirectory() as directory:
            lock_path = Path(directory) / "desktop.lock"
            first = ApplicationInstanceLock(lock_path)
            second = ApplicationInstanceLock(lock_path)

            self.assertTrue(first.acquire())
            self.assertTrue(first.acquired)
            self.assertFalse(second.acquire())
            self.assertFalse(second.acquired)

            first.release()
            self.assertFalse(first.acquired)
            self.assertTrue(second.acquire())
            second.release()

    def test_release_is_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            lock = ApplicationInstanceLock(Path(directory) / "desktop.lock")

            self.assertTrue(lock.acquire())
            lock.release()
            lock.release()

            self.assertFalse(lock.acquired)


class DesktopBootstrapTests(unittest.TestCase):
    @staticmethod
    def _application():
        application = Mock()
        application.aboutToQuit = Mock()
        application.aboutToQuit.connect = Mock()
        application.exec_.return_value = 17
        application.allWidgets.return_value = []
        return application

    def test_second_instance_returns_before_window_creation(self):
        import main

        application = self._application()
        lock = Mock()
        lock.acquire.return_value = False
        window_factory = Mock()

        with patch("builtins.print"):
            result = main.run_desktop_application(
                [],
                application_factory=Mock(return_value=application),
                window_factory=window_factory,
                instance_lock_factory=Mock(return_value=lock),
                logging_configurator=Mock(),
            )

        self.assertEqual(result, 2)
        window_factory.assert_not_called()
        lock.release.assert_not_called()

    def test_lock_is_released_after_normal_event_loop(self):
        import main

        application = self._application()
        lock = Mock()
        lock.acquire.return_value = True
        window = Mock()

        with (
            patch.object(main, "DEVELOPMENT_MODE", True),
            patch.object(main, "_shutdown_safely") as shutdown,
            patch.object(main.atexit, "register"),
            patch.object(main.signal, "signal"),
            patch("builtins.print"),
        ):
            result = main.run_desktop_application(
                [],
                application_factory=Mock(return_value=application),
                window_factory=Mock(return_value=window),
                instance_lock_factory=Mock(return_value=lock),
                logging_configurator=Mock(),
            )

        self.assertEqual(result, 17)
        application.setStyle.assert_called_once_with("Fusion")
        application.setPalette.assert_called_once()
        application.setStyleSheet.assert_called_once()
        window.show_admin_panel.assert_called_once_with()
        shutdown.assert_called_once_with(window, reason="finally")
        lock.release.assert_called_once_with()

    def test_lock_is_released_when_window_creation_fails(self):
        import main

        application = self._application()
        lock = Mock()
        lock.acquire.return_value = True

        with self.assertRaisesRegex(RuntimeError, "startup failed"):
            main.run_desktop_application(
                [],
                application_factory=Mock(return_value=application),
                window_factory=Mock(
                    side_effect=RuntimeError("startup failed")
                ),
                instance_lock_factory=Mock(return_value=lock),
                logging_configurator=Mock(),
            )

        lock.release.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
