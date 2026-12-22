"""SQLAlchemy persistence models for simulations, steps, and comparisons."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.database import Base


class Simulation(Base):
    """A persisted simulation and its most recent resumable engine checkpoint."""

    __tablename__ = "ignis_simulations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    forest_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="created", index=True)
    start_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    end_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    config: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    engine_state: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    scenario_type: Mapped[str] = mapped_column(String(24), nullable=False, default="baseline")
    error_message: Mapped[str | None] = mapped_column(String(512), nullable=True)


class SimulationStep(Base):
    """A durable state and metrics snapshot after an engine or control event."""

    __tablename__ = "ignis_simulation_steps"
    __table_args__ = (
        Index("ix_ignis_step_simulation_step", "simulation_id", "step"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    simulation_id: Mapped[int] = mapped_column(
        ForeignKey("ignis_simulations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    step: Mapped[int] = mapped_column(Integer, nullable=False)
    fire_state_grid: Mapped[list[list[int]]] = mapped_column(JSON, nullable=False)
    metrics: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    event_type: Mapped[str] = mapped_column(String(24), nullable=False, default="step")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class Scenario(Base):
    """A reproducible comparison run and the summary of its child simulation."""

    __tablename__ = "ignis_scenarios"
    __table_args__ = (
        CheckConstraint(
            "strategy IN ('baseline', 'conventional', 'optimized')",
            name="ck_ignis_scenario_strategy",
        ),
        UniqueConstraint("comparison_id", "strategy", name="uq_ignis_comparison_strategy"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    comparison_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    source_simulation_id: Mapped[int] = mapped_column(
        ForeignKey("ignis_simulations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    simulation_id: Mapped[int] = mapped_column(
        ForeignKey("ignis_simulations.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    strategy: Mapped[str] = mapped_column(String(24), nullable=False)
    results: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
