"""Optional Avisos API panel/owner; synthetic network, no Core/DB/hardware."""
from copy import deepcopy
from dataclasses import replace
from datetime import datetime
import os
from threading import Event, get_ident
from time import monotonic
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PyQt5 import sip
from PyQt5.QtCore import QCoreApplication, QEvent, Qt, QTimer
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QLabel, QWidget

from controllers.api_alert_controller import APIAlertController
from services.api_alerts import APIAlerts
from services.api_client import APIError
from tests.test_api_alerts import ALERT, AlertFixture
from tests.test_api_monitoring import OTHER_UUID, STAMP, page
from tests.test_camera_api import KEY_UUID
from views.alert_view import AlertView
from views.presentation_text import local_time


class APIAlertPanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.f = AlertFixture()
        self.f.session.invalidate()
        self.f.session.sign_in('api@example.invalid', 'synthetic-password')
        self.f.transport.request.reset_mock()
        self.controller = APIAlertController(self.f.session)
        self.source = APIAlerts(self.f.session)
        self.rows = [deepcopy(ALERT)]
        self.pages = None
        self.widgets, self.releases, self.threads = [], [], []
        original = self.f.request
        def request(method, url, **kwargs):
            self.threads.append(get_ident())
            if method == 'GET' and url.endswith('/alerts'):
                query = kwargs['query']
                rows = [row for row in deepcopy(self.rows)
                        if query.get('status_key') in (None, row['status_key'])]
                self.f.listing = self.pages(query) if self.pages else page(rows)
            if method == 'POST' and '/acknowledgements' in url:
                for row in self.rows:
                    if row['alert_uuid'] == KEY_UUID:
                        row.update(status_key='acknowledged', acknowledged_at=STAMP)
            return original(method, url, **kwargs)
        self.f.transport.request.side_effect = request
        self.parent = QWidget()
        self.parent.get_authenticated_user_id = Mock(side_effect=AssertionError('No Core actor'))
        self.parent.alert_controller = Mock(begin_review=Mock(side_effect=AssertionError('No Core lease')))
        guard = patch('views.alert_view.AlertService', side_effect=AssertionError('No Core service'))
        guard.start()
        self.addCleanup(guard.stop)

    def wait(self, predicate):
        deadline = monotonic() + 5
        while not predicate() and monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(predicate())

    def tearDown(self):
        for release in self.releases:
            release.set()
        live = [view for view in self.widgets if not sip.isdeleted(view)]
        for view in live:
            view.close()
        self.wait(lambda: not self.controller.busy and all(not view._reader.running for view in live))
        for view in live:
            view.deleteLater()
        self.parent.deleteLater()
        self.controller.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)

    def view(self, writer=True):
        view = AlertView(self.parent, embed=True, api_source=self.source,
                         api_controller=self.controller if writer else None)
        self.widgets.append(view)
        view.resize(1000, 720)
        view.show()
        self.ready(view)
        return view

    def ready(self, view):
        self.wait(lambda: not view._reader.running and not self.controller.busy
                  and not view._load_again and view._load_status in ('ready', 'error'))

    def block(self, stage):
        entered, release = Event(), Event()
        self.releases.append(release)
        def held(row):
            entered.set()
            if not release.wait(4):
                raise RuntimeError('Test release missing')
            return row
        setattr(self.f, stage + '_hook', held)
        return entered, release

    def test_same_session_optional_panel_uses_no_core_and_network_is_off_qt(self):
        view = self.view()
        self.assertIsNone(view.service)
        self.assertIsNone(view.repository)
        self.assertIsNone(view._review_controller)
        self.assertIs(self.controller.parent(), self.app)
        self.assertTrue(view.action_buttons[KEY_UUID].isEnabled())
        self.assertTrue(self.threads)
        self.assertTrue(all(thread != get_ident() for thread in self.threads))
        self.parent.get_authenticated_user_id.assert_not_called()
        self.parent.alert_controller.begin_review.assert_not_called()

    def test_constructor_rejects_mixed_core_or_different_api_session(self):
        other = AlertFixture()
        for options in ({'api_source': self.source, 'service': object()},
                        {'api_controller': self.controller},
                        {'api_source': APIAlerts(other.session), 'api_controller': self.controller},
                        {'api_source': object()}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                AlertView(self.parent, embed=True, **options)

    def test_operator_human_review_posts_once_and_updates_page_automatically(self):
        view = self.view()
        view.action_buttons[KEY_UUID].click()
        self.ready(view)
        self.assertEqual(self.controller.result.write_status, 'confirmed')
        self.assertIn('Tu revisión se guardó', view.notice.text())
        self.assertIn('no resuelve', view.notice.text())
        self.assertEqual(view.alerts, [])  # Default filter is pending, not a false resolution.
        self.assertEqual(self.rows[0]['status_key'], 'acknowledged')
        self.assertEqual(len(self.f.calls('POST')), 1)
        self.assertGreaterEqual(len(self.f.calls('GET')), 2)
        view.filter_combo.setCurrentIndex(1)
        self.ready(view)
        self.assertEqual(view.alerts[0]['status_key'], 'acknowledged')
        self.assertFalse(view.action_buttons[KEY_UUID].isEnabled())
        self.assertIsNone(self.rows[0]['resolved_at'])

    def test_read_only_panel_and_missing_review_scope_block_methods_not_only_buttons(self):
        view = self.view(writer=False)
        self.assertFalse(view.action_buttons[KEY_UUID].isEnabled())
        view._acknowledge(view.alerts[0])
        self.assertFalse(self.f.calls('POST'))
        view.close()
        self.f.identity['scopes'].remove('alert:acknowledge')
        view = self.view()
        self.assertFalse(view.action_buttons[KEY_UUID].isEnabled())
        view._acknowledge(view.alerts[0])
        self.assertFalse(self.f.calls('POST'))

    def test_all_filter_and_page_counts_are_explicitly_not_global(self):
        self.rows += [{**ALERT, 'alert_uuid': OTHER_UUID, 'status_key': 'resolved', 'resolved_at': STAMP}]
        view = self.view()
        self.assertEqual(len(view.alerts), 1)
        view.filter_combo.setCurrentIndex(3)
        self.ready(view)
        self.assertEqual(len(view.alerts), 2)
        self.assertIn('Página 1 · 2 avisos consultados', view.count_label.text())
        self.assertIn('1 pendientes en esta página', view.count_label.text())
        self.assertNotIn('problemas actuales', view.count_label.text())
        self.assertNotIn('status_key', self.f.calls('GET')[-1].kwargs['query'])

    def test_pagination_uses_opaque_cursor_and_filters_are_sent_to_server(self):
        self.pages = lambda query: (page([ALERT], True, 'opaque+/=&?') if 'cursor' not in query
                                    else page([{**ALERT, 'alert_uuid': OTHER_UUID}]))
        view = self.view()
        self.assertTrue(view.next_button.isEnabled())
        self.assertFalse(view.previous_button.isEnabled())
        view.next_button.click()
        self.ready(view)
        self.assertIn('Página 2', view.count_label.text())
        self.assertEqual(view.alerts[0]['alert_uuid'], OTHER_UUID)
        self.assertEqual(self.f.calls('GET')[-1].kwargs['query'],
                         {'limit': 100, 'cursor': 'opaque+/=&?', 'status_key': 'open'})
        view.previous_button.click()
        self.ready(view)
        self.assertIn('Página 1', view.count_label.text())
        view.filter_combo.setCurrentIndex(2)
        self.ready(view)
        self.assertEqual(self.f.calls('GET')[-1].kwargs['query'], {'limit': 100, 'status_key': 'resolved'})
        self.assertEqual(view._api_previous, [])

    def test_content_is_plain_text_and_multiline_not_rich_text(self):
        self.rows[0].update(summary='<b>Resumen</b>', detail='Detalle 🌱\n<a href="https://example.invalid">Texto</a>')
        view = self.view()
        labels = view.findChildren(QLabel)
        heading = next(label for label in labels if label.text() == self.rows[0]['summary'])
        detail = next(label for label in labels if label.text() == self.rows[0]['detail'])
        self.assertEqual(heading.textFormat(), Qt.PlainText)
        self.assertEqual(detail.textFormat(), Qt.PlainText)

    def test_original_server_utc_timestamp_is_shown_in_local_time_not_a_placeholder(self):
        view = self.view()
        stamp = datetime.fromisoformat(STAMP.replace('Z', '+00:00'))
        self.assertEqual(view.alerts[0]['last_occurred_at'], stamp)
        self.assertIsNotNone(view.alerts[0]['last_occurred_at'].tzinfo)
        text = 'Último aviso: ' + local_time(stamp)
        self.assertNotEqual(text, 'Último aviso: —')
        self.assertIn(text, [label.text() for label in view.findChildren(QLabel)])
        self.assertEqual(view._api_page.items[0].last_occurred_at, STAMP)

    def test_lost_response_does_not_become_confirmed_after_automatic_page_read(self):
        view = self.view()
        self.f.write_hook = Mock(side_effect=APIError('unavailable'))
        view.action_buttons[KEY_UUID].click()
        self.ready(view)
        self.assertEqual(self.controller.result.write_status, 'unconfirmed')
        self.assertIn('No se pudo confirmar', view.notice.text())
        self.assertEqual(view.alerts, [])  # Server may have stored the review.
        self.assertEqual(len(self.f.calls('POST')), 1)
        self.assertNotIn('se guardó', view.notice.text())

    def test_conflict_reads_current_page_without_retry_or_fake_success(self):
        view = self.view()
        self.f.write_hook = Mock(side_effect=APIError('conflict'))
        view.action_buttons[KEY_UUID].click()
        self.ready(view)
        self.assertEqual(self.controller.result.write_status, 'rejected')
        self.assertIn('rechazó', view.notice.text())
        self.assertEqual(len(self.f.calls('POST')), 1)

    def test_read_failure_clears_rows_and_existing_timer_recovers_without_refresh_click(self):
        view = self.view()
        self.f.read_hook = Mock(side_effect=APIError('unavailable'))
        view._auto_refresh_timer.timeout.emit()
        self.ready(view)
        self.assertEqual(view._load_status, 'error')
        self.assertEqual(view.alerts, [])
        self.assertIsNone(view._snapshot_user_id)
        self.assertIn('automáticamente', view.notice.text())
        self.f.read_hook = None
        view._auto_refresh_timer.timeout.emit()
        self.ready(view)
        self.assertEqual(view._load_status, 'ready')
        self.assertIn(KEY_UUID, view.action_buttons)
        self.assertEqual(view._auto_refresh_timer.interval(), 15000)
        self.assertTrue(view._auto_refresh_timer.isActive())

    def test_render_failure_is_recovered_by_timer_with_unchanged_data(self):
        view = self.view()
        with patch.object(view, '_api_load_page', side_effect=RuntimeError('synthetic')):
            view._auto_refresh_timer.timeout.emit()
            self.ready(view)
            self.assertEqual(view._load_status, 'error')
        view._auto_refresh_timer.timeout.emit()
        self.ready(view)
        self.assertEqual(view._load_status, 'ready')
        self.assertEqual(view.alerts[0]['alert_uuid'], KEY_UUID)

    def test_slow_read_keeps_qt_responsive_and_repeated_refreshes_coalesce(self):
        entered, release = self.block('read')
        view = AlertView(self.parent, embed=True, api_source=self.source, api_controller=self.controller)
        self.widgets.append(view)
        ticks = []
        timer = QTimer()
        timer.timeout.connect(lambda: ticks.append(1))
        timer.start(2)
        view.show()
        try:
            self.wait(entered.is_set)
            self.wait(lambda: len(ticks) >= 3)
            for _ in range(5):
                view.refresh_async()
            self.assertEqual(len(self.f.calls('GET')), 1)
        finally:
            release.set()
            timer.stop()
        self.ready(view)
        self.assertEqual(len(self.f.calls('GET')), 2)

    def test_hide_discards_read_and_reopen_reads_new_data(self):
        view = self.view()
        entered, release = self.block('read')
        view.refresh_async()
        self.wait(entered.is_set)
        view.hide()
        release.set()
        self.wait(lambda: not view._reader.running)
        self.assertEqual(view.alerts, [])
        self.assertFalse(view._auto_refresh_timer.isActive())
        self.f.read_hook = None
        self.rows[0]['summary'] = 'Nueva lectura'
        view.show()
        self.ready(view)
        self.assertEqual(view.alerts[0]['summary'], 'Nueva lectura')

    def test_logout_while_reading_and_old_card_do_not_write_as_next_session(self):
        view = self.view()
        old = view.alerts[0]
        self.f.session.invalidate()
        view._acknowledge(old)
        self.ready(view)
        self.assertFalse(self.f.calls('POST'))
        self.assertEqual(view.alerts, [])
        self.f.session.sign_in('api@example.invalid', 'synthetic-password')
        view._auto_refresh_timer.timeout.emit()
        self.ready(view)
        self.assertEqual(view._load_status, 'ready')

    def test_page_cursors_are_discarded_when_panel_closes(self):
        self.pages = lambda query: page([ALERT], True, 'next')
        view = self.view()
        view.next_button.click()
        self.ready(view)
        view.hide()
        self.assertIsNone(view._api_cursor)
        self.assertEqual(view._api_previous, [])

    def test_new_session_poll_immediately_clears_previous_cards_and_cursors(self):
        view = self.view()
        view._api_previous = [None]
        view._api_cursor = 'old-account-cursor'
        self.f.session.invalidate()
        self.f.session.sign_in('api@example.invalid', 'synthetic-password')
        entered, release = self.block('read')
        view._auto_refresh_timer.timeout.emit()
        self.wait(entered.is_set)
        self.assertEqual(view.alerts, [])
        self.assertEqual(view._api_previous, [])
        self.assertIsNone(view._api_cursor)
        self.assertEqual(view._load_status, 'loading')
        release.set()
        self.ready(view)

    def test_hide_while_reviewing_retains_owner_and_prevents_second_admission(self):
        view = self.view()
        entered, release = self.block('write')
        view.action_buttons[KEY_UUID].click()
        self.wait(entered.is_set)
        view.hide()
        self.assertTrue(self.controller.busy)
        self.assertFalse(self.controller.request_acknowledge(KEY_UUID))
        release.set()
        self.wait(lambda: not self.controller.busy)
        self.assertIsNone(self.controller.result)
        self.assertEqual(view.alerts, [])
        view.show()
        self.ready(view)
        self.assertEqual(view.alerts, [])
        self.assertNotIn('Tu revisión se guardó', view.notice.text())
        self.assertEqual(len(self.f.calls('POST')), 1)

    def test_destroy_panel_during_post_does_not_destroy_or_abort_owner(self):
        view = self.view()
        entered, release = self.block('write')
        view.action_buttons[KEY_UUID].click()
        self.wait(entered.is_set)
        view.close()
        view.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        self.assertTrue(sip.isdeleted(view))
        self.assertFalse(sip.isdeleted(self.controller))
        release.set()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(len(self.f.calls('POST')), 1)

    def test_no_adoption_of_review_notice_after_logout_and_relogin_same_uuid(self):
        view = self.view()
        entered, release = self.block('write')
        view.action_buttons[KEY_UUID].click()
        self.wait(entered.is_set)
        self.f.session.invalidate()
        release.set()
        self.wait(lambda: not self.controller.busy)
        self.assertIsNone(self.controller.result)
        self.f.session.sign_in('api@example.invalid', 'synthetic-password')
        view._auto_refresh_timer.timeout.emit()
        self.ready(view)
        self.assertNotIn('Tu revisión se guardó', view.notice.text())

    def test_review_then_failed_read_preserves_confirmed_notice_not_false_empty(self):
        view = self.view()
        self.f.read_hook = Mock(side_effect=APIError('unavailable'))
        view.action_buttons[KEY_UUID].click()
        self.ready(view)
        self.assertEqual(view._load_status, 'error')
        self.assertIn('Tu revisión se guardó', view.notice.text())
        self.assertIn('No se pudo consultar la API', view.notice.text())
        self.assertNotIn('0 avisos', view.count_label.text())

    def test_pending_review_disables_filter_navigation_and_refresh(self):
        view = self.view()
        entered, release = self.block('write')
        view.action_buttons[KEY_UUID].click()
        self.wait(entered.is_set)
        self.assertFalse(view.filter_combo.isEnabled())
        self.assertFalse(view.refresh_button.isEnabled())
        self.assertFalse(view.action_buttons[KEY_UUID].isEnabled())
        release.set()
        self.ready(view)
        self.assertTrue(view.filter_combo.isEnabled())

    def test_slow_post_keeps_qt_responsive_and_does_not_enqueue_duplicate_reviews(self):
        view = self.view()
        entered, release = self.block('write')
        ticks = []
        timer = QTimer()
        timer.timeout.connect(lambda: ticks.append(1))
        timer.start(2)
        view.action_buttons[KEY_UUID].click()
        try:
            self.wait(entered.is_set)
            self.wait(lambda: len(ticks) >= 3)
            view._acknowledge(view.alerts[0])
            self.assertEqual(len(self.f.calls('POST')), 1)
            self.assertTrue(all(thread != get_ident() for thread in self.threads))
        finally:
            release.set()
            timer.stop()
        self.ready(view)

    def test_wrong_uuid_owner_result_is_not_presented_as_confirmation(self):
        view = self.view()
        result = self.f.acknowledge()
        self.f.transport.request.reset_mock()
        with patch.object(self.controller.service, 'acknowledge', return_value=replace(result, alert_uuid=OTHER_UUID)):
            view.action_buttons[KEY_UUID].click()
            self.ready(view)
        self.assertIsNone(self.controller.result)
        self.assertIn('No se pudo confirmar', view.notice.text())
        self.assertFalse(self.f.calls('POST'))


    def test_owner_presentation_permission_checks_without_network(self):
        self.assertTrue(self.controller.can_submit())
        principal = self.f.session.principal
        for changed in (replace(principal, scopes=('profile:read',)),
                        replace(principal, site_keys=('other-site',))):
            self.f.session._principal = changed
            self.assertFalse(self.controller.can_submit())
        self.f.session._principal = principal
        self.assertTrue(self.controller.can_submit())
        self.f.transport.request.assert_not_called()

    def test_invalid_owner_request_is_rejected_without_network(self):
        self.assertFalse(self.controller.request_acknowledge('../escape'))
        self.f.transport.request.assert_not_called()

    def test_owner_revalidates_scope_in_worker_not_only_presentation(self):
        self.f.identity['scopes'].remove('alert:acknowledge')
        self.assertTrue(self.controller.request_acknowledge(KEY_UUID))
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.controller.result.write_status, 'not_sent')
        self.assertFalse(self.f.calls('POST'))

    def test_owner_is_busy_through_reentrant_changed_and_completed_delivery(self):
        attempted = []
        self.controller.completed.connect(lambda result: attempted.append(
            (self.controller.busy, self.controller.request_acknowledge(KEY_UUID))))
        self.assertTrue(self.controller.request_acknowledge(KEY_UUID))
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(attempted, [(True, False)])
        self.assertEqual(len(self.f.calls('POST')), 1)

    def test_session_invalidation_after_queuing_prevents_old_post(self):
        self.f.session._operation.acquire()
        try:
            self.assertTrue(self.controller.request_acknowledge(KEY_UUID))
            self.f.session.invalidate()
        finally:
            self.f.session._operation.release()
        self.wait(lambda: not self.controller.busy)
        self.assertIsNone(self.controller.result)
        self.assertEqual(self.controller.message, '')
        self.assertFalse(self.f.calls('POST'))

    def test_close_admission_does_not_abort_admitted_post_or_fake_logout(self):
        entered, release = self.block('write')
        self.assertTrue(self.controller.request_acknowledge(KEY_UUID))
        self.wait(entered.is_set)
        self.controller.close_admission()
        self.assertTrue(self.controller.busy)
        self.assertTrue(self.controller.closing)
        self.assertFalse(self.controller.request_acknowledge(KEY_UUID))
        self.assertIsNotNone(self.f.session.principal)
        release.set()
        self.wait(lambda: not self.controller.busy)
        self.assertIsNone(self.controller.result)
        self.assertEqual(len(self.f.calls('POST')), 1)

    def test_owner_error_is_fixed_public_text_and_triggers_read_not_write_retry(self):
        view = self.view()
        with patch.object(self.controller.service, 'acknowledge', side_effect=RuntimeError('private diagnostic')):
            view.action_buttons[KEY_UUID].click()
            self.ready(view)
        self.assertIsNone(self.controller.result)
        self.assertIn('No se pudo confirmar', view.notice.text())
        self.assertNotIn('private', view.notice.text())
        self.assertEqual(len(self.f.calls('GET')), 2)
        self.assertFalse(self.f.calls('POST'))

    def test_logout_from_changed_delivery_blocks_completed_signal(self):
        completed = []
        self.controller.completed.connect(completed.append)
        def logout():
            if self.controller.result is not None:
                self.f.session.invalidate()
        self.controller.changed.connect(logout)
        self.assertTrue(self.controller.request_acknowledge(KEY_UUID))
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(completed, [])
        self.assertIsNone(self.controller.result)
        self.assertEqual(self.controller.message, '')
