"""Novelty, anomaly, and ecosystem review endpoints."""

from __future__ import annotations

import logging
import math
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.discovery.acoustic_novelty import AcousticNoveltyDetector
from backend.discovery.behavior_anomaly import BehaviorAnomalyDetector
from backend.discovery.ecosystem_analysis import EcosystemAnalyzer
from backend.discovery.models import (
    BehaviorAnomaly,
    EcosystemDisruption,
    NovelAcousticEvent,
    UnknownSpecies,
)
from backend.discovery.novelty_detector import NoveltyDetector, NoveltyModelUnavailable
from backend.wildtrace.models import AcousticEvent, AnimalTrack, WildlifeObservation

logger = logging.getLogger("ignis360.discovery")
router = APIRouter(prefix="/api/discovery", tags=["Biological discovery"])
_ecosystem_analyzer = EcosystemAnalyzer()


class UnknownClassificationRequest(BaseModel):
    features: list[float] = Field(min_length=1, max_length=4096)
    known_features: list[list[float]] = Field(min_length=8, max_length=10000)
    source_observation_id: int | None = Field(default=None, gt=0)
    is_synthetic: bool = False


class BehaviorAnalysisRequest(BaseModel):
    movement_threshold: float = Field(default=8.0, gt=0)
    nocturnal_species: list[str] = Field(default_factory=list, max_length=1000)


class EcosystemAnalysisRequest(BaseModel):
    region: str = Field(min_length=1, max_length=128)
    fire_time: datetime
    before_seconds: int = Field(default=86400, ge=60, le=31_536_000)
    after_seconds: int = Field(default=86400, ge=60, le=31_536_000)


class HumanLabelRequest(BaseModel):
    proposed_taxon: str = Field(min_length=1, max_length=128)
    note: str = Field(min_length=1, max_length=2000)


def _novelty_payload(record: UnknownSpecies) -> dict[str, Any]:
    return {
        "id": record.id,
        "temporary_name": record.temporary_name,
        "first_observed": record.first_observed.isoformat(),
        "observations_count": record.observations_count,
        "features": record.features,
        "confidence": record.confidence,
        "cluster_id": record.cluster_id,
        "is_synthetic": record.is_synthetic,
        "classification_note": record.classification_note,
        "proposed_taxon": record.proposed_taxon,
    }


@router.get("/unknown-species")
def list_unknown_species(
    limit: int = 200,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    records = db.scalars(
        select(UnknownSpecies)
        .order_by(UnknownSpecies.first_observed.desc())
        .limit(max(1, min(limit, 1000)))
    ).all()
    return {
        "unknown_species": [_novelty_payload(record) for record in records],
        "note": "Temporary novelty clusters are not taxonomic identifications.",
    }


@router.get("/anomalies")
def list_anomalies(
    limit: int = 200,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    records = db.scalars(
        select(BehaviorAnomaly)
        .order_by(BehaviorAnomaly.timestamp.desc())
        .limit(max(1, min(limit, 1000)))
    ).all()
    return {
        "anomalies": [
            {
                "id": record.id,
                "timestamp": record.timestamp.isoformat(),
                "x": record.x,
                "y": record.y,
                "anomaly_type": record.anomaly_type,
                "severity": record.severity,
                "description": record.description,
                "is_synthetic": record.is_synthetic,
            }
            for record in records
        ]
    }


@router.get("/novel-calls")
def list_novel_calls(
    limit: int = 200,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    records = db.scalars(
        select(NovelAcousticEvent)
        .order_by(NovelAcousticEvent.timestamp.desc())
        .limit(max(1, min(limit, 1000)))
    ).all()
    return {
        "novel_calls": [
            {
                "id": record.id,
                "timestamp": record.timestamp.isoformat(),
                "x": record.x,
                "y": record.y,
                "call_id": record.call_id,
                "confidence": record.confidence,
                "spectrogram": record.spectrogram,
                "is_synthetic": record.is_synthetic,
            }
            for record in records
        ]
    }


@router.get("/ecosystem-status")
def ecosystem_status(db: Session = Depends(get_db)) -> dict[str, Any]:
    observations = db.scalars(select(WildlifeObservation)).all()
    species = [record.species for record in observations if not record.is_synthetic]
    synthetic_species = [record.species for record in observations if record.is_synthetic]
    actual_index = _ecosystem_analyzer.biodiversity_index(species)
    demo_index = _ecosystem_analyzer.biodiversity_index(synthetic_species)
    anomalies = db.scalar(select(func.count()).select_from(BehaviorAnomaly)) or 0
    disruptions = db.scalars(
        select(EcosystemDisruption).order_by(EcosystemDisruption.timestamp.desc()).limit(50)
    ).all()
    return {
        "observed_records": len(species),
        "synthetic_records": len(synthetic_species),
        "biodiversity": actual_index,
        "synthetic_demo_biodiversity": demo_index,
        "anomaly_records": anomalies,
        "disruptions": [
            {
                "region": item.region,
                "timestamp": item.timestamp.isoformat(),
                "disruption_score": item.disruption_score,
                "affected_species": item.affected_species,
                "is_synthetic": item.is_synthetic,
            }
            for item in disruptions
        ],
        "habitat_loss": None,
        "recovery_timeline": None,
        "limitations": "Population abundance, habitat area, and long-term recovery data are not configured.",
    }


@router.post("/classify-unknown")
def classify_unknown(
    request: UnknownClassificationRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    novelty_detector = NoveltyDetector()
    try:
        novelty_detector.fit(request.known_features)
        result = novelty_detector.classify(request.features)
    except NoveltyModelUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    if not result["is_unknown"]:
        return {**result, "temporary_name": None, "stored": False}

    persisted_unknowns = db.scalars(select(UnknownSpecies)).all()
    nearest = None
    nearest_distance = math.inf
    for candidate in persisted_unknowns:
        candidate_features = candidate.features.get("vector", [])
        if len(candidate_features) != len(request.features):
            continue
        distance = math.sqrt(
            sum((left - right) ** 2 for left, right in zip(candidate_features, request.features))
        )
        if distance < nearest_distance:
            nearest, nearest_distance = candidate, distance
    existing = nearest if nearest_distance <= 1.0 else None
    if existing is not None:
        existing.observations_count += 1
        existing.features = {
            **existing.features,
            "latest_vector": request.features,
            "latest_scores": result,
        }
        existing.confidence = (existing.confidence + result["unknown_confidence"]) / 2
        existing.is_synthetic = existing.is_synthetic and request.is_synthetic
        db.commit()
        db.refresh(existing)
        return {**result, "temporary_name": existing.temporary_name, "stored": True}

    next_id = max(
        (
            int(record.temporary_name.removeprefix("UNK_"))
            for record in persisted_unknowns
            if record.temporary_name.startswith("UNK_")
            and record.temporary_name.removeprefix("UNK_").isdigit()
        ),
        default=0,
    ) + 1
    temporary_name = f"UNK_{next_id:03d}"
    source = (
        db.get(WildlifeObservation, request.source_observation_id)
        if request.source_observation_id
        else None
    )
    if request.source_observation_id and source is None:
        raise HTTPException(status_code=404, detail="Source observation was not found.")
    record = UnknownSpecies(
        temporary_name=temporary_name,
        first_observed=source.timestamp if source else datetime.now(timezone.utc),
        observations_count=1,
        features={"vector": request.features, "scores": result},
        confidence=result["unknown_confidence"],
        cluster_id=temporary_name,
        is_synthetic=request.is_synthetic or bool(source and source.is_synthetic),
        classification_note="Unsupervised novelty flag; not a new-species identification.",
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return {**result, "temporary_name": record.temporary_name, "stored": True}


@router.post("/unknown-species/{unknown_id}/label")
def add_human_label(
    unknown_id: int,
    request: HumanLabelRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    record = db.get(UnknownSpecies, unknown_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Unknown cluster was not found.")
    record.proposed_taxon = request.proposed_taxon.strip()
    record.classification_note = (
        f"Human research suggestion (unverified): {request.note.strip()}"
    )
    db.commit()
    db.refresh(record)
    return _novelty_payload(record)


@router.post("/analyze-behavior")
def analyze_behavior(
    request: BehaviorAnalysisRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    tracks = db.scalars(select(AnimalTrack)).all()
    events = db.scalars(select(AcousticEvent)).all()
    observations = db.scalars(select(WildlifeObservation)).all()
    detector = BehaviorAnomalyDetector(request.movement_threshold)
    track_data = [
        {
            "id": record.id,
            "species": record.species,
            "end_time": record.end_time,
            "positions": record.positions,
            "summary": record.summary,
            "is_synthetic": record.is_synthetic,
        }
        for record in tracks
    ]
    event_data = [
        {
            "timestamp": record.timestamp,
            "x": record.x,
            "y": record.y,
            "distress_candidate_score": record.distress_candidate_score,
            "features": record.features,
            "is_synthetic": record.is_synthetic,
        }
        for record in events
    ]
    observation_data = [
        {
            "timestamp": record.timestamp,
            "x": record.x,
            "y": record.y,
            "species": record.species,
            "is_synthetic": record.is_synthetic,
        }
        for record in observations
    ]
    anomalies = (
        detector.detect_movement(track_data)
        + detector.detect_acoustic(event_data)
        + detector.detect_unusual_cooccurrence(observation_data)
    )
    nocturnal_species = set(request.nocturnal_species)
    for observation in observation_data:
        activity = detector.temporal_activity_score(
            observation["timestamp"],
            observation["species"] in nocturnal_species,
        )
        if activity["review_flag"]:
            anomalies.append(
                {
                    "timestamp": observation["timestamp"],
                    "x": observation["x"],
                    "y": observation["y"],
                    "anomaly_type": "activity_window_review",
                    "severity": 0.25,
                    "description": activity["note"],
                    "synthetic": observation["is_synthetic"],
                }
            )
    saved = []
    for anomaly in anomalies:
        duplicate = db.scalar(
            select(BehaviorAnomaly.id).where(
                BehaviorAnomaly.timestamp == (anomaly["timestamp"] or datetime.now(timezone.utc)),
                BehaviorAnomaly.anomaly_type == anomaly["anomaly_type"],
            )
        )
        if duplicate is not None:
            continue
        record = BehaviorAnomaly(
            timestamp=anomaly["timestamp"] or datetime.now(timezone.utc),
            x=anomaly.get("x"),
            y=anomaly.get("y"),
            anomaly_type=anomaly["anomaly_type"],
            severity=anomaly["severity"],
            description=anomaly["description"],
            is_synthetic=anomaly.get(
                "synthetic",
                all(item["is_synthetic"] for item in observation_data),
            ),
        )
        db.add(record)
        saved.append(record)
    db.commit()
    return {"anomalies_created": len(saved), "anomalies": anomalies}


@router.post("/analyze-acoustics")
def analyze_novel_acoustics(db: Session = Depends(get_db)) -> dict[str, Any]:
    events = db.scalars(
        select(AcousticEvent).order_by(AcousticEvent.timestamp.asc(), AcousticEvent.id.asc())
    ).all()
    acoustic_detector = AcousticNoveltyDetector()
    grouped = acoustic_detector.cluster(
        [
            {
                "id": event.id,
                "timestamp": event.timestamp,
                "x": event.x,
                "y": event.y,
                "features": event.features,
                "is_synthetic": event.is_synthetic,
            }
            for event in events
            if event.features.get("mfcc")
        ]
    )
    saved = []
    for group in grouped:
        for event in group["events"]:
            existing = db.scalar(
                select(NovelAcousticEvent.id).where(
                    NovelAcousticEvent.source_event_id == event["id"]
                )
            )
            if existing is not None:
                continue
            record = NovelAcousticEvent(
                source_event_id=event["id"],
                timestamp=event["timestamp"],
                x=event.get("x"),
                y=event.get("y"),
                call_id=group["call_id"],
                confidence=float(event["novelty"]["similarity"]),
                spectrogram={
                    "features": event["features"],
                    "novelty_status": event["novelty"]["novelty_status"],
                },
                is_synthetic=event.get("is_synthetic", False),
            )
            db.add(record)
            saved.append(record)
    db.commit()
    return {
        "novel_events_created": len(saved),
        "clusters": [{"call_id": item["call_id"], "count": item["count"]} for item in grouped],
        "note": "CALL identifiers denote feature clusters, not biological species calls.",
    }


@router.post("/analyze-ecosystem")
def analyze_ecosystem(
    request: EcosystemAnalysisRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    from datetime import timedelta

    fire_time = (
        request.fire_time.replace(tzinfo=timezone.utc)
        if request.fire_time.tzinfo is None
        else request.fire_time.astimezone(timezone.utc)
    )
    before_start = fire_time - timedelta(seconds=request.before_seconds)
    after_end = fire_time + timedelta(seconds=request.after_seconds)
    records = db.scalars(
        select(WildlifeObservation).where(
            WildlifeObservation.is_synthetic.is_(False),
            WildlifeObservation.timestamp >= before_start,
            WildlifeObservation.timestamp <= after_end,
        )
    ).all()
    before_species = []
    after_species = []
    for item in records:
        observation_time = (
            item.timestamp.replace(tzinfo=timezone.utc)
            if item.timestamp.tzinfo is None
            else item.timestamp.astimezone(timezone.utc)
        )
        (before_species if observation_time < fire_time else after_species).append(item.species)
    comparison = _ecosystem_analyzer.compare_periods(before_species, after_species)
    before_count = len(before_species)
    after_count = len(after_species)
    if before_count and after_count:
        disruption_score = min(
            1.0,
            max(0.0, (before_count - after_count) / before_count),
        )
        affected = sorted(set(before_species) - set(after_species))
        record = EcosystemDisruption(
            timestamp=datetime.now(timezone.utc),
            region=request.region,
            disruption_score=disruption_score,
            affected_species=affected,
            evidence={
                "before_observations": before_count,
                "after_observations": after_count,
                "fire_time": fire_time.isoformat(),
            },
            is_synthetic=False,
        )
        db.add(record)
        db.commit()
        comparison["disruption_score"] = disruption_score
        comparison["affected_species"] = affected
    else:
        comparison["disruption_score"] = None
        comparison["affected_species"] = []
        comparison["limitation"] = "Insufficient pre- and post-event observations to compare."
    return comparison


@router.get("/research-summary")
def research_summary(db: Session = Depends(get_db)) -> dict[str, Any]:
    unknown_count = db.scalar(select(func.count()).select_from(UnknownSpecies)) or 0
    anomaly_count = db.scalar(select(func.count()).select_from(BehaviorAnomaly)) or 0
    call_count = db.scalar(select(func.count()).select_from(NovelAcousticEvent)) or 0
    return {
        "temporary_unknown_clusters": unknown_count,
        "behavior_review_flags": anomaly_count,
        "novel_acoustic_clusters": call_count,
        "claims": [],
        "limitations": [
            "No new taxon is confirmed by unsupervised novelty scoring.",
            "Anomaly flags require expert review and are not diagnoses.",
            "Synthetic records are excluded from scientific findings.",
        ],
    }
