"""Fireline dataset discovery, validation, checkpoint, and export APIs.

This project currently has no authentication or authorization dependency. These
endpoints follow the existing local API pattern and must not be exposed publicly
until an authentication policy is implemented.
"""

from __future__ import annotations

import csv
import json
import logging
import math
import re
import uuid
from datetime import datetime, timezone
from itertools import chain
from pathlib import Path
from typing import Any, Iterable, Iterator

from fastapi import APIRouter, Body, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
import numpy as np
from sqlalchemy import delete
from sqlalchemy.orm import Session
from starlette.background import BackgroundTask

from backend.config import settings
from backend.data_pipeline.checkpoint_handler import CheckpointHandler
from backend.data_pipeline.dataset_manager import DatasetManager
from backend.data_pipeline.feature_engineer import FeatureEngineer
from backend.data_pipeline.loader import (
    MAX_METADATA_BYTES,
    SUPPORTED_FORMATS,
    DatasetLoadError,
    DatasetLoader,
    iter_records,
)
from backend.data_pipeline.models import (
    AgentData,
    ConflictRecord,
    DatasetMetadata,
    FireState,
    GroundTruth,
    Observation,
    Terrain,
    Weather,
)
from backend.data_pipeline.preprocessor import DataPreprocessor
from backend.data_pipeline.validator import (
    STEP_KEYS,
    DataValidator,
    _first,
)
from backend.database import get_db

logger = logging.getLogger("ignis360.api.datasets")
router = APIRouter(prefix="/api/datasets", tags=["Fireline datasets"])
MAX_UPLOAD_BYTES = 25 * 1024 * 1024
MAX_UPLOAD_TOTAL_BYTES = 100 * 1024 * 1024
MAX_UPLOAD_FILES = 20
MAX_EXPORT_RECORDS = 100_000
MAX_PAGE_SIZE = 5_000
RESOURCE_NAMES = {"terrain", "weather", "fire_grid", "observations", "agents", "ground_truth"}
DATASET_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
loader = DatasetLoader(settings.fireline_dataset_dir)
checkpoint_handler = CheckpointHandler(loader)
dataset_manager = DatasetManager(loader, checkpoint_handler)
validator = DataValidator()
preprocessor = DataPreprocessor()
feature_engineer = FeatureEngineer()


def _http_error(error: Exception) -> HTTPException:
    if isinstance(error, FileNotFoundError):
        return HTTPException(status_code=404, detail=str(error))
    if isinstance(error, DatasetLoadError):
        message = str(error)
        code = 404 if "not found" in message.lower() or "does not contain" in message.lower() else 422
        return HTTPException(status_code=code, detail=message)
    if isinstance(error, ValueError):
        return HTTPException(status_code=422, detail=str(error))
    logger.exception("Fireline dataset request failed: %s", error)
    return HTTPException(
        status_code=500,
        detail="The dataset request failed. Check the server logs for details.",
    )


def _dataset_id(dataset_id: str) -> str:
    if not DATASET_NAME.fullmatch(dataset_id):
        raise HTTPException(
            status_code=422,
            detail="Dataset ID must contain only letters, numbers, underscores, and hyphens.",
        )
    return dataset_id


def _dataset_path(dataset_id: str) -> Path:
    dataset_id = _dataset_id(dataset_id)
    root = settings.fireline_dataset_dir.resolve()
    path = (root / dataset_id).resolve()
    if root not in path.parents:
        raise HTTPException(status_code=422, detail="Dataset path is outside the configured root.")
    if not path.is_dir():
        raise HTTPException(
            status_code=404,
            detail=f"Dataset {dataset_id} is not present under the configured dataset root.",
        )
    return path


def _manifest(dataset_id: str, require_ground_truth: bool = False) -> dict[str, Any]:
    path = _dataset_path(dataset_id)
    return loader._load_dataset_manifest(path, require_ground_truth=require_ground_truth)


def _store_manifest(db: Session, manifest: dict[str, Any]) -> DatasetMetadata:
    name = manifest["name"]
    stored_manifest = manifest
    if name.upper().startswith("BLIND"):
        stored_manifest = {**manifest, "inventory": dict(manifest["inventory"])}
        stored_manifest["inventory"]["ground_truth"] = []
    row = db.get(DatasetMetadata, name)
    if row is None:
        row = DatasetMetadata(
            dataset_id=name,
            dataset_type="blind" if name.upper().startswith("BLIND") else "calibration",
            root_path=manifest["path"],
            status=stored_manifest["status"],
            metadata_json=stored_manifest["metadata"],
            inventory_json=stored_manifest["inventory"],
            last_error=None,
            updated_at=datetime.now(timezone.utc),
        )
        db.add(row)
    else:
        row.root_path = manifest["path"]
        row.status = stored_manifest["status"]
        row.metadata_json = stored_manifest["metadata"]
        row.inventory_json = stored_manifest["inventory"]
        row.last_error = None
        row.updated_at = datetime.now(timezone.utc)
    db.flush()
    return row


def _iter_records(dataset_path: Path, resource: str) -> Iterator[dict[str, Any]]:
    yield from loader._read_resource(dataset_path, resource)


def _checkpoint_records(
    dataset_id: str, checkpoint_num: int, resource: str
) -> tuple[dict[str, Any], Iterator[dict[str, Any]]]:
    checkpoint = checkpoint_handler.load_at_checkpoint(dataset_id, checkpoint_num)
    records = checkpoint_handler.iter_resource_at_checkpoint(checkpoint, resource)
    return checkpoint, records


def _public_manifest(manifest: dict[str, Any]) -> dict[str, Any]:
    if not manifest["name"].upper().startswith("BLIND"):
        return manifest
    result = {**manifest, "inventory": dict(manifest["inventory"])}
    result["inventory"]["ground_truth"] = []
    return result


def _paginate(
    records: Iterable[dict[str, Any]], offset: int, limit: int
) -> dict[str, Any]:
    if offset < 0:
        raise HTTPException(status_code=422, detail="offset must be zero or greater.")
    if limit < 1 or limit > MAX_PAGE_SIZE:
        raise HTTPException(status_code=422, detail=f"limit must be between 1 and {MAX_PAGE_SIZE}.")
    iterator = iter(records)
    skipped = 0
    while skipped < offset:
        if next(iterator, None) is None:
            return {"items": [], "offset": offset, "limit": limit, "has_more": False}
        skipped += 1
    items = []
    for _ in range(limit + 1):
        item = next(iterator, None)
        if item is None:
            break
        items.append(item)
    has_more = len(items) > limit
    return {
        "items": items[:limit],
        "offset": offset,
        "limit": limit,
        "has_more": has_more,
    }


def _as_int(record: dict[str, Any], keys: tuple[str, ...]) -> int | None:
    value = _first(record, keys)
    if value in (None, ""):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _as_float(record: dict[str, Any], keys: tuple[str, ...]) -> float | None:
    value = _first(record, keys)
    if value in (None, ""):
        return None
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return None
    return numeric if math.isfinite(numeric) else None


def _coordinates(record: dict[str, Any]) -> tuple[int | None, int | None]:
    result = validator.validate_coordinates(record)
    if result["valid"]:
        return result["row"], result["col"]
    return None, None


def _timestamp(record: dict[str, Any]) -> datetime | None:
    result = validator.validate_timestamps(record)
    if result.get("field") is None or not result["valid"]:
        return None
    value = record[result["field"]]
    if isinstance(value, datetime):
        return value
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def _json_safe(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_safe(item) for item in value]
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def _persist_records(
    db: Session,
    dataset_id: str,
    resource: str,
    records: Iterable[dict[str, Any]],
) -> int:
    model_by_resource = {
        "terrain": Terrain,
        "weather": Weather,
        "fire_grid": FireState,
        "observations": Observation,
        "agents": AgentData,
        "ground_truth": GroundTruth,
    }
    model = model_by_resource[resource]
    db.execute(delete(model).where(model.dataset_id == dataset_id))
    batch = []
    count = 0
    for record in records:
        row, col = _coordinates(record)
        safe_record = _json_safe(record)
        if resource == "terrain":
            instance = Terrain(
                dataset_id=dataset_id,
                row=row,
                col=col,
                elevation=_as_float(record, ("elevation", "altitude", "elevation_m")),
                slope=_as_float(record, ("slope", "slope_degrees")),
                vegetation_type=record.get("vegetation_type", record.get("vegetation")),
                vegetation_density=_as_float(record, ("vegetation_density", "density")),
                fuel_moisture=_as_float(record, ("fuel_moisture", "fuel_moisture_percent")),
                source_record=safe_record,
            )
        elif resource == "weather":
            instance = Weather(
                dataset_id=dataset_id,
                step=_as_int(record, STEP_KEYS),
                row=row,
                col=col,
                temperature=_as_float(record, ("temperature_c", "temperature")),
                humidity=_as_float(record, ("relative_humidity", "humidity")),
                wind_speed=_as_float(record, ("wind_speed_mps", "wind_speed")),
                wind_direction=_as_float(record, ("wind_direction_degrees", "wind_direction")),
                rainfall=_as_float(record, ("rainfall", "precipitation")),
                source_record=safe_record,
            )
        elif resource in {"fire_grid", "ground_truth"}:
            step = _as_int(record, STEP_KEYS)
            if step is None or row is None or col is None:
                continue
            state = _as_int(record, ("state", "fire_state"))
            if state not in {0, 1, 2, 3}:
                continue
            instance = (
                GroundTruth(
                    dataset_id=dataset_id,
                    step=step,
                    available_step=_as_int(record, ("available_step", "availability_step")),
                    row=row,
                    col=col,
                    state=state,
                    source_record=safe_record,
                )
                if resource == "ground_truth"
                else FireState(
                    dataset_id=dataset_id,
                    step=step,
                    row=row,
                    col=col,
                    state=state,
                    available_step=_as_int(record, ("available_step", "availability_step")),
                    is_ground_truth=False,
                    source_record=safe_record,
                )
            )
        elif resource == "observations":
            measure_field = next(
                (
                    key
                    for key in (
                        "measurement_value",
                        "value",
                        "temperature",
                        "temperature_c",
                        "humidity",
                        "relative_humidity",
                        "wind_speed",
                        "fire_state",
                        "species",
                        "label",
                    )
                    if key in record
                ),
                None,
            )
            instance = Observation(
                dataset_id=dataset_id,
                event_step=_as_int(record, ("event_step", "step", "time_step", "timestep")),
                available_step=_as_int(
                    record, ("available_step", "availability_step", "observed_at_step")
                ),
                observed_at=_timestamp(record),
                sensor_id=str(record.get("sensor_id", record.get("sensor", ""))) or None,
                sensor_type=record.get("sensor_type"),
                measurement_type=record.get(
                    "measurement_type", measure_field
                ),
                row=row,
                col=col,
                measurement_value=(
                    _json_safe(record[measure_field]) if measure_field is not None else None
                ),
                confidence=_as_float(record, ("confidence", "sensor_confidence")),
                sensor_status=record.get("sensor_status", record.get("status")),
                is_ground_truth=False,
                source_record=safe_record,
            )
        else:
            instance = AgentData(
                dataset_id=dataset_id,
                agent_id=str(record.get("agent_id", record.get("id", ""))) or None,
                agent_type=record.get("agent_type", record.get("kind")),
                event_step=_as_int(record, ("event_step", "step", "time_step", "timestep")),
                available_step=_as_int(
                    record, ("available_step", "availability_step", "observed_at_step")
                ),
                row=row,
                col=col,
                fuel_level=_as_float(record, ("fuel_level", "fuel")),
                resource_units=_as_float(record, ("resource_units", "resources")),
                status=record.get("status"),
                source_record=safe_record,
            )
        batch.append(instance)
        count += 1
        if len(batch) >= 500:
            db.add_all(batch)
            db.flush()
            batch.clear()
    if batch:
        db.add_all(batch)
    db.flush()
    return count


@router.get("")
def list_datasets(db: Session = Depends(get_db)) -> dict[str, Any]:
    try:
        datasets = dataset_manager.list_datasets()
        for item in datasets:
            if (
                item.get("available")
                and item.get("metadata") is not None
                and DATASET_NAME.fullmatch(item["name"])
            ):
                path = _dataset_path(item["name"])
                manifest = loader._load_dataset_manifest(
                    path, require_ground_truth=item["name"].upper() == "CAL01"
                )
                _store_manifest(db, manifest)
        db.commit()
        return {"datasets": datasets, "dataset_root": str(settings.fireline_dataset_dir)}
    except Exception as error:
        db.rollback()
        if isinstance(error, HTTPException):
            raise
        if isinstance(error, (DatasetLoadError, ValueError, FileNotFoundError)):
            raise _http_error(error) from error
        logger.exception("Could not list Fireline datasets.")
        raise HTTPException(status_code=500, detail="Could not list Fireline datasets.") from error


@router.get("/active")
def get_active_dataset() -> dict[str, Any]:
    return {"active": dataset_manager.get_active_dataset()}


@router.post("/{dataset_id}/unload")
def unload_dataset(dataset_id: str | None = None) -> dict[str, Any]:
    try:
        return dataset_manager.unload_dataset(dataset_id)
    except (DatasetLoadError, ValueError) as error:
        raise _http_error(error) from error


@router.get("/{dataset_id}/metadata")
def get_metadata(dataset_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    try:
        manifest = _public_manifest(_manifest(dataset_id))
        _store_manifest(db, manifest)
        db.commit()
        return manifest
    except Exception as error:
        db.rollback()
        if isinstance(error, HTTPException):
            raise
        if isinstance(error, (DatasetLoadError, ValueError, FileNotFoundError)):
            raise _http_error(error) from error
        logger.exception("Could not load dataset metadata for %s.", dataset_id)
        raise HTTPException(status_code=500, detail="Could not load dataset metadata.") from error


@router.get("/{dataset_id}/terrain")
def get_terrain(
    dataset_id: str,
    offset: int = Query(0, ge=0),
    limit: int = Query(1000, ge=1, le=MAX_PAGE_SIZE),
) -> dict[str, Any]:
    try:
        return _paginate(_iter_records(_dataset_path(dataset_id), "terrain"), offset, limit)
    except (DatasetLoadError, ValueError, FileNotFoundError) as error:
        raise _http_error(error) from error


@router.get("/{dataset_id}/weather")
def get_weather(
    dataset_id: str,
    start_step: int | None = Query(None, ge=0),
    end_step: int | None = Query(None, ge=0),
    checkpoint_num: int | None = Query(None, ge=0),
    offset: int = Query(0, ge=0),
    limit: int = Query(1000, ge=1, le=MAX_PAGE_SIZE),
) -> dict[str, Any]:
    try:
        if dataset_id.upper().startswith("BLIND"):
            if checkpoint_num is None:
                raise HTTPException(
                    status_code=422,
                    detail="A checkpoint number is required to read blind weather data.",
                )
            checkpoint, records = _checkpoint_records(
                dataset_id, checkpoint_num, "weather"
            )
            if start_step is not None or end_step is not None:
                records = (
                    record
                    for record in records
                    if (start_step is None or _as_int(record, STEP_KEYS) >= start_step)
                    and (end_step is None or _as_int(record, STEP_KEYS) <= end_step)
                )
            return {
                "checkpoint_step": checkpoint["checkpoint_step"],
                **_paginate(records, offset, limit),
            }
        dataset_path = _dataset_path(dataset_id)
        records = loader._read_resource(dataset_path, "weather", start_step, end_step)
        return _paginate(records, offset, limit)
    except HTTPException:
        raise
    except (DatasetLoadError, ValueError, FileNotFoundError) as error:
        raise _http_error(error) from error


@router.get("/{dataset_id}/fire-state")
def get_fire_state(
    dataset_id: str,
    step: int | None = Query(None, ge=0),
    checkpoint_num: int | None = Query(None, ge=0),
    offset: int = Query(0, ge=0),
    limit: int = Query(1000, ge=1, le=MAX_PAGE_SIZE),
) -> dict[str, Any]:
    try:
        if dataset_id.upper().startswith("BLIND"):
            if checkpoint_num is None:
                raise HTTPException(
                    status_code=422,
                    detail="A checkpoint number is required to read blind fire-state data.",
                )
            checkpoint = checkpoint_handler.load_at_checkpoint(dataset_id, checkpoint_num)
            records = checkpoint_handler.iter_fire_state(dataset_id, checkpoint_num)
            response_step = checkpoint["checkpoint_step"]
        else:
            if step is None:
                raise HTTPException(status_code=422, detail="A simulation step is required.")
            records = loader.load_fire_state(_dataset_path(dataset_id), step)
            response_step = step
        return {"step": response_step, **_paginate(records, offset, limit)}
    except HTTPException:
        raise
    except (DatasetLoadError, ValueError, FileNotFoundError) as error:
        raise _http_error(error) from error


@router.get("/{dataset_id}/observations")
def get_observations(
    dataset_id: str,
    sensor_type: str | None = None,
    step: int | None = Query(None, ge=0),
    checkpoint_step: int | None = Query(None, ge=0),
    checkpoint_num: int | None = Query(None, ge=0),
    offset: int = Query(0, ge=0),
    limit: int = Query(1000, ge=1, le=MAX_PAGE_SIZE),
) -> dict[str, Any]:
    try:
        if dataset_id.upper().startswith("BLIND"):
            if checkpoint_num is None:
                raise HTTPException(
                    status_code=422,
                    detail="A checkpoint number is required to read blind observations.",
                )
            records = checkpoint_handler.iter_available_observations(
                dataset_id, checkpoint_num
            )
        else:
            records = _iter_records(_dataset_path(dataset_id), "observations")
        if sensor_type:
            records = (
                record
                for record in records
                if str(record.get("sensor_type", "")).lower() == sensor_type.lower()
            )
        if step is not None:
            records = (
                record for record in records if _as_int(record, STEP_KEYS) == step
            )
        if checkpoint_step is not None and not dataset_id.upper().startswith("BLIND"):
            records = validator.filter_available_observations(records, checkpoint_step)
        return _paginate(records, offset, limit)
    except HTTPException:
        raise
    except (DatasetLoadError, ValueError, FileNotFoundError) as error:
        raise _http_error(error) from error


@router.get("/{dataset_id}/agents")
def get_agents(
    dataset_id: str,
    step: int | None = Query(None, ge=0),
    checkpoint_step: int | None = Query(None, ge=0),
    checkpoint_num: int | None = Query(None, ge=0),
    offset: int = Query(0, ge=0),
    limit: int = Query(1000, ge=1, le=MAX_PAGE_SIZE),
) -> dict[str, Any]:
    try:
        if dataset_id.upper().startswith("BLIND"):
            if checkpoint_num is None:
                raise HTTPException(
                    status_code=422,
                    detail="A checkpoint number is required to read blind agent data.",
                )
            _, records = _checkpoint_records(
                dataset_id, checkpoint_num, "agents"
            )
        else:
            records = _iter_records(_dataset_path(dataset_id), "agents")
        if step is not None:
            records = (
                record for record in records if _as_int(record, STEP_KEYS) == step
            )
        if checkpoint_step is not None and not dataset_id.upper().startswith("BLIND"):
            records = validator.filter_available_observations(records, checkpoint_step)
        return _paginate(records, offset, limit)
    except HTTPException:
        raise
    except (DatasetLoadError, ValueError, FileNotFoundError) as error:
        raise _http_error(error) from error


@router.get("/{dataset_id}/checkpoints")
def get_checkpoints(dataset_id: str) -> dict[str, Any]:
    try:
        return {
            "dataset_id": dataset_id,
            "checkpoints": checkpoint_handler.get_checkpoint_times_for_dataset(dataset_id),
        }
    except (DatasetLoadError, ValueError, FileNotFoundError) as error:
        raise _http_error(error) from error


@router.post("/{dataset_id}/checkpoint/{checkpoint_num}/load")
def load_blind_checkpoint(
    dataset_id: str,
    checkpoint_num: int,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        if not dataset_id.upper().startswith("BLIND"):
            raise HTTPException(
                status_code=422, detail="Checkpoint loading is reserved for blind datasets."
            )
        loaded = dataset_manager.load_dataset(dataset_id, checkpoint_num)
        inventory = dict(loaded["inventory"])
        inventory["ground_truth"] = []
        manifest = {
            "name": loaded["name"],
            "path": str(_dataset_path(dataset_id)),
            "metadata": loaded["metadata"],
            "inventory": inventory,
            "status": loaded["status"],
        }
        _store_manifest(db, manifest)
        db.commit()
        return {
            "dataset_id": dataset_id,
            "checkpoint": checkpoint_num,
            "checkpoint_step": loaded["checkpoint_step"],
            "status": loaded["status"],
            "inventory": inventory,
            "note": "Only records available and event-dated by this checkpoint can be returned.",
        }
    except HTTPException:
        db.rollback()
        raise
    except Exception as error:
        db.rollback()
        if isinstance(error, HTTPException):
            raise
        if isinstance(error, (DatasetLoadError, ValueError, FileNotFoundError)):
            raise _http_error(error) from error
        logger.exception("Could not load %s checkpoint %s.", dataset_id, checkpoint_num)
        raise HTTPException(status_code=500, detail="Could not load the requested checkpoint.") from error


@router.get("/{dataset_id}/checkpoint/{checkpoint_num}/observations")
def get_checkpoint_observations(
    dataset_id: str,
    checkpoint_num: int,
    offset: int = Query(0, ge=0),
    limit: int = Query(1000, ge=1, le=MAX_PAGE_SIZE),
) -> dict[str, Any]:
    try:
        if not dataset_id.upper().startswith("BLIND"):
            raise HTTPException(
                status_code=422, detail="Checkpoint observation loading is reserved for blind datasets."
            )
        loaded = checkpoint_handler.load_at_checkpoint(dataset_id, checkpoint_num)
        records = checkpoint_handler.iter_available_observations(dataset_id, checkpoint_num)
        return {
            "dataset_id": dataset_id,
            "checkpoint": checkpoint_num,
            "checkpoint_step": loaded["checkpoint_step"],
            **_paginate(records, offset, limit),
            "causal_filter": "available_step <= checkpoint_step and event_step <= checkpoint_step",
        }
    except HTTPException:
        raise
    except (DatasetLoadError, ValueError, FileNotFoundError) as error:
        raise _http_error(error) from error


@router.post("/{dataset_id}/checkpoint/{checkpoint_num}/evaluate")
def evaluate_checkpoint(
    dataset_id: str,
    checkpoint_num: int,
    predicted_grid: list[list[Any]] = Body(...),
) -> dict[str, Any]:
    try:
        if dataset_id.upper().startswith("BLIND"):
            raise HTTPException(
                status_code=422,
                detail="Ground-truth evaluation is unavailable for blind datasets.",
            )
        return checkpoint_handler.evaluate_at_checkpoint(
            _dataset_path(dataset_id),
            checkpoint_num,
            predicted_grid,
            dataset_id,
        )
    except HTTPException:
        raise
    except (DatasetLoadError, ValueError, FileNotFoundError) as error:
        raise _http_error(error) from error


@router.get("/{dataset_id}/statistics")
def get_statistics(
    dataset_id: str,
    checkpoint_num: int | None = Query(None, ge=0),
) -> dict[str, Any]:
    try:
        blind = dataset_id.upper().startswith("BLIND")
        if blind and checkpoint_num is None:
            raise HTTPException(
                status_code=422,
                detail="A checkpoint number is required to read blind dataset statistics.",
            )
        if blind:
            checkpoint = checkpoint_handler.load_at_checkpoint(dataset_id, checkpoint_num)
            dataset_path = Path(checkpoint["dataset_path"])
            inventory = checkpoint["inventory"]
        else:
            checkpoint = None
            dataset_path = _dataset_path(dataset_id)
            inventory = loader._inventory(dataset_path)
        counts = {}
        fire_states: dict[str, int] = {}
        for resource, files in inventory.items():
            if blind and resource == "ground_truth":
                counts[resource] = None
                continue
            count = 0
            if blind and resource in {"fire_grid", "weather", "observations", "agents"}:
                records = checkpoint_handler.iter_resource_at_checkpoint(
                    checkpoint, resource
                )
            else:
                source_path = (
                    Path(checkpoint["path"])
                    if blind and checkpoint["checkpoint_inventory"].get(resource)
                    else dataset_path
                )
                records = (
                    loader._read_resource(source_path, resource)
                    if blind
                    else chain.from_iterable(
                        iter_records(dataset_path / relative_path)
                        for relative_path in files
                    )
                )
            for record in records:
                count += 1
                if resource == "fire_grid":
                    state = _as_int(record, ("state", "fire_state"))
                    if state is not None:
                        key = str(state)
                        fire_states[key] = fire_states.get(key, 0) + 1
            counts[resource] = count
        return {
            "dataset_id": dataset_id,
            "record_counts_by_resource": counts,
            "fire_state_counts": fire_states,
            "total_records": sum(value for value in counts.values() if value is not None),
            "checkpoint": checkpoint_num,
            "note": "Counts describe stored records, not inferred or forecast values.",
        }
    except HTTPException:
        raise
    except (DatasetLoadError, ValueError, FileNotFoundError) as error:
        raise _http_error(error) from error


@router.get("/{dataset_id}/quality")
def get_quality(
    dataset_id: str,
    checkpoint_num: int | None = Query(None, ge=0),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        blind = dataset_id.upper().startswith("BLIND")
        if blind and checkpoint_num is None:
            raise HTTPException(
                status_code=422,
                detail="A checkpoint number is required for blind-set quality reports.",
            )
        checkpoint = None
        if blind:
            checkpoint = checkpoint_handler.load_at_checkpoint(dataset_id, checkpoint_num)
            dataset_path = Path(checkpoint["dataset_path"])
            inventory = checkpoint["inventory"]
        else:
            dataset_path = _dataset_path(dataset_id)
        if blind:
            records = chain.from_iterable(
                checkpoint_handler.iter_resource_at_checkpoint(checkpoint, resource)
                for resource in ("observations", "weather", "agents")
                if inventory[resource]
            )
        else:
            inventory = loader._inventory(dataset_path)
            sources = [
                file
                for resource in ("observations", "weather", "agents")
                if inventory[resource]
                for file in loader._resource_files(dataset_path, resource)
            ]
            records = chain.from_iterable(iter_records(file) for file in sources)
        manifest = loader._load_dataset_manifest(
            _dataset_path(dataset_id), require_ground_truth=False
        )
        expected_fields = manifest["metadata"].get("required_observation_fields", [])
        if not isinstance(expected_fields, list):
            expected_fields = []
        expected_steps = manifest["metadata"].get("expected_steps")
        if blind and isinstance(expected_steps, list):
            expected_steps = [
                step
                for step in expected_steps
                if _as_int({"step": step}, ("step",)) is not None
                and _as_int({"step": step}, ("step",)) <= checkpoint["checkpoint_step"]
            ]
        report = validator.report_data_quality(
            records,
            expected_fields=expected_fields,
            expected_steps=expected_steps if isinstance(expected_steps, list) else None,
        )
        _store_manifest(db, manifest)
        db.execute(
            delete(ConflictRecord).where(
                ConflictRecord.dataset_id == dataset_id,
                ConflictRecord.checkpoint_step
                == (checkpoint["checkpoint_step"] if blind else None),
            )
        )
        for conflict in report["conflicts"]:
            db.add(
                ConflictRecord(
                    dataset_id=dataset_id,
                    checkpoint_step=(
                        checkpoint["checkpoint_step"] if blind else None
                    ),
                    step=_as_int(conflict, ("step",)),
                    row=conflict["row"],
                    col=conflict["col"],
                    field=conflict["field"],
                    severity=conflict["severity"],
                    details=_json_safe(conflict),
                    created_at=datetime.now(timezone.utc),
                )
            )
        db.commit()
        return {
            "dataset_id": dataset_id,
            "checkpoint_step": checkpoint["checkpoint_step"] if blind else None,
            **report,
        }
    except HTTPException:
        db.rollback()
        raise
    except Exception as error:
        db.rollback()
        if isinstance(error, HTTPException):
            raise
        if isinstance(error, (DatasetLoadError, ValueError, FileNotFoundError)):
            raise _http_error(error) from error
        logger.exception("Could not compute quality report for %s.", dataset_id)
        raise HTTPException(status_code=500, detail="Could not compute the dataset quality report.") from error


@router.get("/{dataset_id}/coverage")
def get_coverage(
    dataset_id: str,
    sensor_type: str | None = None,
    checkpoint_num: int | None = Query(None, ge=0),
) -> dict[str, Any]:
    try:
        if dataset_id.upper().startswith("BLIND"):
            if checkpoint_num is None:
                raise HTTPException(
                    status_code=422,
                    detail="A checkpoint number is required for blind-set coverage.",
                )
            checkpoint, records = _checkpoint_records(
                dataset_id, checkpoint_num, "observations"
            )
        else:
            checkpoint = None
            records = _iter_records(_dataset_path(dataset_id), "observations")
        report = validator.report_coverage(
            records, sensor_type
        )
        return {
            "dataset_id": dataset_id,
            "checkpoint_step": checkpoint["checkpoint_step"] if checkpoint else None,
            **report,
        }
    except HTTPException:
        raise
    except (DatasetLoadError, ValueError, FileNotFoundError) as error:
        raise _http_error(error) from error


@router.get("/{dataset_id}/conflicts")
def get_conflicts(
    dataset_id: str,
    checkpoint_num: int | None = Query(None, ge=0),
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=MAX_PAGE_SIZE),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if not _dataset_path(dataset_id).is_dir():
        raise HTTPException(status_code=404, detail=f"Dataset {dataset_id} was not found.")
    blind = dataset_id.upper().startswith("BLIND")
    if blind and checkpoint_num is None:
        raise HTTPException(
            status_code=422,
            detail="A checkpoint number is required to read blind-set conflicts.",
        )
    checkpoint_step = (
        checkpoint_handler.load_at_checkpoint(dataset_id, checkpoint_num)["checkpoint_step"]
        if blind
        else None
    )
    rows = (
        db.query(ConflictRecord)
        .filter(
            ConflictRecord.dataset_id == dataset_id,
            ConflictRecord.checkpoint_step == checkpoint_step,
        )
        .order_by(ConflictRecord.id)
        .offset(offset)
        .limit(limit + 1)
        .all()
    )
    has_more = len(rows) > limit
    return {
        "items": [
            {
                "id": item.id,
                "step": item.step,
                "row": item.row,
                "col": item.col,
                "field": item.field,
                "severity": item.severity,
                "details": item.details,
                "resolved": item.resolved,
            }
            for item in rows[:limit]
        ],
        "offset": offset,
        "limit": limit,
        "has_more": has_more,
    }


@router.post("/upload")
async def upload_dataset_files(
    dataset_id: str = Form(...),
    resource: str = Form(...),
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    dataset_id = _dataset_id(dataset_id)
    if resource not in RESOURCE_NAMES | {"metadata"}:
        raise HTTPException(
            status_code=422,
            detail=f"resource must be one of {sorted(RESOURCE_NAMES | {'metadata'})}.",
        )
    if dataset_id.upper().startswith("BLIND") and resource == "ground_truth":
        raise HTTPException(
            status_code=422,
            detail="Blind-set ground truth must remain withheld from the application.",
        )
    if not files or len(files) > MAX_UPLOAD_FILES:
        raise HTTPException(
            status_code=422,
            detail=f"Upload between 1 and {MAX_UPLOAD_FILES} files per request.",
        )
    if any(not upload.filename or Path(upload.filename).name != upload.filename for upload in files):
        raise HTTPException(status_code=422, detail="Uploaded file names must not contain paths.")
    if resource == "metadata" and (
        len(files) != 1 or files[0].filename.lower() != "metadata.json"
    ):
        raise HTTPException(status_code=422, detail="Metadata upload must be one metadata.json file.")
    invalid = [
        upload.filename
        for upload in files
        if Path(upload.filename).suffix.lower() not in SUPPORTED_FORMATS
    ]
    if invalid:
        raise HTTPException(status_code=415, detail=f"Unsupported file types: {invalid}.")
    root = settings.fireline_dataset_dir.resolve()
    dataset_path = (root / dataset_id).resolve()
    if root not in dataset_path.parents:
        raise HTTPException(status_code=422, detail="Dataset path is outside the configured root.")
    destination = dataset_path if resource == "metadata" else dataset_path / resource
    destination.mkdir(parents=True, exist_ok=True)
    saved = []
    created_paths = []
    total_bytes = 0
    uploaded_metadata = None
    try:
        for upload in files:
            output_path = destination / Path(upload.filename).name
            file_bytes = 0
            try:
                target_file = output_path.open("xb")
            except FileExistsError as error:
                raise HTTPException(
                    status_code=409,
                    detail=f"{upload.filename} already exists in the selected dataset resource.",
                ) from error
            created_paths.append(output_path)
            with target_file as target:
                while True:
                    chunk = await upload.read(1024 * 1024)
                    if not chunk:
                        break
                    file_bytes += len(chunk)
                    total_bytes += len(chunk)
                    file_limit = (
                        MAX_METADATA_BYTES
                        if resource == "metadata"
                        else MAX_UPLOAD_BYTES
                    )
                    if file_bytes > file_limit or total_bytes > MAX_UPLOAD_TOTAL_BYTES:
                        raise HTTPException(
                            status_code=413,
                            detail="Upload exceeds the per-file or total size limit.",
                        )
                    target.write(chunk)
            if resource == "metadata":
                try:
                    with output_path.open("r", encoding="utf-8") as file:
                        metadata = json.load(file)
                except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
                    raise HTTPException(status_code=422, detail="metadata.json is not valid UTF-8 JSON.") from error
                if not isinstance(metadata, dict):
                    raise HTTPException(status_code=422, detail="metadata.json must be a JSON object.")
                uploaded_metadata = metadata
            saved.append(
                {
                    "file_name": output_path.name,
                    "resource": resource,
                    "size_bytes": file_bytes,
                }
            )
    except Exception:
        for output_path in created_paths:
            output_path.unlink(missing_ok=True)
        raise
    finally:
        for upload in files:
            await upload.close()
    db_row = db.get(DatasetMetadata, dataset_id)
    if db_row is None:
        db_row = DatasetMetadata(
            dataset_id=dataset_id,
            dataset_type="blind" if dataset_id.upper().startswith("BLIND") else "calibration",
            root_path=str(dataset_path),
            status="metadata_required" if resource != "metadata" else "uploaded",
            metadata_json={},
            inventory_json={},
            updated_at=datetime.now(timezone.utc),
        )
        db.add(db_row)
    else:
        db_row.status = "uploaded"
        db_row.updated_at = datetime.now(timezone.utc)
    if uploaded_metadata is not None:
        db_row.metadata_json = uploaded_metadata
        db_row.status = "uploaded"
    db.commit()
    logger.info(
        "Uploaded %s file(s) for dataset %s resource %s (%s bytes).",
        len(saved),
        dataset_id,
        resource,
        total_bytes,
    )
    return {
        "dataset_id": dataset_id,
        "resource": resource,
        "files": saved,
        "total_bytes": total_bytes,
        "status": "uploaded",
        "note": "Uploaded values are untrusted until metadata and validation are complete.",
    }


@router.post("/{dataset_id}/validate")
def validate_dataset(dataset_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    try:
        dataset_path = _dataset_path(dataset_id)
        manifest = loader._load_dataset_manifest(dataset_path, require_ground_truth=False)
        validation = {}
        for resource, files in manifest["inventory"].items():
            if dataset_id.upper().startswith("BLIND") and resource == "ground_truth":
                validation[resource] = {
                    "file_count": None,
                    "record_count": None,
                    "valid": None,
                    "errors": [],
                    "error_count": None,
                    "status": "withheld",
                }
                continue
            row_count = 0
            malformed = []
            error_count = 0
            if files:
                for file_name in files:
                    try:
                        for record in iter_records(dataset_path / file_name):
                            row_count += 1
                            if resource in {"observations", "agents", "weather"}:
                                timestamp = validator.validate_timestamps(record)
                                if not timestamp["valid"]:
                                    error_count += 1
                                    if len(malformed) < 100:
                                        malformed.append(
                                            {
                                                "file": file_name,
                                                "row": row_count,
                                                "error": timestamp["error"],
                                            }
                                        )
                            if resource in {
                                "terrain",
                                "observations",
                                "agents",
                                "fire_grid",
                                "ground_truth",
                            }:
                                coordinates = validator.validate_coordinates(record)
                                if not coordinates["valid"]:
                                    error_count += 1
                                    if len(malformed) < 100:
                                        malformed.append(
                                            {
                                                "file": file_name,
                                                "row": row_count,
                                                "error": coordinates["error"],
                                            }
                                        )
                            if (
                                dataset_id.upper().startswith("BLIND")
                                and resource in {"observations", "agents", "fire_grid", "weather"}
                            ):
                                if _as_int(
                                    record,
                                    ("available_step", "availability_step", "observed_at_step"),
                                ) is None:
                                    error_count += 1
                                    if len(malformed) < 100:
                                        malformed.append(
                                            {
                                                "file": file_name,
                                                "row": row_count,
                                                "error": "Blind checkpoint data must declare available_step.",
                                            }
                                        )
                                if _as_int(
                                    record, ("event_step", "step", "time_step", "timestep")
                                ) is None:
                                    error_count += 1
                                    if len(malformed) < 100:
                                        malformed.append(
                                            {
                                                "file": file_name,
                                                "row": row_count,
                                                "error": "Blind checkpoint data must declare event_step.",
                                            }
                                        )
                            if resource in {"fire_grid", "ground_truth"}:
                                state = _as_int(record, ("state", "fire_state"))
                                if state not in {0, 1, 2, 3}:
                                    error_count += 1
                                    if len(malformed) < 100:
                                        malformed.append({
                                            "file": file_name,
                                            "row": row_count,
                                            "error": "Fire state must be 0, 1, 2, or 3.",
                                        })
                    except DatasetLoadError as error:
                        error_count += 1
                        if len(malformed) < 100:
                            malformed.append({"file": file_name, "error": str(error)})
            validation[resource] = {
                "file_count": len(files),
                "record_count": row_count,
                "valid": error_count == 0,
                "errors": malformed,
                "error_count": error_count,
            }
        _store_manifest(db, manifest)
        db.commit()
        return {
            "dataset_id": dataset_id,
            "status": (
                "incomplete"
                if manifest["missing_resources"]
                else "valid"
                if all(item["valid"] for item in validation.values())
                else "invalid"
            ),
            "missing_resources": manifest["missing_resources"],
            "resources": validation,
            "note": "Validation checks file readability and schemas; it does not certify scientific validity.",
        }
    except Exception as error:
        db.rollback()
        if isinstance(error, HTTPException):
            raise
        if isinstance(error, (DatasetLoadError, ValueError, FileNotFoundError)):
            raise _http_error(error) from error
        logger.exception("Validation failed for dataset %s.", dataset_id)
        raise HTTPException(status_code=500, detail="Dataset validation failed.") from error


@router.post("/{dataset_id}/preprocess")
def preprocess_dataset(
    dataset_id: str,
    checkpoint_num: int | None = Query(None, ge=0),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        dataset_path = _dataset_path(dataset_id)
        manifest = loader._load_dataset_manifest(dataset_path, require_ground_truth=False)
        blind = dataset_id.upper().startswith("BLIND")
        checkpoint = None
        checkpoint_path = None
        if blind:
            if checkpoint_num is None:
                raise HTTPException(
                    status_code=422,
                    detail="A checkpoint number is required to preprocess blind data.",
                )
            checkpoint = checkpoint_handler.load_at_checkpoint(dataset_id, checkpoint_num)
            checkpoint_path = Path(checkpoint["path"])
        checkpoint_inventory = (
            checkpoint["checkpoint_inventory"] if checkpoint is not None else {}
        )
        metadata_row = _store_manifest(db, manifest)
        db.flush()
        result = {}
        for resource in RESOURCE_NAMES:
            if blind and resource == "ground_truth":
                db.execute(
                    delete(GroundTruth).where(GroundTruth.dataset_id == dataset_id)
                )
                result[resource] = "withheld"
                continue
            use_checkpoint_files = bool(checkpoint_inventory.get(resource))
            resource_inventory = (
                checkpoint_inventory if use_checkpoint_files else manifest["inventory"]
            )
            resource_path = checkpoint_path if use_checkpoint_files else dataset_path
            if not resource_inventory.get(resource):
                result[resource] = _persist_records(db, dataset_id, resource, ())
                continue
            source = chain.from_iterable(
                iter_records(resource_path / file_name)
                for file_name in resource_inventory[resource]
            )
            if blind and resource in {"fire_grid", "weather", "observations", "agents"}:
                source = validator.filter_available_observations(
                    source, checkpoint["checkpoint_step"]
                )
            if resource == "observations":
                source = preprocessor.iter_normalized(source)
            imported = _persist_records(db, dataset_id, resource, source)
            result[resource] = imported
        metadata_row.status = manifest["status"]
        metadata_row.updated_at = datetime.now(timezone.utc)
        db.commit()
        return {
            "dataset_id": dataset_id,
            "status": manifest["status"],
            "checkpoint": checkpoint_num,
            "persisted_records": result,
            "note": (
                "Ground truth is stored separately and withheld for blind datasets; "
                "blind records are causally filtered at the selected checkpoint."
            ),
        }
    except Exception as error:
        db.rollback()
        if isinstance(error, HTTPException):
            raise
        if isinstance(error, HTTPException):
            raise
        if isinstance(error, (DatasetLoadError, ValueError, FileNotFoundError)):
            raise _http_error(error) from error
        logger.exception("Preprocessing failed for dataset %s.", dataset_id)
        raise HTTPException(status_code=500, detail="Dataset preprocessing failed.") from error


@router.get("/{dataset_id}/features/spatial")
def get_spatial_features(
    dataset_id: str,
    step: int | None = Query(None, ge=0),
    checkpoint_num: int | None = Query(None, ge=0),
) -> dict[str, Any]:
    try:
        dataset_path = _dataset_path(dataset_id)
        blind = dataset_id.upper().startswith("BLIND")
        checkpoint = None
        if blind:
            if checkpoint_num is None:
                raise HTTPException(
                    status_code=422,
                    detail="A checkpoint number is required to calculate blind spatial features.",
                )
            checkpoint = checkpoint_handler.load_at_checkpoint(dataset_id, checkpoint_num)
            source_path = Path(checkpoint["path"])
            feature_step = checkpoint["checkpoint_step"]
            grid_records = checkpoint_handler.iter_fire_state(dataset_id, checkpoint_num)
        else:
            if step is None:
                raise HTTPException(status_code=422, detail="A simulation step is required.")
            source_path = dataset_path
            feature_step = step
            grid_records = loader.load_fire_state(dataset_path, step)
        grid = preprocessor.create_fire_grid_array(grid_records, feature_step)
        inventory = loader._inventory(dataset_path)
        elevation = np.full((64, 64), np.nan, dtype=np.float32)
        density = np.full((64, 64), np.nan, dtype=np.float32)
        moisture = np.full((64, 64), np.nan, dtype=np.float32)
        vegetation = np.full((64, 64), None, dtype=object)
        if inventory["terrain"]:
            for record in _iter_records(dataset_path, "terrain"):
                coordinates = validator.validate_coordinates(record)
                if not coordinates["valid"]:
                    continue
                row, col = coordinates["row"], coordinates["col"]
                for target, keys in (
                    (elevation, ("elevation", "altitude", "elevation_m")),
                    (density, ("vegetation_density", "density")),
                    (moisture, ("fuel_moisture", "fuel_moisture_percent")),
                ):
                    value = _as_float(record, keys)
                    if value is not None:
                        target[row, col] = value
                vegetation[row, col] = record.get(
                    "vegetation_type", record.get("vegetation")
                )
        weather = {}
        weather_path = source_path
        weather_inventory = loader._inventory(weather_path)
        if not weather_inventory["weather"] and weather_path != dataset_path:
            weather_path = dataset_path
            weather_inventory = inventory
        if weather_inventory["weather"]:
            for field in (
                "temperature_c",
                "temperature",
                "relative_humidity",
                "humidity",
                "wind_speed_mps",
                "wind_speed",
                "wind_direction_degrees",
                "wind_direction",
            ):
                weather_records = _iter_records(weather_path, "weather")
                if blind:
                    weather_records = validator.filter_available_observations(
                        weather_records, checkpoint["checkpoint_step"]
                    )
                field_grid = preprocessor.create_weather_grid(
                    weather_records, field, feature_step
                )
                if np.isfinite(field_grid).any():
                    weather[field] = field_grid
        features = feature_engineer.extract_fire_spread_features(
            grid,
            terrain=elevation,
            weather=weather,
            vegetation_type=vegetation,
            vegetation_density=density,
            fuel_moisture=moisture,
        )
        return {
            "dataset_id": dataset_id,
            "step": feature_step,
            "checkpoint": checkpoint_num,
            "features": features,
            "note": "Features are descriptive inputs; they are not forecasts or calibrated uncertainty.",
        }
    except HTTPException:
        raise
    except (DatasetLoadError, ValueError, FileNotFoundError) as error:
        raise _http_error(error) from error


@router.post("/{dataset_id}/export")
def export_dataset(
    dataset_id: str,
    resource: str = Query(...),
    file_format: str = Query("jsonl", alias="format"),
    max_records: int = Query(MAX_EXPORT_RECORDS, ge=1, le=MAX_EXPORT_RECORDS),
    checkpoint_num: int | None = Query(None, ge=0),
) -> FileResponse:
    if resource not in RESOURCE_NAMES:
        raise HTTPException(status_code=422, detail=f"resource must be one of {sorted(RESOURCE_NAMES)}.")
    if dataset_id.upper().startswith("BLIND") and resource == "ground_truth":
        raise HTTPException(
            status_code=404, detail="Ground truth is withheld for blind datasets."
        )
    extension = {"json": "json", "jsonl": "jsonl", "csv": "csv", "parquet": "parquet"}.get(
        file_format.lower()
    )
    if extension is None:
        raise HTTPException(status_code=422, detail="format must be csv, json, jsonl, or parquet.")
    checkpoint = None
    try:
        dataset_path = _dataset_path(dataset_id)
        if dataset_id.upper().startswith("BLIND") and resource in {
            "weather",
            "fire_grid",
            "observations",
            "agents",
        }:
            if checkpoint_num is None:
                raise HTTPException(
                    status_code=422,
                    detail="A checkpoint number is required to export blind time-varying data.",
                )
            checkpoint, records = _checkpoint_records(dataset_id, checkpoint_num, resource)
        else:
            records = _iter_records(dataset_path, resource)
    except HTTPException:
        raise
    except (DatasetLoadError, ValueError, FileNotFoundError) as error:
        raise _http_error(error) from error
    output_dir = settings.storage_dir / "exports"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"{uuid.uuid4().hex}.{extension}"
    count = 0
    parquet_writer = None
    try:
        if extension in {"json", "jsonl"}:
            with output_path.open("w", encoding="utf-8", newline="") as file:
                if extension == "json":
                    file.write("[")
                first = True
                for record in records:
                    count += 1
                    if count > max_records:
                        raise HTTPException(
                            status_code=413,
                            detail=f"Export exceeded the maximum of {max_records} records.",
                        )
                    safe = _json_safe(record)
                    encoded = json.dumps(safe, ensure_ascii=False, default=str)
                    if extension == "jsonl":
                        file.write(encoded + "\n")
                    else:
                        file.write("" if first else ",")
                        file.write(encoded)
                        first = False
                if extension == "json":
                    file.write("]")
        elif extension == "csv":
            with output_path.open("w", encoding="utf-8-sig", newline="") as file:
                writer = None
                for record in records:
                    count += 1
                    if count > max_records:
                        raise HTTPException(
                            status_code=413,
                            detail=f"Export exceeded the maximum of {max_records} records.",
                        )
                    if writer is None:
                        writer = csv.DictWriter(file, fieldnames=list(record))
                        writer.writeheader()
                    writer.writerow({key: _json_safe(value) for key, value in record.items()})
        else:
            import pyarrow as pa
            import pyarrow.parquet as parquet

            writer = None
            batch = []
            for record in records:
                count += 1
                if count > max_records:
                    raise HTTPException(
                        status_code=413,
                        detail=f"Export exceeded the maximum of {max_records} records.",
                    )
                batch.append(_json_safe(record))
                if len(batch) >= 4096:
                    table = pa.Table.from_pylist(batch)
                    if writer is None:
                        writer = parquet.ParquetWriter(output_path, table.schema)
                        parquet_writer = writer
                    writer.write_table(table)
                    batch.clear()
            if batch:
                table = pa.Table.from_pylist(batch)
                if writer is None:
                    writer = parquet.ParquetWriter(output_path, table.schema)
                    parquet_writer = writer
                writer.write_table(table)
            if writer is None:
                raise HTTPException(status_code=404, detail=f"No {resource} records to export.")
    except HTTPException:
        if parquet_writer is not None:
            parquet_writer.close()
        output_path.unlink(missing_ok=True)
        raise
    except (DatasetLoadError, ValueError, OSError, ImportError) as error:
        if parquet_writer is not None:
            parquet_writer.close()
        output_path.unlink(missing_ok=True)
        raise _http_error(error) from error
    except Exception:
        if parquet_writer is not None:
            parquet_writer.close()
        output_path.unlink(missing_ok=True)
        logger.exception("Could not export %s from %s.", resource, dataset_id)
        raise HTTPException(status_code=500, detail="Dataset export failed.")
    if count == 0:
        output_path.unlink(missing_ok=True)
        raise HTTPException(status_code=404, detail=f"No {resource} records to export.")
    media_types = {
        "csv": "text/csv",
        "json": "application/json",
        "jsonl": "application/x-ndjson",
        "parquet": "application/vnd.apache.parquet",
    }
    return FileResponse(
        output_path,
        filename=(
            f"{dataset_id}-{resource}-checkpoint-{checkpoint_num}.{extension}"
            if checkpoint is not None
            else f"{dataset_id}-{resource}.{extension}"
        ),
        media_type=media_types[extension],
        background=BackgroundTask(output_path.unlink, missing_ok=True),
    )


@router.post("/{dataset_id}/select")
def select_dataset(
    dataset_id: str,
    checkpoint_num: int | None = Query(None, ge=0),
) -> dict[str, Any]:
    try:
        loaded = dataset_manager.switch_dataset(dataset_id, checkpoint_num)
        inventory = dict(loaded["inventory"])
        if dataset_id.upper().startswith("BLIND"):
            inventory["ground_truth"] = []
        return {
            "active": dataset_manager.get_active_dataset(),
            "status": loaded["status"],
            "inventory": inventory,
        }
    except (DatasetLoadError, ValueError, FileNotFoundError) as error:
        raise _http_error(error) from error
