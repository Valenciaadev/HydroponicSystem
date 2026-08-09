from PyQt5.QtWidgets import (
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QSpacerItem,
    QVBoxLayout,
    QWidget,
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont, QIcon

from models.database import connect_db
from views.title_bar import TitleBar



class SensorInfoDialog(QDialog):
    def __init__(self, parent_app, sensor_id=None):
        super().__init__()
        self.sensor_id = sensor_id
        self.parent_app = parent_app
        self.setWindowFlags(Qt.FramelessWindowHint)
        self.setFixedSize(400, 600)

        layout = QVBoxLayout()
        layout.setContentsMargins(0, 5, 0, 10)
        self.setStyleSheet("background-color: #1E1B2E;")

        self.title_bar = TitleBar(self)
        layout.addWidget(self.title_bar)

        title_label = QLabel("Características del sensor")
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setFont(QFont("Candara", 14))
        title_label.setStyleSheet("color: #60D4B8; font-weight: bold;")
        layout.addWidget(title_label)

        form_layout = QFormLayout()
        form_layout.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        form_layout.setVerticalSpacing(15)

        self.name_input = self.create_labeled_input("Nombre del sensor")
        form_layout.addRow("", self.name_input)

        self.bus_input = self.create_labeled_input("Bus")
        form_layout.addRow("", self.bus_input)

        self.address_input = self.create_labeled_input("Address")
        form_layout.addRow("", self.address_input)

        self.flujo_input = self.create_labeled_input("Tasa de flujo")
        form_layout.addRow("", self.flujo_input)

        self.output_mode_input = self.create_labeled_input("Modo de salida")
        form_layout.addRow("", self.output_mode_input)

        form_widget = QWidget()
        form_widget.setLayout(form_layout)
        layout.addWidget(form_widget)

        back_button = QPushButton("Volver")
        back_button.setIcon(QIcon("assets/icons/cancel-white.svg"))
        back_button.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                color: white;
                border: 2px solid #444;
                border-radius: 30px;
                padding: 6px 20px;
                font-size: 14px;
                font-weight: bold;
                font-family: Candara;
            }
            QPushButton:hover {
                background-color: #444;
            }
        """)
        back_button.clicked.connect(self.reject)
        back_button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        button_layout = QHBoxLayout()
        button_layout.addStretch(1)
        button_layout.setSpacing(10)
        button_layout.addWidget(back_button)
        button_layout.addSpacerItem(QSpacerItem(15, 20, QSizePolicy.Fixed, QSizePolicy.Minimum))

        layout.addSpacerItem(QSpacerItem(20, 20, QSizePolicy.Minimum, QSizePolicy.Fixed))
        layout.addLayout(button_layout)

        self.setLayout(layout)

        if self.sensor_id is not None:
            self.load_sensor_data()

    def create_labeled_input(self, label_text):
        """Crea un contenedor con label + input con el nuevo diseño"""
        container = QWidget()
        container_layout = QVBoxLayout(container)
        container_layout.setContentsMargins(0, 0, 0, 0)
        container_layout.setSpacing(2)

        # Label descriptivo
        label = QLabel(label_text)
        label.setFont(QFont("Candara", 12))
        label.setStyleSheet("""
            QLabel {
                color: white;
                font-size: 15px;
                font-weight: bold;
                margin-left: 12px;
                margin-bottom: 2px;
            }
        """)
        container_layout.addWidget(label)

        # Input field con las modificaciones solicitadas
        input_field = QLineEdit()
        input_field.setFont(QFont("Candara", 10))
        input_field.setReadOnly(True)
        input_field.setStyleSheet("""
            QLineEdit {
                font: bold;
                color: #AAAAAA;
                background-color: #1E1B2E;
                padding: 10px;
                border: 2px solid #30EACE;
                border-radius: 20px;
            }
        """)
        input_field.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        container_layout.addWidget(input_field)

        # Guardamos referencia al input
        container.input_field = input_field

        return container

    def load_sensor_data(self):
        conn = connect_db()
        if conn:
            cursor = conn.cursor(dictionary=True)
            query = """
                SELECT nombre, bus, address, tasa_flujo, modo_salida 
                FROM sensores 
                WHERE id_sensor = %s
            """
            cursor.execute(query, (self.sensor_id,))
            row = cursor.fetchone()
            if row:
                self.name_input.input_field.setText(row['nombre'] or "")
                self.bus_input.input_field.setText(str(row['bus'] or ""))
                self.address_input.input_field.setText(str(row['address'] or ""))
                self.flujo_input.input_field.setText(str(row['tasa_flujo'] or ""))
                self.output_mode_input.input_field.setText(str(row['modo_salida'] or ""))
            cursor.close()
            conn.close()
        else:
            print("No se pudo conectar a la base de datos para cargar datos del sensor.")
