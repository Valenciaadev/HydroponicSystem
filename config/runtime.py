import os
from pathlib import Path

from config.environment import load_project_environment


load_project_environment()


VALID_MODES = {"development", "production"}
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}


def _read_boolean_env(name, default=None):
    """Read a boolean environment variable and reject ambiguous values."""
    raw_value = os.environ.get(name)
    if raw_value is None:
        return default

    value = raw_value.strip().lower()
    if value in TRUE_VALUES:
        return True
    if value in FALSE_VALUES:
        return False

    raise RuntimeError(
        f"{name} inválido. Usa 1/0, true/false, yes/no u on/off."
    )


HYDROBOX_MODE = os.environ.get("HYDROBOX_MODE", "production").strip().lower()
if HYDROBOX_MODE not in VALID_MODES:
    raise RuntimeError(
        "HYDROBOX_MODE inválido. Usa 'development' o 'production'."
    )

DEVELOPMENT_MODE = HYDROBOX_MODE == "development"

# Detect the real NVIDIA Jetson platform instead of trusting a user variable.
IS_JETSON = Path("/etc/nv_tegra_release").is_file()

HARDWARE_REQUESTED = _read_boolean_env(
    "HYDROBOX_HARDWARE_ENABLED",
    default=False,
)

# Physical hardware is never enabled in development or on a non-Jetson host.
HARDWARE_ENABLED = (
    not DEVELOPMENT_MODE
    and HARDWARE_REQUESTED
    and IS_JETSON
)

# Camera defaults:
# - development: OFF
# - production on Jetson: ON
# - production on a regular PC: OFF
_camera_override = _read_boolean_env("HYDROBOX_CAMERA_ENABLED", default=None)
if _camera_override is None:
    CAMERA_ENABLED = not DEVELOPMENT_MODE and IS_JETSON
else:
    CAMERA_ENABLED = _camera_override
