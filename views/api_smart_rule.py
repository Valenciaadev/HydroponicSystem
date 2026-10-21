"""Smart Rule presentation reuses the existing API list ownership/Qt delivery."""
from services.api_client import APIError
from services.api_smart_rule_source import APISmartRuleSnapshot
from views.api_automation import APIAutomationViewMixin


def rule_fields(item, sensors=(), actuators=()):
    sensor = next((row for row in sensors if row.sensor_key == item.sensor_key), None)
    actuator = next((row for row in actuators if row.actuator_key == item.actuator_key), None)
    return dict(rule_uuid=item.rule_uuid, version=item.version, name=item.name,
                sensor_key=item.sensor_key, sensor_name=sensor.name if sensor else None,
                unit_symbol=sensor.unit_symbol if sensor else None,
                direction_key=item.direction, threshold_value=item.threshold, hysteresis=item.hysteresis,
                debounce_seconds=item.debounce_seconds, cooldown_seconds=item.cooldown_seconds,
                freshness_seconds=item.freshness_seconds, priority=item.priority,
                actuator_key=item.actuator_key, actuator_name=actuator.name if actuator else None,
                actuator_type=item.actuator_type, active_state=item.active_state,
                inactive_state=item.inactive_state, is_enabled=item.is_enabled)


class APISmartRuleViewMixin(APIAutomationViewMixin):
    _api_unavailable_title = 'Reglas no disponibles'
    _api_read_notice = 'Los cambios en las reglas se consultan automáticamente mientras esta vista esté abierta.'

    def _api_rows(self, snapshot):
        if not isinstance(snapshot, APISmartRuleSnapshot):
            raise APIError('invalid_response')
        return [rule_fields(item, snapshot.sensors, snapshot.actuators) for item in snapshot.rules]
