"""Registry records and safe server-generated model artifact paths."""

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from backend.config import settings


def new_model_artifact_path() -> tuple[str, Path]:
    model_id = str(uuid4())
    directory = settings.models_dir / "registered"
    directory.mkdir(parents=True, exist_ok=True)
    return model_id, directory / f"{model_id}.pkl"


def resolve_model_artifact(model_id: str) -> Path:
    if not model_id or any(character not in "0123456789abcdef-" for character in model_id.lower()):
        raise ValueError("Invalid model identifier.")
    path = (settings.models_dir / "registered" / f"{model_id}.pkl").resolve()
    registry = (settings.models_dir / "registered").resolve()
    if path.parent != registry:
        raise ValueError("Invalid model artifact path.")
    return path
