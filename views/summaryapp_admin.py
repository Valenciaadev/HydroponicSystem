from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from PyQt5.QtGui import *

from config.runtime import CAMERA_ENABLED

from models.database import create_line_graph
from models.database import create_bar_graph
from models.database import get_hortalizas, get_sensors_data

from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from picamera2 import Picamera2
from PyQt5.QtCore import QTimer
import cv2
from PyQt5.QtGui import QImage, QPixmap
import matplotlib.pyplot as plt

import cv2
from PyQt5.QtCore import QTimer
from PyQt5.QtGui import QImage, QPixmap

import random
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


class SummaryAppAdmin(QWidget):
    def __init__(self, ventana_login, embed=False):
        super().__init__()
        self.gauges = {}
        self.sensor_data = {}
        self.cards = {}
        self.rangos_ideales = {}
        self.camera = None

        # Cámara
        self.picam = None              # Puede ser Picamera2() o cv2.VideoCapture()
        self.camera_backend = None     # "picamera2" | "opencv" | None
        self.timer = None

        # ⬇️ MAPEOS NECESARIOS PARA REPINTAR TARJETAS
        self.title_to_key = {
            "Temperatura del agua": "temp_agua",
            "Nivel pH del agua": "ph",
            "Nivel ORP": "orp",
            "Nivel del agua": "nivel_agua",   # sin rango → se mantiene 'na'
            "Temperatura del aire": "temp_aire",
            "Humedad del aire": "humedad_aire",
        }

        QToolTip.setFont(QFont("Arial", 12))
        QApplication.instance().setStyleSheet("""
            QToolTip {
                font-size: 12pt;
                color: white;
                background-color: #1E1B2E;
                border: 1px solid white;
                padding: 4px;
                border-radius: 6px;
                min-width: 300px;
            }
        """)

        # Este es el nuevo contenedor
        main_frame = QFrame()
        main_frame.setStyleSheet("background-color: #27243A; border-radius: 10px;")
        main_layout = QVBoxLayout(main_frame)
        main_layout.setContentsMargins(15, 15, 15, 15)

        # ⬅️ Layout externo que contiene al frame
        outer_layout = QVBoxLayout()
        outer_layout.addWidget(main_frame)
        self.setLayout(outer_layout)

        layout = main_layout  # Seguimos usando el mismo nombre para no romper el resto del código

        # 1. Tarjetas superiores
        top_cards_layout = QHBoxLayout()
        top_cards_layout.setSpacing(20)

        cards_info = [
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
                "Nivel del agua", "0 bool", "00/0 00:00:00",
                "<b>Nivel del Agua</b><br>"
                "Debe cubrir completamente las raíces sin llegar al tallo.<br>"
                "Se recomienda mantener un nivel constante para evitar estrés hídrico."
            ),
        ]

        for title, value, timestamp, tooltip in cards_info:
            card = self.create_card(title, value, timestamp, tooltip)
            top_cards_layout.addWidget(card)
        layout.addLayout(top_cards_layout)

        # 2. Segunda sección: 3 gauges verticales + gráfica + vista cámara
        middle_layout = QHBoxLayout()

        # 2.1 Gauges izquierdos
        middle_layout.addLayout(self.create_gauge_column(["PH Agua", "Temp. Agua", "ORP"]))

        # 2.2 INICIO DE LA GRÁFICA DE BARRAS //////////////////////
        self.graph_canvas_top = create_bar_graph()
        self.graph_canvas_top.setFixedSize(900, 400)

        graph_frame = QFrame()
        graph_frame.setStyleSheet("""
            background-color: #1f2232;
            border-radius: 20px;
            border: 2px solid #444444;
        """)
        graph_frame.setFixedSize(900, 400)

        graph_layout = QVBoxLayout(graph_frame)
        graph_layout.setContentsMargins(0, 0, 0, 0)
        graph_layout.addWidget(self.graph_canvas_top)

        middle_layout.addWidget(graph_frame)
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
        self.graph_canvas_bottom.setFixedSize(1350, 400)
        bottom_layout = QHBoxLayout()
        bottom_layout.addWidget(self.graph_canvas_bottom)
        bottom_layout.addLayout(self.create_gauge_column(["Humedad Aire", "Temp. Aire", "Nivel Agua"]))
        layout.addLayout(bottom_layout)

        # --- Inicializar cámara de forma compatible (Jetson/RPi/USB) ---
        self._init_camera()

        QTimer.singleShot(0, self.actualizar_rangos_ideales_desde_db)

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
        self.picam = None
        self.camera_backend = None

        if not CAMERA_ENABLED:
            self.camera_label.setText("Cámara deshabilitada")
            print("[CAM] Cámara deshabilitada por configuración.")
            return

        # 1) Picamera2 (Raspberry)
        if HAS_PICAM2:
            try:
                self.picam = Picamera2()
                config = self.picam.create_preview_configuration(main={"size": (640, 480)})
                self.picam.configure(config)
                self.picam.start()
                self.camera_backend = "picamera2"
                self.camera_label.setText("")
                print("[CAM] Picamera2 iniciado.")
            except Exception as e:
                print(f"[CAM] Falló Picamera2, fallback a OpenCV. Error: {e}")
                self.picam = None
                self.camera_backend = None

        # 2) OpenCV (Jetson/USB)
        if self.picam is None:
            cap = cv2.VideoCapture(0, cv2.CAP_V4L2)  # USB /dev/video0
            if not cap.isOpened():
                cap = cv2.VideoCapture(gstreamer_pipeline(), cv2.CAP_GSTREAMER)  # CSI Jetson

            if not cap.isOpened():
                print("[CAM] No se pudo abrir cámara (USB / CSI). Se desactiva preview.")
                self.picam = None
                self.camera_backend = None
                self.camera_label.setText("Cámara no disponible")
                return
            else:
                self.picam = cap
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
                frame = self.picam.capture_array()  # suele venir RGB
                frame = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
                return frame
            except Exception as e:
                print("[CAM] Error capturando con Picamera2:", e)
                return None

        if self.camera_backend == "opencv":
            ok, frame = self.picam.read()
            return frame if ok else None

        return None

    def update_camera_frame(self):
        frame = self._get_frame_bgr()
        if frame is None:
            # No spamear texto cada 30ms: solo si no hay pixmap
            if self.camera_label.pixmap() is None:
                self.camera_label.setText("Sin señal de cámara")
            return

        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, ch = frame_rgb.shape
        bytes_per_line = ch * w
        qimg = QImage(frame_rgb.data, w, h, bytes_per_line, QImage.Format_RGB888)
        pixmap = QPixmap.fromImage(qimg).scaled(
            400, 400, Qt.KeepAspectRatio, Qt.SmoothTransformation
        )
        self.camera_label.setPixmap(pixmap)

    def liberar_camara(self):
        if hasattr(self, "timer") and self.timer:
            try:
                self.timer.stop()
            except Exception:
                pass

        if not hasattr(self, "picam") or self.picam is None:
            return

        try:
            if self.camera_backend == "picamera2":
                # Picamera2
                if hasattr(self.picam, "stop"):
                    self.picam.stop()
                if hasattr(self.picam, "close"):
                    self.picam.close()
            elif self.camera_backend == "opencv":
                # OpenCV
                self.picam.release()

            print("📷 Cámara liberada correctamente.")
        except Exception as e:
            print("⚠️ Error al liberar la cámara:", e)
        finally:
            self.picam = None
            self.camera_backend = None

    # -------------------------
    # TU CÓDIGO (IGUAL)
    # -------------------------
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
        card.setFixedSize(250, 185)

        # Diccionario de tooltips dinámicos
        if not hasattr(self, "tooltips_dict"):
            self.tooltips_dict = {}
        self.tooltips_dict[title] = tooltip_text

        # Botón info
        info_button = QPushButton()
        icon_i = QIcon("assets/icons/info-circle.svg")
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

        for w in (title_label, value_label, time_label):
            w.setAutoFillBackground(False)
            w.setStyleSheet("background: transparent; color: white;")

        # Guardar referencias
        if not hasattr(self, "card_labels"):
            self.card_labels = {}
        self.card_labels[title] = (value_label, time_label)
        self.cards[title] = card  # ← guardar tarjeta

        main_layout = QVBoxLayout()
        main_layout.setAlignment(Qt.AlignCenter)
        main_layout.addLayout(title_info_layout)
        main_layout.addWidget(value_label)
        main_layout.addWidget(time_label)
        card.setLayout(main_layout)

        # Forzar aplicar el estado inicial
        card.style().unpolish(card)
        card.style().polish(card)
        return card

    def _compute_state(self, title, valor):
        """
        Devuelve 'low' | 'ok' | 'high' | 'na' según rangos y valor.
        """
        if valor is None:
            return "na"
        rangos = self.rangos_ideales.get(title)
        try:
            v = float(valor)
        except (TypeError, ValueError):
            return "na"
        if not rangos:
            return "na"
        vmin, vmax = rangos
        if v < vmin:
            return "low"
        if v > vmax:
            return "high"
        return "ok"

    def _apply_card_state(self, title, valor):
        """
        Aplica el estado calculado a la tarjeta correspondiente.
        """
        card = self.cards.get(title)
        if not card:
            return
        state = self._compute_state(title, valor)
        card.setProperty("state", state)
        card.style().unpolish(card)
        card.style().polish(card)
        card.update()

    def _recompute_all_card_states(self):
        """
        Recalcula y pinta TODAS las tarjetas con el último valor conocido,
        útil al cambiar de hortaliza.
        """
        for title, key in self.title_to_key.items():
            valor = self.sensor_data.get(key)
            self._apply_card_state(title, valor)

    def recibir_datos_sensores(self, data):
        self.sensor_data.update(data)  # Mantener unificado el estado

        mapping = {
            "Temperatura del agua": ("temp_agua", "°C"),
            "Nivel pH del agua": ("ph", " pH"),
            "Nivel ORP": ("orp", " mV"),
            "Nivel del agua": ("nivel_agua", " cm"),
            "Temperatura del aire": ("temp_aire", "°C"),
            "Humedad del aire": ("humedad_aire", "%")
        }

        for title, (key, unidad) in mapping.items():
            if title in self.card_labels:
                value_label, time_label = self.card_labels[title]
                valor = self.sensor_data.get(key)
                hora = self.sensor_data.get("hora", "—")
                if valor is not None:
                    try:
                        value_label.setText(f"{float(valor):.2f} {unidad}")
                    except Exception:
                        value_label.setText(f"{valor} {unidad}")
                else:
                    value_label.setText("N/A")
                time_label.setText(hora)

                # Pintar estado de esta tarjeta
                self._apply_card_state(title, valor)

        # Gauges
        if "ph" in self.sensor_data and "PH Agua" in self.gauges:
            self.gauges["PH Agua"].set_value(self.sensor_data["ph"])
        if "orp" in self.sensor_data and "ORP" in self.gauges:
            self.gauges["ORP"].set_value(self.sensor_data["orp"])
        if "temp_agua" in self.sensor_data and "Temp. Agua" in self.gauges:
            self.gauges["Temp. Agua"].set_value(self.sensor_data["temp_agua"])
        if "nivel_agua" in self.sensor_data and "Nivel Agua" in self.gauges:
            self.gauges["Nivel Agua"].set_value(self.sensor_data["nivel_agua"])
        if "temp_aire" in self.sensor_data and "Temp. Aire" in self.gauges:
            self.gauges["Temp. Aire"].set_value(self.sensor_data["temp_aire"])
        if "humedad_aire" in self.sensor_data and "Humedad Aire" in self.gauges:
            self.gauges["Humedad Aire"].set_value(self.sensor_data["humedad_aire"])

    def _get_selected_crop_from_db(self):
        """
        Usa get_hortalizas() y devuelve (id_hortaliza, nombre) con seleccion=1.
        Si hay varias, toma la primera que venga.
        """
        try:
            horts = get_hortalizas() or []
            for h in horts:
                if h.get('seleccion') == 1:
                    return h.get('id_hortaliza'), h.get('nombre')
        except Exception as e:
            print("⚠️ Error consultando hortaliza seleccionada:", e)
        return None, None

    def _build_tooltips_from_sensors_data(self, crop_name, sensores_data):
        """
        sensores_data: lista de dicts con al menos { 'nombre', 'rango_min', 'rango_max' }
        Actualiza self.tooltips_dict y self.rangos_ideales por TÍTULO de tarjeta.
        """
        # nombre de sensor → título de tarjeta
        name_to_title = {
            "Sensor PH": "Nivel pH del agua",
            "Temperatura en el aire": "Temperatura del aire",
            "Temperatura en el agua": "Temperatura del agua",
            "Sensor de Humedad": "Humedad del aire",
            "Sensor de ORP": "Nivel ORP",
            # "Sensor Ultrasónico": "Nivel del agua"  # sin rango
        }

        def tooltip_tpl(titulo, cuerpo):
            return f"<b>{titulo}</b><br>{cuerpo}"

        # Limpia rangos antes de reconstruir (conserva 'Nivel del agua' como na)
        self.rangos_ideales = {}

        for s in sensores_data or []:
            nombre = s.get("nombre", "")
            vmin = s.get("rango_min", None)
            vmax = s.get("rango_max", None)
            if nombre not in name_to_title or vmin is None or vmax is None:
                continue

            title = name_to_title[nombre]
            try:
                vmin_f = float(vmin)
                vmax_f = float(vmax)
            except (TypeError, ValueError):
                continue

            # Guarda rangos para evaluación de color
            self.rangos_ideales[title] = (vmin_f, vmax_f)

            # Tooltips
            if nombre == "Sensor PH":
                self.tooltips_dict[title] = tooltip_tpl(
                    "Nivel de pH del Agua",
                    f"Rango ideal: <b>{vmin_f:.2f} a {vmax_f:.2f}</b> para {crop_name}.<br>"
                    "Valores fuera de este rango dificultan la absorción de nutrientes."
                )
            elif nombre == "Temperatura en el aire":
                self.tooltips_dict[title] = tooltip_tpl(
                    "Temperatura del Aire",
                    f"Ideal entre <b>{vmin_f:.0f}°C y {vmax_f:.0f}°C</b> para {crop_name}.<br>"
                    "Evita temperaturas mayores a 27°C para prevenir estrés térmico."
                )
            elif nombre == "Temperatura en el agua":
                self.tooltips_dict[title] = tooltip_tpl(
                    "Temperatura del Agua",
                    f"Ideal entre <b>{vmin_f:.0f}°C y {vmax_f:.0f}°C</b>.<br>"
                    "Temperaturas superiores a 24°C pueden reducir el oxígeno disuelto."
                )
            elif nombre == "Sensor de Humedad":
                self.tooltips_dict[title] = tooltip_tpl(
                    "Humedad Relativa del Aire",
                    f"Rango ideal: <b>{vmin_f:.0f}% a {vmax_f:.0f}%</b>.<br>"
                    "Niveles adecuados reducen la transpiración y promueven la fotosíntesis."
                )
            elif nombre == "Sensor de ORP":
                self.tooltips_dict[title] = tooltip_tpl(
                    "Potencial Redox (ORP)",
                    f"Rango ideal para {crop_name}: <b>{vmin_f:.0f} mV a {vmax_f:.0f} mV</b>."
                )
        # 'Nivel del agua' queda sin rango → estado 'na'

    @pyqtSlot()
    def actualizar_rangos_ideales_desde_db(self, id_hortaliza=None):
        """
        Si no se pasa id_hortaliza, toma el actualmente seleccionado en DB.
        Construye tooltips según get_sensors_data(id_hortaliza).
        """
        crop_id = id_hortaliza
        crop_name = None

        if crop_id is None:
            crop_id, crop_name = self._get_selected_crop_from_db()
        else:
            # si nos pasan el id, buscamos solo el nombre para el texto
            try:
                horts = get_hortalizas() or []
                for h in horts:
                    if h.get('id_hortaliza') == crop_id:
                        crop_name = h.get('nombre')
                        break
            except Exception as e:
                print("⚠️ Error consultando nombre de hortaliza:", e)

        if not crop_id:
            print("⚠️ No hay hortaliza seleccionada.")
            return

        try:
            sensores_data = get_sensors_data(crop_id) or []
        except Exception as e:
            print("⚠️ Error obteniendo rangos de sensores:", e)
            sensores_data = []

        if not crop_name:
            crop_name = "esta hortaliza"

        self._build_tooltips_from_sensors_data(crop_name, sensores_data)
        print(f"ℹ️ Rangos ideales actualizados para {crop_name} (id={crop_id}).")
        self._recompute_all_card_states()

    @pyqtSlot(int)
    def on_crop_changed(self, id_hortaliza):
        """Slot público para que Hortalizas nos notifique un cambio."""
        self.actualizar_rangos_ideales_desde_db(id_hortaliza=id_hortaliza)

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

                # Fondo
                painter.setBrush(QColor("#1f2232"))
                painter.setPen(Qt.NoPen)
                painter.drawRect(rect)

                # Título
                painter.setPen(Qt.white)
                font = QFont("Candara", 8)
                painter.setFont(font)
                painter.drawText(0, 35, rect.width(), 20, Qt.AlignCenter, self.title)

                # Arco
                gradient = QConicalGradient(center, -90)  # -90 grados es hacia arriba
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

                # Aguja
                if getattr(self, "valid", True):
                    angle = 225 - (self.value - 15) / 20 * 270
                    angle_rad = math.radians(angle)

                    needle_length = radius - 10
                    needle_x = center.x() + needle_length * math.cos(angle_rad)
                    needle_y = center.y() - needle_length * math.sin(angle_rad)
                    painter.setPen(QPen(Qt.white, 2))
                    painter.drawLine(center, QPointF(needle_x, needle_y))

                # Valor
                font.setPointSize(10)
                painter.setFont(font)
                painter.drawText(
                    0, int(center.y() + radius / 2),
                    rect.width(), 40,
                    Qt.AlignCenter,
                    f"{self.value:.1f}"
                )

        gauge = CircularGauge(title)
        self.gauges[title] = gauge  # ⬅️ Guardamos la instancia
        return gauge