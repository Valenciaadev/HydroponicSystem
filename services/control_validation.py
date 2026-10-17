"""Public local codes for the existing exact dosing validation allowlist only."""
from types import MappingProxyType


DOSING_ERROR_CODES = MappingProxyType({
    "La dosis debe ser un número válido.": "DOSE_INVALID_NUMBER",
    "La dosis debe ser un número finito.": "DOSE_NOT_FINITE",
    "La dosis debe ser mayor a 0 ml.": "DOSE_NOT_POSITIVE",
    "El actuador no corresponde a una bomba dosificadora.": "DOSE_WRONG_ACTUATOR",
    "La dosis solicitada produce una duración física inválida.": "DOSE_INVALID_DURATION",
    "No existe un nutriente activo asociado a este actuador.": "DOSE_NO_NUTRIENT",
})


def control_failure_code(error, operation):
    if operation == "dose" and isinstance(error, ValueError):
        try:
            return DOSING_ERROR_CODES.get(str(error), "RESULT_UNCONFIRMED")
        except Exception:
            pass  # formatting a diagnostic must not kill the owner/Qt handler
    return "RESULT_UNCONFIRMED"
