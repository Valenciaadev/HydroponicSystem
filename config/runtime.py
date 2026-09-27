import os

from config.environment import load_project_environment


load_project_environment()


VALID_MODES = {"development", "production"}
HYDROBOX_MODE = os.environ.get("HYDROBOX_MODE", "production").strip().lower()
if HYDROBOX_MODE not in VALID_MODES:
    raise RuntimeError(
        "HYDROBOX_MODE inválido. Usa 'development' o 'production'."
    )

DEVELOPMENT_MODE = HYDROBOX_MODE == "development"
