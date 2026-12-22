"""Dataset, model-training, evaluation, and resource-planning APIs."""

from __future__ import annotations

import json
import logging
import pickle
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.config import settings
from backend.database import SessionLocal, get_db
from backend.ml.dataset_manager import (
    DatasetValidationError,
    deterministic_split,
    load_records,
    parse_csv,
    preview,
)
from backend.ml.evaluation import binary_curves, classification_metrics
from backend.ml.model_registry import resolve_model_artifact
from backend.ml.model_trainer import (
    TrainingDependencyUnavailable,
    train_classifier,
    transform_features,
)
from backend.ml.models import (
    DatabaseBackup,
    ManagedDataset,
    ModelEvaluation,
    RegisteredModel,
    ResourcePolicy,
    TrainingRun,
)
from backend.ml.resource_optimizer import greedy_resource_plan, train_q_policy
from backend.database import engine

logger = logging.getLogger("ignis360.ml")
router = APIRouter(prefix="/api/ml", tags=["Datasets and models"])
MAX_UPLOAD_BYTES = 50 * 1024 * 1024
ALLOWED_EXTENSIONS = {".csv", ".json", ".jpg", ".jpeg", ".png", ".wav"}


class ModelTrainingRequest(BaseModel):
    dataset_id: str
    target_column: str = Field(min_length=1, max_length=128)
    algorithm: Literal["random_forest", "gradient_boosting", "xgboost"]
    name: str | None = Field(default=None, max_length=255)
    seed: int = 42


class SplitRequest(BaseModel):
    test_fraction: float = Field(default=0.2, ge=0.1, le=0.5)
    seed: int = 42


class ResourcePlanRequest(BaseModel):
    available_units: float = Field(ge=0, le=1_000_000)
    needs: list[dict[str, Any]] = Field(max_length=1000)


class QTrainingRequest(BaseModel):
    name: str = Field(default="Q-learning resource policy", max_length=255)
    transitions: list[tuple[str, str, float, str]] = Field(min_length=1, max_length=10000)
    actions: list[str] = Field(min_length=1, max_length=100)
    episodes: int = Field(default=100, ge=1, le=10000)
    seed: int = 42


def _dataset_path(dataset: ManagedDataset) -> Path:
    path = (settings.datasets_dir / "managed" / dataset.file_path).resolve()
    root = (settings.datasets_dir / "managed").resolve()
    if path.parent != root:
        raise HTTPException(status_code=500, detail="Dataset storage path is invalid.")
    return path


def _dataset_payload(dataset: ManagedDataset) -> dict[str, Any]:
    return {
        "id": dataset.id,
        "name": dataset.name,
        "data_type": dataset.data_type,
        "status": dataset.status,
        "file_size_bytes": dataset.file_size_bytes,
        "row_count": dataset.row_count,
        "columns": dataset.columns,
        "notes": dataset.notes,
        "created_at": dataset.created_at.isoformat(),
    }


def _model_payload(model: RegisteredModel) -> dict[str, Any]:
    return {
        "id": model.id,
        "name": model.name,
        "algorithm": model.algorithm,
        "status": model.status,
        "dataset_id": model.dataset_id,
        "target_column": model.target_column,
        "metrics": model.metrics,
        "error_message": model.error_message,
        "created_at": model.created_at.isoformat(),
        "completed_at": model.completed_at.isoformat() if model.completed_at else None,
    }


@router.post("/datasets/upload")
async def upload_dataset(
    file: UploadFile = File(...),
    data_type: Literal["image", "audio", "tabular", "wildlife", "fire"] = Query("tabular"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=415, detail="Upload CSV, JSON, JPG, PNG, or WAV files.")
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Dataset upload exceeds the 50 MB limit.")
    if not content:
        raise HTTPException(status_code=422, detail="The uploaded dataset is empty.")
    rows = None
    columns: list[str] = []
    notes = None
    try:
        if suffix == ".csv":
            rows, columns = parse_csv(content)
        elif suffix == ".json":
            parsed = json.loads(content)
            if not isinstance(parsed, list) or not parsed or not all(isinstance(item, dict) for item in parsed):
                raise ValueError("JSON datasets must be non-empty arrays of records.")
            if len(parsed) > 100_000:
                raise ValueError("JSON datasets cannot exceed 100,000 rows.")
            columns = sorted({str(key) for item in parsed for key in item})
            if len(columns) > 2000:
                raise ValueError("JSON datasets cannot exceed 2000 columns.")
            rows = [{column: str(item.get(column, "")) for column in columns} for item in parsed]
        else:
            notes = "Media upload stored locally; no inference is run until a compatible model is configured."
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError, DatasetValidationError) as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    dataset_id = str(uuid.uuid4())
    directory = settings.datasets_dir / "managed"
    directory.mkdir(parents=True, exist_ok=True)
    file_name = f"{dataset_id}{suffix}"
    path = directory / file_name
    try:
        path.write_bytes(content)
    except OSError as error:
        logger.exception("Could not save uploaded dataset %s", dataset_id)
        raise HTTPException(status_code=500, detail="The dataset could not be stored.") from error
    record = ManagedDataset(
        id=dataset_id,
        name=Path(file.filename or file_name).name[:255],
        data_type=data_type,
        status="ready",
        file_path=file_name,
        file_size_bytes=len(content),
        row_count=len(rows) if rows is not None else None,
        columns=columns,
        notes=notes,
        created_at=datetime.now(timezone.utc),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return _dataset_payload(record)


@router.get("/datasets")
def list_datasets(limit: int = 200, db: Session = Depends(get_db)) -> dict[str, Any]:
    records = db.scalars(
        select(ManagedDataset).order_by(ManagedDataset.created_at.desc()).limit(max(1, min(limit, 1000)))
    ).all()
    return {"datasets": [_dataset_payload(item) for item in records]}


@router.get("/datasets/{dataset_id}")
def get_dataset(dataset_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    record = db.get(ManagedDataset, dataset_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Dataset was not found.")
    result = _dataset_payload(record)
    if Path(record.file_path).suffix.lower() == ".csv":
        rows, columns = load_records(_dataset_path(record))
        result["preview"] = preview(rows, columns)
    return result


@router.post("/datasets/{dataset_id}/split")
def split_dataset(
    dataset_id: str,
    request: SplitRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    record = db.get(ManagedDataset, dataset_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Dataset was not found.")
    if record.row_count is None:
        raise HTTPException(status_code=415, detail="Only tabular datasets can be split.")
    try:
        split = deterministic_split(record.row_count, request.test_fraction, request.seed)
    except DatasetValidationError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return {
        "dataset_id": dataset_id,
        "train_count": len(split["train_indices"]),
        "test_count": len(split["test_indices"]),
        "train_indices": split["train_indices"],
        "test_indices": split["test_indices"],
        "seed": request.seed,
    }


def _run_training(model_id: str, run_id: str, dataset_id: str, target: str, algorithm: str, seed: int) -> None:
    with SessionLocal() as db:
        model = db.get(RegisteredModel, model_id)
        run = db.get(TrainingRun, run_id)
        dataset = db.get(ManagedDataset, dataset_id)
        if not model or not run or not dataset:
            logger.error("Training job %s lost its persisted records.", run_id)
            return
        try:
            rows, _ = load_records(_dataset_path(dataset))
            artifact_path = resolve_model_artifact(model.id)
            metrics = train_classifier(rows, target, algorithm, artifact_path, seed)
            model.status = "ready"
            model.artifact_path = artifact_path.name
            model.metrics = metrics
            model.error_message = None
            run.status = "completed"
            run.progress = 1.0
            run.message = "Training and held-out evaluation completed."
        except (DatasetValidationError, TrainingDependencyUnavailable, ValueError) as error:
            logger.warning("Training job %s failed validation or dependency checks: %s", run_id, error)
            model.status = "failed"
            model.error_message = str(error)
            run.status = "failed"
            run.message = str(error)
        except Exception as error:
            logger.exception("Training job %s failed unexpectedly.", run_id)
            model.status = "failed"
            model.error_message = "Training failed unexpectedly. Review the server log."
            run.status = "failed"
            run.message = "Training failed unexpectedly. Review the server log."
        finally:
            completed = datetime.now(timezone.utc)
            model.completed_at = completed
            run.completed_at = completed
            db.commit()


@router.post("/models/train", status_code=202)
def start_training(
    request: ModelTrainingRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    dataset = db.get(ManagedDataset, request.dataset_id)
    if dataset is None:
        raise HTTPException(status_code=404, detail="Dataset was not found.")
    if Path(dataset.file_path).suffix.lower() != ".csv":
        raise HTTPException(status_code=415, detail="Training currently requires a labeled CSV dataset.")
    if request.target_column not in dataset.columns:
        raise HTTPException(status_code=422, detail="Target column was not found in the selected dataset.")
    model_id = str(uuid.uuid4())
    run_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc)
    model = RegisteredModel(
        id=model_id,
        name=request.name or f"{request.algorithm} · {dataset.name}",
        algorithm=request.algorithm,
        status="training",
        dataset_id=dataset.id,
        target_column=request.target_column,
        artifact_path=f"{model_id}.pkl",
        metrics={},
        created_at=now,
    )
    run = TrainingRun(
        id=run_id,
        model_id=model_id,
        status="queued",
        progress=0.0,
        message="Waiting for background training.",
        created_at=now,
    )
    db.add_all([model, run])
    db.commit()
    background_tasks.add_task(
        _run_training, model_id, run_id, dataset.id,
        request.target_column, request.algorithm, request.seed,
    )
    return {"model_id": model_id, "training_run_id": run_id, "status": "queued"}


@router.get("/training/{run_id}")
def training_status(run_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    run = db.get(TrainingRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Training run was not found.")
    model = db.get(RegisteredModel, run.model_id)
    return {
        "run_id": run.id,
        "model_id": run.model_id,
        "status": run.status,
        "progress": run.progress,
        "message": run.message,
        "model": _model_payload(model) if model else None,
    }


@router.get("/models")
def list_models(limit: int = 200, db: Session = Depends(get_db)) -> dict[str, Any]:
    records = db.scalars(
        select(RegisteredModel).order_by(RegisteredModel.created_at.desc()).limit(max(1, min(limit, 1000)))
    ).all()
    return {"models": [_model_payload(record) for record in records]}


@router.get("/models/compare")
def compare_models(db: Session = Depends(get_db)) -> dict[str, Any]:
    records = db.scalars(
        select(RegisteredModel).where(RegisteredModel.status == "ready")
    ).all()
    return {
        "models": [
            {"id": item.id, "name": item.name, "algorithm": item.algorithm, **item.metrics}
            for item in records
        ],
        "metric_note": "Comparison is valid only when datasets and splits are comparable.",
    }


@router.post("/models/{model_id}/evaluate")
def evaluate_model(
    model_id: str,
    dataset_id: str = Query(...),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    model = db.get(RegisteredModel, model_id)
    dataset = db.get(ManagedDataset, dataset_id)
    if model is None or dataset is None:
        raise HTTPException(status_code=404, detail="Model or dataset was not found.")
    if model.status != "ready":
        raise HTTPException(status_code=409, detail="Only trained models can be evaluated.")
    if dataset.data_type not in {"tabular", "wildlife", "fire"} or Path(dataset.file_path).suffix.lower() != ".csv":
        raise HTTPException(status_code=415, detail="Evaluation requires a labeled CSV dataset.")
    try:
        artifact_path = resolve_model_artifact(model.id)
        with artifact_path.open("rb") as file:
            artifact = pickle.load(file)
        rows, _ = load_records(_dataset_path(dataset))
        if not rows or model.target_column not in rows[0]:
            raise DatasetValidationError("Evaluation dataset is missing the model target column.")
        expected = [row[model.target_column] for row in rows]
        unknown = set(expected) - set(artifact["label_encoder"].classes_)
        if unknown:
            raise DatasetValidationError("Evaluation dataset contains target classes not seen during training.")
        features = transform_features(rows, model.target_column)
        matrix = artifact["vectorizer"].transform(features)
        predicted = artifact["label_encoder"].inverse_transform(artifact["model"].predict(matrix).astype(int))
        metrics = classification_metrics(expected, [str(value) for value in predicted])
        if len(artifact["label_encoder"].classes_) == 2 and len(set(expected)) == 2:
            codes = artifact["label_encoder"].transform(expected)
            probabilities = artifact["model"].predict_proba(matrix)[:, 1]
            metrics.update(
                binary_curves(
                    [int(value) for value in codes],
                    [float(value) for value in probabilities],
                    str(artifact["label_encoder"].classes_[1]),
                )
            )
    except (OSError, pickle.PickleError, KeyError, TypeError, ValueError) as error:
        raise HTTPException(status_code=422, detail=f"Model evaluation failed: {error}") from error
    evaluation = ModelEvaluation(
        model_id=model.id,
        dataset_id=dataset.id,
        metrics=metrics,
        created_at=datetime.now(timezone.utc),
    )
    db.add(evaluation)
    db.commit()
    return {"evaluation_id": evaluation.id, "model_id": model.id, "dataset_id": dataset.id, "metrics": metrics}


@router.get("/evaluations")
def list_evaluations(limit: int = 200, db: Session = Depends(get_db)) -> dict[str, Any]:
    records = db.scalars(
        select(ModelEvaluation).order_by(ModelEvaluation.created_at.desc()).limit(max(1, min(limit, 1000)))
    ).all()
    return {
        "evaluations": [
            {"id": item.id, "model_id": item.model_id, "dataset_id": item.dataset_id,
             "metrics": item.metrics, "created_at": item.created_at.isoformat()}
            for item in records
        ]
    }


@router.post("/resources/plan")
def plan_resources(request: ResourcePlanRequest) -> dict[str, Any]:
    try:
        return greedy_resource_plan(request.needs, request.available_units)
    except (TypeError, ValueError) as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.post("/resources/train-q-policy")
def train_resource_q_policy(
    request: QTrainingRequest, db: Session = Depends(get_db)
) -> dict[str, Any]:
    try:
        result = train_q_policy(
            request.transitions, request.actions, request.episodes, request.seed
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    valid_actions = set(request.actions)
    if any(action not in valid_actions for _, action, _, _ in request.transitions):
        raise HTTPException(
            status_code=422,
            detail="Every observed transition action must be included in the action list.",
        )
    record = ResourcePolicy(
        id=str(uuid.uuid4()),
        name=request.name,
        actions=request.actions,
        policy=result["policy"],
        q_values=result["q_values"],
        episodes=request.episodes,
        seed=request.seed,
        transition_count=len(request.transitions),
        created_at=datetime.now(timezone.utc),
    )
    db.add(record)
    db.commit()
    return {
        "id": record.id,
        **result,
        "transition_count": record.transition_count,
        "created_at": record.created_at.isoformat(),
    }


@router.get("/resources/policies")
def list_resource_policies(db: Session = Depends(get_db)) -> dict[str, Any]:
    records = db.scalars(
        select(ResourcePolicy).order_by(ResourcePolicy.created_at.desc()).limit(100)
    ).all()
    return {
        "policies": [
            {"id": item.id, "name": item.name, "policy": item.policy,
             "episodes": item.episodes, "seed": item.seed,
             "transition_count": item.transition_count,
             "created_at": item.created_at.isoformat()}
            for item in records
        ]
    }


def recover_interrupted_training_runs() -> int:
    """Mark process-local queued or running work interrupted by a restart."""
    recovered = 0
    with SessionLocal() as db:
        runs = db.scalars(
            select(TrainingRun).where(TrainingRun.status.in_(("queued", "running")))
        ).all()
        for run in runs:
            run.status = "failed"
            run.message = "Training was interrupted by a server restart; submit a new run."
            run.completed_at = datetime.now(timezone.utc)
            model = db.get(RegisteredModel, run.model_id)
            if model and model.status == "training":
                model.status = "failed"
                model.error_message = run.message
                model.completed_at = run.completed_at
            recovered += 1
        if recovered:
            db.commit()
    return recovered


@router.get("/system/readiness")
def system_readiness(db: Session = Depends(get_db)) -> dict[str, Any]:
    dataset_count = len(db.scalars(select(ManagedDataset.id)).all())
    model_count = len(db.scalars(select(RegisteredModel.id)).all())
    ready_models = len(
        db.scalars(select(RegisteredModel.id).where(RegisteredModel.status == "ready")).all()
    )
    weight_files = [
        path.name
        for path in settings.models_dir.iterdir()
        if path.is_file() and path.suffix.lower() in {".onnx", ".pt", ".pth", ".h5"}
    ] if settings.models_dir.exists() else []
    return {
        "status": "ok",
        "stored_datasets": dataset_count,
        "registered_models": model_count,
        "ready_models": ready_models,
        "local_weight_files": weight_files,
        "database_dialect": engine.dialect.name,
        "sqlite_backup_available": engine.dialect.name == "sqlite",
        "limitations": [
            "Readiness reports local artifact presence, not scientific validity.",
            "No CAL01, BLIND01, or BLIND02 evaluation datasets are bundled.",
        ],
    }


@router.post("/system/backup")
def create_database_backup(db: Session = Depends(get_db)) -> dict[str, Any]:
    if engine.dialect.name != "sqlite":
        raise HTTPException(status_code=501, detail="Local backup is only implemented for SQLite.")
    source_path = settings.database_path
    if not source_path.is_file():
        raise HTTPException(status_code=404, detail="The configured SQLite database file was not found.")
    directory = settings.storage_dir / "backups"
    directory.mkdir(parents=True, exist_ok=True)
    backup_id = str(uuid.uuid4())
    file_name = f"ignis360-{backup_id}.sqlite3"
    destination = directory / file_name
    try:
        with sqlite3.connect(source_path) as source, sqlite3.connect(destination) as target:
            source.backup(target)
        size = destination.stat().st_size
    except sqlite3.Error as error:
        logger.exception("Could not create SQLite backup %s", backup_id)
        if destination.exists():
            destination.unlink()
        raise HTTPException(status_code=500, detail="Database backup failed.") from error
    record = DatabaseBackup(
        id=backup_id,
        file_name=file_name,
        size_bytes=size,
        created_at=datetime.now(timezone.utc),
    )
    db.add(record)
    db.commit()
    return {
        "id": record.id,
        "file_name": record.file_name,
        "size_bytes": record.size_bytes,
        "created_at": record.created_at.isoformat(),
        "storage": "local_only",
        "note": "Backup is stored on this machine and is not an offsite disaster-recovery copy.",
    }


@router.get("/system/backups")
def list_database_backups(db: Session = Depends(get_db)) -> dict[str, Any]:
    records = db.scalars(
        select(DatabaseBackup).order_by(DatabaseBackup.created_at.desc()).limit(100)
    ).all()
    return {
        "backups": [
            {"id": item.id, "file_name": item.file_name, "size_bytes": item.size_bytes,
             "created_at": item.created_at.isoformat()}
            for item in records
        ]
    }


@router.get("/system/backups/{backup_id}/download")
def download_database_backup(
    backup_id: str, db: Session = Depends(get_db)
) -> FileResponse:
    record = db.get(DatabaseBackup, backup_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Backup was not found.")
    path = (settings.storage_dir / "backups" / record.file_name).resolve()
    if path.parent != (settings.storage_dir / "backups").resolve() or not path.is_file():
        raise HTTPException(status_code=404, detail="Backup file is unavailable.")
    return FileResponse(path, filename=record.file_name, media_type="application/octet-stream")
