"""Local content for the existing Home shell, never API or Core fallback pages."""
from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Callable

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from controllers.local_read_controller import LocalReadController
from services.local_read_client import SCOPES, SENSOR_UNITS, LocalPrincipal
from services.local_policy_client import LocalCalendarDefinition
from views.local_read_dialog import SENSORS, ACTUATORS, UNITS, FRESHNESS
from views.presentation_text import execution_action, local_time


@dataclass(frozen=True, repr=False)
class LocalHomePorts:
    controller: LocalReadController
    close_session: Callable[[], None]
    camera_widget: QWidget | None = None
    control_widget: QWidget | None = None

    def validate(self):
        if (not isinstance(self.controller, LocalReadController)
                or not isinstance(self.controller.principal, LocalPrincipal)
                or self.controller.session_scope is None or not self.controller.policies_available
                or not set(SCOPES).issubset(self.controller.principal.scopes)
                or not callable(self.close_session)
                or any(w is not None and not isinstance(w, QWidget)
                       for w in (self.camera_widget, self.control_widget))):
            raise ValueError('An authenticated explicit local Home composition is required.')

    def set_camera_visible(self, visible):
        if self.controller.camera is not None:
            self.controller.camera.set_visible(bool(visible) and self.controller.camera_available)


def _label(text='', role=None):
    label = QLabel(text)
    label.setTextFormat(Qt.PlainText)
    label.setWordWrap(True)
    if role:
        label.setProperty('uiRole', role)
    return label


def _frame():
    card = QFrame()
    card.setProperty('uiCard', True)
    card.setMinimumWidth(0)
    layout = QVBoxLayout(card)
    layout.setContentsMargins(14, 12, 14, 12)
    layout.setSpacing(8)
    return card, layout


class LocalReadingPage(QWidget):
    def __init__(self, ports, *, kind, camera=False, controls=False):
        super().__init__()
        self.ports, self.kind = ports, kind
        self.cards = {}
        root = QVBoxLayout(self)
        root.setContentsMargins(15, 15, 15, 15)
        root.setSpacing(12)
        title = 'Monitoreo del cultivo' if camera else 'Sensores' if kind == 'sensors' else 'Actuadores'
        root.addWidget(_label(title, 'pageTitle'))
        self.timestamp = _label('', 'muted')
        root.addWidget(self.timestamp)
        grid_widget = QWidget()
        grid = QGridLayout(grid_widget)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(10)
        names = SENSORS if kind == 'sensors' else ACTUATORS
        for index, (key, title) in enumerate(names.items()):
            card, body = _frame()
            body.addWidget(_label(title, 'sectionTitle'))
            value, evidence = _label('Sin lectura', 'pageTitle'), _label('', 'muted')
            body.addWidget(value)
            body.addWidget(evidence)
            self.cards[key] = (value, evidence)
            grid.addWidget(card, index//2, index % 2)
        if camera:
            row = QHBoxLayout()
            row.addWidget(grid_widget, 1)
            if ports.camera_widget is not None:
                row.addWidget(ports.camera_widget, 1)  # Existing widget/renderer/receiver, reparented once.
            else:
                row.addWidget(_label('Cámara local no configurada.'), 1)
            root.addLayout(row, 1)
        else:
            root.addWidget(grid_widget)
            if controls and ports.control_widget is not None:
                root.addWidget(ports.control_widget)
                self.control_notice = _label('', 'muted')
                root.addWidget(self.control_notice)
            root.addStretch()
        ports.controller.changed.connect(self.render_local)
        self.render_local()

    def reset_local_view(self):
        self.render_local()

    def render_local(self):
        controller = self.ports.controller
        snapshot = controller.snapshot if controller.session_scope is not None else None
        self.timestamp.setText('Última respuesta local: '+local_time(snapshot.generated_at)
            +snapshot.generated_at.strftime(':%S')+' · Evidencia al recibir.'
            if snapshot is not None else 'Esperando lecturas locales…')
        items = ((snapshot.sensors if self.kind == 'sensors' else snapshot.actuators)
                 if snapshot is not None else ())
        known = {(item.sensor_key if self.kind == 'sensors' else item.actuator_key): item for item in items}
        for key, (value, evidence) in self.cards.items():
            item = known.get(key)
            if item is None:
                value.setText('Sin lectura' if self.kind == 'sensors' else 'Desconocido')
                evidence.clear()
                continue
            if self.kind == 'sensors':
                text = (f'{item.value:g} {UNITS[item.unit]}' if item.status == 'ok' else
                        'Error de sensor' if item.status == 'error' else 'Sin lectura')
            else:
                text = ('Desconocido' if item.reported_state is None else
                        'Encendido' if item.reported_state == 1 else 'Apagado')
            value.setText(text)
            age = f' · {item.evidence.age_ms/1000:g} s' if item.evidence.age_ms is not None else ''
            evidence.setText(FRESHNESS[item.evidence.freshness]+age)
        if hasattr(self, 'control_notice'):
            self.control_notice.setText(
                'Control manual local: ventilador, lámpara y bomba de agua. Las dosificaciones requieren calibración y permiso.'
                if controller.control_available else 'El control local no está habilitado para esta sesión.')


class LocalPolicyView(QWidget):
    def __init__(self, ports, collection):
        super().__init__()
        self.ports, self.collection = ports, collection
        self._last_page, self._requested = object(), False
        self._cursors = [None]
        root = QVBoxLayout(self)
        root.setContentsMargins(15, 15, 15, 15)
        title = 'Automatización' if collection == 'automations' else 'Reglas inteligentes'
        root.addWidget(_label(title, 'pageTitle'))
        root.addWidget(_label('Consulta de definiciones instaladas. Los cambios se realizan con conexión al servidor.', 'muted'))
        self.notice = _label()
        root.addWidget(self.notice)
        self.refresh = QPushButton('Actualizar')
        self.refresh.setProperty('variant', 'outline')
        self.refresh.clicked.connect(self.first_page)
        root.addWidget(self.refresh, alignment=Qt.AlignRight)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QScrollArea.NoFrame)
        root.addWidget(self.scroll, 1)
        buttons = QHBoxLayout()
        self.previous, self.next = QPushButton('← Anterior'), QPushButton('Siguiente →')
        self.previous.clicked.connect(lambda: self._navigate(False))
        self.next.clicked.connect(lambda: self._navigate(True))
        buttons.addWidget(self.previous)
        buttons.addStretch()
        buttons.addWidget(self.next)
        root.addLayout(buttons)
        ports.controller.changed.connect(self.render_local)
        self.render_local()

    def reset_local_view(self):
        self._requested, self._cursors = False, [None]
        self._last_page = object()
        self.render_local()

    def showEvent(self, event):
        super().showEvent(event)
        self._maybe_read()

    def _maybe_read(self):
        if self.isVisible() and not self._requested and not self.ports.controller.operation_busy:
            self.first_page()

    def first_page(self):
        if self.ports.controller.request_policies(self.collection):
            self._requested, self._cursors = True, [None]

    def _navigate(self, forward):
        controller = self.ports.controller
        page = controller.policy_pages.get(self.collection)
        if page is None or (forward and page.next_after is None) or (not forward and len(self._cursors) < 2):
            return
        after = page.next_after if forward else self._cursors[-2]
        if controller.request_policies(self.collection, after=after, revision=page.revision):
            if forward:
                self._cursors.append(after)
            else:
                self._cursors.pop()

    def render_local(self):
        controller = self.ports.controller
        page = controller.policy_pages.get(self.collection)
        self.notice.setText(controller.policy_messages.get(self.collection, 'Sin consulta local todavía.'))
        enabled = controller.policies_available and not controller.operation_busy
        self.refresh.setEnabled(enabled)
        self.previous.setEnabled(enabled and page is not None and len(self._cursors) > 1)
        self.next.setEnabled(enabled and page is not None and page.next_after is not None)
        if page is not self._last_page:
            self._last_page = page
            contents = QWidget()
            body = QVBoxLayout(contents)
            body.setContentsMargins(0, 0, 0, 0)
            for entry in page.items if page is not None else ():
                definition = entry.definition
                card, text = _frame()
                if isinstance(definition, LocalCalendarDefinition):
                    text.addWidget(_label(definition.name, 'sectionTitle'))
                    text.addWidget(_label(execution_action(asdict(definition.action))))
                    schedule = definition.schedule
                    when = (local_time(datetime.fromisoformat(schedule.once_at.replace('Z', '+00:00')))
                            if schedule.schedule_type == 'once' else
                            schedule.time_of_day+' · '+schedule.timezone_name)
                    names = {1: 'Lunes', 2: 'Martes', 3: 'Miércoles', 4: 'Jueves',
                             5: 'Viernes', 6: 'Sábado', 7: 'Domingo'}
                    days = ' · '+', '.join(names[d] for d in schedule.iso_weekdays) if schedule.iso_weekdays else ''
                    text.addWidget(_label(str(when)+days))
                else:
                    heading = _label('Regla · '+definition.rule_uuid[-12:], 'sectionTitle')
                    heading.setToolTip(definition.rule_uuid)
                    text.addWidget(heading)
                    direction = 'supera' if definition.direction == 'above' else 'baja de'
                    unit = UNITS.get(SENSOR_UNITS.get(definition.sensor_key), '')
                    text.addWidget(_label(SENSORS.get(definition.sensor_key, definition.sensor_key)
                        +f' {direction} {definition.threshold:g} {unit}; histéresis {definition.hysteresis:g} {unit}'))
                    state = lambda value: 'Encender' if value else 'Apagar'
                    text.addWidget(_label(ACTUATORS.get(definition.actuator_key, definition.actuator_key)
                        +f' · Al activar: {state(definition.active_state)} / al retornar: {state(definition.inactive_state)}'))
                enabled_text = 'Habilitada' if definition.is_enabled else 'Deshabilitada'
                text.addWidget(_label(f'Versión {definition.version} · {enabled_text} · Recibida '
                                      +local_time(entry.received_at), 'muted'))
                body.addWidget(card)
            if page is None or not page.items:
                body.addWidget(_label('No hay definiciones para mostrar en esta página.'))
            body.addStretch()
            old = self.scroll.takeWidget()
            self.scroll.setWidget(contents)
            if old is not None:
                old.deleteLater()
            if page is None:
                self._cursors = [None]
        self._maybe_read()


def create_local_pages(home, ports):
    ports.validate()
    home.summary_widget = LocalReadingPage(ports, kind='sensors', camera=True)
    home.actuator_widget = LocalReadingPage(ports, kind='actuators', controls=True)
    home.sensor_widget = LocalReadingPage(ports, kind='sensors')
    home.automation_widget = LocalPolicyView(ports, 'automations')
    home.smart_rule_widget = LocalPolicyView(ports, 'smart_rules')
    home.history_widget = QWidget()  # Retain stack indices without a legacy data source.
    for page in (home.summary_widget, home.actuator_widget, home.sensor_widget,
                 home.history_widget, QWidget(), QWidget(), home.automation_widget, home.smart_rule_widget):
        home.stacked_layout.addWidget(page)
    home.stacked_layout.setCurrentIndex(0)
