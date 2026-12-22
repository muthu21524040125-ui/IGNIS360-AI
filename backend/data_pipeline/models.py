"""Persistence models for Fireline datasets and their validated records."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.database import Base


class DatasetMetadata(Base):
    __tablename__ = "fireline_dataset_metadata"

    dataset_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    dataset_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    root_path: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    inventory_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class Terrain(Base):
    __tablename__ = "fireline_terrain"
    __table_args__ = (
        UniqueConstraint("dataset_id", "row", "col", name="uq_fireline_terrain_cell"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_id: Mapped[str] = mapped_column(
        ForeignKey("fireline_dataset_metadata.dataset_id"), nullable=False, index=True
    )
    row: Mapped[int | None] = mapped_column(Integer, nullable=True)
    col: Mapped[int | None] = mapped_column(Integer, nullable=True)
    elevation: Mapped[float | None] = mapped_column(Float, nullable=True)
    slope: Mapped[float | None] = mapped_column(Float, nullable=True)
    vegetation_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    vegetation_density: Mapped[float | None] = mapped_column(Float, nullable=True)
    fuel_moisture: Mapped[float | None] = mapped_column(Float, nullable=True)
    source_record: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)


class Weather(Base):
    __tablename__ = "fireline_weather"
    __table_args__ = (
        Index("ix_fireline_weather_dataset_step", "dataset_id", "step"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_id: Mapped[str] = mapped_column(
        ForeignKey("fireline_dataset_metadata.dataset_id"), nullable=False, index=True
    )
    step: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    row: Mapped[int | None] = mapped_column(Integer, nullable=True)
    col: Mapped[int | None] = mapped_column(Integer, nullable=True)
    temperature: Mapped[float | None] = mapped_column(Float, nullable=True)
    humidity: Mapped[float | None] = mapped_column(Float, nullable=True)
    wind_speed: Mapped[float | None] = mapped_column(Float, nullable=True)
    wind_direction: Mapped[float | None] = mapped_column(Float, nullable=True)
    rainfall: Mapped[float | None] = mapped_column(Float, nullable=True)
    source_record: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)


class FireState(Base):
    __tablename__ = "fireline_fire_state"
    __table_args__ = (
        UniqueConstraint(
            "dataset_id", "step", "row", "col", name="uq_fireline_state_cell_step"
        ),
        Index("ix_fireline_state_dataset_step", "dataset_id", "step"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_id: Mapped[str] = mapped_column(
        ForeignKey("fireline_dataset_metadata.dataset_id"), nullable=False, index=True
    )
    step: Mapped[int] = mapped_column(Integer, nullable=False)
    row: Mapped[int] = mapped_column(Integer, nullable=False)
    col: Mapped[int] = mapped_column(Integer, nullable=False)
    state: Mapped[int] = mapped_column(Integer, nullable=False)
    available_step: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_ground_truth: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    source_record: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)


class GroundTruth(Base):
    __tablename__ = "fireline_ground_truth"
    __table_args__ = (
        UniqueConstraint(
            "dataset_id", "step", "row", "col", name="uq_fireline_ground_truth_cell_step"
        ),
        Index("ix_fireline_ground_truth_dataset_step", "dataset_id", "step"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_id: Mapped[str] = mapped_column(
        ForeignKey("fireline_dataset_metadata.dataset_id"), nullable=False, index=True
    )
    step: Mapped[int] = mapped_column(Integer, nullable=False)
    available_step: Mapped[int | None] = mapped_column(Integer, nullable=True)
    row: Mapped[int] = mapped_column(Integer, nullable=False)
    col: Mapped[int] = mapped_column(Integer, nullable=False)
    state: Mapped[int] = mapped_column(Integer, nullable=False)
    source_record: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)


class Observation(Base):
    __tablename__ = "fireline_observations"
    __table_args__ = (
        Index(
            "ix_fireline_observation_dataset_available",
            "dataset_id",
            "available_step",
        ),
        Index(
            "ix_fireline_observation_dataset_sensor",
            "dataset_id",
            "sensor_type",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_id: Mapped[str] = mapped_column(
        ForeignKey("fireline_dataset_metadata.dataset_id"), nullable=False, index=True
    )
    event_step: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    available_step: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    observed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sensor_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    sensor_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    measurement_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    row: Mapped[int | None] = mapped_column(Integer, nullable=True)
    col: Mapped[int | None] = mapped_column(Integer, nullable=True)
    measurement_value: Mapped[Any | None] = mapped_column(JSON, nullable=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    sensor_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    is_ground_truth: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    source_record: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)


class AgentData(Base):
    __tablename__ = "fireline_agent_data"
    __table_args__ = (
        Index("ix_fireline_agent_dataset_step", "dataset_id", "event_step"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_id: Mapped[str] = mapped_column(
        ForeignKey("fireline_dataset_metadata.dataset_id"), nullable=False, index=True
    )
    agent_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    agent_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    event_step: Mapped[int | None] = mapped_column(Integer, nullable=True)
    available_step: Mapped[int | None] = mapped_column(Integer, nullable=True)
    row: Mapped[int | None] = mapped_column(Integer, nullable=True)
    col: Mapped[int | None] = mapped_column(Integer, nullable=True)
    fuel_level: Mapped[float | None] = mapped_column(Float, nullable=True)
    resource_units: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    source_record: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)


class ConflictRecord(Base):
    __tablename__ = "fireline_conflicts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_id: Mapped[str] = mapped_column(
        ForeignKey("fireline_dataset_metadata.dataset_id"), nullable=False, index=True
    )
    checkpoint_step: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    step: Mapped[int | None] = mapped_column(Integer, nullable=True)
    row: Mapped[int | None] = mapped_column(Integer, nullable=True)
    col: Mapped[int | None] = mapped_column(Integer, nullable=True)
    field: Mapped[str] = mapped_column(String(128), nullable=False)
    severity: Mapped[float] = mapped_column(Float, nullable=False)
    details: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    resolved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class DatasetImportJob(Base):
    __tablename__ = "fireline_import_jobs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    operation: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    progress: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    result: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
