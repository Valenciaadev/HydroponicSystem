import os
import unittest
from unittest.mock import patch


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import QSize, Qt
from PyQt5.QtWidgets import QApplication, QLabel

from views.display import (
    configure_high_dpi,
    responsive_form_columns,
    responsive_form_dialog_size,
)
from views.summary_view import SummaryView


class ResponsiveHidpiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_high_dpi_configuration_is_applied_before_application_creation(self):
        with (
            patch("views.display.QApplication.instance", return_value=None),
            patch("views.display.QApplication.setAttribute") as set_attribute,
            patch(
                "views.display.QGuiApplication.setHighDpiScaleFactorRoundingPolicy"
            ) as set_policy,
        ):
            self.assertTrue(configure_high_dpi())

        set_attribute.assert_any_call(Qt.AA_EnableHighDpiScaling, True)
        set_attribute.assert_any_call(Qt.AA_UseHighDpiPixmaps, True)
        set_policy.assert_called_once_with(
            Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
        )

    def test_form_layout_uses_logical_pixels_across_resolution_scale_matrix(self):
        # Physical resolution / scale -> logical viewport.
        profiles = {
            "1366x768@100": QSize(1366, 768),
            "1366x768@150": QSize(911, 512),
            "1366x768@200": QSize(683, 384),
            "1920x1080@100": QSize(1920, 1080),
            "2560x1440@150": QSize(1707, 960),
            "3840x2160@200": QSize(1920, 1080),
        }
        for name, viewport in profiles.items():
            with self.subTest(profile=name):
                columns = responsive_form_columns(7, viewport)
                size = responsive_form_dialog_size(7, columns, viewport)
                self.assertLessEqual(size.width(), viewport.width() - 48)
                self.assertLessEqual(size.height(), viewport.height() - 48)
                self.assertGreaterEqual(columns, 1)

    def test_summary_reflows_cards_and_panels_without_fixed_wide_canvas(self):
        cases = (
            (QSize(683, 384), 1, [0, 0, 0, 0, 0, 0]),
            (QSize(1208, 800), 3, [0, 1, 2, 0, 1, 2]),
            (QSize(1920, 1080), 6, [0, 1, 2, 3, 4, 5]),
        )
        for screen_size, expected_columns, expected_positions in cases:
            with (
                self.subTest(width=screen_size.width()),
                patch(
                    "views.summary_view.available_screen_size",
                    return_value=screen_size,
                ),
                patch(
                    "views.summary_view.create_bar_graph",
                    side_effect=lambda: QLabel("vacío"),
                ),
                patch(
                    "views.summary_view.create_line_graph",
                    side_effect=lambda: QLabel("vacío"),
                ),
                patch("views.summary_view.get_crops", return_value=[]),
            ):
                view = SummaryView(None)
            view.freshness_timer.stop()
            positions = [
                view.top_cards_layout.getItemPosition(index)
                for index in range(view.top_cards_layout.count())
            ]
            self.assertEqual(view.responsive_card_columns, expected_columns)
            self.assertEqual(
                [position[1] for position in positions],
                expected_positions,
            )
            if expected_columns == 1:
                dashboard_positions = [
                    view.dashboard_layout.getItemPosition(index)
                    for index in range(view.dashboard_layout.count())
                ]
                self.assertTrue(
                    all(position[1] == 0 for position in dashboard_positions)
                )
            view.deleteLater()


if __name__ == "__main__":
    unittest.main()
