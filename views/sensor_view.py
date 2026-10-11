import logging

from PyQt5.QtCore import QTimer, Qt
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from models.database import get_sensors_catalog
from config.logging_config import get_logger, log_event
from models.repositories.measurement_repository import MeasurementRepository
from services.operational_status import OperationalStatusService
from views.sensor_info_dialog import SensorInfoDialog
from views.operational_status import OperationalStatusBanner, OperationalStatusLabel
from views.display import sharp_pixmap
from views.background import BackgroundCall
from views.ui_components import EmptyStateCard, exec_message_box

LOGGER = get_logger(__name__)


SENSOR_ICONS = {
    "ph": "assets/img/ph.png",
    "water_temperature": "assets/img/water_temperature.png",
    "orp": "assets/img/orp.png",
    "water_level": "assets/img/water_level.png",
    "air_temperature": "assets/img/air_temperature.png",
    "air_humidity": "assets/img/humidity.png",
}


class SensorView(QWidget):
    def __init__(
        self,
        parent_app,
        embed=False,
        measurement_repository=None,
        status_service=None,
    ):
        super().__init__(parent_app)
        self.parent_app = parent_app
        self.sensor_list_layout = None
        self.measurement_repository = measurement_repository or MeasurementRepository()
        self.status_service = status_service or OperationalStatusService()
        self._sensor_widgets = {}
        self._sensor_units = {}
        self._status_reader = BackgroundCall(self)
        self._build_ui()
        self.populate_sensors()
        self._freshness_timer = QTimer(self)
        self._freshness_timer.setInterval(5000)
        self._freshness_timer.timeout.connect(self.refresh_freshness_async)
        self._freshness_timer.start()
        self.refresh_freshness()

    def _build_ui(self):
        self.setStyleSheet("""
            QLabel#Title {
                font-size: 28px;
                font-weight: bold;
                color: white;
                margin-left: 3px;
            }
            QLabel#Subtitle {
                font-size: 16px;
                font-weight: bold;
                color: white;
            }
            QPushButton {
                padding: 8px 16px;
                border-radius: 20px;
                background-color: #7FD1B9;
                color: black;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #6fc9a9;
            }
        """)

        main_layout = QVBoxLayout(self)

        sensors_frame = QFrame()
        sensors_frame.setStyleSheet(
            "background-color: #28243C; border-radius: 15px;"
        )
        sensors_layout = QVBoxLayout(sensors_frame)
        sensors_layout.setContentsMargins(20, 20, 20, 20)

        icon_label = QLabel()
        icon_pixmap = QPixmap("assets/icons/sensors-white.svg")
        if not icon_pixmap.isNull():
            icon_label.setPixmap(
                sharp_pixmap("assets/icons/sensors-white.svg", 28, self)
            )
        icon_label.setContentsMargins(10, 0, 0, 0)
        icon_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Minimum)
        icon_label.setAlignment(Qt.AlignCenter)

        title_label = QLabel("Sensores")
        title_label.setObjectName("Title")

        top_layout = QHBoxLayout()
        top_layout.addWidget(icon_label)
        top_layout.addWidget(title_label, alignment=Qt.AlignVCenter)
        top_layout.addStretch()
        sensors_layout.addLayout(top_layout)
        self.telemetry_status_banner = OperationalStatusBanner(
            "Actualización de mediciones"
        )
        sensors_layout.addWidget(self.telemetry_status_banner)
        sensors_layout.addSpacing(12)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setStyleSheet("""
            QScrollArea {
                border: none;
            }
            QScrollBar:vertical {
                width: 12px;
                background: #252535;
            }
            QScrollBar::handle:vertical {
                background: #4a4a5a;
                min-height: 20px;
                border-radius: 6px;
            }
        """)

        scroll_content = QWidget()
        scroll_content.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        self.sensor_list_layout = QVBoxLayout(scroll_content)
        self.sensor_list_layout.setContentsMargins(10, 10, 10, 10)
        self.sensor_list_layout.setSpacing(10)
        scroll_area.setWidget(scroll_content)

        sensors_layout.addWidget(scroll_area)
        main_layout.addWidget(sensors_frame)

    def populate_sensors(self):
        # Discard stale metadata on failure and avoid duplicated cards on retry.
        while self.sensor_list_layout.count():
            widget = self.sensor_list_layout.takeAt(0).widget()
            if widget is not None:
                widget.hide()
                widget.deleteLater()
        self._sensor_widgets.clear()
        self._sensor_units.clear()
        try:
            sensors = get_sensors_catalog(strict=True)
        except Exception as error:
            log_event(LOGGER, logging.ERROR, "desktop.sensor.catalog.failed",
                      component="sensor_view", operation="catalog",
                      exception_type=type(error).__name__, outcome="failed")
            self.sensor_list_layout.addWidget(EmptyStateCard(
                "No se pudo cargar el catálogo",
                "Vuelve a abrir la aplicación para reintentar.",
            ))
            return
        if not sensors:
            self.sensor_list_layout.addWidget(EmptyStateCard(
                "No hay sensores disponibles", "El catálogo no contiene sensores.",
            ))
            return

        for sensor in sensors:
            self._add_sensor_card(
                sensor_key=sensor["key"],
                name=sensor["name"],
                unit=sensor.get("unit") or "",
            )

    def _add_sensor_card(self, sensor_key, name, unit=""):
        outer_frame = QFrame()
        outer_frame.setFixedHeight(90)
        outer_frame.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #60D4B8, stop:1 #1E2233);
                border-radius: 35px;
                padding: 2px;
            }
        """)

        sensor_frame = QFrame()
        sensor_frame.setStyleSheet(
            "background-color: #1f2232; border-radius: 35px;"
        )
        sensor_frame.setFixedHeight(86)
        sensor_layout = QHBoxLayout(sensor_frame)
        sensor_layout.setContentsMargins(20, 10, 20, 10)

        icon_path = SENSOR_ICONS.get(sensor_key, "assets/img/logo.png")
        icon_label = QLabel()
        icon_pixmap = QPixmap(icon_path)
        if not icon_pixmap.isNull():
            icon_label.setPixmap(
                sharp_pixmap(icon_path, 32, self)
            )
        icon_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Minimum)
        icon_label.setAlignment(Qt.AlignCenter)

        name_label = QLabel(name)
        name_label.setStyleSheet(
            "color: white; font-weight: bold; font-size: 16px;"
        )
        status_layout = QVBoxLayout()
        status_layout.setContentsMargins(0, 0, 0, 0)
        status_layout.setSpacing(4)
        reading_label = OperationalStatusLabel()
        freshness_label = OperationalStatusLabel("Lectura: ")
        status_layout.addWidget(name_label)
        status_layout.addWidget(reading_label)
        status_layout.addWidget(freshness_label)

        features_button = QPushButton("Características")
        features_button.setStyleSheet("""
            QPushButton {
                background-color: #0D2B23;
                color: white;
                font-weight: bold;
                border-radius: 14px;
                padding: 6px 14px;
                border: 1px solid #10B981;
            }
            QPushButton:hover {
                background-color: #218463;
            }
        """)
        features_button.clicked.connect(
            lambda _, sensor_key=sensor_key: self.show_sensor_info(sensor_key)
        )

        sensor_layout.addWidget(icon_label)
        sensor_layout.addLayout(status_layout, 1)
        sensor_layout.addStretch()
        sensor_layout.addWidget(features_button)

        outer_layout = QVBoxLayout(outer_frame)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.addWidget(sensor_frame)
        self.sensor_list_layout.addWidget(outer_frame)
        self._sensor_units[sensor_key] = unit
        self._sensor_widgets[sensor_key] = {
            "reading": reading_label,
            "freshness": freshness_label,
        }

    def refresh_freshness_async(self):
        self._status_reader.start(self.measurement_repository.get_latest_readings,
                                  self._apply_readings, self._readings_unavailable)

    def _readings_unavailable(self, error):
        status = self.status_service.freshness(None)
        self.telemetry_status_banner.set_status(type(status)(status.key, "Mediciones no disponibles", "No fue posible actualizar las mediciones.", status.tone))

    def refresh_freshness(self):
        try:
            readings = self.measurement_repository.get_latest_readings()
        except Exception as error:
            status = self.status_service.freshness(None)
            status = type(status)(
                status.key,
                "Telemetría no disponible",
                f"No fue posible consultar Core: {type(error).__name__}.",
                status.tone,
            )
            self.telemetry_status_banner.set_status(status)
            return

        self._apply_readings(readings)

    def _apply_readings(self, readings):
        statuses = []
        for sensor_key, widgets in self._sensor_widgets.items():
            reading = readings.get(sensor_key)
            status = self.status_service.telemetry(reading)
            statuses.append(status)
            widgets["freshness"].set_status(status)
            if reading is None:
                value_text = "Sin lectura"
            else:
                value = reading.get("value")
                unit = self._sensor_units.get(sensor_key, "")
                try:
                    value_text = f"{float(value):.2f}".rstrip("0").rstrip(".")
                except (TypeError, ValueError):
                    value_text = "Lectura inválida"
                if unit and value_text != "Lectura inválida":
                    value_text = f"{value_text} {unit}"
            widgets["reading"].set_status(
                type(status)(
                    status.key,
                    value_text,
                    status.detail,
                    status.tone,
                    status.observed_at,
                    status.age_seconds,
                )
            )

        if not statuses or all(item.key == "unknown" for item in statuses):
            aggregate = self.status_service.freshness(None, subject="telemetría")
        elif any(item.key == "stale" for item in statuses):
            aggregate = next(item for item in statuses if item.key == "stale")
        else:
            aggregate = next(item for item in statuses if item.key == "online")
        self.telemetry_status_banner.set_status(aggregate)

    def show_sensor_info(self, sensor_key):
        self._active_dialog = None
        try:
            self._active_dialog = SensorInfoDialog(
                self,
                sensor_key,
                defer_load=True,
            )
            self._active_dialog.exec_()
        except Exception as error:
            log_event(LOGGER, logging.ERROR, "desktop.sensor.dialog.failed",
                      component="sensor_view", operation="open_info",
                      exception_type=type(error).__name__, outcome="failed")
            exec_message_box(
                self,
                "No fue posible abrir la ventana",
                "No fue posible abrir las características del sensor. Vuelve a intentarlo.",
                icon=QMessageBox.Critical,
            )
        finally:
            if self._active_dialog is not None:
                self._active_dialog.deleteLater()
            self._active_dialog = None
