from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = PROJECT_ROOT / ".env"


def load_project_environment(path=ENV_FILE):
    """Load local configuration without overriding the process environment."""
    return load_dotenv(path, override=False)
