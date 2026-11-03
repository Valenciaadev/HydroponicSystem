import os
import unittest
from unittest.mock import Mock, patch
from time import monotonic

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtCore import QSettings, QSize
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QFrame
from services.profile_service import ProfileService
from views.settings_dialog import SettingsDialog
from views.theme import PALETTES, COLORS, _adapt_stylesheet, apply_application_theme, ui_preferences
from tests.test_visual_review import build_home

SESSION = {"id": 7, "name": "Ana Pérez", "role_key": "operator"}
ACCOUNT = {"id": 7, "name": "Ana Pérez", "first_name": "Ana", "email": "ana@example.invalid", "phone": "12345", "status_key": "active"}


class ProfileServiceTests(unittest.TestCase):
    def test_update_is_scoped_to_session_for_both_roles(self):
        for role in ("administrator", "operator"):
            repo = Mock()
            repo.update_own_profile.return_value = {**ACCOUNT, "password": "never-expose"}
            service = ProfileService({**SESSION, "role_key": role}, repo)
            row = service.update(first_name=" Ana ", email="ANA@example.invalid ", phone="+52 123")
            repo.update_own_profile.assert_called_once_with(7, first_name="Ana", email="ana@example.invalid", phone="+52 123")
            self.assertNotIn("password", row)
            with self.assertRaises(TypeError):
                service.update(first_name="Ana", email="ana@example.invalid", phone="", user_id=8)

    def test_invalid_session_and_input_never_reach_repository(self):
        repo = Mock()
        for session in (None, {}, {"id": 7, "role_key": "viewer"}, {**SESSION, "id": -1}):
            with self.assertRaises(ValueError):
                ProfileService(session, repo).update(first_name="Ana", email="ana@example.invalid", phone="")
        for name, email, phone in (("", "a@b.c", ""), ("A"*81, "a@b.c", ""), ("A\x00", "a@b.c", ""), ("Ana", "incorrecto", ""), ("Ana", "a@b.c", "abc"), ("Ana", "a@b.c", "1"*21)):
            with self.assertRaises(ValueError):
                ProfileService(SESSION, repo).update(first_name=name, email=email, phone=phone)
        repo.update_own_profile.assert_not_called()

    def test_read_excludes_secrets_and_rejects_inactive_account(self):
        repo = Mock()
        repo.get_by_id.return_value = {**ACCOUNT, "password": "never-expose", "remember_token": "never-expose"}
        service = ProfileService(SESSION, repo)
        self.assertEqual(set(service.read()), set(service.PUBLIC_FIELDS))
        repo.get_by_id.return_value["status_key"] = "inactive"
        with self.assertRaises(ValueError):
            service.read()

    def test_duplicate_email_is_a_safe_message(self):
        repo = Mock()
        error = RuntimeError("SQL sensitive")
        error.errno = 1062
        repo.update_own_profile.side_effect = error
        with self.assertRaisesRegex(ValueError, "ya pertenece"):
            ProfileService(SESSION, repo).update(first_name="Ana", email="ana@example.invalid", phone="")


class PreferencesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        apply_application_theme(cls.app)

    def tearDown(self):
        with patch("views.theme.ui_preferences", return_value={"font_percent": 100, "contrast": False, "palette": "hydrobox"}):
            apply_application_theme(self.app)

    def wait(self, predicate):
        end = monotonic() + 3
        while not predicate() and monotonic() < end:
            QTest.qWait(5)
        self.assertTrue(predicate())

    def test_all_palettes_retheme_existing_widgets_without_changing_semantic_colors(self):
        frame = QFrame()
        frame.setStyleSheet("background: #211E31; border: 1px solid #403A59;")
        frame.show()
        self.app.processEvents()
        for key, (_, overrides) in PALETTES.items():
            prefs = {"font_percent": 100, "contrast": True, "palette": key}
            with patch("views.theme.ui_preferences", return_value=prefs):
                apply_application_theme(self.app)
                once = frame.styleSheet()
                apply_application_theme(self.app)
                self.assertEqual(frame.styleSheet(), once)
                self.assertIn(overrides.get("surface", COLORS["surface"]), once)
                for semantic in ("danger", "success", "warning"):
                    self.assertEqual(_adapt_stylesheet(COLORS[semantic], prefs), COLORS[semantic])
        frame.close()
        frame.deleteLater()

    def test_palette_fallback_and_save_local_preferences(self):
        with patch("views.theme.QSettings") as settings:
            settings.return_value.value.side_effect = [100, "invalid", False]
            self.assertEqual(ui_preferences()["palette"], "hydrobox")
        dialog = SettingsDialog(None)
        dialog.palette_choice.setCurrentIndex(dialog.palette_choice.findData("oceano"))
        with patch("views.settings_dialog.QSettings") as settings, patch("views.settings_dialog.apply_application_theme") as theme:
            settings.return_value.status.return_value = QSettings.NoError
            dialog.save_preferences()
            self.wait(lambda: theme.called)
            settings.return_value.setValue.assert_any_call("palette", "oceano")
        dialog.deleteLater()

    def test_profile_save_feedback_error_retry_and_no_session(self):
        for role in ("operator", "administrator"):
            service = Mock()
            service.update.side_effect = [RuntimeError("SQL secret"), ACCOUNT]
            dialog = SettingsDialog(None, {**SESSION, "role_key": role}, account=ACCOUNT, profile_service=service)
            dialog.tabs.setCurrentIndex(1)
            dialog.show()
            received = []
            dialog.profile_saved.connect(received.append)
            dialog.save_profile()
            self.assertFalse(dialog.profile_button.isEnabled())
            dialog.reject()
            self.assertTrue(dialog.isVisible())
            self.wait(lambda: not dialog._writer.running)
            self.assertNotIn("SQL", dialog.account_status.text())
            self.assertTrue(dialog.profile_button.isEnabled())
            dialog.save_profile()
            self.wait(lambda: bool(received))
            self.assertEqual(received[0], ACCOUNT)
            dialog.close()
            dialog.deleteLater()
        dialog = SettingsDialog(None)
        self.assertFalse(dialog.profile_button.isEnabled())
        dialog.deleteLater()

    def test_settings_both_tabs_fit_125_percent_with_large_font_for_all_palettes(self):
        for role in ("operator", "administrator"):
            for key in PALETTES:
                prefs = {"font_percent": 120, "contrast": False, "palette": key}
                with patch("views.theme.ui_preferences", return_value=prefs), patch("views.settings_dialog.ui_preferences", return_value=prefs):
                    apply_application_theme(self.app)
                    dialog = SettingsDialog(None, {**SESSION, "role_key": role}, account=ACCOUNT, profile_service=Mock())
                    dialog.show()
                    self.app.processEvents()
                    for tab in (0, 1):
                        dialog.tabs.setCurrentIndex(tab)
                        self.app.processEvents()
                        QTest.qWait(20)
                        self.assertLessEqual(dialog.sizeHint().height(), QSize(1536, 864).height()-48)
                    self.assertGreater(dialog.email.y(), dialog.first_name.y()+dialog.first_name.height())
                    dialog.close()
                    dialog.deleteLater()

    def test_large_font_does_not_force_horizontal_overflow_in_home(self):
        with build_home(QSize(1536, 864)) as home:
            for key in PALETTES:
                prefs = {"font_percent": 120, "contrast": False, "palette": key}
                with patch("views.theme.ui_preferences", return_value=prefs), patch("views.home_view.ui_preferences", return_value=prefs):
                    apply_application_theme(self.app)
                    home._apply_sidebar_size()
                    for _, timestamp, _ in home.summary_widget.card_labels.values():
                        timestamp.setText("2026-10-10 12:44:07")
                    QTest.qWait(20)
                    view = home.summary_widget
                    self.assertLessEqual(view.minimumSizeHint().width(), view.width())
