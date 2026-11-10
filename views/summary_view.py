import logging
from datetime import datetime, timezone
from html import escape

from PyQt5.QtWidgets import (
    QFrame,
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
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
    QPainter,
    QPen,
)

from models.database import create_line_graph, create_bar_graph
from models.database import get_crops, get_sensors_data
from services.operational_status import OperationalStatusService
from views.operational_status import OperationalStatusLabel
from views.ui_components import EmptyStateCard
from views.display import available_screen_size
from config.logging_config import get_logger, log_event
from views.title_bar import TitleBar
from views.ui_components import configure_modal_window
from views.camera_controller import CameraController
from views.api_local_camera import APILocalCameraController
from services.api_local_camera import APILocalCameraPlayback
from views.background import BackgroundCall

LOGGER = get_logger(__name__)


import math


class SummaryView(QWidget):
    def __init__(self, parent_app, embed=False, *, defer_load=False, api_source=None, camera_playback=None):
        if camera_playback is not None and (api_source is None or camera_playback.session is not api_source.session):
            raise ValueError("Camera and monitoring must use the same human API session.")
        super().__init__()
        self.parent_app = parent_app
        self._api_source = api_source
        self._api_latest = {}
        self._api_presented_context = None
        self._api_graph_data = None
        defer_load = defer_load or api_source is not None
        self._defer_ranges = defer_load
        self._range_reader = BackgroundCall(self)
        self._range_reader.finished.connect(self._range_read_finished)
        self._range_generation = 0
        self._range_accept = True
        self._range_pending = False
        self._range_crop_id = None
        self._range_status = "idle"
        self.gauges = {}
        self.sensor_data = {}
        self.cards = {}
        self.ideal_ranges = {}
        self.status_service = OperationalStatusService()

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

        heading = QLabel("Monitoreo del cultivo")
        heading.setProperty("uiRole", "sectionTitle")
        header = QHBoxLayout()
        header.addWidget(heading, 1)
        self.range_refresh_button = QPushButton("Actualizar rangos", self)
        self.range_refresh_button.setProperty("variant", "outline")
        self.range_refresh_button.setVisible(defer_load)
        self.range_refresh_button.clicked.connect(lambda: self.refresh_ranges_async())
        header.addWidget(self.range_refresh_button)
        layout.addLayout(header)
        # 1. Tarjetas superiores
        top_cards_layout = QGridLayout()
        top_cards_layout.setSpacing(10)
        content_width = max(
            440,
            available_screen_size(parent_app or self).width() - 228,
        )
        if content_width >= 1080:
            card_columns = 6
        elif content_width >= 900:
            card_columns = 3
        elif content_width >= 560:
            card_columns = 2
        else:
            card_columns = 1
        self.responsive_content_width = content_width
        self.responsive_card_columns = card_columns
        self.top_cards_layout = top_cards_layout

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

        for index, (title, value, timestamp, tooltip) in enumerate(card_definitions):
            card = self.create_card(title, "—", "Sin mediciones", tooltip)
            top_cards_layout.addWidget(
                card,
                index // card_columns,
                index % card_columns,
            )
        for column in range(card_columns):
            top_cards_layout.setColumnStretch(column, 1)
        layout.addLayout(top_cards_layout)

        # Graphs on the left; camera and individual gauge cards on the right.
        dashboard_layout = QGridLayout()
        dashboard_layout.setSpacing(16)
        self.dashboard_layout = dashboard_layout

        # 2.2 INICIO DE LA GRÁFICA DE BARRAS //////////////////////
        self.graph_canvas_top = create_bar_graph(averages={}) if api_source is not None else create_bar_graph()
        graph_panel = self._build_graph_panel(
            self.graph_canvas_top,
            "Promedio de mediciones",
        )
        graph_panel.setMinimumHeight(210)
        # FIN DE LA GRÁFICA DE BARRAS //////////////////////

        # 2.3 RECUADRO PARA LA CÁMARA //////////////////////
        camera_frame = QPushButton()
        camera_frame.setProperty("cameraPreview", True)
        camera_frame.clicked.connect(self.show_camera_fullscreen)
        camera_frame.setAccessibleName("Ampliar cámara del cultivo")
        camera_frame.setToolTip("Pulsa para ver la cámara en pantalla completa. Esc permite volver.")
        if api_source is not None and camera_playback is None:
            # The old sidecar would open a second login. The shared camera
            # owner is connected in the later Main migration, not implicitly.
            camera_frame.setEnabled(False)
            camera_frame.setToolTip("La cámara se conectará a la sesión API compartida al integrar Main.")
        camera_frame.setMinimumSize(220, 220)
        camera_frame.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        camera_frame.setStyleSheet("""
            QPushButton {
                background-color: #111827;
                border: 1px solid white;
                border-radius: 0;
                padding: 0;
            }
            QPushButton:hover { background-color: #192334; border: 1px solid white; }
            QPushButton:pressed { background-color: #211E31; border: 1px solid white; }
        """)
        camera_layout = QVBoxLayout(camera_frame)
        camera_layout.setContentsMargins(2, 2, 2, 2)

        self.camera_label = QLabel(
            "Cámara remota\n\n"
            "Sin sesión segura activa.\n"
            "La imagen aparecerá cuando la cámara esté disponible."
        )
        self.camera_label.setAlignment(Qt.AlignCenter)
        self.camera_label.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.camera_label.setWordWrap(True)
        self.camera_label.setStyleSheet(
            "color: #cbd5e1; background: transparent; border: none; padding: 16px;"
        )
        self.camera_label.setMinimumSize(0, 180)
        self.camera_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        camera_layout.addWidget(self.camera_label)
        self.camera_controller = (APILocalCameraController(self, playback=camera_playback)
                                  if isinstance(camera_playback, APILocalCameraPlayback)
                                  else CameraController(self, playback=camera_playback) if camera_playback is not None
                                  else CameraController(self, configuration=None) if api_source is not None
                                  else CameraController(self))
        self.camera_recovery_button = None
        recover = getattr(parent_app, 'request_local_recovery', None)
        if isinstance(self.camera_controller, APILocalCameraController) and callable(recover):
            self.camera_recovery_button = QPushButton('Recuperación local')
            self.camera_recovery_button.setProperty('variant', 'outline')
            self.camera_recovery_button.setStyleSheet('padding: 6px 14px;')
            self.camera_recovery_button.clicked.connect(recover)
            self.camera_recovery_button.hide()
            self.camera_controller.changed.connect(lambda: self.camera_recovery_button.setVisible(
                self.camera_controller.recovery_available))
            camera_layout.addWidget(self.camera_recovery_button, 0, Qt.AlignRight)

        self.graph_canvas_bottom = create_line_graph(rows=[]) if api_source is not None else create_line_graph()
        recent_panel = self._build_graph_panel(
            self.graph_canvas_bottom,
            "Mediciones recientes",
        )
        recent_panel.setMinimumHeight(210)
        self.graphs_panel = QWidget()
        graphs_layout = QVBoxLayout(self.graphs_panel)
        graphs_layout.setContentsMargins(0, 0, 0, 0)
        graphs_layout.setSpacing(12)
        graphs_layout.addWidget(graph_panel, 1)
        graphs_layout.addWidget(recent_panel, 1)
        self._graphs_layout = graphs_layout
        self._graph_panels = (graph_panel, recent_panel)
        self.monitor_panel = QWidget()
        monitor_layout = QVBoxLayout(self.monitor_panel)
        monitor_layout.setContentsMargins(0, 0, 0, 0)
        monitor_layout.setSpacing(12)
        # Fill the right column instead of centering a small fixed square.
        monitor_layout.addWidget(camera_frame, 1)
        self.gauge_cards = {}
        self.gauges_layout = QGridLayout()
        self.gauges_layout.setSpacing(10)
        for index, title in enumerate(("PH Agua", "Temp. Agua", "ORP", "Humedad Aire", "Temp. Aire", "Nivel Agua")):
            card = QFrame()
            card.setProperty("uiCard", True)
            card.setMinimumWidth(0)
            card.setMinimumHeight(112)
            card.setStyleSheet("background-color: #29253D; border: 1px solid #403A59; border-radius: 12px;")
            gauge_layout = QVBoxLayout(card)
            gauge_layout.setContentsMargins(6, 6, 6, 6)
            gauge_layout.addWidget(self.create_circular_gauge(title), 0, Qt.AlignCenter)
            self.gauge_cards[title] = card
            self.gauges_layout.addWidget(card, index // 3, index % 3)
        monitor_layout.addLayout(self.gauges_layout)
        self._dashboard_panels = (self.graphs_panel, self.monitor_panel)
        if content_width >= 700:
            dashboard_layout.addWidget(self.graphs_panel, 0, 0)
            dashboard_layout.addWidget(self.monitor_panel, 0, 1)
            dashboard_layout.setColumnStretch(0, 1)
            dashboard_layout.setColumnStretch(1, 1)
        else:
            for row, widget in enumerate(self._dashboard_panels):
                dashboard_layout.addWidget(widget, row, 0)
        layout.addLayout(dashboard_layout, 1)
        self.camera_frame = camera_frame
        self._layout_width = None

        if defer_load:
            self.refresh_ranges_async()
        else:
            QTimer.singleShot(0, self.refresh_ideal_ranges_from_db)
        self.freshness_timer = QTimer(self)
        self.freshness_timer.setInterval(5000)
        self.freshness_timer.timeout.connect(self.refresh_card_freshness)
        self.freshness_timer.start()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not hasattr(self, "_dashboard_panels"):
            return
        width = max(320, self.width() - 52)
        columns = 6 if width >= 1080 else 3 if width >= 700 else 2 if width >= 430 else 1
        layout_size = (width, self.height())
        if layout_size == self._layout_width:
            return
        self._layout_width = layout_size
        self.responsive_card_columns = columns
        self.responsive_content_width = width
        cards = list(self.cards.values())
        while self.top_cards_layout.count():
            self.top_cards_layout.takeAt(0)
        for column in range(6):
            self.top_cards_layout.setColumnStretch(column, 0)
        for index, card in enumerate(cards):
            self.top_cards_layout.addWidget(card, index // columns, index % columns)
        for column in range(columns):
            self.top_cards_layout.setColumnStretch(column, 1)
        while self.dashboard_layout.count():
            self.dashboard_layout.takeAt(0)
        for column in range(3):
            self.dashboard_layout.setColumnStretch(column, 0)
        if width >= 700:
            self.dashboard_layout.addWidget(self.graphs_panel, 0, 0)
            self.dashboard_layout.addWidget(self.monitor_panel, 0, 1)
            self.dashboard_layout.setColumnStretch(0, 1)
            self.dashboard_layout.setColumnStretch(1, 1)
        else:
            for row, panel in enumerate(self._dashboard_panels):
                self.dashboard_layout.addWidget(panel, row, 0)
        gauge_columns = 3 if width >= 360 else 2
        while self.gauges_layout.count():
            self.gauges_layout.takeAt(0)
        for index, card in enumerate(self.gauge_cards.values()):
            self.gauges_layout.addWidget(card, index // gauge_columns, index % gauge_columns)

    @staticmethod
    def _build_graph_panel(widget, title):
        if isinstance(widget, QLabel):
            if widget.property("presentationFailed"):
                return EmptyStateCard(
                    title,
                    "No se pudo cargar la gráfica. "
                    "Vuelve a abrir la aplicación para reintentar.",
                )
            message = widget.text().strip() or "No hay datos para mostrar"
            return EmptyStateCard(
                title,
                f"{message}. La gráfica aparecerá cuando HydroBox reciba mediciones.",
            )

        # The dashboard heading already names the graph. Give the plot the
        # remaining space and recompute its labels when the canvas is resized.
        if hasattr(widget, 'figure'):
            widget.setMinimumSize(0, 0)
            widget.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
            for axis in widget.figure.axes:
                axis.set_title('')
                axis.tick_params(labelsize=8)
                axis.xaxis.label.set_fontsize(9)
                axis.yaxis.label.set_fontsize(9)
            widget.figure.set_tight_layout({'pad': .7})

        panel = QFrame()
        panel.setProperty("uiCard", True)
        panel.setMinimumWidth(0)
        panel.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(14, 12, 14, 12)
        heading = QLabel(title)
        heading.setProperty("uiRole", "sectionTitle")
        layout.addWidget(heading)
        layout.addWidget(widget, 1)
        return panel

    def release_camera(self):
        """Stop this playback, not B identity or Edge capture/publication."""
        self.camera_controller.stop()
        dialog = getattr(self, "_camera_fullscreen", None)
        if dialog is not None:
            dialog.close()

    def show_camera_fullscreen(self):
        if self._api_source is not None and not self.camera_controller.shared:
            return  # Never open the old separate camera login from an API view.
        dialog = self._camera_fullscreen = QDialog(self.window())
        configure_modal_window(dialog)
        dialog.setWindowTitle("Cámara del cultivo")
        layout = QVBoxLayout(dialog)
        layout.addWidget(TitleBar(dialog))
        preview = QLabel(self.camera_label.text())
        preview.setAlignment(Qt.AlignCenter)
        preview.setWordWrap(True)
        preview.setProperty("uiRole", "sectionTitle")
        preview.setMinimumSize(0, 0)
        preview.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        layout.addWidget(preview, 1)
        identity = QLabel()
        identity.setTextFormat(Qt.PlainText)
        identity.setWordWrap(True)
        layout.addWidget(identity)
        connect = QPushButton("Conectar cámara")
        recovery = None
        if self.camera_recovery_button is not None:
            recovery = QPushButton('Recuperación local')
            recovery.setProperty('variant', 'outline')
            recovery.setStyleSheet('padding: 6px 14px;')
            recovery.clicked.connect(self.parent_app.request_local_recovery)
            layout.addWidget(recovery, 0, Qt.AlignRight)
        def refresh_controls():
            identity.setText(self.camera_controller.identity_text)
            connect.setText("Desconectar cámara" if self.camera_controller.receiver else "Conectar cámara")
            connect.setEnabled(not self.camera_controller.busy)
            if recovery is not None:
                recovery.setVisible(self.camera_controller.recovery_available)
        def toggle_connection():
            if self.camera_controller.receiver:
                self.camera_controller.stop()
            else:
                self.camera_controller.open_login(dialog)
        connect.clicked.connect(toggle_connection)
        self.camera_controller.changed.connect(refresh_controls)
        self.camera_controller.attach_preview(preview)
        refresh_controls()
        layout.addWidget(connect, 0, Qt.AlignRight)
        back = QPushButton("Volver al inicio · Esc")
        back.setProperty("variant", "outline")
        back.clicked.connect(dialog.reject)
        layout.addWidget(back, 0, Qt.AlignRight)
        dialog.showFullScreen()
        dialog.exec_()
        self.camera_controller.changed.disconnect(refresh_controls)
        self.camera_controller.detach_preview()
        dialog.deleteLater()
        self._camera_fullscreen = None

    def hideEvent(self, event):
        if self._defer_ranges:
            self._stop_range_reads_safely()
        if hasattr(self, "camera_controller"):
            self.camera_controller.stop()
        super().hideEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        self._range_accept = True
        if self._defer_ranges and self._range_status == "idle":
            self.refresh_ranges_async()
        if isinstance(self.camera_controller, APILocalCameraController):
            self.camera_controller.connect_camera()

    def closeEvent(self, event):
        self._stop_range_reads_safely()
        super().closeEvent(event)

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
        card.setMinimumSize(150, 132)
        card.setMaximumHeight(210)
        card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Maximum)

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
            QPushButton { min-height: 0; padding: 0; background-color: transparent; border: none; margin: 0; }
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
        title_label.setProperty("uiRole", "sensorTitle")
        title_label.setAlignment(Qt.AlignVCenter)
        title_label.setWordWrap(True)
        title_label.setMinimumWidth(0)
        title_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        title_label.setFont(QFont("Arial", 10, QFont.Bold))

        title_info_layout = QHBoxLayout()
        title_info_layout.setAlignment(Qt.AlignHCenter)
        title_info_layout.setSpacing(4)
        title_info_layout.addWidget(title_label, 1, Qt.AlignVCenter)
        title_info_layout.addWidget(info_button, 0, Qt.AlignVCenter)

        # Centro
        value_label = QLabel(value)
        value_label.setFont(QFont("Arial", 18, QFont.Bold))
        value_label.setMinimumHeight(40)
        value_label.setAlignment(Qt.AlignCenter)

        time_label = QLabel(timestamp)
        time_label.setWordWrap(True)
        time_label.setMinimumWidth(0)
        time_label.setFont(QFont("Arial", 9))
        time_label.setAlignment(Qt.AlignCenter)

        freshness_label = OperationalStatusLabel("Lectura: ")
        freshness_label.setWordWrap(True)
        freshness_label.setMinimumWidth(0)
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
        main_layout.setContentsMargins(8, 8, 8, 8)
        main_layout.setSpacing(4)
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
        if self._api_source is not None:
            return  # Never mix Core/Edge signal payloads into an API presentation.
        controller = getattr(self.parent_app, "control_controller", None)
        if controller is not None and hasattr(self, "_control_session"):
            if (self._control_session is not controller.state.session or controller.state.closing):
                return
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
        if self._api_source is not None:
            try:
                context = self._api_source.context()
            except Exception:
                context = None
            if context is None or (self._api_presented_context is not None and context != self._api_presented_context):
                self._clear_api_monitoring()
                self._clear_crop_ranges()
            self._render_api_readings()
            if self.isVisible() and self._range_accept and not self._range_reader.running:
                self.refresh_ranges_async()
            return
        # Reuse the existing tick for failed READs only. Never cancel a read,
        # queue retries, or resume a hidden/session-invalidated page.
        if (self.isVisible() and self._range_accept
                and self._range_status == "error" and not self._range_reader.running):
            self.refresh_ranges_async()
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
            crops = get_crops(strict=True) or []
            for crop in crops:
                if crop.get('selected') == 1:
                    return crop.get('id'), crop.get('name')
        except Exception as error:
            log_event(LOGGER, logging.ERROR, "desktop.summary.crop.failed",
                      component="summary", operation="selected_crop",
                      exception_type=type(error).__name__, outcome="failed")
        return None, None

    def _clear_crop_ranges(self, message=None):
        self.ideal_ranges = {}
        for title in ("Nivel pH del agua", "Temperatura del aire",
                      "Temperatura del agua", "Humedad del aire", "Nivel ORP"):
            self.tooltips_dict[title] = message or "Rangos de cultivo no disponibles."
        self._recompute_all_card_states()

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
        if getattr(self, "_api_source", None) is not None:
            return self.refresh_ranges_async()
        if hasattr(self, "_range_reader"):
            self._range_generation += 1
            self._range_pending = False
            self._range_reader.cancel_delivery()
        crop_name = None

        if crop_id is None:
            crop_id, crop_name = self._get_selected_crop_from_db()
        else:
            try:
                crops = get_crops(strict=True) or []
                for crop in crops:
                    if crop.get('id') == crop_id:
                        crop_name = crop.get('name')
                        break
            except Exception as error:
                log_event(LOGGER, logging.ERROR, "desktop.summary.crop.failed",
                          component="summary", operation="crop_name",
                          exception_type=type(error).__name__, outcome="failed")
                self._clear_crop_ranges()
                return

        if not crop_id:
            self._clear_crop_ranges()
            LOGGER.info("No hay rangos de cultivo disponibles.")
            return

        try:
            sensors_data = get_sensors_data(crop_id, strict=True) or []
        except Exception as error:
            log_event(LOGGER, logging.ERROR, "desktop.summary.ranges.failed",
                      component="summary", operation="load_ranges",
                      exception_type=type(error).__name__, outcome="failed")
            self._clear_crop_ranges()
            return

        if not crop_name:
            crop_name = "esta hortaliza"

        self._build_tooltips_from_sensors_data(crop_name, sensors_data)
        log_event(LOGGER, logging.INFO, "desktop.summary.ranges.loaded",
                  component="summary", operation="load_ranges", outcome="loaded")
        self._recompute_all_card_states()

    @pyqtSlot(int)
    def on_crop_changed(self, crop_id):
        if self._defer_ranges:
            self.refresh_ranges_async(crop_id)
        else:
            self.refresh_ideal_ranges_from_db(crop_id=crop_id)

    @pyqtSlot(str)
    def on_api_crop_changed(self, crop_key):
        if self._api_source is not None and self._range_accept:
            # Re-read server authority; the signal is not a local selection.
            self.refresh_ranges_async()

    def _range_identity(self):
        if self._api_source is not None:
            return self._api_source.context()
        getter = getattr(self.parent_app, "get_authenticated_user_id", None)
        return getter() if callable(getter) else None

    def _owns_range_result(self, generation, user_id):
        if not self._range_accept or generation != self._range_generation:
            return False
        try:
            return user_id == self._range_identity()
        except Exception as error:
            log_event(LOGGER, logging.ERROR, "desktop.summary.identity.failed",
                      component="summary", operation="delivery",
                      exception_type=type(error).__name__, outcome="failed")
            return False

    def stop_range_reads(self):
        """Detach delivery only; a DB read in flight is not cancelled."""
        self._range_accept = False
        self._range_generation += 1
        self._range_pending = False
        self._range_reader.cancel_delivery()
        self._range_status = "idle"
        self._clear_crop_ranges()
        if self._api_source is not None:
            self._clear_api_monitoring()

    def _stop_range_reads_safely(self):
        try:
            self.stop_range_reads()
        except Exception as error:
            log_event(LOGGER, logging.WARNING, "desktop.summary.cleanup.failed",
                      component="summary", operation="stop_range_reads",
                      exception_type=type(error).__name__, outcome="unconfirmed")

    def refresh_ranges_async(self, crop_id=None):
        self._range_generation += 1
        self._range_crop_id = crop_id
        self._range_pending = True
        self._range_reader.cancel_delivery()
        if self._api_source is None:
            self._clear_crop_ranges("Consultando los rangos del cultivo actual…")
        if not self._range_accept:
            self._range_status = "idle"
            return False
        self._range_status = "loading"
        self.range_refresh_button.setText("Cargando rangos…")
        self.range_refresh_button.setEnabled(False)
        if self._range_reader.running:
            return False
        return self._start_range_read()

    def _start_range_read(self):
        if self._api_source is not None:
            return self._start_api_monitoring_read()
        self._range_pending = False
        generation, crop_id = self._range_generation, self._range_crop_id
        try:
            user_id = self._range_identity()
            query, range_query = get_crops, get_sensors_data
            def snapshot():
                catalog = query(strict=True) or []
                crop = next((item for item in catalog if
                             (item.get("selected") == 1 if crop_id is None else item.get("id") == crop_id)), None)
                if crop is None:
                    return None
                return crop.get("name") or "esta hortaliza", range_query(crop["id"], strict=True) or []
            def loaded(value):
                if not self._owns_range_result(generation, user_id):
                    self._range_status = "idle"
                    return
                try:
                    if value is None:
                        self._clear_crop_ranges("No hay rangos disponibles para el cultivo consultado.")
                        self._range_status = "empty"
                        return
                    self._build_tooltips_from_sensors_data(*value)
                    self._recompute_all_card_states()
                    self._range_status = "ready"
                except Exception as error:
                    self._ranges_failed(error)
            def failed(error):
                if self._owns_range_result(generation, user_id):
                    self._ranges_failed(error)
                else:
                    self._range_status = "idle"
            return self._range_reader.start(snapshot, loaded, failed)
        except Exception as error:
            self._ranges_failed(error)
            self._range_read_finished()
            return False

    def _start_api_monitoring_read(self):
        self._range_pending = False
        generation = self._range_generation
        try:
            source, context = self._api_source, self._range_identity()
            def loaded(snapshot):
                if not self._owns_range_result(generation, context):
                    self._clear_api_monitoring()
                    self._range_status = "idle"
                    return
                try:
                    if snapshot.crop is None:
                        self._clear_crop_ranges("No hay rangos disponibles para el cultivo actual.")
                    else:
                        self._build_tooltips_from_sensors_data(escape(snapshot.crop.name), [
                            {"key": item.sensor.sensor_key, "min": item.minimum, "max": item.maximum}
                            for item in snapshot.ranges])
                    self._api_latest = {item.sensor_key: item for item in snapshot.telemetry.latest}
                    self._api_presented_context = context
                    self._render_api_readings()
                    self._set_api_graphs(snapshot.telemetry)
                    self._range_status = "ready"
                except Exception as error:
                    failed(error)
            def failed(error):
                if self._owns_range_result(generation, context):
                    self._clear_api_monitoring(failed=True)
                    self._ranges_failed(error)
                else:
                    self._clear_api_monitoring()
                    self._range_status = "idle"
            return self._range_reader.start(
                lambda: source.home(expected_generation=context[0]), loaded, failed)
        except Exception as error:
            self._clear_api_monitoring(failed=True)
            self._ranges_failed(error)
            self._range_read_finished()
            return False

    def _render_api_readings(self):
        self.sensor_data = {key: self._api_latest[key].value if key in self._api_latest else None
                            for key in self.title_to_key.values()}
        units = {"ph": "pH", "orp": "mV", "water_temperature": "°C",
                 "water_level": "cm", "air_temperature": "°C", "air_humidity": "%"}
        for title, key in self.title_to_key.items():
            value_label, time_label, freshness_label = self.card_labels[title]
            item = self._api_latest.get(key)
            value_label.setText("—" if item is None else f"{item.value:.2f} {units[key]}")
            time_label.setText("Sin mediciones" if item is None else item.captured_at)
            freshness_label.set_status(self.status_service.telemetry(
                None if item is None else {"value": item.value, "captured_at": item.captured_at}))
            self._apply_card_state(title, None if item is None else item.value)
        for title, key in (("PH Agua", "ph"), ("ORP", "orp"), ("Temp. Agua", "water_temperature"),
                           ("Nivel Agua", "water_level"), ("Temp. Aire", "air_temperature"), ("Humedad Aire", "air_humidity")):
            self.gauges[title].set_value(self.sensor_data[key])

    def _set_api_graphs(self, telemetry, *, failed=False):
        data = ("error",) if failed else None if telemetry is None else (telemetry.averages, telemetry.recent)
        if data == self._api_graph_data:
            return  # Only avoid repainting identical widget data; no read cache.
        self._api_graph_data = data
        averages = {} if telemetry is None else {item.sensor_key: item.value for item in telemetry.averages}
        rows = [] if telemetry is None else [
            {**{key: next((item.value for item in measurement.readings if item.sensor_key == key), None)
                for key in self.title_to_key.values()},
             "captured_at": datetime.fromisoformat(measurement.captured_at.replace("Z", "+00:00")).astimezone(timezone.utc).replace(tzinfo=None)}
            for measurement in telemetry.recent]
        if failed:
            message = "No se pudieron consultar las mediciones. Se reintentará automáticamente mientras Inicio esté abierto."
            top, bottom = EmptyStateCard("Promedio de mediciones", message), EmptyStateCard("Mediciones recientes", message)
            replacements = top, bottom
        else:
            top, bottom = create_bar_graph(averages=averages), create_line_graph(rows=rows)
            widgets = ((top, "Promedio de mediciones"), (bottom, "Mediciones recientes"))
            replacements = tuple(
                EmptyStateCard(title, "No se pudo dibujar la gráfica. Se reintentará automáticamente mientras Inicio esté abierto.")
                if widget.property("presentationFailed") else self._build_graph_panel(widget, title)
                for widget, title in widgets)
            if any(widget.property("presentationFailed") for widget, _title in widgets):
                self._api_graph_data = ("render-error",)  # The next timer retries rendering even for unchanged data.
        for old, new in zip(self._graph_panels, replacements):
            new.setMinimumHeight(210)
            self._graphs_layout.replaceWidget(old, new)
            old.hide()
            old.deleteLater()
        self.graph_canvas_top, self.graph_canvas_bottom = top, bottom
        self._graph_panels = replacements

    def _clear_api_monitoring(self, *, failed=False):
        self._api_latest = {}
        self._api_presented_context = None
        self._clear_crop_ranges()
        self._render_api_readings()
        self._set_api_graphs(None, failed=failed)

    def _ranges_failed(self, error):
        log_event(LOGGER, logging.ERROR, "desktop.summary.ranges.failed",
                  component="summary", operation="load_ranges",
                  exception_type=type(error).__name__, outcome="failed")
        self._clear_crop_ranges("Rangos de cultivo no disponibles. Se reintentará automáticamente mientras Inicio esté abierto.")
        self._range_status = "error"

    def _range_read_finished(self):
        if self._range_reader.running:
            return
        if self._range_pending and self._range_accept:
            self._start_range_read()
            return
        self.range_refresh_button.setText("Actualizar rangos")
        self.range_refresh_button.setEnabled(True)
        self.range_refresh_button.setToolTip(
            "Rangos no disponibles. Se reintentará automáticamente; también puedes pulsar para reintentar ahora."
            if self._range_status == "error" else "Consultar los rangos del cultivo actual."
        )

    def create_circular_gauge(self, title="Gauge"):
        class CircularGauge(QWidget):
            def __init__(self, title="Gauge"):
                super().__init__()
                self.value = 0.0
                self.valid = False
                self.title = title
                self.setFixedSize(94, 94)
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

                painter.setPen(Qt.white)
                font = QFont("Candara", 8)
                painter.setFont(font)
                painter.drawText(0, int(center.y()) - 12, rect.width(), 18, Qt.AlignCenter, self.title)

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

                painter.setPen(QPen(QBrush(gradient), 8))
                painter.drawArc(arc_rect, 225 * 16, -270 * 16)

                if getattr(self, "valid", True):
                    angle = 225 - (self.value - 15) / 20 * 270
                    angle_rad = math.radians(angle)

                    needle_length = radius - 10
                    needle_x = center.x() + needle_length * math.cos(angle_rad)
                    needle_y = center.y() - needle_length * math.sin(angle_rad)
                    painter.setPen(QPen(Qt.white, 2))
                    painter.drawLine(QPointF(center), QPointF(needle_x, needle_y))

                font.setPointSize(8)
                painter.setFont(font)
                painter.drawText(
                    0, int(center.y()) + 8,
                    rect.width(), 18,
                    Qt.AlignCenter,
                    f"{self.value:.1f}" if self.valid else "—"
                )

        gauge = CircularGauge(title)
        self.gauges[title] = gauge
        return gauge
