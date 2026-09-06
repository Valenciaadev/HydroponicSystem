"""Render deterministic offscreen previews for manual Desktop UX review."""

import os
import sys
from datetime import datetime, timedelta
from pathlib import Path


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("HYDROBOX_MODE", "development")
os.environ.setdefault("HYDROBOX_CAMERA_ENABLED", "0")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PyQt5.QtWidgets import QApplication, QHBoxLayout, QWidget

from views.automation_view import AutomationDialog, AutomationView
from views.theme import apply_application_theme
from views.ui_components import EmptyStateCard


ACTUATORS = [
    {"name": "Ventilador", "actuator_key": "fan", "actuator_type": "fan"},
    {
        "name": "Bomba de agua",
        "actuator_key": "water_pump",
        "actuator_type": "water_pump",
    },
    {
        "name": "Bomba Flora Grow",
        "actuator_key": "flora_grow_pump",
        "actuator_type": "dosing_pump",
    },
]

NUTRIENTS = [
    {
        "name": "Flora Grow",
        "nutrient_key": "flora_grow",
        "actuator_key": "flora_grow_pump",
    }
]


class Catalog:
    def __init__(self, values):
        self.values = values

    def list_actuators(self, active_only=True):
        return self.values

    def list_nutrients(self, active_only=True):
        return self.values


class AutomationPreviewService:
    def list_automations(self):
        return [
            {
                "rule_uuid": "00000000-0000-4000-8000-000000000001",
                "name": "Ventilación de la mañana",
                "action_key": "run_for",
                "actuator_key": "fan",
                "actuator_name": "Ventilador",
                "duration_seconds": 600,
                "nutrient_key": None,
                "nutrient_name": None,
                "target_state": None,
                "amount_ml": None,
                "schedule_type": "daily",
                "time_of_day": timedelta(hours=8),
                "once_at_utc": None,
                "timezone_name": "America/Mexico_City",
                "weekdays": [],
                "next_run_at": datetime(2026, 9, 7, 14, 0),
                "misfire_grace_seconds": 300,
                "is_enabled": True,
            },
            {
                "rule_uuid": "00000000-0000-4000-8000-000000000002",
                "name": "Dosis Flora Grow",
                "action_key": "nutrient_dose",
                "actuator_key": "flora_grow_pump",
                "actuator_name": "Bomba Flora Grow",
                "duration_seconds": None,
                "nutrient_key": "flora_grow",
                "nutrient_name": "Flora Grow",
                "target_state": None,
                "amount_ml": 2.5,
                "schedule_type": "weekdays",
                "time_of_day": timedelta(hours=9, minutes=30),
                "once_at_utc": None,
                "timezone_name": "America/Mexico_City",
                "weekdays": [1, 3, 5],
                "next_run_at": None,
                "misfire_grace_seconds": 30,
                "is_enabled": False,
            },
        ]

    def list_history(self, **_kwargs):
        return []


def save_widget(widget, output_path, width, height):
    widget.resize(width, height)
    widget.show()
    QApplication.processEvents()
    if not widget.grab().save(str(output_path)):
        raise RuntimeError(f"No se pudo guardar {output_path}")
    widget.close()


def main():
    output_dir = Path(sys.argv[1] if len(sys.argv) > 1 else ".ux-preview")
    mode = sys.argv[2] if len(sys.argv) > 2 else "all"
    output_dir.mkdir(parents=True, exist_ok=True)

    app = QApplication.instance() or QApplication([])
    apply_application_theme(app)

    if mode in ("all", "automation"):
        view = AutomationView(
            None,
            embed=True,
            service=AutomationPreviewService(),
            actuator_repository=Catalog(ACTUATORS),
            nutrient_repository=Catalog(NUTRIENTS),
        )
        save_widget(view, output_dir / "automation-view.png", 1400, 850)

        dialog = AutomationDialog(None, ACTUATORS, NUTRIENTS)
        save_widget(dialog, output_dir / "automation-dialog.png", 680, 650)

    if mode in ("all", "home"):
        home_empty = QWidget()
        layout = QHBoxLayout(home_empty)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(18)
        layout.addWidget(
            EmptyStateCard(
                "Promedio de mediciones",
                "Sin datos para mostrar. La gráfica aparecerá cuando HydroBox reciba mediciones.",
            )
        )
        layout.addWidget(
            EmptyStateCard(
                "Mediciones recientes",
                "Sin datos para mostrar. La gráfica aparecerá cuando HydroBox reciba mediciones.",
            )
        )
        save_widget(home_empty, output_dir / "home-empty.png", 1200, 360)

    print(output_dir.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
