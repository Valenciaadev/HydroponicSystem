from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from models.database import connect_db
from views.sensor_info_dialog import SensorInfoDialog


SENSOR_ICONS = {
    "Sensor PH": "assets/img/ph.png",
    "Temperatura en el aire": "assets/img/air_temperature.png",
    "Temperatura en el agua": "assets/img/water_temperature.png",
    "Sensor de Humedad": "assets/img/humidity.png",
    "Sensor de ORP": "assets/img/orp.png",
    "Sensor Ultrasónico": "assets/img/water_level.png",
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
        connection = connect_db()
        if connection is None:
            print("No se pudo conectar a la base de datos para cargar sensores.")
            return

        cursor = None
        try:
            cursor = connection.cursor(dictionary=True)
            cursor.execute("SELECT id_sensor, nombre FROM sensores")
            for sensor in cursor.fetchall():
                self._add_sensor_card(
                    sensor_id=sensor["id_sensor"],
                    name=sensor["nombre"],
                )
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def _add_sensor_card(self, sensor_id, name):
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

        icon_path = SENSOR_ICONS.get(name, "assets/img/logo.png")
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
            lambda _, sensor_id=sensor_id: self.show_sensor_info(sensor_id)
        )

        sensor_layout.addWidget(icon_label)
        sensor_layout.addWidget(name_label)
        sensor_layout.addStretch()
        sensor_layout.addWidget(features_button)

        outer_layout = QVBoxLayout(outer_frame)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.addWidget(sensor_frame)
        self.sensor_list_layout.addWidget(outer_frame)

    def show_sensor_info(self, sensor_id):
        SensorInfoDialog(self.parent_app, sensor_id).exec_()
