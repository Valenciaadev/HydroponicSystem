import os
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[1]
LOCAL_ENV_FILE = PROJECT_ROOT / ".env"


def default_user_environment_file(environ=None):
    """Return the per-user config path used by an installed Desktop."""
    environ = os.environ if environ is None else environ
    configured_home = str(environ.get("XDG_CONFIG_HOME", "")).strip()
    if configured_home:
        config_home = Path(configured_home).expanduser() / "hydrobox"
    elif os.name == "nt" and environ.get("APPDATA"):
        config_home = Path(environ["APPDATA"]) / "HydroBox"
    else:
        config_home = Path.home() / ".config" / "hydrobox"
    return config_home / "desktop.env"


def resolve_environment_file(environ=None, project_root=PROJECT_ROOT):
    """Resolve explicit, checkout-local, then installed user configuration."""
    environ = os.environ if environ is None else environ
    explicit = str(environ.get("HYDROBOX_ENV_FILE", "")).strip()
    if explicit:
        return Path(explicit).expanduser()

    local_file = Path(project_root) / ".env"
    if local_file.is_file():
        return local_file
    return default_user_environment_file(environ)


ENV_FILE = resolve_environment_file()


def load_project_environment(path=None):
    """Load local configuration without overriding the process environment."""
    selected_path = Path(path) if path is not None else resolve_environment_file()
    return load_dotenv(selected_path, override=False)
