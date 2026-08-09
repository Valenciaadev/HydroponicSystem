from pathlib import Path
import os


VALID_MODES = {"development", "production"}


HYDROBOX_MODE = os.environ.get(
    "HYDROBOX_MODE",
    "production"
).strip().lower()

if HYDROBOX_MODE not in VALID_MODES:
    raise RuntimeError(
        "HYDROBOX_MODE inválido. "
        "Usa 'development' o 'production'."
    )


DEVELOPMENT_MODE = (
    HYDROBOX_MODE == "development"
)


# Detección real de plataforma NVIDIA Jetson.
# No depende de variables que un usuario pueda establecer accidentalmente.
IS_JETSON = Path(
    "/etc/nv_tegra_release"
).is_file()


HARDWARE_REQUESTED = os.environ.get(
    "HYDROBOX_HARDWARE_ENABLED",
    "0"
).strip().lower() in {
    "1",
    "true",
    "yes",
    "on",
}


# El hardware físico solamente puede habilitarse cuando:
#
# 1. Estamos en production.
# 2. Se solicitó explícitamente.
# 3. El sistema realmente es una Jetson.
#
# Development SIEMPRE fuerza hardware OFF.
HARDWARE_ENABLED = (
    not DEVELOPMENT_MODE
    and HARDWARE_REQUESTED
    and IS_JETSON
)


# ----------------------------------------------------------
# Cámara
# ----------------------------------------------------------
#
# Comportamiento por defecto:
# - development: OFF
# - production en Jetson: ON
# - production en PC normal: OFF
#
# Puede sobreescribirse explícitamente con:
# HYDROBOX_CAMERA_ENABLED=1
# HYDROBOX_CAMERA_ENABLED=0

_CAMERA_ENV = os.environ.get("HYDROBOX_CAMERA_ENABLED")

if _CAMERA_ENV is None:
    CAMERA_ENABLED = (
        not DEVELOPMENT_MODE
        and IS_JETSON
    )
else:
    _camera_value = _CAMERA_ENV.strip().lower()

    if _camera_value not in {
        "1", "true", "yes", "on",
        "0", "false", "no", "off",
    }:
        raise RuntimeError(
            "HYDROBOX_CAMERA_ENABLED inválido. "
            "Usa 1/0, true/false, yes/no u on/off."
        )

    CAMERA_ENABLED = _camera_value in {
        "1", "true", "yes", "on"
    }
