import logging
import os
import tempfile
from pathlib import Path
from datetime import datetime
from PyQt5.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QProgressBar,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QToolTip,
    QVBoxLayout,
    QWidget,
)
from PyQt5.QtCore import QPoint, QRect, QSize, Qt
from PyQt5.QtGui import QIcon, QPixmap

from models.database import (
    get_all_measurements,
    get_measurements_by_month,
    get_measurements_by_quarter,
    get_measurements_by_semester,
    get_measurements_by_year,
    get_monthly_averages,
    get_weekly_averages,
    get_all_averages,
    get_date_ranges,
)
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
from matplotlib import rcParams
import numpy as np
from reportlab.lib.pagesizes import landscape, letter
from reportlab.platypus import Table, TableStyle
from reportlab.lib import colors
from reportlab.pdfgen import canvas

from views.display import sharp_pixmap
from views.ui_components import EmptyStateCard, exec_message_box
from config.logging_config import get_logger, log_event
from views.history_reads import HistoryReadLifecycle

LOGGER = get_logger(__name__)

class HistoryView(HistoryReadLifecycle, QWidget):
    def __init__(self, parent_app, embed=None, *, defer_load=False):
        super().__init__(parent_app)
        self.parent_app = parent_app
        self.current_filter = None
        self._init_history_reads(defer_load)
        self.init_ui()
        measurement_signal = getattr(
            self.parent_app,
            "edge_measurement_saved",
            None,
        )
        if measurement_signal is not None:
            measurement_signal.connect(self.on_new_measurement)

    def init_ui(self):

        self.all_data = []
        self.current_page = 0
        self.records_per_page = 15
        self.setStyleSheet("""
            QLabel#Title {
                font-size: 32px;
                font-weight: bold;
                color: white;
                margin-top: 20px;
                margin-bottom: 20px;
                font-family: 'Candara';
            }
            QLabel#Subtitle {
                font-size: 22px;
                font-weight: bold;
                color: white;
                margin-top: 10px;
                font-family: 'Candara';
            }
            QPushButton {
                padding: 5px 10px;
                border-radius: 10px;
                background-color: #4A90E2;
                color: white;
            }
            QPushButton:hover {
                background-color: #357ABD;
            }
            QComboBox {
                padding: 5px;
                border-radius: 10px;
                background-color: #2E2E3A;
                color: white;
            }
            QTableWidget {
                gridline-color: #7FD1B9;
                color: white;
                border: none;
            }
        """)

        layout = QVBoxLayout(self)

        # --- Cuadro Historial ---
        history_frame = QFrame()
        history_frame.setStyleSheet("background-color: #27243A; border-radius: 10px;")
        history_frame.setContentsMargins(20, 10, 20, 20)
        self.history_layout = QVBoxLayout(history_frame)

        # --- Layout para el título y los botones ---
        title_buttons_layout = QHBoxLayout()


        # Buscar ícono según el nombre
        icon_path = "assets/icons/history.svg"

        # Icono PNG al lado izquierdo del nombre
        icon_label = QLabel()
        icon_pixmap = QPixmap(icon_path)

        if icon_pixmap.isNull():
            print(f"⚠️ No se pudo cargar el ícono: {icon_path}")

        # Escalar sin recortar
        icon_label.setPixmap(sharp_pixmap(icon_path, 28, self))
        icon_label.setContentsMargins(10, 0, 0, 0)
        icon_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Minimum)
        icon_label.setAlignment(Qt.AlignCenter)

        history_title = QLabel("Historial")
        history_title.setObjectName("Title")
        title_buttons_layout.addWidget(icon_label)
        title_buttons_layout.addWidget(history_title, alignment=Qt.AlignVCenter)
        title_buttons_layout.addStretch(1) # Empuja los widgets siguientes a la derecha

        top_buttons_layout = QHBoxLayout()

        self.pdf_button = QPushButton("Exportar PDF")
        self.pdf_button.setIcon(QIcon("assets/icons/export-pdf.svg"))
        self.pdf_button.setIconSize(QSize(20, 20))
        self.pdf_button.setCursor(Qt.PointingHandCursor)
        self.pdf_button.setAttribute(Qt.WA_AlwaysShowToolTips)
        self.pdf_button.setToolTip("Exportar el periodo visible a PDF")
        self.pdf_button.setEnabled(False)
        self.pdf_button.setStyleSheet("""
            QPushButton {
                background-color: #29253D;
                border: 1px solid #AAA5BA;
                border-radius: 8px;
                color: white;
            }

            QPushButton:hover {
                background-color: #444;
                border-radius: 20px;
            }
            QPushButton:disabled {
                color: #AAA5BA;
                background-color: #171522;
                border-color: #403A59;
            }
        """)

        self.filter_combo = QComboBox()
        self.filter_combo.setStyleSheet("""
            QComboBox {
                padding: 5px 34px 5px 10px;
                border: 4px solid #60D4B8;
                border-radius: 10px;
                background-color: #1E1E2E;
                color: white;
                margin-right: 5px;
            }
            QComboBox::drop-down {
                border: none;
                width: 30px;
                subcontrol-origin: padding;
                subcontrol-position: top right;
            }
            QComboBox::down-arrow {
                image: url(assets/icons/arrow-down.svg);
                width: 12px;
                height: 12px;
            }
            QComboBox:hover {
                border-color: #357ABD;
            }
            QComboBox QAbstractItemView {
                background-color: #1E1E2E;
                color: white;
                selection-background-color: #357ABD;
                selection-color: white;
            }
            QComboBox QAbstractItemView::item:hover {
                font-weight: bold;
            }
        """)

        self.filter_combo.addItems([
            "Todo", "Mes anterior", "Último trimestre", "Último semestre", "Último año"
        ])

        self.history_refresh_button = QPushButton("Actualizar")
        self.history_refresh_button.clicked.connect(lambda: self.populate_table(force=True))
        self.history_refresh_button.setCursor(Qt.PointingHandCursor)
        top_buttons_layout.addWidget(self.history_refresh_button)
        top_buttons_layout.addWidget(self.pdf_button)
        top_buttons_layout.addWidget(self.filter_combo)

        title_buttons_layout.addLayout(top_buttons_layout) # Añadir el layout de botones al layout título-botones

        self.filter_combo.currentIndexChanged.connect(self.populate_table)

        # --- Lista de dispositivos ---
        self.history_sections_layout = QVBoxLayout()
        self.history_sections_layout.setSpacing(15)

        # --- Cuadro Tabla ---
        self.create_table_frame()

        self.history_layout.addLayout(title_buttons_layout) # Añadir el layout combinado al historial_layout
        self.read_progress = QProgressBar()
        self.read_progress.setRange(0, 0)
        self.read_progress.setTextVisible(False)
        self.read_progress.setMaximumHeight(4)
        self.read_progress.hide()
        self.history_layout.addWidget(self.read_progress)
        self.history_layout.addLayout(self.history_sections_layout)
        self.history_layout.addStretch(1)

        layout.addWidget(history_frame)

        self.pdf_button.clicked.connect(self.generate_pdf)
        self.populate_history_sections()
        self.filter_combo.setCurrentText("Mes anterior")
        self.populate_table()

    def on_new_measurement(self, payload: dict):
        if self._defer_load and not self._accept_reads:
            return
        if getattr(self, "_refresh_pending", False):
            return
        self._refresh_pending = True
        self._refresh_timer.start()

    def _do_refresh_history(self):
        try:
            if self._defer_load and not self._accept_reads:
                return
            self.populate_table(force=True)
        finally:
            self._refresh_pending = False



    def create_table_frame(self):
        """Crea el frame de la tabla que se usará para 'Datos con tabla'"""
        self.record_frame = QFrame()
        self.record_frame.setProperty("uiCard", True)
        record_layout = QVBoxLayout(self.record_frame)
        record_layout.setContentsMargins(20, 18, 20, 20)
        record_layout.setSpacing(14)
        record_layout.setAlignment(Qt.AlignCenter)

        self.table_title = QLabel("Registro de datos")
        self.table_title.setObjectName("Subtitle")

        self.table = QTableWidget()
        self.table.setColumnCount(7)
        self.table.setStyleSheet("""
            QHeaderView::section {
                background: #60D4B8;
                color: black;
                padding: 5px;
                border: none;
                font-weight: bold;
            }

            QTableCornerButton::section {
                background-color: #1f2232;
                border: none;
            }
        """)
        self.table.setHorizontalHeaderLabels(["pH", "ORP", "Temperatura del agua", "Nivel del agua",
                                            "Temperatura ambiente", "Humedad", "Fecha y hora"])
        self.table.horizontalHeader().setFixedHeight(35)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.table.setMinimumHeight(430)

        record_layout.addWidget(self.table_title, alignment=Qt.AlignCenter)
        record_layout.addSpacing(20)
        self.empty_table_state = EmptyStateCard(
            "No hay mediciones en este periodo",
            "Los registros aparecerán aquí cuando HydroBox reciba datos para el filtro seleccionado.",
        )
        self.empty_table_state.setMinimumHeight(430)
        self.empty_table_state.setSizePolicy(
            QSizePolicy.Expanding,
            QSizePolicy.Expanding,
        )
        self.empty_table_state.hide()
        record_layout.addWidget(self.empty_table_state, 1)
        record_layout.addWidget(self.table, 1)

        self.pagination_layout = QHBoxLayout()
        self.pagination_layout.setAlignment(Qt.AlignCenter)

        self.previous_button = QPushButton("← Anterior")
        self.next_button = QPushButton("Siguiente →")
        self.previous_button.setStyleSheet("""
            QPushButton {
                background-color: #27243A;
                color: white;
                padding: 8px 16px;
                border-radius: 10px;
                border: 4px solid #60D4B8;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #357ABD;
            }
        """)

        self.next_button.setStyleSheet("""
            QPushButton {
                background-color: #27243A;
                color: white;
                padding: 8px 16px;
                border-radius: 10px;
                border: 4px solid #60D4B8;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #357ABD;
            }
        """)

        self.previous_button.clicked.connect(self.previous_page)
        self.next_button.clicked.connect(self.next_page)

        self.pagination_layout.addWidget(self.previous_button)
        self.pagination_layout.addWidget(self.next_button)

        record_layout.addLayout(self.pagination_layout)

    def populate_history_sections(self):
        display_modes = ["Datos con gráficas", "Datos con tabla"]
        self.arrow_buttons = {}  # Diccionario para guardar los botones de flecha
        self.content_frames = {} # Diccionario para guardar los frames de contenido


        self.section_icons = {
            "Datos con gráficas": "assets/img/chart.png",
            "Datos con tabla": "assets/img/table.png"
        }

        for name in display_modes:
            # --- Frame exterior ---
            outer_frame = QFrame()
            outer_frame.setFixedHeight(75)
            outer_frame.setStyleSheet("""
                QFrame {
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                        stop:0 #60D4B8, stop:1 #1E2233);
                    border-radius: 35px;
                    padding: 2px;
                }
            """)

            # --- Frame interior ---
            section_frame = QFrame()
            section_frame.setStyleSheet("""
                background-color: #1f2232;
                border-radius: 35px;
            """)
            section_frame.setFixedHeight(70)
            section_layout = QHBoxLayout(section_frame)
            section_layout.setContentsMargins(20, 10, 20, 10)

                    # Buscar ícono según el nombre
            icon_path = self.section_icons.get(name, "assets/img/logo.png")

            # Icono PNG al lado izquierdo del nombre
            icon_label = QLabel()
            icon_pixmap = QPixmap(icon_path)

            if icon_pixmap.isNull():
                print(f"⚠️ No se pudo cargar el ícono: {icon_path}")

            # Escalar sin recortar
            icon_label.setPixmap(icon_pixmap.scaledToHeight(32, Qt.SmoothTransformation))
            icon_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Minimum)
            icon_label.setAlignment(Qt.AlignCenter)

            name_label = QLabel(name)
            name_label.setStyleSheet("color: white; font-weight: bold; font-size: 16px;")

            # Botón de flecha
            arrow_button = QPushButton()
            arrow_button.setIcon(QIcon("assets/icons/arrow-down.svg"))
            arrow_button.setIconSize(QSize(16, 16))
            arrow_button.setFixedSize(30, 30)
            arrow_button.setStyleSheet("""
                QPushButton {
                    background-color: transparent;
                    border: none;
                    padding: 0;
                    min-height: 30px;
                    max-height: 30px;
                }
                QPushButton:hover {
                    background-color: #444;
                    border-radius: 15px;
                }
            """)
            self.arrow_buttons[name] = arrow_button # Guardar referencia al botón

            # Configurar el frame de contenido
            if name == "Datos con gráficas":
                content_frame = QFrame()
                content_frame.setObjectName("graphics_content")
                content_frame.setStyleSheet("background-color: #1f2232; border-radius: 15px;")
                content_frame.setMinimumHeight(260)
                content_frame.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
                content_layout = QVBoxLayout(content_frame)
                content_layout.setContentsMargins(20, 16, 20, 20)
                content_layout.setSpacing(12)

                # --- Crear header con título y botón de info ---
                header_widget = QWidget()
                header_layout = QHBoxLayout(header_widget)
                header_layout.setContentsMargins(0, 0, 0, 0)

                # Botón de información
                info_button = QPushButton()
                info_icon = QIcon("assets/icons/info.svg")
                pixmap = info_icon.pixmap(QSize(28, 28))
                info_button.setIcon(QIcon(pixmap))
                info_button.setFixedSize(30, 30)
                info_button.setIconSize(QSize(18, 18))
                info_button.setStyleSheet("""
                    QPushButton {
                        background-color: transparent;
                        border: none;
                        min-height: 0;
                        padding: 0;
                    }
                    QPushButton:hover {
                        background-color: #444;
                        border-radius: 15px;
                    }
                """)

                # Definir una clase personalizada para manejar el evento hover
                class InfoButtonEnterEvent:
                    def __init__(self, button):
                        self.button = button

                    def enterEvent(self, event):
                        QToolTip.showText(
                            self.button.mapToGlobal(QPoint(0, 20)),  # Posición arriba del botón
                            """
                            <span style='font-size: 12pt; color: white;'>
                            <b>Información sobre las gráficas:</b><br><br>
                            Los valores mostrados en las gráficas están promediados<br>
                            según el filtro de tiempo seleccionado:<br><br>
                            • <b>Todo:</b> Promedio general<br>
                            • <b>Mes anterior:</b> Promedio del último mes<br>
                            • <b>Último trimestre:</b> Promedio de los últimos 3 meses<br>
                            • <b>Último semestre:</b> Promedio de los últimos 6 meses<br>
                            • <b>Último año:</b> Promedio de los últimos 12 meses<br>
                            </span>
                            """,
                            self.button,
                            QRect(),  # Área de activación
                            0  # Tiempo visible (0 = hasta que el mouse se mueva)
                        )
                        super(type(self.button), self.button).enterEvent(event)

                # Aplicar el evento personalizado al botón
                info_button.enterEvent = InfoButtonEnterEvent(info_button).enterEvent

                header_layout.addStretch()
                header_layout.addWidget(info_button)

                # --- Contenedor de gráficas ---
                graphics_container = QWidget()
                graphics_container.setStyleSheet("background-color: #1f2232;")
                graphics_layout = QVBoxLayout(graphics_container)
                graphics_layout.setContentsMargins(8, 0, 8, 8)
                graphics_layout.setSpacing(14)

                self.graphics_empty_state = EmptyStateCard(
                    "No hay mediciones para graficar",
                    "Selecciona otro periodo o espera a que HydroBox reciba nuevas mediciones.",
                )
                self.graphics_empty_state.hide()

                # Configurar estilo de matplotlib
                rcParams['axes.facecolor'] = '#1f2232'
                rcParams['axes.edgecolor'] = 'white'
                rcParams['axes.labelcolor'] = 'white'
                rcParams['xtick.color'] = 'white'
                rcParams['ytick.color'] = 'white'
                rcParams['text.color'] = 'white'

                # Gráfica 1: pH y ORP
                fig1 = Figure(figsize=(10, 4), facecolor='#1f2232')
                canvas1 = FigureCanvas(fig1)
                ax1 = fig1.add_subplot(111)
                ax1_orp = ax1.twinx()
                ax1.set_title('Variación de pH y ORP', color='white')
                ax1.set_xlabel('Muestras')
                ax1.set_ylabel('pH')
                ax1_orp.set_ylabel('ORP (mV)', color='#4A90E2')
                ax1.grid(True, color='#444')

                # Gráfica 2: Temperaturas
                fig2 = Figure(figsize=(10, 4), facecolor='#1f2232')
                canvas2 = FigureCanvas(fig2)
                ax2 = fig2.add_subplot(111)
                ax2.set_title('Temperaturas (Agua y Ambiente)', color='white')
                ax2.set_xlabel('Muestras')
                ax2.set_ylabel('°C')
                ax2.grid(True, color='#444')

                # Gráfica 3: Humedad y Nivel de agua
                fig3 = Figure(figsize=(10, 4), facecolor='#1f2232')
                canvas3 = FigureCanvas(fig3)
                ax3 = fig3.add_subplot(111)
                ax3.set_title('Humedad y Nivel de agua', color='white')
                ax3.set_xlabel('Muestras')
                ax3.set_ylabel('Valores')
                ax3.grid(True, color='#444')

                # Añadir las gráficas al layout
                graphics_layout.addWidget(canvas1)
                graphics_layout.addWidget(canvas2)
                graphics_layout.addWidget(canvas3)

                # Añadir el contenedor al layout principal
                content_layout.addWidget(header_widget)
                content_layout.addWidget(self.graphics_empty_state)
                content_layout.addWidget(graphics_container)
                self.graphics_container = graphics_container

                self.content_frames[name] = content_frame
                arrow_button.clicked.connect(lambda checked, frame=content_frame, button=arrow_button, mode=name:
                                            self.toggle_content_frame(frame, button, mode))
                self.history_sections_layout.addWidget(outer_frame)
                self.history_sections_layout.addWidget(content_frame)
                content_frame.hide()

                # Guardar referencias para actualizar datos
                self.fig1 = fig1
                self.ax1 = ax1
                self.ax1_orp = ax1_orp
                self.canvas1 = canvas1
                self.fig2 = fig2
                self.ax2 = ax2
                self.canvas2 = canvas2
                self.fig3 = fig3
                self.ax3 = ax3
                self.canvas3 = canvas3
            else: # nombre == "Datos con tabla"
                table_content_frame = QFrame()
                table_content_frame.setObjectName("table_content")
                table_content_frame.setStyleSheet("background-color: #1f2232; border-radius: 15px;")
                table_content_frame.setMinimumHeight(260)
                table_content_frame.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
                table_content_layout = QVBoxLayout(table_content_frame)
                table_content_layout.addWidget(self.record_frame)
                self.content_frames[name] = table_content_frame
                arrow_button.clicked.connect(lambda checked, frame=table_content_frame, button=arrow_button, mode=name:
                                        self.toggle_content_frame(frame, button, mode))
                self.history_sections_layout.addWidget(outer_frame)
                self.history_sections_layout.addWidget(table_content_frame)
                table_content_frame.hide()

            buttons_layout = QHBoxLayout()
            buttons_layout.setSpacing(10)
            buttons_layout.addWidget(arrow_button, alignment=Qt.AlignVCenter)


            section_layout.addWidget(icon_label)
            section_layout.addWidget(name_label)
            section_layout.addStretch()
            section_layout.addLayout(buttons_layout)

            # Asignar el interior al exterior
            outer_layout = QVBoxLayout(outer_frame)
            outer_layout.setContentsMargins(0, 0, 0, 0)
            outer_layout.addWidget(section_frame)

    def toggle_content_frame(self, current_frame, current_button, current_name):
        """Alterna la visibilidad del frame de contenido, cerrando el otro si está abierto"""
        # Si el frame actual está visible, lo ocultamos
        if current_frame.isVisible():
            current_frame.hide()
            current_button.setIcon(QIcon("assets/icons/arrow-down.svg"))
        else:
            # Primero cerramos cualquier otro frame que esté abierto
            for name, frame in self.content_frames.items():
                if name != current_name and frame.isVisible():
                    frame.hide()
                    self.arrow_buttons[name].setIcon(QIcon("assets/icons/arrow-down.svg"))

            # Luego mostramos el frame actual
            current_frame.show()
            current_button.setIcon(QIcon("assets/icons/arrow-up.svg"))

    def show_error_message(self, message):
        self.graphics_container.hide()
        self.graphics_empty_state.message_label.setText(message)
        self.graphics_empty_state.show()

        # Limpiar datos previos sin representar tres gráficas vacías.
        for ax in [self.ax1, self.ax2, self.ax3]:
            ax.clear()
            ax.set_facecolor('#1f2232')
        if hasattr(self, "ax1_orp"):
            self.ax1_orp.clear()
            self.ax1_orp.set_facecolor('#1f2232')

        self.canvas1.draw()
        self.canvas2.draw()
        self.canvas3.draw()

        # Un conjunto vacío es un estado normal; no interrumpir al usuario
        # con un modal durante la construcción inicial de HomeView.

    def update_graphs(self, data, *, snapshot=None):
        """Actualiza las gráficas con los datos proporcionados"""
        if not data:
            return

        self.graphics_empty_state.hide()
        self.graphics_container.show()

        filter_name = snapshot["filter"] if snapshot is not None else self.filter_combo.currentText()

        # Configuración inicial de ejes Y para todas las gráficas
        self.ax1.clear()
        self.ax1_orp.clear()
        self.ax2.clear()
        self.ax3.clear()

        try:
            if filter_name == "Todo":
                # Obtener promedios generales
                averages = snapshot["values"] if snapshot is not None else get_all_averages(strict=True)
                if averages and all(p is not None for p in averages):
                    avg_ph, avg_orp, avg_water_temperature, avg_water_level, avg_air_temperature, avg_air_humidity = averages

                    # Configuración común para gráficas de barras
                    bar_width = 0.35
                    index = np.arange(2)  # Dos grupos de barras

                    # Gráfica 1 (pH y ORP)
                    self.ax1.bar(index[0], avg_ph, bar_width, color='#60D4B8', label='pH')
                    self.ax1_orp.bar(index[1], avg_orp, bar_width, color='#4A90E2', label='ORP')
                    self.ax1.set_title('Promedios de PH y ORP', color='white')
                    self.ax1.set_xticks(index)
                    self.ax1.set_xticklabels(['Sensor PH', 'Sensor ORP'], color='white')
                    self.ax1.set_ylabel('pH')
                    self.ax1_orp.set_ylabel('ORP (mV)', color='#4A90E2')
                    self._set_dual_axis_legend()

                    # Añadir etiquetas de valores
                    self.ax1.text(0, avg_ph, f"{avg_ph:.2f}", ha='center', va='bottom', color='white')
                    self.ax1_orp.text(1, avg_orp, f"{avg_orp:.2f}", ha='center', va='bottom', color='white')

                    # Gráfica 2 (Temperaturas)
                    self.ax2.bar(index[0], avg_water_temperature, bar_width, color='#60D4B8', label='Temp Agua')
                    self.ax2.bar(index[1], avg_air_temperature, bar_width, color='#4A90E2', label='Temp Ambiente')
                    self.ax2.set_title('Promedios de Temperaturas', color='white')
                    self.ax2.set_xticks(index)
                    self.ax2.set_xticklabels(['Temp Agua', 'Temp Ambiente'], color='white')
                    self.ax2.legend()

                    # Añadir etiquetas de valores
                    for i, val in enumerate([avg_water_temperature, avg_air_temperature]):
                        self.ax2.text(i, val, f"{val:.2f}", ha='center', va='bottom', color='white')

                    # Gráfica 3 (Humedad y Nivel)
                    self.ax3.bar(index[0], avg_air_humidity, bar_width, color='#60D4B8', label='Humedad')
                    self.ax3.bar(index[1], avg_water_level, bar_width, color='#4A90E2', label='Nivel Agua')
                    self.ax3.set_title('Promedios de Humedad y Nivel', color='white')
                    self.ax3.set_xticks(index)
                    self.ax3.set_xticklabels(['Humedad', 'Nivel Agua'], color='white')
                    self.ax3.legend()

                    # Añadir etiquetas de valores
                    for i, val in enumerate([avg_air_humidity, avg_water_level]):
                        self.ax3.text(i, val, f"{val:.2f}", ha='center', va='bottom', color='white')

            elif filter_name == "Mes anterior":
                weeks_data = snapshot["values"] if snapshot is not None else get_weekly_averages(strict=True)
                if weeks_data and len(weeks_data) > 0 and all(all(v is not None for v in s) for s in weeks_data):
                    week_labels = snapshot["labels"] if snapshot is not None else get_date_ranges(weeks=True)
                    ph_values = [s[0] for s in weeks_data]
                    orp_values = [s[1] for s in weeks_data]
                    water_temperature_values = [s[2] for s in weeks_data]
                    air_temperature_values = [s[4] for s in weeks_data]
                    humidity_values = [s[5] for s in weeks_data]
                    water_level_values = [s[3] for s in weeks_data]

                    # Gráfica 1 (pH y ORP)
                    self.ax1.plot(week_labels, ph_values, 'o-', color='#60D4B8', label='pH')
                    self.ax1_orp.plot(week_labels, orp_values, 'o-', color='#4A90E2', label='ORP')
                    self.ax1.set_title('Variación semanal de PH y ORP', color='white')
                    self.ax1.set_ylabel('pH')
                    self.ax1_orp.set_ylabel('ORP (mV)', color='#4A90E2')
                    self._set_dual_axis_legend()

                    # Añadir etiquetas de valores
                    for i, (ph, orp) in enumerate(zip(ph_values, orp_values)):
                        if ph is not None and orp is not None:
                            self.ax1.annotate(
                                f"{ph:.2f}", (i, ph), xytext=(0, 8),
                                textcoords="offset points", ha='center', color='white'
                            )
                            self.ax1_orp.annotate(
                                f"{orp:.2f}", (i, orp), xytext=(0, -14),
                                textcoords="offset points", ha='center', color='#8EC5FF'
                            )

                    # Gráfica 2 (Temperaturas)
                    self.ax2.plot(week_labels, water_temperature_values, 'o-', color='#60D4B8', label='Temp Agua')
                    self.ax2.plot(week_labels, air_temperature_values, 'o-', color='#4A90E2', label='Temp Ambiente')
                    self.ax2.set_title('Variación semanal de Temperaturas', color='white')
                    self.ax2.legend()

                    # Añadir etiquetas de valores
                    for i, (water_temperature, air_temperature) in enumerate(zip(water_temperature_values, air_temperature_values)):
                        if water_temperature is not None and air_temperature is not None:
                            self.ax2.text(i, water_temperature, f"{water_temperature:.2f}", ha='center', va='bottom', color='white')
                            self.ax2.text(i, air_temperature, f"{air_temperature:.2f}", ha='center', va='bottom', color='white')

                    # Gráfica 3 (Humedad y Nivel)
                    self.ax3.plot(week_labels, humidity_values, 'o-', color='#60D4B8', label='Humedad')
                    self.ax3.plot(week_labels, water_level_values, 'o-', color='#4A90E2', label='Nivel Agua')
                    self.ax3.set_title('Variación semanal de Humedad y Nivel', color='white')
                    self.ax3.legend()

                    # Añadir etiquetas de valores
                    for i, (humidity, water_level) in enumerate(zip(humidity_values, water_level_values)):
                        if humidity is not None and water_level is not None:
                            self.ax3.text(i, humidity, f"{humidity:.2f}", ha='center', va='bottom', color='white')
                            self.ax3.text(i, water_level, f"{water_level:.2f}", ha='center', va='bottom', color='white')

            elif filter_name in ["Último trimestre", "Último semestre", "Último año"]:
                months = 3 if filter_name == "Último trimestre" else 6 if filter_name == "Último semestre" else 12
                months_data = snapshot["values"] if snapshot is not None else get_monthly_averages(months, strict=True)
                if months_data and len(months_data) > 0 and all(all(v is not None for v in m) for m in months_data):
                    month_labels = snapshot["labels"] if snapshot is not None else get_date_ranges(months=months)
                    ph_values = [s[0] for s in months_data]
                    orp_values = [s[1] for s in months_data]
                    water_temperature_values = [s[2] for s in months_data]
                    air_temperature_values = [s[4] for s in months_data]
                    humidity_values = [s[5] for s in months_data]
                    water_level_values = [s[3] for s in months_data]

                    # Gráfica 1 (pH y ORP)
                    self.ax1.plot(month_labels, ph_values, 'o-', color='#60D4B8', label='pH')
                    self.ax1_orp.plot(month_labels, orp_values, 'o-', color='#4A90E2', label='ORP')
                    self.ax1.set_title(f'Variación mensual de PH y ORP ({filter_name.lower()})', color='white')
                    self.ax1.set_ylabel('pH')
                    self.ax1_orp.set_ylabel('ORP (mV)', color='#4A90E2')
                    self._set_dual_axis_legend()

                    # Añadir etiquetas de valores
                    for i, (ph, orp) in enumerate(zip(ph_values, orp_values)):
                        if ph is not None and orp is not None:
                            self.ax1.annotate(
                                f"{ph:.2f}", (i, ph), xytext=(0, 8),
                                textcoords="offset points", ha='center', color='white'
                            )
                            self.ax1_orp.annotate(
                                f"{orp:.2f}", (i, orp), xytext=(0, -14),
                                textcoords="offset points", ha='center', color='#8EC5FF'
                            )

                    # Gráfica 2 (Temperaturas)
                    self.ax2.plot(month_labels, water_temperature_values, 'o-', color='#60D4B8', label='Temp Agua')
                    self.ax2.plot(month_labels, air_temperature_values, 'o-', color='#4A90E2', label='Temp Ambiente')
                    self.ax2.set_title(f'Variación mensual de Temperaturas ({filter_name.lower()})', color='white')
                    self.ax2.legend()

                    # Añadir etiquetas de valores
                    for i, (water_temperature, air_temperature) in enumerate(zip(water_temperature_values, air_temperature_values)):
                        if water_temperature is not None and air_temperature is not None:
                            self.ax2.text(i, water_temperature, f"{water_temperature:.2f}", ha='center', va='bottom', color='white')
                            self.ax2.text(i, air_temperature, f"{air_temperature:.2f}", ha='center', va='bottom', color='white')

                    # Gráfica 3 (Humedad y Nivel)
                    self.ax3.plot(month_labels, humidity_values, 'o-', color='#60D4B8', label='Humedad')
                    self.ax3.plot(month_labels, water_level_values, 'o-', color='#4A90E2', label='Nivel Agua')
                    self.ax3.set_title(f'Variación mensual de Humedad y Nivel ({filter_name.lower()})', color='white')
                    self.ax3.legend()

                    # Añadir etiquetas de valores
                    for i, (humidity, water_level) in enumerate(zip(humidity_values, water_level_values)):
                        if humidity is not None and water_level is not None:
                            self.ax3.text(i, humidity, f"{humidity:.2f}", ha='center', va='bottom', color='white')
                            self.ax3.text(i, water_level, f"{water_level:.2f}", ha='center', va='bottom', color='white')

        except Exception as error:
            log_event(LOGGER, logging.ERROR, "desktop.history.graphs.failed",
                      component="history", operation="update_graphs",
                      exception_type=type(error).__name__, outcome="failed")
            self.current_filter = None
            self.pdf_button.setEnabled(False)
            self.pdf_button.setToolTip("No se pudo preparar el PDF. Cambia de periodo para reintentar.")
            self.show_error_message("No se pudieron actualizar las gráficas. Cambia de periodo para reintentar.")
            return

        # Configuración común para todas las gráficas
        for ax in [self.ax1, self.ax2, self.ax3]:
            ax.grid(True, color='#403A59', linewidth=0.7, alpha=0.65)
            ax.set_facecolor('#1f2232')
            ax.tick_params(axis='x', colors='white', rotation=0)  # Texto horizontal
            ax.tick_params(axis='y', colors='white')
            for spine in ax.spines.values():
                spine.set_color('#514A69')
        self.ax1_orp.tick_params(axis='y', colors='#4A90E2')
        self.ax1_orp.set_facecolor('none')
        for spine in self.ax1_orp.spines.values():
            spine.set_color('#514A69')

        # Redibujar las gráficas
        self.canvas1.draw()
        self.canvas2.draw()
        self.canvas3.draw()

    def _set_dual_axis_legend(self):
        handles_left, labels_left = self.ax1.get_legend_handles_labels()
        handles_right, labels_right = self.ax1_orp.get_legend_handles_labels()
        self.ax1.legend(handles_left + handles_right, labels_left + labels_right)

    def populate_table(self, *_unused, force=False):
        if getattr(self, "_defer_load", False) is True:
            return self.load_history_async(force=force)
        filter_name = (self.filter_combo.currentText() or "").strip()

        if (not force) and getattr(self, "current_filter", None) == filter_name:
            return
        self.current_filter = filter_name

        actions = {
            "Todo": get_all_measurements,
            "Mes anterior": get_measurements_by_month,
            "Último trimestre": get_measurements_by_quarter,
            "Último semestre": get_measurements_by_semester,
            "Último año": get_measurements_by_year,
        }

        failed = False
        try:
            fn = actions.get(filter_name)
            self.all_data = (fn(strict=True) if fn else []) or []
        except Exception as error:
            log_event(LOGGER, logging.ERROR, "desktop.history.load.failed",
                      component="history", operation="load_measurements",
                      exception_type=type(error).__name__, outcome="failed")
            failed = True
            self.current_filter = None
            self.all_data = []

        self.current_page = 0
        self.show_page()
        self.pdf_button.setEnabled(bool(self.all_data))
        self.pdf_button.setCursor(Qt.PointingHandCursor if self.all_data else Qt.ForbiddenCursor)
        self.pdf_button.setToolTip("Exportar el periodo visible a PDF" if self.all_data else "No hay mediciones en este periodo. Selecciona otro periodo para exportar un PDF.")
        self.empty_table_state.title_label.setText("No se pudo cargar el historial" if failed else "No hay mediciones en este periodo")
        self.empty_table_state.message_label.setText(
            "Cambia de periodo para reintentar." if failed else
            "Los registros aparecerán aquí cuando HydroBox reciba datos para el filtro seleccionado."
        )

        # Solo actualizar gráficas si hay datos
        if failed:
            self.pdf_button.setToolTip("No se pudo cargar el historial. Cambia de periodo para reintentar.")
            self.show_error_message("No se pudo cargar el historial. Cambia de periodo para reintentar.")
        elif self.all_data:
            self.update_graphs(self.all_data)
        else:
            self.show_error_message(f"No hay datos disponibles para el filtro: {filter_name}")

    def _history_read_ports(self, filter_name):
        actions = {"Todo": get_all_measurements, "Mes anterior": get_measurements_by_month,
                   "Último trimestre": get_measurements_by_quarter,
                   "Último semestre": get_measurements_by_semester, "Último año": get_measurements_by_year}
        if filter_name not in actions:
            raise ValueError("Unsupported history filter")
        months = {"Último trimestre": 3, "Último semestre": 6, "Último año": 12}.get(filter_name)
        aggregate = get_all_averages if filter_name == "Todo" else get_monthly_averages if months else get_weekly_averages
        return actions[filter_name], aggregate, get_date_ranges, months

    def show_page(self):
        start_index = self.current_page * self.records_per_page
        end_index = start_index + self.records_per_page
        page_data = self.all_data[start_index:end_index]

        self.table.setRowCount(len(page_data))
        has_data = bool(self.all_data)
        self.table.setVisible(has_data)
        self.empty_table_state.setVisible(not has_data)
        self.table_title.setVisible(has_data)

        for i, row in enumerate(page_data):
            for j, value in enumerate(row):
                item = QTableWidgetItem(str(value))
                item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(i, j, item)

        # Mostrar/ocultar botones
        total_pages = (len(self.all_data) - 1) // self.records_per_page
        self.previous_button.setVisible(self.current_page > 0)
        self.next_button.setVisible(self.current_page < total_pages)

    def next_page(self):
        self.current_page += 1
        self.show_page()

    def previous_page(self):
        self.current_page -= 1
        self.show_page()

    def generate_pdf(self):
        """Genera un PDF con gráficas y datos del filtro seleccionado"""
        if getattr(self, "_defer_load", False) is True and not self._can_export_history_snapshot():
            self._history_expired()
            return
        if not self.all_data or not self.pdf_button.isEnabled() or getattr(self, "_pdf_exporting", False):
            return
        staged_path = None
        busy = False
        try:
            options = QFileDialog.Options()
            file_path, _ = QFileDialog.getSaveFileName(
                self, "Guardar PDF", "", "Archivos PDF (*.pdf)", options=options
            )
            if not file_path or not self.all_data or not self.pdf_button.isEnabled():
                return
            if getattr(self, "_defer_load", False) is True and not self._can_export_history_snapshot():
                self._history_expired()
                return
            destination = Path(file_path)
            # Snapshot on the UI thread after the native file dialog: it can
            # process incoming measurements while open. Figures stay UI-owned.
            rows = list(self.all_data)
            filter_name = self.filter_combo.currentText()
            figures = (self.fig1, self.fig2, self.fig3)
            self._pdf_exporting = busy = True
            self.pdf_button.setText("Exportando…")
            self.pdf_button.setEnabled(False)
            with tempfile.NamedTemporaryFile(
                prefix=".hydrobox-export-", suffix=".pdf", dir=destination.parent, delete=False,
            ) as staged:
                staged_path = Path(staged.name)
            with tempfile.TemporaryDirectory(prefix="hydrobox-pdf-") as temp_dir:
                self._write_pdf(staged_path, temp_dir, rows, filter_name, figures)
            # Commit only a completely saved document, on the same filesystem.
            os.replace(staged_path, destination)
            staged_path = None
            log_event(LOGGER, logging.INFO, "desktop.history.pdf.saved",
                      component="history", operation="export_pdf", outcome="saved")
        except Exception as error:
            log_event(LOGGER, logging.ERROR, "desktop.history.pdf.failed",
                      component="history", operation="export_pdf",
                      exception_type=type(error).__name__, outcome="unconfirmed")
            exec_message_box(
                self, "No fue posible exportar el PDF",
                "No se pudo confirmar el guardado. Comprueba los permisos y vuelve a intentar.",
                icon=QMessageBox.Critical,
            )
        finally:
            if staged_path is not None:
                try:
                    staged_path.unlink(missing_ok=True)
                except OSError as error:
                    log_event(LOGGER, logging.WARNING, "desktop.history.pdf.cleanup.failed",
                              component="history", operation="export_pdf_cleanup",
                              exception_type=type(error).__name__, outcome="failed")
            if busy:
                self._pdf_exporting = False
                self.pdf_button.setText("Exportar PDF")
                self.pdf_button.setEnabled(bool(self.all_data))
                if getattr(self, "_defer_load", False) is True:
                    self.pdf_button.setEnabled(bool(self.all_data) and self._can_export_history_snapshot())

    def _write_pdf(self, file_path, temp_dir, rows, filter_name, figures):
        """Synchronous rendering; do not pass live Qt/Matplotlib figures to workers."""
        graph1_path = f"{temp_dir}/graph1.png"
        graph2_path = f"{temp_dir}/graph2.png"
        graph3_path = f"{temp_dir}/graph3.png"

        # Guardar las gráficas con fondo transparente
        figures[0].savefig(graph1_path, facecolor='#1f2232', bbox_inches='tight', dpi=150)
        figures[1].savefig(graph2_path, facecolor='#1f2232', bbox_inches='tight', dpi=150)
        figures[2].savefig(graph3_path, facecolor='#1f2232', bbox_inches='tight', dpi=150)

        # Crear el PDF
        c = canvas.Canvas(str(file_path), pagesize=landscape(letter))
        width, height = landscape(letter)

        # --- PRIMERA PÁGINA (GRÁFICAS) ---
        # Fondo blanco para toda la página
        c.setFillColor(colors.white)
        c.rect(0, 0, width, height, fill=True, stroke=False)

        # Logo con transparencia
        logo_path = "assets/img/logo.png"
        c.drawImage(logo_path, 50, height - 140, width=100, height=100,
                preserveAspectRatio=True, mask='auto')

        # Texto HydroBox y filtro
        c.setFont("Helvetica-Bold", 36)
        c.setFillColor(colors.black)
        c.drawString(160, height - 100, "HydroBox")
        c.setFont("Helvetica", 12)
        c.drawString(160, height - 130, f"Filtro aplicado: {filter_name}")

        # Ajustar posición de las gráficas más abajo (inicio en height - 300)
        graph_height = (height - 350) / 2  # Altura para cada gráfica

        # Dos gráficas en la fila superior
        c.drawImage(graph1_path, 50, height - 300,
                width=(width-150)/2, height=graph_height,
                preserveAspectRatio=True, mask='auto')
        c.drawImage(graph2_path, (width-150)/2 + 100, height - 300,
                width=(width-150)/2, height=graph_height,
                preserveAspectRatio=True, mask='auto')

        # Una gráfica en la fila inferior (más ancha)
        c.drawImage(graph3_path, 50, height - 300 - graph_height - 30,
                width=width-100, height=graph_height,
                preserveAspectRatio=True, mask='auto')

        # Pie de página
        footer_text = (
            f"© {datetime.now().year} HydroBox. Proyecto académico realizado para fines educativos. "
            "Todos los derechos reservados."
        )
        c.setFont("Helvetica", 10)
        c.drawCentredString(width/2, 40, footer_text)

        c.showPage()  # Terminar la primera página

        # --- SEGUNDA PÁGINA EN ADELANTE (DATOS EN TABLA) ---
        headers = ["PH", "ORP", "Temp. Agua", "Nivel Agua", "Temp. Ambiente", "Humedad", "Fecha y Hora"]
        data = [headers] + rows

        # Configurar estilo de tabla mejorado
        table_style = TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#7FD1B9")),  # Verde más brillante
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.black),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 12),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.white),  # Fondo blanco
            ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
            ('GRID', (0, 0), (-1, -1), 1, colors.HexColor("#1f2232")),  # Bordes oscuros
            ('FONTSIZE', (0, 1), (-1, -1), 10),
            ('LEFTPADDING', (0, 0), (-1, -1), 5),
            ('RIGHTPADDING', (0, 0), (-1, -1), 5),
        ])

        margin_top = 80
        margin_bottom = 50
        available_height = height - margin_top - margin_bottom
        row_height = 20
        max_rows_per_page = int(available_height // row_height) - 1

        current_row = 1
        total_rows = len(data) - 1

        while current_row <= total_rows:
            # Fondo blanco para la página
            c.setFillColor(colors.white)
            c.rect(0, 0, width, height, fill=True, stroke=False)

            # Pie de página
            c.setFont("Helvetica", 10)
            c.setFillColor(colors.black)
            c.drawCentredString(width/2, 40, footer_text)

            page_data = [headers] + data[current_row: current_row + max_rows_per_page]
            col_widths = [80, 80, 90, 80, 110, 80, 160]
            table = Table(page_data, colWidths=col_widths)
            table.setStyle(table_style)

            table_width, table_height = table.wrap(0, 0)
            x_position = (width - table_width) / 2
            y_position = height - margin_top - table_height

            table.drawOn(c, x_position, y_position)

            current_row += max_rows_per_page

            if current_row <= total_rows:
                c.showPage()

        c.save()
