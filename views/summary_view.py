from PyQt5.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QToolTip,
    QVBoxLayout,
    QWidget,
)
from PyQt5.QtCore import QPoint, QPointF, QRect, QSize, QTimer, Qt, pyqtSlot
from PyQt5.QtGui import (
    QBrush,
    QColor,
    QConicalGradient,
    QFont,
    QIcon,
    QImage,
    QPainter,
    QPen,
    QPixmap,
)

from config.runtime import CAMERA_ENABLED

from models.database import create_line_graph, create_bar_graph
from models.database import get_crops, get_sensors_data
from services.operational_status import OperationalStatusService
from views.operational_status import OperationalStatusLabel
from views.ui_components import EmptyStateCard


import cv2

import math

# Picamera2 solo se carga cuando la cámara está habilitada.
Picamera2 = None
HAS_PICAM2 = False

if CAMERA_ENABLED:
    try:
        from picamera2 import Picamera2
        HAS_PICAM2 = True
    except Exception:
        HAS_PICAM2 = False


def gstreamer_pipeline(
    capture_width=1280, capture_height=720,
    display_width=640, display_height=480,
    framerate=30, flip_method=0
):
    """
    Pipeline típico para CSI en Jetson (nvarguscamerasrc).
    Si no tienes CSI, caerá al intento V4L2 (USB).
    """
    return (
        f"nvarguscamerasrc ! video/x-raw(memory:NVMM), "
        f"width={capture_width}, height={capture_height}, format=NV12, framerate={framerate}/1 ! "
        f"nvvidconv flip-method={flip_method} ! "
        f"video/x-raw, width={display_width}, height={display_height}, format=BGRx ! "
        f"videoconvert ! video/x-raw, format=BGR ! appsink drop=1"
    )


class SummaryView(QWidget):
    def __init__(self, parent_app, embed=False):
        super().__init__()
        self.gauges = {}
        self.sensor_data = {}
        self.cards = {}
        self.ideal_ranges = {}
        self.status_service = OperationalStatusService()

        # Cámara
        self.camera_capture = None              # Puede ser Picamera2() o cv2.VideoCapture()
        self.camera_backend = None     # "picamera2" | "opencv" | None
        self.timer = None

        # ⬇️ MAPEOS NECESARIOS PARA REPINTAR TARJETAS
        self.title_to_key = {
            "Temperatura del agua": "water_temperature",
            "Nivel pH del agua": "ph",
            "Nivel ORP": "orp",
            "Nivel del agua": "water_level",   # sin rango → se mantiene 'na'
            "Temperatura del aire": "air_temperature",
            "Humedad del aire": "air_humidity",
        }

        QToolTip.setFont(QFont("Arial", 12))

        # Este es el nuevo contenedor
        main_frame = QFrame()
        main_frame.setStyleSheet("background-color: #27243A; border-radius: 10px;")
        main_layout = QVBoxLayout(main_frame)
        main_layout.setContentsMargins(15, 15, 15, 15)

        # ⬅️ Layout externo que contiene al frame
        outer_layout = QVBoxLayout()
        outer_layout.addWidget(main_frame)
        self.setLayout(outer_layout)

        layout = main_layout

        # 1. Tarjetas superiores
        top_cards_layout = QHBoxLayout()
        top_cards_layout.setSpacing(20)

        card_definitions = [
            (
                "Nivel pH del agua", "0 pH", "00/0 00:00:00",
                "<b>Nivel de pH del Agua</b><br>"
                "Rango óptimo: <b>0 a 0</b> para lechugas.<br>"
                "Valores fuera de este rango dificultan la absorción de nutrientes."
            ),
            (
                "Temperatura del aire", "0°", "00/0 00:00:00",
                "<b>Temperatura del Aire</b><br>"
                "Ideal entre <b>0°C y 0°C</b> para el crecimiento óptimo de lechugas.<br>"
                "Evita temperaturas mayores a 27°C para prevenir estrés térmico."
            ),
            (
                "Temperatura del agua", "00°", "00/0 00:00:00",
                "<b>Temperatura del Agua</b><br>"
                "Ideal entre <b>0°C y 0°C</b>.<br>"
                "Temperaturas superiores a 24°C pueden reducir el oxígeno disuelto, afectando las raíces."
            ),
            (
                "Humedad del aire", "00.0", "00/0 00:00:00",
                "<b>Humedad Relativa del Aire</b><br>"
                "Rango ideal: <b>0% a 0%</b>.<br>"
                "Niveles adecuados reducen la transpiración excesiva y promueven la fotosíntesis."
            ),
            (
                "Nivel ORP", "0 mV", "00/0 00:00:00",
                "<b>Potencial Redox (ORP)</b><br>"
                "Rango ideal para lechugas: <b>0 mV a 0 mV</b>.<br>"
                "Un ORP dentro de este rango indica un buen equilibrio entre oxidantes y reductores, "
                "lo cual favorece la absorción de nutrientes y evita la proliferación de microorganismos indeseados."
            ),
            (
                "Nivel del agua", "0 cm", "00/0 00:00:00",
                "<b>Nivel del Agua</b><br>"
                "Debe cubrir completamente las raíces sin llegar al tallo.<br>"
                "Se recomienda mantener un nivel constante para evitar estrés hídrico."
            ),
        ]

        for title, value, timestamp, tooltip in card_definitions:
            card = self.create_card(title, value, timestamp, tooltip)
            top_cards_layout.addWidget(card)
        layout.addLayout(top_cards_layout)

        # 2. Segunda sección: 3 gauges verticales + gráfica + vista cámara
        middle_layout = QHBoxLayout()

        # 2.1 Gauges izquierdos
        middle_layout.addLayout(self.create_gauge_column(["PH Agua", "Temp. Agua", "ORP"]))

        # 2.2 INICIO DE LA GRÁFICA DE BARRAS //////////////////////
        self.graph_canvas_top = create_bar_graph()
        graph_panel = self._build_graph_panel(
            self.graph_canvas_top,
            "Promedio de mediciones",
        )
        graph_panel.setMinimumWidth(620)
        graph_panel.setMinimumHeight(400)
        middle_layout.addWidget(graph_panel, 1)
        # FIN DE LA GRÁFICA DE BARRAS //////////////////////

        # 2.3 RECUADRO PARA LA CÁMARA //////////////////////
        camera_frame = QFrame()
        camera_frame.setFixedSize(405, 405)
        camera_frame.setStyleSheet("""
            background-color: #1f2232;
            border: 2px solid #444444;
            border-radius: 20px;
        """)
        camera_layout = QVBoxLayout(camera_frame)
        camera_layout.setContentsMargins(0, 0, 0, 0)

        self.camera_label = QLabel("Cargando cámara...")
        self.camera_label.setAlignment(Qt.AlignCenter)
        self.camera_label.setStyleSheet("color: white; background-color: black;")
        self.camera_label.setFixedSize(400, 400)
        camera_layout.addWidget(self.camera_label)
        middle_layout.addWidget(camera_frame)

        layout.addLayout(middle_layout)

        self.graph_canvas_bottom = create_line_graph()
        bottom_layout = QHBoxLayout()
        recent_panel = self._build_graph_panel(
            self.graph_canvas_bottom,
            "Mediciones recientes",
        )
        recent_panel.setMinimumHeight(400)
        bottom_layout.addWidget(recent_panel, 1)
        bottom_layout.addLayout(self.create_gauge_column(["Humedad Aire", "Temp. Aire", "Nivel Agua"]))
        layout.addLayout(bottom_layout)

        # --- Inicializar cámara de forma compatible (Jetson/RPi/USB) ---
        self._init_camera()

        QTimer.singleShot(0, self.refresh_ideal_ranges_from_db)
        self.freshness_timer = QTimer(self)
        self.freshness_timer.setInterval(5000)
        self.freshness_timer.timeout.connect(self.refresh_card_freshness)
        self.freshness_timer.start()

    @staticmethod
    def _build_graph_panel(widget, title):
        if isinstance(widget, QLabel):
            message = widget.text().strip() or "No hay datos para mostrar"
            return EmptyStateCard(
                title,
                f"{message}. La gráfica aparecerá cuando HydroBox reciba mediciones.",
            )

        panel = QFrame()
        panel.setProperty("uiCard", True)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(14, 12, 14, 12)
        heading = QLabel(title)
        heading.setProperty("uiRole", "sectionTitle")
        layout.addWidget(heading)
        layout.addWidget(widget, 1)
        return panel

    # -------------------------
    # CÁMARA (COMPATIBLE)
    # -------------------------
    def _init_camera(self):
        """
        Inicializa cámara:
        - Picamera2 (si existe)
        - OpenCV V4L2 (/dev/video0)
        - OpenCV GStreamer (CSI Jetson)
        """
        self.camera_capture = None
        self.camera_backend = None

        if not CAMERA_ENABLED:
            self.camera_label.setText("Cámara deshabilitada")
            print("[CAM] Cámara deshabilitada por configuración.")
            return

        # 1) Picamera2 (Raspberry)
        if HAS_PICAM2:
            try:
                self.camera_capture = Picamera2()
                config = self.camera_capture.create_preview_configuration(main={"size": (640, 480)})
                self.camera_capture.configure(config)
                self.camera_capture.start()
                self.camera_backend = "picamera2"
                self.camera_label.setText("")
                print("[CAM] Picamera2 iniciado.")
            except Exception as e:
                print(f"[CAM] Falló Picamera2, fallback a OpenCV. Error: {e}")
                self.camera_capture = None
                self.camera_backend = None

        # 2) OpenCV (Jetson/USB)
        if self.camera_capture is None:
            video_capture = cv2.VideoCapture(0, cv2.CAP_V4L2)  # USB /dev/video0
            if not video_capture.isOpened():
                video_capture = cv2.VideoCapture(gstreamer_pipeline(), cv2.CAP_GSTREAMER)  # CSI Jetson

            if not video_capture.isOpened():
                print("[CAM] No se pudo abrir cámara. Se desactiva preview.")
                self.camera_capture = None
                self.camera_backend = None
                self.camera_label.setText("Cámara no disponible")
                return
            else:
                self.camera_capture = video_capture
                self.camera_backend = "opencv"
                self.camera_label.setText("")
                print("[CAM] OpenCV iniciado.")

        # Timer de refresco
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_camera_frame)
        self.timer.start(30)

    def _get_frame_bgr(self):
        """
        Devuelve frame en BGR (OpenCV) o None si falla.
        """
        if self.camera_backend == "picamera2":
            try:
                frame = self.camera_capture.capture_array()  # suele venir RGB
                frame = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
                return frame
            except Exception as e:
                print("[CAM] Error capturando con Picamera2:", e)
                return None

        if self.camera_backend == "opencv":
            ok, frame = self.camera_capture.read()
            return frame if ok else None

        return None

    def update_camera_frame(self):
        frame = self._get_frame_bgr()
        if frame is None:
            if self.camera_label.pixmap() is None:
                self.camera_label.setText("Sin señal de cámara")
            return

        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, ch = frame_rgb.shape
        bytes_per_line = ch * w
        qt_image = QImage(frame_rgb.data, w, h, bytes_per_line, QImage.Format_RGB888)
        pixmap = QPixmap.fromImage(qt_image).scaled(400, 400, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.camera_label.setPixmap(pixmap)

    def release_camera(self):
        if hasattr(self, "timer") and self.timer:
            try:
                self.timer.stop()
            except Exception:
                pass

        if not hasattr(self, "picam") or self.camera_capture is None:
            return

        try:
            if self.camera_backend == "picamera2":
                if hasattr(self.camera_capture, "stop"):
                    self.camera_capture.stop()
                if hasattr(self.camera_capture, "close"):
                    self.camera_capture.close()
            elif self.camera_backend == "opencv":
                self.camera_capture.release()

            print("📷 Cámara liberada correctamente.")
        except Exception as e:
            print("⚠️ Error al liberar la cámara:", e)
        finally:
            self.camera_capture = None
            self.camera_backend = None

    def create_card(self, title, value, timestamp, tooltip_text):
        card = QFrame()
        card.setProperty("role", "card")
        card.setProperty("state", "na")  # estados: low | ok | high | na
        card.setStyleSheet("""
            QFrame[role="card"] {
                background-color: #1f2232;
                border-radius: 25px;
                padding: 5px;
                color: white;
                border: 1px solid transparent;
            }

            /* Hacemos que todo dentro de la card no pinte fondos extra */
            QFrame[role="card"] QLabel { 
                background: transparent; 
                color: white; 
            }
            QFrame[role="card"] QPushButton { 
                background: transparent; 
            }
            QFrame[role="card"] QPushButton:hover { 
                background-color: rgba(255,255,255,0.08); 
                border-radius: 12px; 
            }

            /* Estados: igualamos el "fondo del texto" al de la card por seguridad */
            QFrame[role="card"][state="low"]  { background-color: #1E2B3A; border: 2px solid #3B82F6; }
            QFrame[role="card"][state="low"]  QLabel { background-color: #1E2B3A; }

            QFrame[role="card"][state="ok"]   { background-color: #1F3A2E; border: 2px solid #22C55E; }
            QFrame[role="card"][state="ok"]   QLabel { background-color: #1F3A2E; }

            QFrame[role="card"][state="high"] { background-color: #3A1F2A; border: 2px solid #EF4444; }
            QFrame[role="card"][state="high"] QLabel { background-color: #3A1F2A; }

            QFrame[role="card"][state="na"]   { background-color: #1f2232; border: 1px dashed #6B7280; }
            QFrame[role="card"][state="na"]   QLabel { background-color: #1f2232; }

            QLabel { qproperty-alignment: AlignCenter; }
        """)
        card.setFixedSize(250, 205)

        # Diccionario de tooltips dinámicos
        if not hasattr(self, "tooltips_dict"):
            self.tooltips_dict = {}
        self.tooltips_dict[title] = tooltip_text

        # Botón info
        info_button = QPushButton()
        icon_i = QIcon("assets/icons/info.svg")
        pixmap = icon_i.pixmap(QSize(20, 20))
        info_button.setIcon(QIcon(pixmap))
        info_button.setFixedSize(24, 24)
        info_button.setIconSize(QSize(20, 20))
        info_button.setStyleSheet("""
            QPushButton { background-color: transparent; border: none; margin-left: 6px; }
            QPushButton:hover { background-color: #444; border-radius: 12px; }
        """)

        class InfoButtonEnterEvent:
            def __init__(self, button, get_tooltip):
                self.button = button
                self.get_tooltip = get_tooltip
            def enterEvent(self, event):
                QToolTip.showText(
                    self.button.mapToGlobal(QPoint(0, 20)),
                    self.get_tooltip(),
                    self.button,
                    QRect(),
                    0
                )
                super(type(self.button), self.button).enterEvent(event)

        info_button.enterEvent = InfoButtonEnterEvent(
            info_button,
            lambda: self.tooltips_dict.get(title, "")
        ).enterEvent

        # Título + ícono
        title_label = QLabel(title)
        title_label.setFont(QFont("Arial", 10, QFont.Bold))

        title_info_layout = QHBoxLayout()
        title_info_layout.setAlignment(Qt.AlignHCenter)
        title_info_layout.setSpacing(4)
        title_info_layout.addWidget(title_label)
        title_info_layout.addWidget(info_button)

        # Centro
        value_label = QLabel(value)
        value_label.setFont(QFont("Arial", 18, QFont.Bold))
        value_label.setMinimumHeight(40)
        value_label.setAlignment(Qt.AlignCenter)

        time_label = QLabel(timestamp)
        time_label.setFont(QFont("Arial", 9))
        time_label.setAlignment(Qt.AlignCenter)

        freshness_label = OperationalStatusLabel("Freshness: ")
        freshness_label.setAlignment(Qt.AlignCenter)
        freshness_label.set_status(
            self.status_service.telemetry(None)
        )

        for w in (title_label, value_label, time_label):
            w.setAutoFillBackground(False)
            w.setStyleSheet("background: transparent; color: white;")

        # Guardar referencias
        if not hasattr(self, "card_labels"):
            self.card_labels = {}
        self.card_labels[title] = (value_label, time_label, freshness_label)
        self.cards[title] = card  # guardar tarjeta

        main_layout = QVBoxLayout()
        main_layout.setAlignment(Qt.AlignCenter)
        main_layout.addLayout(title_info_layout)
        main_layout.addWidget(value_label)
        main_layout.addWidget(time_label)
        main_layout.addWidget(freshness_label)
        card.setLayout(main_layout)

        # Forzar aplicar el estado inicial
        card.style().unpolish(card)
        card.style().polish(card)
        return card

    def _compute_state(self, title, value):
        if value is None:
            return "na"
        ranges = self.ideal_ranges.get(title)
        try:
            v = float(value)
        except (TypeError, ValueError):
            return "na"
        if not ranges:
            return "na"
        vmin, vmax = ranges
        if v < vmin:
            return "low"
        if v > vmax:
            return "high"
        return "ok"

    def _apply_card_state(self, title, value):
        card = self.cards.get(title)
        if not card:
            return
        state = self._compute_state(title, value)
        card.setProperty("state", state)
        card.style().unpolish(card)
        card.style().polish(card)
        card.update()

    def _recompute_all_card_states(self):
        for title, key in self.title_to_key.items():
            value = self.sensor_data.get(key)
            self._apply_card_state(title, value)

    def receive_sensor_data(self, data):
        self.sensor_data.update(data)

        mapping = {
            "Temperatura del agua": ("water_temperature", "°C"),
            "Nivel pH del agua": ("ph", " pH"),
            "Nivel ORP": ("orp", " mV"),
            "Nivel del agua": ("water_level", " cm"),
            "Temperatura del aire": ("air_temperature", "°C"),
            "Humedad del aire": ("air_humidity", "%")
        }

        for title, (key, unit) in mapping.items():
            if title in self.card_labels:
                value_label, time_label, freshness_label = self.card_labels[title]
                value = self.sensor_data.get(key)
                timestamp = self.sensor_data.get("timestamp", "—")
                if value is not None:
                    try:
                        value_label.setText(f"{float(value):.2f} {unit}")
                    except Exception:
                        value_label.setText(f"{value} {unit}")
                else:
                    value_label.setText("N/A")
                time_label.setText(timestamp)
                freshness_label.set_status(
                    self.status_service.telemetry(
                        {
                            "value": value,
                            "captured_at": timestamp,
                        }
                    )
                )
                self._apply_card_state(title, value)

        # Gauges
        if "ph" in self.sensor_data and "PH Agua" in self.gauges:
            self.gauges["PH Agua"].set_value(self.sensor_data["ph"])
        if "orp" in self.sensor_data and "ORP" in self.gauges:
            self.gauges["ORP"].set_value(self.sensor_data["orp"])
        if "water_temperature" in self.sensor_data and "Temp. Agua" in self.gauges:
            self.gauges["Temp. Agua"].set_value(self.sensor_data["water_temperature"])
        if "water_level" in self.sensor_data and "Nivel Agua" in self.gauges:
            self.gauges["Nivel Agua"].set_value(self.sensor_data["water_level"])
        if "air_temperature" in self.sensor_data and "Temp. Aire" in self.gauges:
            self.gauges["Temp. Aire"].set_value(self.sensor_data["air_temperature"])
        if "air_humidity" in self.sensor_data and "Humedad Aire" in self.gauges:
            self.gauges["Humedad Aire"].set_value(self.sensor_data["air_humidity"])

    def refresh_card_freshness(self):
        timestamp = self.sensor_data.get("timestamp")
        for title, key in self.title_to_key.items():
            labels = self.card_labels.get(title)
            if labels is None:
                continue
            _value_label, _time_label, freshness_label = labels
            freshness_label.set_status(
                self.status_service.telemetry(
                    {
                        "value": self.sensor_data.get(key),
                        "captured_at": timestamp,
                    }
                    if timestamp is not None
                    else None
                )
            )

    def _get_selected_crop_from_db(self):
        try:
            crops = get_crops() or []
            for crop in crops:
                if crop.get('selected') == 1:
                    return crop.get('id'), crop.get('name')
        except Exception as e:
            print("⚠️ Error consultando hortaliza seleccionada:", e)
        return None, None

    def _build_tooltips_from_sensors_data(
        self,
        crop_name,
        sensors_data,
    ):
        # Stable DB v2 sensor_key -> existing Summary card title.
        #
        # water_level intentionally remains outside this mapping
        # to preserve the current Summary behavior where that card
        # is not evaluated against an ideal range.
        key_to_title = {
            "ph": "Nivel pH del agua",
            "air_temperature": "Temperatura del aire",
            "water_temperature": "Temperatura del agua",
            "air_humidity": "Humedad del aire",
            "orp": "Nivel ORP",
        }

        def tooltip_tpl(
            title_text,
            body,
        ):
            return (
                f"<b>{title_text}</b><br>{body}"
            )

        self.ideal_ranges = {}

        for sensor in sensors_data or []:
            sensor_key = sensor.get(
                "key",
                "",
            )

            vmin = sensor.get(
                "min",
                None,
            )

            vmax = sensor.get(
                "max",
                None,
            )

            if (
                sensor_key not in key_to_title
                or vmin is None
                or vmax is None
            ):
                continue

            title = key_to_title[
                sensor_key
            ]

            try:
                min_value = float(
                    vmin
                )

                max_value = float(
                    vmax
                )

            except (
                TypeError,
                ValueError,
            ):
                continue

            self.ideal_ranges[
                title
            ] = (
                min_value,
                max_value,
            )

            if sensor_key == "ph":
                self.tooltips_dict[
                    title
                ] = tooltip_tpl(
                    "Nivel de pH del Agua",
                    (
                        "Rango ideal: "
                        f"<b>{min_value:.2f} a "
                        f"{max_value:.2f}</b> "
                        f"para {crop_name}.<br>"
                        "Valores fuera de este rango "
                        "dificultan la absorción de "
                        "nutrientes."
                    ),
                )

            elif sensor_key == "air_temperature":
                self.tooltips_dict[
                    title
                ] = tooltip_tpl(
                    "Temperatura del Aire",
                    (
                        "Ideal entre "
                        f"<b>{min_value:.0f}°C y "
                        f"{max_value:.0f}°C</b> "
                        f"para {crop_name}.<br>"
                        "Evita temperaturas mayores "
                        "a 27°C para prevenir estrés "
                        "térmico."
                    ),
                )

            elif sensor_key == "water_temperature":
                self.tooltips_dict[
                    title
                ] = tooltip_tpl(
                    "Temperatura del Agua",
                    (
                        "Ideal entre "
                        f"<b>{min_value:.0f}°C y "
                        f"{max_value:.0f}°C</b>.<br>"
                        "Temperaturas superiores a "
                        "24°C pueden reducir el "
                        "oxígeno disuelto."
                    ),
                )

            elif sensor_key == "air_humidity":
                self.tooltips_dict[
                    title
                ] = tooltip_tpl(
                    "Humedad Relativa del Aire",
                    (
                        "Rango ideal: "
                        f"<b>{min_value:.0f}% a "
                        f"{max_value:.0f}%</b>.<br>"
                        "Niveles adecuados reducen "
                        "la transpiración y promueven "
                        "la fotosíntesis."
                    ),
                )

            elif sensor_key == "orp":
                self.tooltips_dict[
                    title
                ] = tooltip_tpl(
                    "Potencial Redox (ORP)",
                    (
                        f"Rango ideal para {crop_name}: "
                        f"<b>{min_value:.0f} mV a "
                        f"{max_value:.0f} mV</b>."
                    ),
                )

    @pyqtSlot()
    def refresh_ideal_ranges_from_db(self, crop_id=None):
        crop_name = None

        if crop_id is None:
            crop_id, crop_name = self._get_selected_crop_from_db()
        else:
            try:
                crops = get_crops() or []
                for crop in crops:
                    if crop.get('id') == crop_id:
                        crop_name = crop.get('name')
                        break
            except Exception as e:
                print("⚠️ Error consultando nombre de hortaliza:", e)

        if not crop_id:
            print("⚠️ No hay hortaliza seleccionada.")
            return

        try:
            sensors_data = get_sensors_data(crop_id) or []
        except Exception as e:
            print("⚠️ Error obteniendo rangos de sensores:", e)
            sensors_data = []

        if not crop_name:
            crop_name = "esta hortaliza"

        self._build_tooltips_from_sensors_data(crop_name, sensors_data)
        print(f"ℹ️ Rangos ideales actualizados para {crop_name} (id={crop_id}).")
        self._recompute_all_card_states()

    @pyqtSlot(int)
    def on_crop_changed(self, crop_id):
        self.refresh_ideal_ranges_from_db(crop_id=crop_id)

    def create_gauge_column(self, titles):
        gauges_layout = QVBoxLayout()
        gauge_frame = QFrame()
        gauge_frame.setFixedWidth(150)
        gauge_frame.setStyleSheet("background-color: #1f2232; border-radius: 20px;")
        gauge_frame_layout = QVBoxLayout()
        for title in titles:
            gauge_frame_layout.addWidget(self.create_circular_gauge(title))
        gauge_frame.setLayout(gauge_frame_layout)
        gauges_layout.addWidget(gauge_frame)
        return gauges_layout

    def create_circular_gauge(self, title="Gauge"):
        class CircularGauge(QWidget):
            def __init__(self, title="Gauge"):
                super().__init__()
                self.value = 0.0
                self.title = title
                self.setFixedSize(125, 125)
                self.timer = QTimer(self)
                self.timer.timeout.connect(self.update)
                self.timer.start(1000)

            def set_value(self, new_value):
                self.value = new_value if new_value is not None else 0
                self.valid = new_value is not None
                self.update()

            def paintEvent(self, event):
                painter = QPainter(self)
                painter.setRenderHint(QPainter.Antialiasing)
                rect = self.rect()
                center = rect.center()
                radius = min(rect.width(), rect.height()) / 2 - 10

                painter.setBrush(QColor("#1f2232"))
                painter.setPen(Qt.NoPen)
                painter.drawRect(rect)

                painter.setPen(Qt.white)
                font = QFont("Candara", 8)
                painter.setFont(font)
                painter.drawText(0, 35, rect.width(), 20, Qt.AlignCenter, self.title)

                gradient = QConicalGradient(center, -90)
                gradient.setColorAt(0.0, QColor("#FF8800"))
                gradient.setColorAt(1/6, QColor("#FF8800"))
                gradient.setColorAt(2/6, QColor("#00FF00"))
                gradient.setColorAt(3/6, QColor("#00FF00"))
                gradient.setColorAt(4/6, QColor("#00FF00"))
                gradient.setColorAt(5/6, QColor("#FF8800"))
                gradient.setColorAt(1.0, QColor("#FF8800"))

                arc_rect = QRect(
                    int(center.x() - radius), int(center.y() - radius),
                    int(2 * radius), int(2 * radius)
                )

                painter.setPen(QPen(QBrush(gradient), 12))
                painter.drawArc(arc_rect, 225 * 16, -270 * 16)

                if getattr(self, "valid", True):
                    angle = 225 - (self.value - 15) / 20 * 270
                    angle_rad = math.radians(angle)

                    needle_length = radius - 10
                    needle_x = center.x() + needle_length * math.cos(angle_rad)
                    needle_y = center.y() - needle_length * math.sin(angle_rad)
                    painter.setPen(QPen(Qt.white, 2))
                    painter.drawLine(center, QPointF(needle_x, needle_y))

                font.setPointSize(10)
                painter.setFont(font)
                painter.drawText(
                    0, int(center.y() + radius / 2),
                    rect.width(), 40,
                    Qt.AlignCenter,
                    f"{self.value:.1f}"
                )

        gauge = CircularGauge(title)
        self.gauges[title] = gauge
        return gauge
