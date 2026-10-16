"""User-reported login recovery, cursor state, crop header and logout theme."""
from contextlib import contextmanager
import unittest
from unittest.mock import Mock, patch

from PyQt5.QtCore import QCoreApplication, QEvent, QSize, QTimer, Qt
from PyQt5.QtTest import QSignalSpy, QTest
from PyQt5.QtWidgets import QApplication, QDialog, QPushButton, QWidget

from tests.test_visual_review import build_home, wait_for_home_reads
from views import user_management_view as users
from views.theme import PALETTES, apply_application_theme, palette_colors


class DesktopReviewFollowupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.theme("hydrobox")

    def tearDown(self):
        self.theme("hydrobox")
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        self.app.processEvents()

    def theme(self, key, font=100):
        prefs = dict(palette=key, font_percent=font, contrast=False)
        with patch("views.theme.ui_preferences", return_value=prefs):
            apply_application_theme(self.app)
        return palette_colors(prefs)

    @contextmanager
    def modal(self, inspect, text="Regresar"):
        errors, seen = [], []
        def action():
            dialog = self.app.activeModalWidget()
            try:
                self.assertIsInstance(dialog, QDialog)
                seen.append(dialog)
                inspect(dialog)
                button = next(b for b in dialog.findChildren(QPushButton) if b.text().strip() == text)
                QTest.mouseClick(button, Qt.LeftButton)
            except BaseException as error:
                errors.append(error)
                if isinstance(dialog, QDialog):
                    dialog.reject()
        QTimer.singleShot(0, action)
        try:
            yield seen
            self.app.processEvents()
            self.assertEqual(errors, [])
            self.assertEqual(len(seen), 1)
        finally:
            # The callback never raises through a Qt signal/event handler.
            self.app.processEvents()

    def test_cursor_tracks_enabled_changes_without_restyling_or_showing_again(self):
        parent = QWidget()
        button = QPushButton("Actualizar", parent)
        try:
            button.setEnabled(False)
            parent.show()
            self.app.processEvents()
            self.assertEqual(button.cursor().shape(), Qt.ForbiddenCursor)
            button.setEnabled(True)
            self.assertEqual(button.cursor().shape(), Qt.PointingHandCursor)
            button.setEnabled(False)
            self.assertEqual(button.cursor().shape(), Qt.ForbiddenCursor)
            button.setEnabled(True)
            parent.setEnabled(False)
            self.assertEqual(button.cursor().shape(), Qt.ForbiddenCursor)
            parent.setEnabled(True)
            self.assertEqual(button.cursor().shape(), Qt.PointingHandCursor)
        finally:
            parent.close()
            parent.deleteLater()

    def test_real_user_and_crop_buttons_recover_cursor_after_loading(self):
        with build_home(QSize(1536, 864)) as home:
            for index, page, names in (
                (4, home.user_management_widget, ("refresh_button",)),
                (5, home.crop_management_widget, ("refresh_button", "select_crop_button")),
            ):
                home.change_view(index)
                wait_for_home_reads(home)
                for name in names:
                    button = getattr(page, name)
                    self.assertTrue(button.isEnabled())
                    self.assertEqual(button.cursor().shape(), Qt.PointingHandCursor, name)
                    button.setEnabled(False)
                    self.assertEqual(button.cursor().shape(), Qt.ForbiddenCursor, name)
                    button.setEnabled(True)
                    self.assertEqual(button.cursor().shape(), Qt.PointingHandCursor, name)

    def test_crop_action_fits_header_at_supported_font_sizes(self):
        for size in (QSize(1536, 864), QSize(2048, 1152)):
            with build_home(size) as home:
                home.change_view(5)
                wait_for_home_reads(home)
                view = home.crop_management_widget
                for font in (100, 125, 150):
                    self.theme("grafito", font)
                    self.app.processEvents()
                    frame, button = view.select_crop_frame, view.select_crop_button
                    self.assertTrue(frame.contentsRect().contains(button.geometry()), (font, frame.size(), button.geometry()))
                    self.assertGreaterEqual(button.height(), button.minimumSizeHint().height())
                    actions = view.header_actions
                    header = actions.parentWidget().layout().itemAt(0).layout()
                    self.assertEqual(header.itemAt(header.indexOf(actions)).alignment(), Qt.AlignTop)

    def test_logout_actions_follow_all_palettes_and_live_theme_changes(self):
        with build_home(QSize(1536, 864)) as home:
            for initial in PALETTES:
                self.theme(initial)
                def inspect(dialog):
                    for key in (initial, "grafito", "oceano", "hydrobox", initial):
                        colors = self.theme(key)
                        self.app.processEvents()
                        for button in dialog.findChildren(QPushButton):
                            if button.objectName() == "TitleBarWindowButton":
                                continue
                            self.assertEqual(button.property("variant"), "outline")
                            self.assertIn("background-color: transparent", button.styleSheet())
                            image = button.grab().toImage()
                            self.assertEqual(image.pixelColor(0, image.height() // 2).name(), colors["primary"].lower())
                with self.modal(inspect):
                    home.log_out()

    def test_crop_header_actions_have_matching_heights_and_vertical_centers(self):
        with build_home(QSize(1536, 864)) as home:
            home.change_view(5)
            wait_for_home_reads(home)
            view = home.crop_management_widget
            for key in PALETTES:
                for font in (100, 125, 150):
                    self.theme(key, font)
                    self.app.processEvents()
                    refresh, select = view.refresh_button, view.select_crop_button
                    refresh_center = refresh.mapTo(view, refresh.rect().center()).y()
                    select_center = select.mapTo(view, select.rect().center()).y()
                    self.assertLessEqual(abs(refresh_center - select_center), 1, (key, font))
                    self.assertLessEqual(abs(refresh.height() - select.height()), 4, (key, font))
                    self.assertGreaterEqual(refresh.width(), select.width() * 0.55)
                    self.assertLessEqual(refresh.width(), select.width() * 1.1)
                    self.assertEqual(refresh.property("variant"), "outline")

    def test_missing_identity_requests_login_without_opening_or_writing_registration(self):
        with build_home(QSize(1536, 864)) as home:
            home.change_view(4)
            wait_for_home_reads(home)
            view = home.user_management_widget
            home.parent_app.get_authenticated_user_id = lambda: None
            with patch.object(users, "RegistrationDialog") as dialog, \
                 patch.object(users.USER_REPOSITORY, "create_user") as write, \
                 patch.object(home, "log_out") as login:
                QTest.mouseClick(view.add_user_button, Qt.LeftButton)
            dialog.assert_not_called()
            write.assert_not_called()
            login.assert_called_once_with(sign_in=True)
            self.assertIn("Inicia sesión", view.load_notice.text())
            self.assertNotIn("lista cambió", view.load_notice.text())

    def test_authenticated_add_click_opens_real_registration_dialog(self):
        with build_home(QSize(1536, 864)) as home:
            home.change_view(4)
            wait_for_home_reads(home)
            view = home.user_management_widget
            def inspect(dialog):
                self.assertIsInstance(dialog, users.RegistrationDialog)
                self.assertIs(dialog.parent(), view)
                self.assertEqual(dialog._user_interaction.owner, 7)
                self.assertTrue(dialog._user_interaction.current())
            with patch.object(users.USER_REPOSITORY, "create_user") as write, \
                 patch.object(home, "log_out") as login:
                with self.modal(inspect, "Cancelar"):
                    QTest.mouseClick(view.add_user_button, Qt.LeftButton)
            login.assert_not_called()
            write.assert_not_called()
            self.assertIsNone(view._user_interaction)

    def test_cancel_login_recovery_keeps_home_and_never_writes(self):
        with build_home(QSize(1536, 864)) as home:
            home.change_view(4)
            wait_for_home_reads(home)
            parent, view = home.parent_app, home.user_management_widget
            parent.get_authenticated_user_id = lambda: None
            parent.clear_authenticated_user = Mock()
            parent.switch_to_user_selection = Mock()
            parent.switch_to_admin = Mock()
            with patch.object(users.USER_REPOSITORY, "create_user") as write:
                with self.modal(lambda dialog: self.assertIn("selector de usuario", dialog.findChildren(users.QLabel)[-1].text())):
                    QTest.mouseClick(view.add_user_button, Qt.LeftButton)
            self.assertTrue(home.isVisible())
            parent.clear_authenticated_user.assert_not_called()
            parent.switch_to_user_selection.assert_not_called()
            parent.switch_to_admin.assert_not_called()
            write.assert_not_called()

    def test_accept_login_recovery_returns_to_selector_without_bypassing_admin_access_code(self):
        with build_home(QSize(1536, 864)) as home:
            home.change_view(4)
            wait_for_home_reads(home)
            parent, view = home.parent_app, home.user_management_widget
            parent.get_authenticated_user_id = lambda: None
            calls = Mock()
            parent.clear_authenticated_user = calls.clear
            parent.switch_to_user_selection = calls.selector
            parent.switch_to_admin = calls.login
            with patch.object(users, "RegistrationDialog") as form, \
                 patch.object(users.USER_REPOSITORY, "create_user") as write:
                with self.modal(lambda dialog: None, "Aceptar"):
                    QTest.mouseClick(view.add_user_button, Qt.LeftButton)
            self.assertEqual([call[0] for call in calls.mock_calls], ["clear", "selector"])
            parent.switch_to_admin.assert_not_called()  # The selector still owns the access-code gate.
            self.assertFalse(home.isVisible())
            form.assert_not_called()
            write.assert_not_called()

    def test_login_recovery_navigation_failure_does_not_open_form_or_show_stale_home(self):
        with build_home(QSize(1536, 864)) as home:
            home.change_view(4)
            wait_for_home_reads(home)
            parent, view = home.parent_app, home.user_management_widget
            parent.get_authenticated_user_id = lambda: None
            parent.clear_authenticated_user = Mock()
            parent.switch_to_user_selection = Mock(side_effect=RuntimeError("synthetic-private"))
            parent.switch_to_admin = Mock()
            with patch.object(users, "RegistrationDialog") as form, \
                 patch("views.home_view._logout_failed") as failure:
                with self.modal(lambda dialog: None, "Aceptar"):
                    QTest.mouseClick(view.add_user_button, Qt.LeftButton)
            parent.switch_to_admin.assert_not_called()
            form.assert_not_called()
            self.assertFalse(home.isVisible())
            self.assertEqual(failure.call_args.args[1], "return_to_selector")

    def test_stale_owner_still_requires_refresh_not_registration_or_reauthentication(self):
        with build_home(QSize(1536, 864)) as home:
            home.change_view(4)
            wait_for_home_reads(home)
            parent, view = home.parent_app, home.user_management_widget
            parent.get_authenticated_user_id = lambda: 9
            with patch.object(users, "RegistrationDialog") as form, patch.object(home, "log_out") as login:
                QTest.mouseClick(view.add_user_button, Qt.LeftButton)
            form.assert_not_called()
            login.assert_not_called()
            self.assertIn("Actualizar", view.load_notice.text())

    def test_hidden_or_pending_page_cannot_request_login_over_an_accepted_write(self):
        with build_home(QSize(1536, 864)) as home:
            home.change_view(4)
            wait_for_home_reads(home)
            view = home.user_management_widget
            home.parent_app.get_authenticated_user_id = lambda: None
            requested = QSignalSpy(view.authentication_required)
            view._user_write_pending = True
            view.open_registration_dialog()
            view._user_write_pending = False
            home.change_view(0)
            view.open_registration_dialog()
            self.assertEqual(len(requested), 0)

    def test_normal_logout_does_not_redirect_to_admin_login(self):
        with build_home(QSize(1536, 864), is_admin=False) as home:
            parent = home.parent_app
            parent.clear_authenticated_user = Mock()
            parent.switch_to_user_selection = Mock()
            parent.switch_to_admin = Mock()
            with self.modal(lambda dialog: None, "Aceptar"):
                home.log_out()
            parent.clear_authenticated_user.assert_called_once_with()
            parent.switch_to_user_selection.assert_called_once_with()
            parent.switch_to_admin.assert_not_called()


if __name__ == "__main__":
    unittest.main()
