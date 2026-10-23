"""History API traversal/projection and existing Qt/PDF lifecycle, no real I/O."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from threading import Event, get_ident
from time import monotonic
import json
import math
import os
import tempfile
import unittest
from unittest.mock import Mock, patch
import pytz

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from services.api_client import APIClient, APIError
from services.api_monitoring_source import APIMonitoringSource
from services.api_session import APIHumanSession
from tests.test_api_catalogs import CONFIG
from tests.test_api_monitoring import MEASUREMENT, page
from tests.test_camera_api import PRINCIPAL_DATA, TOKEN_DATA


NOW = datetime(2026, 10, 23, 12, tzinfo=timezone.utc)


def measurement(index=1, *, captured=None, readings=None):
    value = deepcopy(MEASUREMENT)
    value.update(event_uuid=f"00000000-0000-4000-8000-{index:012d}",
                 captured_at=(captured or NOW - timedelta(hours=index)).isoformat().replace("+00:00", "Z"),
                 readings={"ph": 0, "orp": 350, "water_temperature": 20,
                           "water_level": 10, "air_temperature": 22, "air_humidity": 65}
                 if readings is None else readings)
    return value


class Fixture:
    def __init__(self):
        self.transport = Mock()
        self.client = APIClient(CONFIG, self.transport)
        self.session = APIHumanSession(self.client, lambda: 1000)
        self.responses = {None: page([measurement()])}
        self.calls = []
        self.hook = None
        self.identity = {**PRINCIPAL_DATA, "scopes": ["profile:read", "telemetry:read"]}
        self.transport.request.side_effect = self.reply
        self.login()
        self.source = APIMonitoringSource(self.session)

    def login(self):
        self.session.sign_in("api@example.invalid", "synthetic-password")

    def reply(self, method, url, **kwargs):
        if url.endswith("/auth/token"):
            return TOKEN_DATA
        if url.endswith("/me"):
            return self.identity
        if url.endswith("/auth/logout"):
            return None
        if method != "GET" or url != CONFIG.base_url + "/sites/university-lab/telemetry/measurements":
            raise AssertionError("Unexpected request")
        self.calls.append((method, url, kwargs))
        if self.hook:
            self.hook()
        return self.responses[kwargs.get("query", {}).get("cursor")]

    def read(self, filter_name="Todo", **kwargs):
        return self.source.history(filter_name, now=NOW, expected_generation=self.session.generation, **kwargs)


class APIHistoryTests(unittest.TestCase):
    def setUp(self):
        self.f = Fixture()

    def test_all_pages_same_identity_cutoff_site_and_no_db(self):
        self.f.responses = {None: page([measurement(1)], True, "next"),
                            "next": page([measurement(2)])}
        result = self.f.read()
        self.assertEqual(len(result["rows"]), 2)
        self.assertEqual(result["values"], (0, 350, 20, 10, 22, 65))
        self.assertIsInstance(result["rows"], tuple)
        for _, _, options in self.f.calls:
            self.assertEqual(options["bearer"], TOKEN_DATA["access_token"])
            self.assertEqual(options["query"]["limit"], 100)
            self.assertEqual(options["query"]["captured_before"], "2026-10-23T12:00:00.000000Z")
        self.assertNotIn("captured_from", self.f.calls[0][2]["query"])

    def test_filters_keep_legacy_calendar_boundaries_and_label_count(self):
        for name, count in (("Mes anterior", 4), ("Último trimestre", 3),
                            ("Último semestre", 6), ("Último año", 12)):
            with self.subTest(name=name):
                result = self.f.read(name)
                self.assertEqual(len(result["values"]), count)
                self.assertEqual(len(result["labels"]), count)
                self.assertEqual(result["values"][-1][0], 0)
                self.assertTrue(all(value is None for row in result["values"][:-1] for value in row))
                self.assertIn("captured_from", self.f.calls[-1][2]["query"])

    def test_local_time_and_dst_are_not_filtered_as_naive_utc(self):
        now = pytz.timezone("America/New_York").localize(datetime(2026, 3, 15, 12))
        self.f.responses = {None: page([measurement(captured=datetime(2026, 3, 14, 16, tzinfo=timezone.utc))])}
        result = self.f.source.history("Mes anterior", now=now, expected_generation=self.f.session.generation)
        query = self.f.calls[-1][2]["query"]
        self.assertEqual(query["captured_from"], "2026-02-15T05:00:00.000000Z")
        self.assertEqual(query["captured_before"], "2026-03-15T16:00:00.000000Z")
        self.assertEqual(result["rows"][0][-1], datetime(2026, 3, 14, 12))

    def test_missing_values_and_empty_php_map_keep_absence_in_table_and_averages(self):
        for readings in ({}, [], {"ph": 0}):
            with self.subTest(readings=readings):
                self.f.responses = {None: page([measurement(readings=readings)])}
                result = self.f.read()
                self.assertEqual(result["rows"][0][:6], (0 if readings else None, None, None, None, None, None))
                self.assertEqual(result["values"], result["rows"][0][:6])

    def test_averages_use_each_sensor_sample_count_not_batch_count(self):
        self.f.responses = {None: page([measurement(1, readings={"ph": 0}),
                                       measurement(2, readings={"ph": 6, "orp": 300}),
                                       measurement(3, readings={})])}
        self.assertEqual(self.f.read()["values"], (3, 300, None, None, None, None))

    def test_successful_empty_is_not_error(self):
        self.f.responses = {None: page([])}
        self.assertEqual(self.f.read(), {"filter": "Todo", "rows": (), "values": (), "labels": ()})

    def test_period_boundaries_are_half_open(self):
        # Exactly one week before the end belongs to the final bucket.
        self.f.responses = {None: page([measurement(captured=NOW - timedelta(days=7))])}
        values = self.f.read("Mes anterior")["values"]
        self.assertIsNone(values[-2][0])
        self.assertEqual(values[-1][0], 0)

    def test_bad_page_is_failure_not_partial_history(self):
        for bad in (page([measurement(1)]), page([measurement(3), measurement(2)]),
                    page([measurement(captured=NOW)]), page([], True, "other")):
            with self.subTest(bad=bad):
                self.f.responses = {None: page([measurement(1)], True, "next"), "next": bad}
                with self.assertRaises(APIError):
                    self.f.read()

    def test_cyclic_cursors_do_not_loop(self):
        self.f.responses = {None: page([measurement(1)], True, "a"),
                            "a": page([measurement(2)], True, "b"),
                            "b": page([measurement(3)], True, "a")}
        with self.assertRaises(APIError):
            self.f.read()
        self.assertEqual(len(self.f.calls), 3)

    def test_same_timestamp_uses_uuid_descending_tiebreaker(self):
        captured = NOW - timedelta(hours=1)
        self.f.responses = {None: page([measurement(2, captured=captured)], True, "n"),
                            "n": page([measurement(1, captured=captured)])}
        self.assertEqual(len(self.f.read()["rows"]), 2)

    def test_out_of_range_row_rejects_full_period(self):
        self.f.responses = {None: page([measurement(captured=NOW - timedelta(days=90))])}
        with self.assertRaises(APIError):
            self.f.read("Mes anterior")

    def test_cancel_before_request_and_between_pages(self):
        cancelled = Event()
        cancelled.set()
        with self.assertRaises(APIError):
            self.f.read(cancelled=cancelled)
        self.assertEqual(self.f.calls, [])
        cancelled.clear()
        self.f.responses = {None: page([measurement()], True, "next")}
        self.f.hook = cancelled.set
        with self.assertRaises(APIError):
            self.f.read(cancelled=cancelled)
        self.assertEqual(len(self.f.calls), 1)

    def test_session_and_client_changes_discard_observation(self):
        for change in ("session", "client"):
            with self.subTest(change=change):
                self.f = Fixture()
                self.f.hook = (self.f.session.invalidate if change == "session" else
                               lambda: setattr(self.f.session, "api", APIClient(CONFIG, Mock())))
                with self.assertRaises(APIError):
                    self.f.read()

    def test_invalid_filter_and_naive_clock_fail_without_network(self):
        with self.assertRaises(ValueError):
            self.f.read("legacy")
        with self.assertRaises(ValueError):
            self.f.source.history("Todo", expected_generation=self.f.session.generation, now=NOW.replace(tzinfo=None))
        self.assertEqual(self.f.calls, [])

    def test_failure_on_later_page_is_not_retried_or_returned_as_partial(self):
        self.f.responses = {None: page([measurement()], True, "next")}
        with self.assertRaises(APIError):
            self.f.read()
        self.assertEqual(len(self.f.calls), 2)

    def test_many_pages_are_not_silently_truncated_to_first_hundred(self):
        self.f.responses = {}
        for index in range(11):
            start, stop = 100 * index + 1, min(100 * (index + 1), 1005) + 1
            self.f.responses[None if index == 0 else str(index)] = page(
                [measurement(i) for i in range(start, stop)], index < 10,
                str(index + 1) if index < 10 else None)
        self.assertEqual(len(self.f.read()["rows"]), 1005)
        self.assertEqual(len(self.f.calls), 11)

    def test_monitoring_adapter_never_adopts_replaced_client_between_pages(self):
        from services.api_monitoring import APIMonitoring
        adapter = APIMonitoring(self.f.session)
        transport = Mock()
        self.f.session.api = APIClient(CONFIG, transport)
        with self.assertRaises(APIError):
            adapter.measurements(expected_generation=self.f.session.generation)
        transport.request.assert_not_called()
        self.assertEqual(self.f.calls, [])

    def test_missing_scope_rejects_before_resource_read(self):
        self.f.session.invalidate()
        self.f.identity["scopes"] = ["profile:read"]
        self.f.login()
        with self.assertRaises(APIError):
            self.f.read()
        self.assertEqual(self.f.calls, [])


class APIHistoryViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PyQt5.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from PyQt5.QtWidgets import QWidget
        from controllers.history_pdf_controller import HistoryPDFController
        self.f = Fixture()
        clock = patch("services.api_history._local_now", return_value=NOW)
        clock.start()
        self.addCleanup(clock.stop)
        self.parent = QWidget()
        self.parent.session_token = object()
        self.parent.get_authenticated_session_token = lambda: self.parent.session_token
        self.parent.get_authenticated_user_id = Mock(side_effect=AssertionError("Core identity must not be used"))
        self.parent.history_pdf_controller = HistoryPDFController(
            self.parent.get_authenticated_session_token, parent=self.parent,
            render=lambda *_: b"%PDF-synthetic\n%%EOF\n")
        self.parent.show()
        self.views, self.releases = [], []
        self.directory = tempfile.TemporaryDirectory()

    def tearDown(self):
        from PyQt5 import sip
        from PyQt5.QtCore import QCoreApplication, QEvent
        for release in self.releases:
            release.set()
        for view in self.views:
            view.close()
            self.wait(lambda: not view._reader.running)
        self.wait(lambda: not self.parent.history_pdf_controller.state.busy)
        self.parent.history_pdf_controller.request_exit()
        self.wait(lambda: self.parent.history_pdf_controller.state.closed)
        self.parent.close()
        self.parent.deleteLater()
        QCoreApplication.sendPostedEvents(self.parent, QEvent.DeferredDelete)
        self.app.processEvents()
        self.assertTrue(sip.isdeleted(self.parent))
        self.assertTrue(all(sip.isdeleted(view) for view in self.views))
        self.directory.cleanup()

    def wait(self, condition):
        from PyQt5.QtTest import QTest
        deadline = monotonic() + 5
        while not condition() and monotonic() < deadline:
            QTest.qWait(10)
        self.assertTrue(condition())

    def view(self, show=True):
        from views.history_view import HistoryView
        view = HistoryView(self.parent, api_source=self.f.source)
        self.views.append(view)
        if show:
            view.show()
            self.wait(lambda: not view._reader.running)
        return view

    def test_constructor_does_not_query_api_or_core_and_requires_pdf_owner(self):
        from views.history_view import HistoryView
        self.view(show=False)
        self.assertEqual(self.f.calls, [])
        self.parent.get_authenticated_user_id.assert_not_called()
        self.parent.history_pdf_controller = None
        from PyQt5.QtWidgets import QWidget
        children = set(self.parent.findChildren(QWidget))
        with self.assertRaises(ValueError):
            HistoryView(self.parent, api_source=self.f.source)
        self.assertEqual(set(self.parent.findChildren(QWidget)), children)
        # Restore for cleanup (the retained QObject still belongs to parent).
        from controllers.history_pdf_controller import HistoryPDFController
        self.parent.history_pdf_controller = self.parent.findChild(HistoryPDFController)

    def test_worker_uses_shared_source_and_qt_stays_responsive(self):
        from PyQt5.QtCore import QTimer
        entered, release, threads, ticks = Event(), Event(), [], []
        self.releases.append(release)
        def hold():
            threads.append(get_ident())
            entered.set()
            release.wait(4)
        self.f.hook = hold
        view = self.view(show=False)
        view.show()
        self.wait(entered.is_set)
        QTimer.singleShot(0, lambda: ticks.append(get_ident()))
        self.wait(lambda: bool(ticks))
        self.assertEqual(ticks, [get_ident()])
        self.assertNotEqual(threads, [get_ident()])
        release.set()
        self.wait(lambda: view._load_status == "ready")
        self.parent.get_authenticated_user_id.assert_not_called()

    def test_missing_sensor_values_render_as_dash_and_allow_partial_pdf(self):
        self.f.responses = {None: page([measurement(readings={"ph": 0})])}
        view = self.view()
        self.assertEqual(view.table.item(0, 0).text(), "0")
        self.assertEqual(view.table.item(0, 1).text(), "—")
        self.assertTrue(view.pdf_button.isEnabled())
        self.assertTrue(view._api_history_timer.isActive())

    def test_failed_read_recovers_automatically_without_refresh_click(self):
        self.f.hook = Mock(side_effect=APIError("unavailable"))
        view = self.view()
        self.assertEqual(view._load_status, "error")
        self.assertIn("automáticamente", view.empty_table_state.message_label.text())
        self.assertTrue(view._api_history_timer.isActive())
        self.f.hook = None
        view._api_history_timer.timeout.emit()
        self.wait(lambda: view._load_status == "ready")

    def test_hide_cancels_further_pages_and_polling(self):
        entered, release = Event(), Event()
        self.releases.append(release)
        self.f.responses = {None: page([measurement()], True, "next")}
        self.f.hook = lambda: (entered.set(), release.wait(4))
        view = self.view(show=False)
        view.show()
        self.wait(entered.is_set)
        view.hide()
        release.set()
        self.wait(lambda: not view._reader.running)
        self.assertEqual(len(self.f.calls), 1)
        self.assertEqual(view.all_data, [])
        self.assertFalse(view._api_history_timer.isActive())

    def test_session_change_during_read_discards_old_rows(self):
        self.f.hook = self.f.session.invalidate
        view = self.view()
        self.assertEqual(view.all_data, [])
        self.assertFalse(view.pdf_button.isEnabled())

    def test_pdf_selection_checks_api_context_even_if_root_token_unchanged(self):
        view = self.view()
        destination = Path(self.directory.name) / "must-not-save.pdf"
        def choose():
            self.f.session.invalidate()
            return str(destination)
        view._choose_pdf_destination = choose
        view.generate_pdf()
        self.assertFalse(destination.exists())
        self.assertFalse(self.parent.history_pdf_controller.state.busy)

    def test_automatic_read_preserves_click_time_pdf_and_same_coordinator(self):
        view = self.view()
        entered, release = Event(), Event()
        self.releases.append(release)
        snapshots = []
        def render(snapshot, cancelled):
            snapshots.append(snapshot)
            entered.set()
            release.wait(4)
            return b"%PDF-synthetic\n%%EOF\n"
        controller = self.parent.history_pdf_controller
        controller._render = render
        view._choose_pdf_destination = lambda: str(Path(self.directory.name) / "observed.pdf")
        view._present_process_pdf = Mock()
        view.generate_pdf()
        self.wait(entered.is_set)
        original = view._pdf_source
        self.f.responses = {None: page([measurement(readings={"ph": 9})])}
        view._api_history_timer.timeout.emit()
        self.wait(lambda: not view._reader.running)
        self.assertEqual(view._history_snapshot["rows"][0][0], 9)
        self.assertIs(view._pdf_source, original)
        self.assertIs(view._pdf_process, controller)
        release.set()
        self.wait(lambda: not controller.state.busy)
        self.assertTrue(controller.last_result.saved)
        self.assertEqual(snapshots[0]["rows"][0][0], 0)

    def test_hidden_page_does_not_restart_poll(self):
        view = self.view()
        count = len(self.f.calls)
        view.hide()
        view._api_history_timer.timeout.emit()
        self.assertEqual(len(self.f.calls), count)

    def test_automatic_refresh_keeps_table_page_without_clearing_live_rows(self):
        self.f.responses = {None: page([measurement(i) for i in range(1, 32)])}
        view = self.view()
        view.next_page()
        original = view.all_data
        view._api_history_timer.timeout.emit()
        self.assertIs(view.all_data, original)
        self.wait(lambda: not view._reader.running)
        self.assertEqual(view.current_page, 1)

    def test_filter_switch_does_not_deliver_cancelled_page(self):
        entered, release = Event(), Event()
        self.releases.append(release)
        self.f.hook = lambda: (entered.set(), release.wait(4))
        view = self.view(show=False)
        view.show()
        self.wait(entered.is_set)
        view.filter_combo.setCurrentText("Todo")
        self.f.hook = None
        release.set()
        self.wait(lambda: not view._reader.running and view._load_status == "ready")
        self.assertEqual(view._history_snapshot["filter"], "Todo")

    def test_changed_api_identity_before_admission_does_not_save_old_pdf(self):
        view = self.view()
        entered, release = Event(), Event()
        self.releases.append(release)
        controller = self.parent.history_pdf_controller
        controller._render = lambda *_: (entered.set(), release.wait(4), b"%PDF-synthetic\n%%EOF\n")[-1]
        destination = Path(self.directory.name) / "old-user.pdf"
        view._choose_pdf_destination = lambda: str(destination)
        view.generate_pdf()
        self.wait(entered.is_set)
        self.f.session.invalidate()
        self.f.login()
        release.set()
        self.wait(lambda: not controller.state.busy)
        self.assertFalse(destination.exists())


class APIHistoryMissingGraphTests(unittest.TestCase):
    def test_none_is_gap_not_zero_or_nan_caption_in_shared_renderer(self):
        from types import SimpleNamespace
        from matplotlib.figure import Figure
        from views.history_charts import draw_history_graphs
        from views.history_pdf_export import serialize_history_pdf
        from views.history_pdf_renderer import render_pdf
        for name, values, labels in (("Todo", (Decimal("0"), None, 20, None, None, 65), ()),
                                     ("Mes anterior", ((None,) * 6, (0, None, 20, None, None, 65)), ("A", "B"))):
            with self.subTest(name=name):
                fig = Figure()
                ax = fig.subplots(1, 3)
                owner = SimpleNamespace(ax1=ax[0], ax1_orp=ax[0].twinx(), ax2=ax[1], ax3=ax[2],
                                        _set_dual_axis_legend=lambda: None)
                draw_history_graphs(owner, name, values, labels)
                self.assertFalse(any("nan" in item.get_text().lower() for a in fig.axes for item in a.texts))
                if name != "Todo":
                    self.assertTrue(math.isnan(owner.ax1.lines[0].get_ydata()[0]))
                    self.assertEqual(owner.ax1.lines[0].get_ydata()[1], 0)
                    self.assertEqual(tuple(owner.ax1.get_xlim()), (-0.5, 1.5))
                    self.assertEqual([tick.get_text() for tick in owner.ax1.get_xticklabels()], ["A", "B"])
                snapshot = {"filter": name, "values": values, "labels": labels, "rows": (), "year": 2026}
                encoded = serialize_history_pdf(snapshot, Event())
                self.assertEqual(json.loads(encoded)["values"], list(values) if name == "Todo" else [list(row) for row in values])
                result = render_pdf(json.loads(encoded))
                self.assertTrue(result.startswith(b"%PDF-"))
                fig.clear()
