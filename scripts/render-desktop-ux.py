"""Render deterministic offscreen previews for manual Desktop UX review."""

import os
import sys
import json
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("HYDROBOX_MODE", "development")
os.environ.setdefault("HYDROBOX_CAMERA_ENABLED", "0")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PyQt5.QtCore import QCoreApplication, QEvent, QSize, QTimer
from PyQt5.QtWidgets import QApplication, QDialog, QHBoxLayout, QMessageBox, QWidget

from views.actuator_info_dialog import ActuatorInfoDialog
from views.actuator_management_dialog import ActuatorManagementDialog
from views.automation_view import AutomationDialog, AutomationView
import views.crop_management_view as crop_module
import views.history_view as history_module
import views.sensor_info_dialog as sensor_dialog_module
import views.user_management_view as users_module
from views.crop_management_view import CropManagementView
from views.history_view import HistoryView
from views.sensor_info_dialog import SensorInfoDialog
from views.theme import apply_application_theme
from views.ui_components import EmptyStateCard, HydroBoxMessageDialog
from views.user_management_view import RegistrationDialog, UserManagementView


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


class UserPreviewRepository:
    def list_users(self, active_only=True):
        return [
            {
                "id": 1,
                "first_name": "María",
                "paternal_last_name": "López",
                "maternal_last_name": "Santos",
                "email": "maria@example.invalid",
                "phone": "0000000000",
                "role_key": "administrator",
                "status_key": "active",
            },
            {
                "id": 2,
                "first_name": "Alex",
                "paternal_last_name": "García",
                "maternal_last_name": "Ruiz",
                "email": "alex@example.invalid",
                "phone": "0000000000",
                "role_key": "operator",
                "status_key": "active",
            },
        ]


def save_widget(widget, output_path, width, height):
    widget.resize(width, height)
    widget.show()
    QApplication.processEvents()
    if not widget.grab().save(str(output_path)):
        raise RuntimeError(f"No se pudo guardar {output_path}")
    for timer in widget.findChildren(QTimer):
        timer.stop()
    widget.close()


def dispose_previews(app):
    """Destroy native widgets while QApplication still owns Qt/style resources.

    close() only hides previews; Python cycles (for example a title bar and its
    parent) can keep them alive until after a locally held application dies.
    Never leave that ordering to interpreter finalization.
    """
    for widget in list(app.topLevelWidgets()):
        for timer in widget.findChildren(QTimer):
            timer.stop()
        widget.close()
        widget.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    app.processEvents()
    if app.topLevelWidgets():
        raise RuntimeError("Los previews Qt no se cerraron completamente.")


def main():
    app = QApplication.instance() or QApplication([])
    try:
        return render_previews(app)
    finally:
        dispose_previews(app)


def render_previews(app):
    output_dir = Path(sys.argv[1] if len(sys.argv) > 1 else ".ux-preview")
    mode = sys.argv[2] if len(sys.argv) > 2 else "all"
    output_dir.mkdir(parents=True, exist_ok=True)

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

    if mode in ("all", "dialogs"):
        actuator = {
            "actuator_key": "fan",
            "name": "Ventilador",
            "actuator_type": "fan",
            "safe_state": 0,
            "desired_state": 1,
            "reported_state": None,
            "availability_key": "unknown",
        }
        sensor = {
            "key": "ph",
            "name": "pH",
            "unit": "pH",
            "description": "Acidez de la solución nutritiva",
            "active": True,
        }
        nutrient = {
            "nutrient_key": "flora_grow",
            "name": "Flora Grow",
        }
        with patch(
            "views.actuator_info_dialog.ActuatorRepository.get_by_key",
            return_value=actuator,
        ):
            actuator_dialog = ActuatorInfoDialog(None, "fan")
        save_widget(
            actuator_dialog,
            output_dir / "actuator-info-dialog.png",
            620,
            840,
        )

        with patch.object(sensor_dialog_module, "get_sensor_info", return_value=sensor):
            sensor_dialog = SensorInfoDialog(None, "ph")
        save_widget(
            sensor_dialog,
            output_dir / "sensor-info-dialog.png",
            620,
            680,
        )

        with patch(
            "views.actuator_management_dialog.DosingService.get_nutrient_for_actuator",
            return_value=nutrient,
        ):
            dose_dialog = ActuatorManagementDialog(None, "flora_grow_pump")
        save_widget(
            dose_dialog,
            output_dir / "dose-dialog.png",
            500,
            320,
        )

        registration_dialog = RegistrationDialog()
        save_widget(
            registration_dialog,
            output_dir / "registration-dialog.png",
            660,
            800,
        )

        alert = HydroBoxMessageDialog(
            None,
            "Sin datos para mostrar",
            "HydroBox mostrará la información cuando existan registros disponibles.",
            icon=QMessageBox.Information,
        )
        save_widget(alert, output_dir / "alert-dialog.png", 460, 260)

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

    if mode in ("all", "history"):
        empty_sources = {
            "get_all_measurements": [],
            "get_measurements_by_month": [],
            "get_measurements_by_quarter": [],
            "get_measurements_by_semester": [],
            "get_measurements_by_year": [],
        }
        with patch.multiple(history_module, **{
            name: (lambda value=value: value)
            for name, value in empty_sources.items()
        }):
            history = HistoryView(None)
        history.toggle_content_frame(
            history.content_frames["Datos con tabla"],
            history.arrow_buttons["Datos con tabla"],
            "Datos con tabla",
        )
        save_widget(history, output_dir / "history-empty.png", 1400, 850)

        rows = [
            (6.2 + index / 10, 320 + index * 3, 22 + index / 5,
             70 - index, 24 + index / 6, 65 + index,
             f"2026-09-{index + 1:02d} 09:00")
            for index in range(8)
        ]
        averages = [
            (6.2, 320.0, 22.0, 70.0, 24.0, 65.0),
            (6.4, 324.0, 22.4, 68.0, 24.3, 66.0),
            (6.5, 329.0, 22.6, 67.0, 24.5, 67.0),
            (6.3, 326.0, 22.3, 69.0, 24.2, 66.0),
        ]
        with (
            patch.object(history_module, "get_measurements_by_month", return_value=rows),
            patch.object(history_module, "get_weekly_averages", return_value=averages),
            patch.object(
                history_module,
                "get_date_ranges",
                return_value=["Sem 1", "Sem 2", "Sem 3", "Sem 4"],
            ),
        ):
            history = HistoryView(None)
        history.toggle_content_frame(
            history.content_frames["Datos con gráficas"],
            history.arrow_buttons["Datos con gráficas"],
            "Datos con gráficas",
        )
        save_widget(history, output_dir / "history-data.png", 1400, 1000)

    if mode in ("all", "crops"):
        crops = [
            {"id": 1, "name": "Lechuga", "selected": 1},
            {"id": 2, "name": "Albahaca", "selected": 0},
        ]
        sensors = [
            {"name": "pH", "min": 5.812345, "max": 6.456789, "unit": "pH"},
            {"name": "Temperatura del agua", "min": 18.0, "max": 24.9999, "unit": "°C"},
        ]
        with (
            patch.object(crop_module, "get_crops", return_value=crops),
            patch.object(crop_module, "get_sensors_data", return_value=sensors),
        ):
            crops_view = CropManagementView(None)
        crops_view.toggle_details(1)
        save_widget(crops_view, output_dir / "crop-management.png", 1400, 850)

        with patch.object(QDialog, "exec_", return_value=QDialog.Rejected):
            crops_view.show_crop_selection_dialog()
        save_widget(
            crops_view.dialog,
            output_dir / "crop-selection-dialog.png",
            400,
            500,
        )

    if mode in ("all", "users"):
        with patch.object(users_module, "USER_REPOSITORY", UserPreviewRepository()):
            users_view = UserManagementView(None)
        save_widget(users_view, output_dir / "user-management.png", 1400, 850)

    if mode in ("all", "responsive"):
        profiles = (
            {
                "name": "1366x768-100",
                "physical": [1366, 768],
                "scale_percent": 100,
                "logical": [1366, 768],
            },
            {
                "name": "1920x1080-125",
                "physical": [1920, 1080],
                "scale_percent": 125,
                "logical": [1536, 864],
            },
            {
                "name": "2560x1440-150",
                "physical": [2560, 1440],
                "scale_percent": 150,
                "logical": [1707, 960],
            },
            {
                "name": "3840x2160-200",
                "physical": [3840, 2160],
                "scale_percent": 200,
                "logical": [1920, 1080],
            },
        )
        evidence = {
            "classification": "AUTOMATED_OFFSCREEN",
            "platform": sys.platform,
            "qt_platform": os.environ.get("QT_QPA_PLATFORM", ""),
            "profiles": [],
        }
        actuator = {
            "actuator_key": "fan",
            "name": "Ventilador",
            "actuator_type": "fan",
            "safe_state": 0,
            "desired_state": 1,
            "reported_state": None,
            "availability_key": "unknown",
        }
        for profile in profiles:
            logical = QSize(*profile["logical"])
            with (
                patch(
                    "views.actuator_info_dialog.available_screen_size",
                    return_value=logical,
                ),
                patch(
                    "views.actuator_info_dialog.ActuatorRepository.get_by_key",
                    return_value=actuator,
                ),
            ):
                dialog = ActuatorInfoDialog(None, "fan")
                save_widget(
                    dialog,
                    output_dir / f"actuator-dialog-{profile['name']}.png",
                    dialog.width(),
                    dialog.height(),
                )

            with patch(
                "views.user_management_view.available_screen_size",
                return_value=logical,
            ):
                dialog = RegistrationDialog()
                save_widget(
                    dialog,
                    output_dir / f"registration-dialog-{profile['name']}.png",
                    dialog.width(),
                    dialog.height(),
                )

            evidence["profiles"].append(
                {
                    **profile,
                    "summary_check": "tests.test_responsive_hidpi",
                    "artifacts": [
                        f"actuator-dialog-{profile['name']}.png",
                        f"registration-dialog-{profile['name']}.png",
                    ],
                }
            )
        (output_dir / "responsive-matrix.json").write_text(
            json.dumps(evidence, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    print(output_dir.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
