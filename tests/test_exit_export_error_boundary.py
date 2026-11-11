"""ERR-02: fail-closed local logout and transactional PDF output, no real I/O."""
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PyQt5.QtWidgets import QApplication, QPushButton

import main
from views import home_view as home
from views import history_view as history
from tests import test_camera_controller as camera_fixtures


DIAGNOSTIC = "SELECT private_field; private@example.invalid; password=synthetic-private"


def check_private(test, *values):
    for private in ("SELECT", "private@example.invalid", "synthetic-private"):
        test.assertNotIn(private, repr(values))


class ExitErrorBoundaryTests(unittest.TestCase):
    def test_safe_off_attempts_exactly_six_commands_and_never_claims_all_accepted_after_failure(self):
        gateway = Mock(is_available=Mock(return_value=True))
        with patch.object(main, "ACTUATOR_COMMAND_SERVICE") as service, \
             self.assertLogs(main.LOGGER, level="WARNING") as logs:
            service.request_set_state.side_effect = RuntimeError(DIAGNOSTIC)
            self.assertFalse(main.request_safe_off(gateway))
        self.assertEqual(service.request_set_state.call_count, 6)
        self.assertEqual([call.args[:2] for call in service.request_set_state.call_args_list], [(key, 0) for key in main.SAFE_OFF_ACTUATOR_KEYS])
        self.assertTrue(all(call.kwargs["restore_desired_state_on_failure"] is False for call in service.request_set_state.call_args_list))
        check_private(self, logs.output)
        self.assertTrue(all(not record.exc_info for record in logs.records))

    def test_logout_invalidates_identity_and_shows_selector_before_best_effort_cleanup(self):
        owner = SimpleNamespace(current_user={"id": 7}, stack=Mock(), user_selection_view=object(), show=Mock(), edge_gateway=object())
        owner.clear_authenticated_user = lambda: setattr(owner, "current_user", None)
        owner.admin_home = Mock(summary_widget=Mock(release_camera=Mock(side_effect=RuntimeError(DIAGNOSTIC))))
        owner.worker_home = Mock(summary_widget=Mock(release_camera=Mock()))
        admin, worker = owner.admin_home, owner.worker_home
        admin.findChildren.return_value = [Mock()]
        worker.findChildren.return_value = [Mock()]
        admin.close.side_effect = RuntimeError(DIAGNOSTIC)
        def safe_off(*args, **kwargs):
            self.assertIsNone(owner.current_user)
            owner.stack.setCurrentWidget.assert_called_once_with(owner.user_selection_view)
            owner.show.assert_called_once()
            raise ValueError(DIAGNOSTIC)
        output = io.StringIO()
        with patch.object(main, "request_safe_off", side_effect=safe_off), \
             self.assertLogs(main.LOGGER, level="WARNING") as logs, redirect_stdout(output):
            main.AuthenticationWindow.switch_to_user_selection(owner)
        self.assertIsNone(owner.current_user)
        self.assertFalse(hasattr(owner, "admin_home"))
        self.assertFalse(hasattr(owner, "worker_home"))
        admin.hide.assert_called_once()
        worker.close.assert_called_once()
        worker.summary_widget.release_camera.assert_called_once()
        admin.findChildren.return_value[0].stop.assert_called_once()
        check_private(self, logs.output, output.getvalue())

    def test_home_success_does_not_duplicate_camera_or_safe_off(self):
        owner = SimpleNamespace(parent_app=Mock(), summary_widget=Mock(), hide=Mock(), close=Mock(), _local_ports=None)
        dialog = Mock()
        home.HomeView.confirm_logout(owner, dialog)
        dialog.accept.assert_called_once()
        owner.hide.assert_called_once()
        owner.parent_app.clear_authenticated_user.assert_called_once()
        owner.parent_app.switch_to_user_selection.assert_called_once()
        owner.summary_widget.release_camera.assert_not_called()

    def test_home_failed_controller_never_shows_authenticated_fallback(self):
        parent = Mock(current_user={"id": 7})
        parent.clear_authenticated_user.side_effect = RuntimeError(DIAGNOSTIC)
        parent.switch_to_user_selection.side_effect = ValueError(DIAGNOSTIC)
        owner = SimpleNamespace(parent_app=parent, summary_widget=Mock(), hide=Mock(), close=Mock(), _local_ports=None)
        owner.summary_widget.release_camera.side_effect = RuntimeError(DIAGNOSTIC)
        with self.assertLogs(home.LOGGER, level="WARNING") as logs:
            home.HomeView.confirm_logout(owner, Mock())
        self.assertIsNone(parent.current_user)
        parent.show.assert_not_called()
        parent.hide.assert_called_once()
        owner.close.assert_called_once()
        check_private(self, logs.output)

    def test_shutdown_failure_diagnostics_are_bounded_without_retry(self):
        main._app_closing = False
        gateway = Mock(is_available=Mock(return_value=False), close=Mock(side_effect=RuntimeError(DIAGNOSTIC)))
        owner = SimpleNamespace(edge_gateway=gateway, _edge_unsubscribers=[Mock(side_effect=ValueError(DIAGNOSTIC))])
        try:
            with self.assertLogs(main.LOGGER, level="WARNING") as logs:
                main._shutdown_safely(owner)
            gateway.close.assert_called_once()
            check_private(self, logs.output)
        finally:
            main._app_closing = False

    def test_navigation_failure_still_releases_homes_and_attempts_safe_off(self):
        owner = SimpleNamespace(current_user={"id": 7}, stack=Mock(), user_selection_view=object(), show=Mock(), edge_gateway=object())
        owner.clear_authenticated_user = lambda: setattr(owner, "current_user", None)
        owner.stack.setCurrentWidget.side_effect = RuntimeError(DIAGNOSTIC)
        page = owner.admin_home = Mock(summary_widget=Mock())
        page.findChildren.return_value = []
        with patch.object(main, "request_safe_off") as safe_off, self.assertLogs(main.LOGGER, level="WARNING") as logs:
            with self.assertRaises(RuntimeError) as error:
                main.AuthenticationWindow.switch_to_user_selection(owner)
        self.assertIsNone(owner.current_user)
        page.summary_widget.release_camera.assert_called_once()
        page.close.assert_called_once()
        safe_off.assert_called_once()
        check_private(self, logs.output, str(error.exception))


class CameraStopFailureTests(unittest.TestCase):
    # Reuse the synthetic fixture without inheriting/discovering its test cases.
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = camera_fixtures.CameraControllerTests.setUp
    tearDown = camera_fixtures.CameraControllerTests.tearDown
    login = camera_fixtures.CameraControllerTests.login
    wait = camera_fixtures.CameraControllerTests.wait
    def test_receiver_stop_failure_cannot_preserve_session_or_skip_remote_cleanup(self):
        dialog = self.login()
        from views import camera_controller
        self.controller.receiver.stop = Mock(side_effect=RuntimeError(DIAGNOSTIC))
        with self.assertLogs(camera_controller.LOGGER, level="WARNING") as logs:
            self.controller.stop()
        self.assertIsNone(self.session.principal)
        self.assertIsNone(self.controller.receiver)
        self.assertIsNone(self.controller._pixmap)
        self.wait(lambda: not self.controller._cleaner.running)
        self.api.logout.assert_called_once_with("synthetic-access")
        check_private(self, logs.output, self.controller.message)
        dialog.deleteLater()


class PDFExportErrorBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def owner(self):
        owner = SimpleNamespace(all_data=[(6.2, 320, 22, 20, 24, 65, "2026-10-11 09:00")],
            pdf_button=QPushButton("Exportar PDF"), filter_combo=Mock(currentText=Mock(return_value="Mes anterior")),
            fig1=Mock(), fig2=Mock(), fig3=Mock(), _write_pdf=Mock())
        self.addCleanup(owner.pdf_button.deleteLater)
        return owner

    def test_cancel_and_disabled_guard_do_not_create_output(self):
        owner = self.owner()
        with patch.object(history.QFileDialog, "getSaveFileName", return_value=("", "")) as chooser:
            history.HistoryView.generate_pdf(owner)
        owner._write_pdf.assert_not_called()
        owner.pdf_button.setEnabled(False)
        with patch.object(history.QFileDialog, "getSaveFileName") as chooser:
            history.HistoryView.generate_pdf(owner)
        chooser.assert_not_called()

    def test_generation_failure_preserves_old_target_and_removes_partial_stage_and_images(self):
        for error in (RuntimeError(DIAGNOSTIC), ValueError(DIAGNOSTIC), PermissionError(DIAGNOSTIC)):
            with self.subTest(error=type(error).__name__), tempfile.TemporaryDirectory(prefix="hydrobox-test-pdf-") as folder:
                target = Path(folder) / "existing.pdf"
                target.write_bytes(b"old-document")
                owner = self.owner()
                images = []
                def fail(stage, temp_dir, rows, filter_name, figures):
                    stage.write_bytes(b"partial-document")
                    images.append(Path(temp_dir))
                    (Path(temp_dir) / "graph1.png").write_bytes(b"synthetic")
                    raise error
                owner._write_pdf.side_effect = fail
                with patch.object(history.QFileDialog, "getSaveFileName", return_value=(str(target), "")), \
                     patch.object(history, "exec_message_box") as message, self.assertLogs(history.LOGGER, level="ERROR") as logs:
                    history.HistoryView.generate_pdf(owner)
                self.assertEqual(target.read_bytes(), b"old-document")
                self.assertEqual(list(Path(folder).iterdir()), [target])
                self.assertFalse(images[0].exists())
                self.assertFalse(owner._pdf_exporting)
                self.assertTrue(owner.pdf_button.isEnabled())
                self.assertEqual(owner.pdf_button.text(), "Exportar PDF")
                check_private(self, message.call_args, logs.output)
                self.assertNotIn("pdf.saved", repr(logs.output))

    def test_success_commits_only_after_writer_and_temp_cleanup_and_blocks_reentry(self):
        with tempfile.TemporaryDirectory(prefix="hydrobox-test-pdf-") as folder:
            target = Path(folder) / "existing.pdf"
            target.write_bytes(b"old-document")
            owner = self.owner()
            images = []
            def write(stage, temp_dir, rows, filter_name, figures):
                self.assertEqual(target.read_bytes(), b"old-document")
                self.assertTrue(owner._pdf_exporting)
                self.assertFalse(owner.pdf_button.isEnabled())
                history.HistoryView.generate_pdf(owner)
                images.append(Path(temp_dir))
                stage.write_bytes(b"complete-document")
                self.assertEqual(rows, owner.all_data)
                self.assertEqual(filter_name, "Mes anterior")
            owner._write_pdf.side_effect = write
            with patch.object(history.QFileDialog, "getSaveFileName", return_value=(str(target), "")) as chooser, \
                 self.assertLogs(history.LOGGER, level="INFO") as logs:
                history.HistoryView.generate_pdf(owner)
            chooser.assert_called_once()
            owner._write_pdf.assert_called_once()
            self.assertEqual(target.read_bytes(), b"complete-document")
            self.assertFalse(images[0].exists())
            self.assertEqual(list(Path(folder).iterdir()), [target])
            self.assertIn("pdf.saved", repr(logs.output))
            self.assertNotIn(str(target), repr(logs.output))

    def test_replace_failure_preserves_existing_file_and_does_not_report_success(self):
        with tempfile.TemporaryDirectory(prefix="hydrobox-test-pdf-") as folder:
            target = Path(folder) / "existing.pdf"
            target.write_bytes(b"old-document")
            owner = self.owner()
            owner._write_pdf.side_effect = lambda stage, *_: stage.write_bytes(b"new-document")
            with patch.object(history.QFileDialog, "getSaveFileName", return_value=(str(target), "")), \
                 patch.object(history.os, "replace", side_effect=PermissionError(DIAGNOSTIC)), \
                 patch.object(history, "exec_message_box") as message, self.assertLogs(history.LOGGER, level="ERROR") as logs:
                history.HistoryView.generate_pdf(owner)
            self.assertEqual(target.read_bytes(), b"old-document")
            self.assertEqual(list(Path(folder).iterdir()), [target])
            check_private(self, logs.output, message.call_args)

    def test_file_dialog_failure_is_bounded(self):
        owner = self.owner()
        with patch.object(history.QFileDialog, "getSaveFileName", side_effect=RuntimeError(DIAGNOSTIC)), \
             patch.object(history, "exec_message_box") as message, self.assertLogs(history.LOGGER, level="ERROR") as logs:
            history.HistoryView.generate_pdf(owner)
        check_private(self, logs.output, message.call_args)

    def test_failed_cleanup_is_logged_without_path_or_false_success(self):
        with tempfile.TemporaryDirectory(prefix="hydrobox-test-pdf-") as folder:
            target = Path(folder) / "existing.pdf"
            target.write_bytes(b"old-document")
            owner = self.owner()
            owner._write_pdf.side_effect = RuntimeError(DIAGNOSTIC)
            with patch.object(history.QFileDialog, "getSaveFileName", return_value=(str(target), "")), \
                 patch.object(history.Path, "unlink", side_effect=PermissionError(DIAGNOSTIC)), \
                 patch.object(history, "exec_message_box") as message, self.assertLogs(history.LOGGER, level="WARNING") as logs:
                history.HistoryView.generate_pdf(owner)
            self.assertEqual(target.read_bytes(), b"old-document")
            self.assertIn("cleanup.failed", repr(logs.output))
            self.assertNotIn("pdf.saved", repr(logs.output))
            check_private(self, logs.output, message.call_args)

    def test_real_writer_failure_in_saving_figures_preserves_old_target(self):
        with tempfile.TemporaryDirectory(prefix="hydrobox-test-pdf-") as folder:
            target = Path(folder) / "existing.pdf"
            target.write_bytes(b"old-document")
            owner = self.owner()
            owner._write_pdf = lambda *args: history.HistoryView._write_pdf(owner, *args)
            owner.fig1.savefig.side_effect = RuntimeError(DIAGNOSTIC)
            with patch.object(history.QFileDialog, "getSaveFileName", return_value=(str(target), "")), \
                 patch.object(history, "exec_message_box") as message, self.assertLogs(history.LOGGER, level="ERROR") as logs:
                history.HistoryView.generate_pdf(owner)
            self.assertEqual(target.read_bytes(), b"old-document")
            self.assertEqual(list(Path(folder).iterdir()), [target])
            check_private(self, logs.output, message.call_args)

    def test_stage_creation_failure_is_bounded_and_releases_busy_button(self):
        owner = self.owner()
        with tempfile.TemporaryDirectory(prefix="hydrobox-test-pdf-") as folder:
            with patch.object(history.QFileDialog, "getSaveFileName", return_value=(str(Path(folder)/"new.pdf"), "")), \
                 patch.object(history.tempfile, "NamedTemporaryFile", side_effect=PermissionError(DIAGNOSTIC)), \
                 patch.object(history, "exec_message_box") as message, self.assertLogs(history.LOGGER, level="ERROR") as logs:
                history.HistoryView.generate_pdf(owner)
            self.assertEqual(list(Path(folder).iterdir()), [])
        owner._write_pdf.assert_not_called()
        self.assertTrue(owner.pdf_button.isEnabled())
        check_private(self, logs.output, message.call_args)

    def test_real_reportlab_writer_renders_graphs_and_table_with_valid_column_widths(self):
        from matplotlib.figure import Figure
        figures = []
        for index in range(3):
            figure = Figure(figsize=(3, 2))
            figure.add_subplot(111).plot([0, 1], [index, index + 1])
            figures.append(figure)
        with tempfile.TemporaryDirectory(prefix="hydrobox-test-pdf-") as folder:
            target = Path(folder) / "report.pdf"
            history.HistoryView._write_pdf(self.owner(), target, folder,
                [(6.2, None, 22, 0, 24, 65, "2026-10-11 09:00")], "Mes anterior", figures)
            result = target.read_bytes()
        self.assertTrue(result.startswith(b"%PDF-"))
        self.assertIn(b"/Count 2", result)
        self.assertIn(b"%%EOF", result)


if __name__ == "__main__":
    unittest.main()
