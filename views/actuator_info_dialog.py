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



class ActuatorInfoDialog(QDialog):
    def __init__(self, parent_app, actuator_id=None):
        super().__init__()
        self.actuator_id = actuator_id
        self.parent_app = parent_app
        self.setWindowFlags(Qt.FramelessWindowHint)
        self.setFixedSize(400, 700)

        layout = QVBoxLayout()
        layout.setContentsMargins(0, 5, 0, 10)
        self.setStyleSheet("background-color: #1E1B2E;")

        self.title_bar = TitleBar(self)
        layout.addWidget(self.title_bar)

        title_label = QLabel("Características del actuador")
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setFont(QFont("Candara", 14))
        title_label.setStyleSheet("color: #60D4B8; font-weight: bold;")
        layout.addWidget(title_label)

        form_layout = QFormLayout()
        form_layout.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        form_layout.setVerticalSpacing(15)

        # Modificado: Ahora usamos create_labeled_input en lugar de create_disabled_input
        self.name_input = self.create_labeled_input("Nombre del actuador")
        form_layout.addRow("", self.name_input)

        self.tipo_input = self.create_labeled_input("Tipo")
        form_layout.addRow("", self.tipo_input)

        self.bus_input = self.create_labeled_input("Bus")
        form_layout.addRow("", self.bus_input)

        self.address_input = self.create_labeled_input("Address")
        form_layout.addRow("", self.address_input)

        self.modo_input = self.create_labeled_input("Modo de activación")
        form_layout.addRow("", self.modo_input)

        self.estado_input = self.create_labeled_input("Estado")
        form_layout.addRow("", self.estado_input)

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

        if self.actuator_id is not None:
            self.load_actuator_data()

    def create_labeled_input(self, label_text):
        """Crea un contenedor con label + input manteniendo el diseño original"""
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

        # Input field (IDÉNTICO a tu versión original)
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

    def load_actuator_data(self):
        conn = connect_db()
        if conn:
            cursor = conn.cursor(dictionary=True)
            query = """
                SELECT nombre, tipo, bus, address, modo_activacion, estado_actual
                FROM actuadores
                WHERE id_actuador = %s
            """
            cursor.execute(query, (self.actuator_id,))
            row = cursor.fetchone()
            if row:
                self.name_input.input_field.setText(row['nombre'] or "")
                self.tipo_input.input_field.setText(row['tipo'] or "")
                self.bus_input.input_field.setText(str(row['bus'] or ""))
                self.address_input.input_field.setText(str(row['address'] or ""))
                self.modo_input.input_field.setText(row['modo_activacion'] or "")
                self.estado_input.input_field.setText("Encendido" if row['estado_actual'] else "Apagado")
            cursor.close()
            conn.close()
        else:
            print("No se pudo conectar a la base de datos para cargar datos del actuador.")

