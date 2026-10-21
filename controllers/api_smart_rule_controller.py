"""Human Smart Rules use the existing definition writer lifecycle, off Qt.

This adapter neither enables rules nor introduces another owner implementation.
The future root must retain the controller and wait for busy before exiting.
"""
from functools import partial

from controllers.api_automation_controller import APIAutomationController
from services.api_smart_rules import APISmartRules, APISmartRuleWriteResult, _fields, _version


class APISmartRuleController(APIAutomationController):
    service_type = APISmartRules
    result_type = APISmartRuleWriteResult
    normalize_fields = staticmethod(_fields)
    validate_version = staticmethod(_version)
    invalid_message = 'Revisa el nombre, los valores, la condición y la versión de la regla.'
    deleting_message = 'Eliminando regla pausada en la API…'

    def request_create(self, definition):
        return self._submit('create', None, None, definition)

    def _create_work(self, service, payload, generation):
        return partial(service.create, payload, expected_generation=generation)

    def _result_message(self, kind, result):
        if result.write_status == 'confirmed' and kind == 'delete':
            return 'Regla pausada eliminada en la API. No es una confirmación física.'
        if result.error_code == 'version_conflict':
            return 'La regla cambió en otro cliente. No se sobrescribió ni se reintentó.'
        if result.write_status == 'rejected' and result.error_code == 'conflict':
            return ('La API rechazó el cambio. Solo se pueden editar o eliminar reglas pausadas; '
                    'también puede existir un conflicto de UUID o de versión agotada. No se reintentó.')
        # The shared messages describe definition persistence, not execution;
        # successful create explicitly says paused and update never implies enable.
        return super()._result_message(kind, result)
