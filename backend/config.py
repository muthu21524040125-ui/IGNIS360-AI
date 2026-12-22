"""
Application configuration for IGNIS 360 AI.

Loads environment variables from a project-root .env file and exposes
typed settings used by the FastAPI app, database layer, and logging.
Paths are resolved with pathlib so the same code works on Windows and Unix.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

# Project root is one level above this file (backend/config.py -> IGNIS360-AI/).
PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent

# Load .env from the project root when present. Missing files are ignored.
load_dotenv(PROJECT_ROOT / ".env")


def _env(key: str, default: str) -> str:
    """Return an environment variable, falling back to default if unset.

    Args:
        key: Environment variable name.
        default: Value used when the variable is missing or empty.

    Returns:
        The resolved string value.
    """
    value = os.getenv(key, default)
    return default if value is None or value.strip() == "" else value


class Settings:
    """Runtime settings for the IGNIS 360 AI backend."""

    def __init__(self) -> None:
        self.project_name: str = "IGNIS 360 AI"
        self.powered_by: str = "WILDTRACE AI"
        self.tagline: str = "Predict Fire. Discover Nature. Protect Life."

        self.api_host: str = _env("API_HOST", "127.0.0.1")
        self.api_port: int = int(_env("API_PORT", "8000"))
        self.frontend_url: str = _env("FRONTEND_URL", "http://localhost:5173")
        self.log_level: str = _env("LOG_LEVEL", "INFO").upper()

        # SQLite URL from env; relative paths are anchored at PROJECT_ROOT.
        self.database_url: str = _env("DATABASE_URL", "sqlite:///./ignis360.db")
        self.database_path: Path = self._resolve_sqlite_path(self.database_url)

        self.datasets_dir: Path = PROJECT_ROOT / "datasets"
        configured_fireline_root = _env(
            "FIRELINE_DATASET_DIR",
            str(self.datasets_dir / "Fireline-Dataset"),
        )
        fireline_path = Path(configured_fireline_root).expanduser()
        if not fireline_path.is_absolute():
            fireline_path = PROJECT_ROOT / fireline_path
        self.fireline_dataset_dir: Path = fireline_path.resolve()
        self.models_dir: Path = PROJECT_ROOT / "models"
        self.storage_dir: Path = PROJECT_ROOT / "storage"

    @staticmethod
    def _resolve_sqlite_path(database_url: str) -> Path:
        """Convert a SQLAlchemy SQLite URL into an absolute filesystem path.

        Args:
            database_url: Connection string such as sqlite:///./ignis360.db.

        Returns:
            Absolute path to the SQLite file.
        """
        prefix = "sqlite:///"
        if database_url.startswith(prefix):
            raw_path = database_url[len(prefix) :]
            path = Path(raw_path)
            if not path.is_absolute():
                path = PROJECT_ROOT / path
            return path.resolve()
        return (PROJECT_ROOT / "ignis360.db").resolve()

    def ensure_directories(self) -> None:
        """Create data directories if they do not already exist."""
        for directory in (self.datasets_dir, self.models_dir, self.storage_dir):
            directory.mkdir(parents=True, exist_ok=True)


settings = Settings()
