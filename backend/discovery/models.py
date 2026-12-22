"""Persistence models for temporary novelty and ecosystem review records."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, Float, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.database import Base


class UnknownSpecies(Base):
    __tablename__ = "discovery_unknown_species"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    temporary_name: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    first_observed: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    observations_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    features: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    cluster_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    is_synthetic: Mapped[bool] = mapped_column(default=False, nullable=False)
    classification_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    proposed_taxon: Mapped[str | None] = mapped_column(String(128), nullable=True)


class BehaviorAnomaly(Base):
    __tablename__ = "discovery_behavior_anomalies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    x: Mapped[float | None] = mapped_column(Float, nullable=True)
    y: Mapped[float | None] = mapped_column(Float, nullable=True)
    anomaly_type: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[float] = mapped_column(Float, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(default=False, nullable=False)


class NovelAcousticEvent(Base):
    __tablename__ = "discovery_novel_acoustic_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    x: Mapped[float | None] = mapped_column(Float, nullable=True)
    y: Mapped[float | None] = mapped_column(Float, nullable=True)
    call_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    spectrogram: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(default=False, nullable=False)
    source_event_id: Mapped[int | None] = mapped_column(Integer, nullable=True, unique=True)


class EcosystemDisruption(Base):
    __tablename__ = "discovery_ecosystem_disruptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    region: Mapped[str] = mapped_column(String(128), nullable=False)
    disruption_score: Mapped[float] = mapped_column(Float, nullable=False)
    affected_species: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    evidence: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    is_synthetic: Mapped[bool] = mapped_column(default=False, nullable=False)
