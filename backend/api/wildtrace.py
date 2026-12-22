"""WILDTRACE wildlife and acoustic endpoints.

Outputs are evidence-bounded: image classification requires a local pretrained
model and label map; acoustic species labels require local call templates.
Synthetic records are marked and never presented as field observations.
"""

from __future__ import annotations

import logging
import math
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.wildtrace.acoustic_processor import AcousticLibraryUnavailable, AcousticProcessor
from backend.wildtrace.movement_tracker import MovementTracker
from backend.wildtrace.models import AcousticEvent, AnimalTrack, EvacuationCorridor, WildlifeObservation
from backend.wildtrace.species_detector import SpeciesModelUnavailable, detector, species_group
from backend.wildtrace.synthetic_data import generate_acoustic_events, generate_observations

logger = logging.getLogger("ignis360.wildtrace")
router = APIRouter(prefix="/api/wildtrace", tags=["WILDTRACE"])
websocket_router = APIRouter()
_movement_tracker = MovementTracker()
_acoustic_processor = AcousticProcessor()
_MAX_UPLOAD_BYTES = 20 * 1024 * 1024


class SyntheticDataRequest(BaseModel):
    count: int = Field(default=40, ge=0, le=500)
    seed: int = 41
    fire_x: float = 50
    fire_y: float = 50
    fire_radius: float = Field(default=20, ge=0, le=10000)
    vegetation_type: str = "forest"
    acoustic_count: int = Field(default=0, ge=0, le=500)


class CorridorRequest(BaseModel):
    fire_x: float
    fire_y: float
    fire_radius: float = Field(gt=0, le=10000)
    map_extent: float = Field(default=100, gt=0, le=100000)


class SpeciesAtRiskRequest(BaseModel):
    fire_x: float
    fire_y: float
    fire_radius: float = Field(gt=0, le=10000)


class ObservationStream:
    def __init__(self) -> None:
        self._clients: set[WebSocket] = set()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self._clients.add(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        self._clients.discard(websocket)

    async def broadcast(self, message: dict[str, Any]) -> None:
        for websocket in tuple(self._clients):
            try:
                await websocket.send_json(message)
            except (WebSocketDisconnect, RuntimeError):
                logger.debug("Removing disconnected WILDTRACE client.")
                self.disconnect(websocket)


observation_stream = ObservationStream()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _observation_payload(record: WildlifeObservation) -> dict[str, Any]:
    return {
        "id": record.id,
        "timestamp": record.timestamp.isoformat(),
        "x": record.x,
        "y": record.y,
        "species": record.species,
        "species_group": record.species_group,
        "confidence": record.confidence,
        "behavior": record.behavior,
        "behavior_note": record.behavior_note,
        "bounding_box": record.bounding_box,
        "source": record.source,
        "is_synthetic": record.is_synthetic,
    }


def _acoustic_payload(record: AcousticEvent) -> dict[str, Any]:
    return {
        "id": record.id,
        "timestamp": record.timestamp.isoformat(),
        "x": record.x,
        "y": record.y,
        "species_call": record.species_call,
        "confidence": record.confidence,
        "distress_candidate_score": record.distress_candidate_score,
        "event_type": record.event_type,
        "features": record.features,
        "source": record.source,
        "is_synthetic": record.is_synthetic,
    }


def _persist_tracks(db: Session, records: list[WildlifeObservation]) -> None:
    track_inputs = [
        {
            "id": record.id,
            "timestamp": record.timestamp,
            "x": record.x,
            "y": record.y,
            "species": record.species,
        }
        for record in records
        if record.x is not None and record.y is not None
    ]
    for track_data in _movement_tracker.build_tracks(track_inputs):
        stored_positions = [
            {
                **position,
                "timestamp": position["timestamp"].isoformat(),
            }
            for position in track_data["positions"]
        ]
        track = db.get(AnimalTrack, track_data["track_id"])
        if track is None:
            track = AnimalTrack(
                id=track_data["track_id"],
                species=track_data["species"],
                start_time=track_data["start_time"],
                end_time=track_data["end_time"],
                positions=stored_positions,
                summary={},
                is_synthetic=all(
                    point.get("is_synthetic", False)
                    for point in track_data["positions"]
                ),
            )
            db.add(track)
        else:
            track.end_time = track_data["end_time"]
            track.positions = stored_positions
            track.is_synthetic = all(
                point.get("is_synthetic", False)
                for point in track_data["positions"]
            )
        track.summary = {
            "movement_vector": track_data["movement_vector"],
            "predicted_next_position": track_data["predicted_next_position"],
            "behavior_candidate": track_data["behavior_candidate"],
        }


@router.get("/observations")
def list_observations(
    species: str | None = None,
    limit: int = 100,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if limit < 1 or limit > 1000:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 1000.")
    query = select(WildlifeObservation).order_by(WildlifeObservation.timestamp.desc())
    if species:
        query = query.where(WildlifeObservation.species == species)
    records = db.scalars(query.limit(limit)).all()
    return {"observations": [_observation_payload(record) for record in records]}


@router.post("/detect")
async def detect_species(
    file: UploadFile = File(...),
    x: float | None = Form(default=None),
    y: float | None = Form(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    contents = await file.read(_MAX_UPLOAD_BYTES + 1)
    if len(contents) > _MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Image uploads cannot exceed 20 MB.")
    try:
        detections = detector.detect(contents)
    except SpeciesModelUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    records = []
    for detection in detections:
        record = WildlifeObservation(
            timestamp=_now(),
            x=x,
            y=y,
            species=detection["species"],
            species_group=detection["species_group"],
            confidence=detection["confidence"],
            behavior=detection["behavior"],
            behavior_note=detection["behavior_note"],
            bounding_box=detection["bounding_box"],
            source=file.filename or "camera_trap",
            is_synthetic=False,
        )
        db.add(record)
        records.append(record)
    db.flush()
    all_records = db.scalars(
        select(WildlifeObservation).order_by(WildlifeObservation.timestamp.asc())
    ).all()
    _persist_tracks(db, all_records)
    db.commit()
    payload = {
        "detections": [
            {**detection, "observation_id": record.id}
            for detection, record in zip(detections, records)
        ],
        "observations": [_observation_payload(record) for record in records],
        "model_status": "ready",
    }
    if records:
        await observation_stream.broadcast(
            {"type": "observations", "observations": payload["observations"]}
        )
    return payload


@router.get("/tracks")
def list_tracks(
    species: str | None = None,
    limit: int = 100,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if limit < 1 or limit > 1000:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 1000.")
    query = select(AnimalTrack).order_by(AnimalTrack.end_time.desc())
    if species:
        query = query.where(AnimalTrack.species == species)
    tracks = db.scalars(query.limit(limit)).all()
    return {
        "tracks": [
            {
                "id": track.id,
                "species": track.species,
                "start_time": track.start_time.isoformat(),
                "end_time": track.end_time.isoformat(),
                "positions": track.positions,
                "summary": track.summary,
                "is_synthetic": track.is_synthetic,
            }
            for track in tracks
        ]
    }


@router.get("/acoustic")
def list_acoustic_events(
    limit: int = 100,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if limit < 1 or limit > 1000:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 1000.")
    records = db.scalars(
        select(AcousticEvent)
        .order_by(AcousticEvent.timestamp.desc())
        .limit(limit)
    ).all()
    return {"events": [_acoustic_payload(record) for record in records]}


@router.post("/acoustic/analyze")
async def analyze_acoustic(
    file: UploadFile = File(...),
    x: float | None = Form(default=None),
    y: float | None = Form(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    audio_bytes = await file.read(_MAX_UPLOAD_BYTES + 1)
    if len(audio_bytes) > _MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Audio uploads cannot exceed 20 MB.")
    try:
        features = _acoustic_processor.analyze(audio_bytes, x=x, y=y)
    except AcousticLibraryUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    record = AcousticEvent(
        timestamp=_now(),
        x=x,
        y=y,
        species_call=features.get("species_call"),
        confidence=features.get("confidence"),
        distress_candidate_score=features["distress_candidate_score"],
        event_type="unclassified_audio_event",
        features=features,
        source=file.filename or "audio_upload",
        is_synthetic=False,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    payload = _acoustic_payload(record)
    await observation_stream.broadcast({"type": "acoustic_event", "event": payload})
    return payload


@router.post("/synthetic-data")
async def create_synthetic_data(
    request: SyntheticDataRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Create labelled demo records for UI development, not as biological evidence."""
    try:
        observations = generate_observations(
            count=request.count,
            seed=request.seed,
            fire_x=request.fire_x,
            fire_y=request.fire_y,
            fire_radius=request.fire_radius,
            vegetation_type=request.vegetation_type,
        )
        acoustic_events = generate_acoustic_events(
            count=request.acoustic_count,
            seed=request.seed + 1,
            center_x=request.fire_x,
            center_y=request.fire_y,
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    records = [
        WildlifeObservation(
            **item,
            species_group=species_group(item["species"]),
        )
        for item in observations
    ]
    audio_records = [AcousticEvent(**item) for item in acoustic_events]
    db.add_all(records + audio_records)
    db.flush()
    all_observations = db.scalars(
        select(WildlifeObservation).order_by(WildlifeObservation.timestamp.asc())
    ).all()
    _persist_tracks(db, all_observations)
    db.commit()
    response_records = [_observation_payload(record) for record in records]
    response_audio = [_acoustic_payload(record) for record in audio_records]
    if response_records:
        await observation_stream.broadcast(
            {"type": "observations", "observations": response_records}
        )
    return {
        "observations": response_records,
        "acoustic_events": response_audio,
        "synthetic": True,
        "warning": "Demo data only; these are not field observations or validated species calls.",
    }


@router.post("/evacuation-corridors/predict")
def predict_corridors(
    request: CorridorRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Persist geometrical route candidates; no route is certified safe."""
    observations = db.scalars(
        select(WildlifeObservation)
        .where(WildlifeObservation.x.is_not(None), WildlifeObservation.y.is_not(None))
        .order_by(WildlifeObservation.timestamp.desc())
        .limit(500)
    ).all()
    grouped: dict[str, list[WildlifeObservation]] = {}
    for observation in observations:
        grouped.setdefault(observation.species, []).append(observation)
    corridors = []
    for species, records in grouped.items():
        latest = records[0]
        start_x, start_y = float(latest.x), float(latest.y)
        away_x, away_y = start_x - request.fire_x, start_y - request.fire_y
        magnitude = math.hypot(away_x, away_y) or 1.0
        destination_distance = max(request.fire_radius, request.map_extent * 0.1)
        end_x = max(0.0, min(request.map_extent, start_x + away_x / magnitude * destination_distance))
        end_y = max(0.0, min(request.map_extent, start_y + away_y / magnitude * destination_distance))
        corridor = EvacuationCorridor(
            start_x=start_x,
            start_y=start_y,
            end_x=end_x,
            end_y=end_y,
            species_list=[species],
            candidate_status="unvalidated_route_candidate",
            conflict_score=min(1.0, max(0.0, 1.0 - magnitude / max(request.fire_radius, 1))),
            created_at=_now(),
        )
        db.add(corridor)
        corridors.append(corridor)
    db.commit()
    for corridor in corridors:
        db.refresh(corridor)
    return {
        "corridors": [
            {
                "id": corridor.id,
                "start_x": corridor.start_x,
                "start_y": corridor.start_y,
                "end_x": corridor.end_x,
                "end_y": corridor.end_y,
                "species_list": corridor.species_list,
                "candidate_status": corridor.candidate_status,
                "conflict_score": corridor.conflict_score,
                "capacity": None,
                "congestion": None,
                "recommended_timing": None,
            }
            for corridor in corridors
        ],
        "warning": "Candidate geometry only. Terrain, fire forecasts, and field validation are required before any safety decision.",
    }


@router.get("/evacuation-corridors")
def list_corridors(
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    corridors = db.scalars(
        select(EvacuationCorridor).order_by(EvacuationCorridor.created_at.desc())
    ).all()
    return {
        "corridors": [
            {
                "id": corridor.id,
                "start_x": corridor.start_x,
                "start_y": corridor.start_y,
                "end_x": corridor.end_x,
                "end_y": corridor.end_y,
                "species_list": corridor.species_list,
                "candidate_status": corridor.candidate_status,
                "conflict_score": corridor.conflict_score,
                "capacity": None,
                "congestion": None,
            }
            for corridor in corridors
        ]
    }


@router.post("/species-at-risk")
def species_at_risk(
    request: SpeciesAtRiskRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    observations = db.scalars(
        select(WildlifeObservation)
        .where(WildlifeObservation.x.is_not(None), WildlifeObservation.y.is_not(None))
        .order_by(WildlifeObservation.timestamp.desc())
        .limit(2000)
    ).all()
    species_stats: dict[str, dict[str, Any]] = {}
    for observation in observations:
        distance = math.hypot(
            float(observation.x) - request.fire_x,
            float(observation.y) - request.fire_y,
        )
        stats = species_stats.setdefault(
            observation.species,
            {"observation_count": 0, "nearest_fire_distance": distance, "synthetic": True},
        )
        stats["observation_count"] += 1
        stats["nearest_fire_distance"] = min(stats["nearest_fire_distance"], distance)
        stats["synthetic"] = stats["synthetic"] and observation.is_synthetic
    ranked = []
    for species, stats in species_stats.items():
        proximity = max(
            0.0,
            min(1.0, 1.0 - stats["nearest_fire_distance"] / request.fire_radius),
        )
        ranked.append(
            {
                "species": species,
                **stats,
                "proximity_score": proximity,
                "risk_status": "potentially_exposed" if proximity > 0 else "outside_supplied_radius",
            }
        )
    return {
        "species_at_risk": sorted(
            ranked,
            key=lambda item: (item["proximity_score"], item["observation_count"]),
            reverse=True,
        ),
        "warning": "Risk ranking is based only on supplied coordinates and observed records; it is not a population or habitat assessment.",
    }


@websocket_router.websocket("/ws/wildtrace/observations")
async def observation_websocket(websocket: WebSocket) -> None:
    await observation_stream.connect(websocket)
    try:
        await websocket.send_json({"type": "connected", "message": "WILDTRACE observation stream ready."})
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        observation_stream.disconnect(websocket)
