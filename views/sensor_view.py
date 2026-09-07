from PyQt5.QtCore import Qt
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
from views.sensor_info_dialog import SensorInfoDialog
from views.ui_components import exec_message_box


SENSOR_ICONS = {
    "ph": "assets/img/ph.png",
    "water_temperature": "assets/img/water_temperature.png",
    "orp": "assets/img/orp.png",
    "water_level": "assets/img/water_level.png",
    "air_temperature": "assets/img/air_temperature.png",
    "air_humidity": "assets/img/humidity.png",
}


class SensorView(QWidget):
    def __init__(self, parent_app, embed=False):
        super().__init__(parent_app)
        self.parent_app = parent_app
        self.sensor_list_layout = None
        self._build_ui()
        self.populate_sensors()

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
        sensors_layout.setContentsMargins(20, 40, 20, 20)

        icon_label = QLabel()
        icon_pixmap = QPixmap("assets/icons/sensors-white.svg")
        if not icon_pixmap.isNull():
            icon_label.setPixmap(
                icon_pixmap.scaledToHeight(28, Qt.SmoothTransformation)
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

        sensors_layout.addSpacing(30)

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
        self.sensor_list_layout.setSpacing(30)
        scroll_area.setWidget(scroll_content)

        sensors_layout.addWidget(scroll_area)
        main_layout.addWidget(sensors_frame)

    def populate_sensors(self):
        sensors = get_sensors_catalog() or []

        if not sensors:
            print(
                "No se encontraron sensores "
                "lógicos activos en DB v2."
            )
            return

        for sensor in sensors:
            self._add_sensor_card(
                sensor_key=sensor["key"],
                name=sensor["name"],
            )

    def _add_sensor_card(self, sensor_key, name):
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

        sensor_frame = QFrame()
        sensor_frame.setStyleSheet(
            "background-color: #1f2232; border-radius: 35px;"
        )
        sensor_frame.setFixedHeight(70)
        sensor_layout = QHBoxLayout(sensor_frame)
        sensor_layout.setContentsMargins(20, 10, 20, 10)

        icon_path = SENSOR_ICONS.get(sensor_key, "assets/img/logo.png")
        icon_label = QLabel()
        icon_pixmap = QPixmap(icon_path)
        if not icon_pixmap.isNull():
            icon_label.setPixmap(
                icon_pixmap.scaledToHeight(32, Qt.SmoothTransformation)
            )
        icon_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Minimum)
        icon_label.setAlignment(Qt.AlignCenter)

        name_label = QLabel(name)
        name_label.setStyleSheet(
            "color: white; font-weight: bold; font-size: 16px;"
        )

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
        sensor_layout.addWidget(name_label)
        sensor_layout.addStretch()
        sensor_layout.addWidget(features_button)

        outer_layout = QVBoxLayout(outer_frame)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.addWidget(sensor_frame)
        self.sensor_list_layout.addWidget(outer_frame)

    def show_sensor_info(self, sensor_key):
        self._active_dialog = None
        try:
            self._active_dialog = SensorInfoDialog(
                self,
                sensor_key,
            )
            self._active_dialog.exec_()
        except Exception as error:
            exec_message_box(
                self,
                "No fue posible abrir la ventana",
                "Ocurrió un error al abrir las características del sensor."
                f"\n\nDetalle: {error}",
                icon=QMessageBox.Critical,
            )
        finally:
            if self._active_dialog is not None:
                self._active_dialog.deleteLater()
            self._active_dialog = None
