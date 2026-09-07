import os
import unittest
from unittest.mock import Mock, patch


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("HYDROBOX_MODE", "development")
os.environ.setdefault("HYDROBOX_CAMERA_ENABLED", "0")

from PyQt5.QtWidgets import QApplication, QLabel

from views.history_view import HistoryView
from views.summary_view import SummaryView
from views.ui_components import EmptyStateCard


class DesktopEmptyStateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_summary_wraps_both_missing_charts_in_visible_cards(self):
        with (
            patch(
                "views.summary_view.create_bar_graph",
                return_value=QLabel("Sin datos para mostrar"),
            ),
            patch(
                "views.summary_view.create_line_graph",
                return_value=QLabel("Sin datos para mostrar"),
            ),
            patch("views.summary_view.get_crops", return_value=[]),
            patch.object(
                SummaryView,
                "create_circular_gauge",
                side_effect=lambda title: QLabel(title),
            ),
        ):
            summary = SummaryView(None, embed=True)
        self.addCleanup(summary.deleteLater)

        cards = summary.findChildren(EmptyStateCard)
        self.assertEqual(len(cards), 2)
        self.assertEqual(
            {card.title_label.text() for card in cards},
            {"Promedio de mediciones", "Mediciones recientes"},
        )
        self.assertTrue(
            all("Sin datos para mostrar" in card.message_label.text() for card in cards)
        )

    def test_empty_history_updates_charts_without_warning_modal(self):
        fake = Mock()
        fake.ax1 = Mock()
        fake.ax2 = Mock()
        fake.ax3 = Mock()
        fake.canvas1 = Mock()
        fake.canvas2 = Mock()
        fake.canvas3 = Mock()
        fake.graphics_container = Mock()
        fake.graphics_empty_state = Mock()
        fake.graphics_empty_state.message_label = Mock()

        with patch("views.history_view.QMessageBox.warning") as warning:
            HistoryView.show_error_message(fake, "No hay datos disponibles")

        warning.assert_not_called()
        fake.graphics_container.hide.assert_called_once_with()
        fake.graphics_empty_state.show.assert_called_once_with()
        fake.canvas1.draw.assert_called_once_with()
        fake.canvas2.draw.assert_called_once_with()
        fake.canvas3.draw.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
