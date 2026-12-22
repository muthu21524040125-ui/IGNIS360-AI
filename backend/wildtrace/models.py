"""Persisted WILDTRACE wildlife, acoustic, track, and corridor records."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.database import Base


class WildlifeObservation(Base):
    __tablename__ = "wildtrace_observations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    x: Mapped[float | None] = mapped_column(Float, nullable=True)
    y: Mapped[float | None] = mapped_column(Float, nullable=True)
    species: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    species_group: Mapped[str] = mapped_column(String(32), nullable=False, default="unclassified")
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    behavior: Mapped[str] = mapped_column(String(64), nullable=False, default="unknown")
    behavior_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    bounding_box: Mapped[dict[str, int] | None] = mapped_column(JSON, nullable=True)
    source: Mapped[str] = mapped_column(String(128), nullable=False, default="camera_trap")
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class AcousticEvent(Base):
    __tablename__ = "wildtrace_acoustic_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    x: Mapped[float | None] = mapped_column(Float, nullable=True)
    y: Mapped[float | None] = mapped_column(Float, nullable=True)
    species_call: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    distress_candidate_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False, default="unclassified")
    features: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    source: Mapped[str] = mapped_column(String(128), nullable=False, default="audio_upload")
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class AnimalTrack(Base):
    __tablename__ = "wildtrace_animal_tracks"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    species: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    positions: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    summary: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class EvacuationCorridor(Base):
    __tablename__ = "wildtrace_evacuation_corridors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    start_x: Mapped[float] = mapped_column(Float, nullable=False)
    start_y: Mapped[float] = mapped_column(Float, nullable=False)
    end_x: Mapped[float] = mapped_column(Float, nullable=False)
    end_y: Mapped[float] = mapped_column(Float, nullable=False)
    species_list: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    candidate_status: Mapped[str] = mapped_column(String(40), nullable=False, default="unvalidated")
    conflict_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
