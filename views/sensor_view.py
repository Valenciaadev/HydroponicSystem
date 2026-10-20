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
        *, defer_load=False, api_source=None,
    ):
        super().__init__(parent_app)
        self.parent_app = parent_app
        self._api_source = api_source
        self._api_catalog = None
        self.sensor_list_layout = None
        self.measurement_repository = None if api_source is not None else (measurement_repository or MeasurementRepository())
        self.status_service = status_service or OperationalStatusService()
        self._sensor_widgets = {}
        self._sensor_units = {}
        self._status_reader = BackgroundCall(self)
        self._status_reader.finished.connect(self._read_finished)
        defer_load = defer_load or api_source is not None
        self._defer_load = defer_load
        self._accept_reads = not defer_load
        self._read_generation = 0
        self._pending_read = False
        self._reload_catalog = False
        self._catalog_ready = False
        self._retry_catalog = False
        self._build_ui()
        self._freshness_timer = QTimer(self)
        self._freshness_timer.setInterval(5000)
        self._freshness_timer.timeout.connect(self.refresh_freshness_async)
        if defer_load:
            self.sensor_list_layout.addWidget(EmptyStateCard("Sensores pendientes de consulta", "El catálogo se cargará al entrar en esta vista."))
        else:
            self.populate_sensors()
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
        self.refresh_button = QPushButton("Actualizar")
        self.refresh_button.setProperty("variant", "outline")
        self.refresh_button.clicked.connect(lambda: self.refresh_sensors_async())
        top_layout.addWidget(self.refresh_button)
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
        if self._api_source is not None:
            return self.refresh_sensors_async()
        self._invalidate_delivery()
        self._clear_catalog()
        try:
            self._render_catalog(get_sensors_catalog(strict=True))
        except Exception as error:
            self._catalog_unavailable(error)

    def _clear_catalog(self):
        # Discard stale metadata on failure and avoid duplicated cards on retry.
        while self.sensor_list_layout.count():
            widget = self.sensor_list_layout.takeAt(0).widget()
            if widget is not None:
                widget.hide()
                widget.deleteLater()
        self._sensor_widgets.clear()
        self._sensor_units.clear()
        self._api_catalog = None

    def _render_catalog(self, sensors):
        self._catalog_ready = True
        self._retry_catalog = False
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

    def _catalog_unavailable(self, error):
        log_event(LOGGER, logging.ERROR, "desktop.sensor.catalog.failed",
                  component="sensor_view", operation="catalog",
                  exception_type=type(error).__name__, outcome="failed")
        self._catalog_ready = False
        self._retry_catalog = True
        self._clear_catalog()
        self.sensor_list_layout.addWidget(EmptyStateCard("No se pudo cargar el catálogo", "Se reintentará automáticamente mientras esta vista esté abierta."))
        self._clear_readings("Mediciones no disponibles", "No fue posible cargar el catálogo de sensores.")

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
        name_label.setTextFormat(Qt.PlainText)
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
        # Timer ticks do not discard useful work or accumulate overlapping reads.
        if not self._accept_reads or not self.isVisible() or self._status_reader.running:
            return False
        if self._api_source is not None:
            dialog = getattr(self, "_active_dialog", None)
            if (dialog is not None and dialog.isVisible() and not dialog._reader.running
                    and dialog._metadata_status in ("error", "idle")):
                dialog.load_sensor_data_async()
            return self.refresh_sensors_async(include_catalog=False)
        if self._retry_catalog:
            return self.refresh_sensors_async()
        if not self._sensor_widgets:
            return False
        return self.refresh_sensors_async(include_catalog=False)

    def _invalidate_delivery(self):
        self._read_generation += 1
        self._pending_read = self._reload_catalog = False
        self._status_reader.cancel_delivery()

    def _user_id(self):
        if self._api_source is not None:
            return self._api_source.context()
        getter = getattr(self.parent_app, "get_authenticated_user_id", None)
        return getter() if callable(getter) else None

    def _owns_result(self, generation, user_id):
        if not self._accept_reads or generation != self._read_generation:
            return False
        try:
            return user_id == self._user_id()
        except Exception as error:
            log_event(LOGGER, logging.ERROR, "desktop.sensor.identity.failed",
                      component="sensor_view", operation="delivery",
                      exception_type=type(error).__name__, outcome="failed")
            return False

    def refresh_sensors_async(self, *, include_catalog=True):
        self._read_generation += 1
        self._pending_read = True
        self._reload_catalog = self._reload_catalog or include_catalog or not self._catalog_ready
        self._status_reader.cancel_delivery()
        if not self._accept_reads:
            return False
        self.refresh_button.setText("Cargando…")
        self.refresh_button.setEnabled(False)
        if self._reload_catalog:
            self._catalog_ready = False
            self._clear_catalog()
            self.sensor_list_layout.addWidget(EmptyStateCard("Cargando sensores", "Espera mientras se consultan el catálogo y las mediciones."))
        if self._api_source is None or self._reload_catalog:
            self._clear_readings("Actualizando mediciones", "Se está consultando la información del sistema.")
        if self._status_reader.running:
            return False
        return self._start_read()

    def _start_read(self):
        if self._api_source is not None:
            return self._start_api_read()
        self._pending_read = False
        include_catalog, self._reload_catalog = self._reload_catalog, False
        generation = self._read_generation
        try:
            user_id = self._user_id()
            catalog_query = get_sensors_catalog
            readings_query = self.measurement_repository.get_latest_readings
            def snapshot():
                catalog = catalog_query(strict=True) if include_catalog else None
                if include_catalog and catalog is None:
                    raise TypeError("Catálogo de sensores inválido.")
                try:
                    readings = {} if include_catalog and not catalog else readings_query()
                    return catalog, readings, None
                except Exception as error:
                    return catalog, None, error
            def loaded(value):
                if not self._owns_result(generation, user_id):
                    self._catalog_ready = False
                    self._retry_catalog = False
                    self._clear_catalog()
                    self._clear_readings("Mediciones pendientes", "La sesión cambió. Pulsa Actualizar para consultar datos vigentes.")
                    return
                catalog, readings, error = value
                if include_catalog:
                    try:
                        self._clear_catalog()
                        self._render_catalog(catalog)
                    except Exception as render_error:
                        self._catalog_unavailable(render_error)
                        return
                try:
                    if error is not None:
                        self._readings_unavailable(error)
                    else:
                        self._apply_readings(readings)
                except Exception as render_error:
                    self._readings_unavailable(render_error)
            def failed(error):
                if self._owns_result(generation, user_id):
                    self._catalog_unavailable(error) if include_catalog else self._readings_unavailable(error)
                else:
                    self._catalog_ready = False
                    self._retry_catalog = False
                    self._clear_catalog()
                    self._clear_readings("Mediciones pendientes", "La sesión cambió. Pulsa Actualizar para consultar datos vigentes.")
            return self._status_reader.start(snapshot, loaded, failed)
        except Exception as error:
            self._catalog_unavailable(error) if include_catalog else self._readings_unavailable(error)
            self._read_finished()
            return False

    def _start_api_read(self):
        self._pending_read = self._reload_catalog = False
        generation = self._read_generation
        try:
            source, context = self._api_source, self._user_id()
            def loaded(snapshot):
                if not self._owns_result(generation, context):
                    self._clear_catalog()
                    self._clear_readings("Mediciones pendientes", "La sesión ya no está disponible.")
                    self._catalog_ready = False
                    return
                try:
                    if self._api_catalog != snapshot.sensors:
                        self._clear_catalog()
                        self._render_catalog([{"key": item.sensor_key, "name": item.name, "unit": item.unit_symbol}
                                              for item in snapshot.sensors])
                        self._api_catalog = snapshot.sensors
                    self._apply_readings({item.sensor_key: {"value": item.value, "captured_at": item.captured_at}
                                          for item in snapshot.telemetry.latest})
                except Exception as error:
                    self._catalog_unavailable(error)
            def failed(error):
                if self._owns_result(generation, context):
                    self._catalog_unavailable(error)
                else:
                    self._clear_catalog()
                    self._catalog_ready = False
            return self._status_reader.start(
                lambda: source.sensors(expected_generation=context[0]), loaded, failed)
        except Exception as error:
            self._catalog_unavailable(error)
            self._read_finished()
            return False

    def _read_finished(self):
        if self._status_reader.running:
            return
        if self._pending_read and self._accept_reads:
            self._start_read()
            return
        self.refresh_button.setText("Actualizar")
        self.refresh_button.setEnabled(True)
        if self._accept_reads and (self._api_source is not None or self._retry_catalog or (self._catalog_ready and self._sensor_widgets)):
            self._freshness_timer.start()
        else:
            self._freshness_timer.stop()

    def _clear_readings(self, label, detail):
        status = self.status_service.freshness(None)
        unavailable = type(status)(status.key, label, detail, status.tone)
        for widgets in self._sensor_widgets.values():
            widgets["reading"].set_status(unavailable)
            widgets["freshness"].set_status(unavailable)
        self.telemetry_status_banner.set_status(unavailable)

    def _readings_unavailable(self, error):
        log_event(LOGGER, logging.ERROR, "desktop.sensor.readings.failed",
                  component="sensor_view", operation="latest_readings",
                  exception_type=type(error).__name__, outcome="failed")
        self._clear_readings("Mediciones no disponibles", "No fue posible actualizar las mediciones. Se reintentará automáticamente mientras esta vista esté abierta.")

    def refresh_freshness(self):
        if self._api_source is not None:
            return self.refresh_sensors_async()
        self._invalidate_delivery()
        try:
            readings = self.measurement_repository.get_latest_readings()
            self._apply_readings(readings)
        except Exception as error:
            self._readings_unavailable(error)
        finally:
            self._read_finished()

    def stop_reads(self):
        self._accept_reads = False
        self._invalidate_delivery()
        self._close_sensor_info()
        self._freshness_timer.stop()
        self._catalog_ready = False
        self._retry_catalog = False
        self._clear_catalog()
        self._clear_readings("Mediciones pendientes", "Entra en Sensores para consultar la información actual.")

    def _stop_reads_safely(self):
        try:
            self.stop_reads()
        except Exception as error:
            log_event(LOGGER, logging.WARNING, "desktop.sensor.cleanup.failed",
                      component="sensor_view", operation="stop_reads",
                      exception_type=type(error).__name__, outcome="unconfirmed")

    def hideEvent(self, event):
        self._stop_reads_safely()
        super().hideEvent(event)

    def closeEvent(self, event):
        self._stop_reads_safely()
        super().closeEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        self._accept_reads = True
        if self._defer_load or not self._catalog_ready:
            self.refresh_sensors_async()
        elif self._sensor_widgets:
            self._freshness_timer.start()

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
        if getattr(self, "_active_dialog", None) is not None:
            return
        dialog = None
        try:
            dialog = self._active_dialog = SensorInfoDialog(
                self,
                sensor_key,
                defer_load=True,
                session_provider=self._user_id,
                api_source=self._api_source,
            )
            dialog.exec_()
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
            try:
                if dialog is not None:
                    dialog._stop_reads_safely()
                    dialog.deleteLater()
            except Exception as error:
                log_event(LOGGER, logging.WARNING, "desktop.sensor.dialog.cleanup.failed",
                          component="sensor_view", operation="dispose_info",
                          exception_type=type(error).__name__, outcome="unconfirmed")
            finally:
                if getattr(self, "_active_dialog", None) is dialog:
                    self._active_dialog = None

    def _close_sensor_info(self):
        dialog = getattr(self, "_active_dialog", None)
        if dialog is None:
            return
        try:
            dialog._stop_reads_safely()
        except Exception as error:
            log_event(LOGGER, logging.WARNING, "desktop.sensor.dialog.cleanup.failed",
                      component="sensor_view", operation="stop_info",
                      exception_type=type(error).__name__, outcome="unconfirmed")
        try:
            dialog.reject()
        except Exception as error:
            log_event(LOGGER, logging.WARNING, "desktop.sensor.dialog.cleanup.failed",
                      component="sensor_view", operation="close_info",
                      exception_type=type(error).__name__, outcome="unconfirmed")
