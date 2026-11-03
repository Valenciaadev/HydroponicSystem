"""Real plots must fit the dashboard; History must not overlap its controls."""
import unittest
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import patch

from matplotlib import rc_context
from PyQt5.QtCore import QRect, QSize
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QLabel, QScrollArea

from tests.test_visual_review import build_home, wait_for_home_reads
from views.theme import apply_application_theme


AVERAGES = dict(ph=6.12, orp=350.43, water_temperature=20.82, water_level=17.28,
                air_temperature=22.16, air_humidity=63.25)
RECENT = [dict(AVERAGES, captured_at=datetime(2026, 10, 26, 12)-timedelta(minutes=i)) for i in range(10)]


class DashboardHistoryLayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def assert_dashboard_fits(self, home):
        view = home.summary_widget
        self.assertIs(home.stacked_layout.widget(0), view)
        self.assertEqual(view.findChildren(QScrollArea), [])
        self.assertLessEqual(home.height(), 864)
        self.assertTrue(home.rect().contains(QRect(view.mapTo(home, view.rect().topLeft()), view.size())))
        for widget in (*view._graph_panels, view.camera_frame, *view.cards.values(), *view.gauge_cards.values()):
            self.assertTrue(view.rect().contains(QRect(widget.mapTo(view, widget.rect().topLeft()), widget.size())))

    def test_full_hd_125_dashboard_keeps_real_charts_and_api_replacements_inside_window(self):
        telemetry = SimpleNamespace(
            averages=tuple(SimpleNamespace(sensor_key=key, value=value) for key, value in AVERAGES.items()),
            recent=tuple(SimpleNamespace(captured_at=row['captured_at'].isoformat()+'Z',
                         readings=tuple(SimpleNamespace(sensor_key=key, value=row[key]) for key in AVERAGES))
                         for row in RECENT))
        for font in (100, 120):
            with self.subTest(font=font), patch('views.theme.ui_preferences',
                    return_value=dict(palette='grafito', font_percent=font, contrast=False)):
                apply_application_theme(self.app)
                with build_home(QSize(1536, 864), charts=(AVERAGES, RECENT)) as home:
                    QTest.qWait(30)
                    self.assert_dashboard_fits(home)
                    home.summary_widget._set_api_graphs(None, failed=True)
                    home.summary_widget._set_api_graphs(telemetry)
                    QTest.qWait(30)
                    self.assert_dashboard_fits(home)

    def test_history_titles_dates_and_pagination_do_not_overlap(self):
        with build_home(QSize(1536, 864)) as home:
            home.change_view(3)
            wait_for_home_reads(home)
            view = home.history_widget
            name = 'Datos con gráficas'
            view.toggle_content_frame(view.content_frames[name], view.arrow_buttons[name], name)
            view._ensure_history_canvases()
            with rc_context(view._history_chart_style()):
                view._prepare_history_graphs(dict(filter='Mes anterior', values=[list(AVERAGES.values())]*4,
                                    labels=['Sep 28 – Oct 05', 'Oct 05 – Oct 12', 'Oct 12 – Oct 19', 'Oct 19 – Oct 26']))
            view.graphics_empty_state.hide()
            view.graphics_container.show()
            QTest.qWait(30)
            previous_bottom = 0
            for canvas in (view.canvas1, view.canvas2, view.canvas3):
                self.assertGreaterEqual(canvas.y(), previous_bottom)
                previous_bottom = canvas.y()+canvas.height()
                self.assertLessEqual(previous_bottom, view.graphics_container.height())
                canvas.draw()
                renderer = canvas.get_renderer()
                for text in (canvas.figure.axes[0].title, *canvas.figure.axes[0].get_xticklabels()):
                    box = text.get_window_extent(renderer)
                    self.assertGreaterEqual(box.y0, 0)
                    self.assertLessEqual(box.y1, canvas.figure.bbox.height)
            name = 'Datos con tabla'
            view.toggle_content_frame(view.content_frames[name], view.arrow_buttons[name], name)
            view.all_data = [tuple(AVERAGES.values())+('2026-10-26 12:00:00',)]*35
            view.current_page = 0
            view.show_page()
            QTest.qWait(20)
            self.assertFalse(view.previous_button.isVisible())
            self.assertEqual(view.table.rowCount(), 15)
            view.next_button.click()
            QTest.qWait(20)
            self.assertEqual(view.current_page, 1)
            for button in (view.previous_button, view.next_button):
                top = button.mapTo(view.record_frame, button.rect().topLeft()).y()
                self.assertGreater(top, view.table.geometry().bottom())
                self.assertLessEqual(top+button.height(), view.record_frame.height())
            view.next_button.click()
            self.assertEqual(view.table.rowCount(), 5)
            self.assertFalse(view.next_button.isVisible())
            view.previous_button.click()
            self.assertEqual(view.current_page, 1)
            self.assertFalse(any(label.text() == 'Registro de datos' for label in view.findChildren(QLabel)))
