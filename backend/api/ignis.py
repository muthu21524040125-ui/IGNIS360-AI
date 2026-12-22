"""HTTP and WebSocket API for IGNIS wildfire simulation."""

from __future__ import annotations

import asyncio
import logging
import secrets
import uuid
from datetime import datetime, timezone
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from backend.database import SessionLocal, get_db
from backend.ignis.fire_engine import FireSimulation, FireState
from backend.ignis.metrics import calculate_metrics
from backend.ignis.models import Scenario, Simulation, SimulationStep

logger = logging.getLogger("ignis360.ignis")
router = APIRouter(prefix="/api/ignis", tags=["IGNIS simulation"])
websocket_router = APIRouter()

_background_tasks: dict[int, asyncio.Task[None]] = {}


class SimulationCreateRequest(BaseModel):
    forest_id: str | None = Field(default=None, max_length=128)
    rows: int = Field(default=40, ge=2, le=60)
    cols: int = Field(default=40, ge=2, le=60)
    ignition_row: int | None = Field(default=None, ge=0)
    ignition_col: int | None = Field(default=None, ge=0)
    random_seed: int | None = None
    wind_speed_mps: float = Field(default=5.0, ge=0, le=100)
    wind_direction_degrees: float = Field(default=0.0, ge=0, le=359.999)
    temperature_celsius: float = Field(default=25.0, ge=-50, le=70)
    relative_humidity_percent: float = Field(default=35.0, ge=0, le=100)
    fuel_moisture_percent: float = Field(default=15.0, ge=0, le=100)
    vegetation_type: Literal["grassland", "shrubland", "forest", "wetland", "bare"] = "forest"
    vegetation_density: float = Field(default=0.7, ge=0, le=1)
    elevation_grid: list[list[float]] | None = None
    cell_size_meters: float = Field(default=30.0, gt=0, le=10000)
    step_duration_seconds: float = Field(default=60.0, gt=0, le=86400)
    step_interval_seconds: float = Field(default=0.5, ge=0.1, le=10)
    resource_budget: float = Field(default=500.0, ge=0, le=1000000)
    resource_units_per_cell: float = Field(default=1.0, ge=0, le=1000000)


class SimulationControlRequest(BaseModel):
    simulation_id: int = Field(gt=0)


class StartSimulationRequest(SimulationControlRequest):
    speed_multiplier: float = Field(default=1.0, ge=0.5, le=4.0)


class Coordinate(BaseModel):
    row: int = Field(ge=0)
    col: int = Field(ge=0)


class SuppressionRequest(SimulationControlRequest):
    cells: list[Coordinate] = Field(min_length=1, max_length=10000)
    effectiveness: float = Field(default=0.8, ge=0, le=1)


class ScenarioRunRequest(SimulationControlRequest):
    max_steps: int = Field(default=300, ge=1, le=500)


class SimulationSocketManager:
    """Keep connected clients grouped by simulation and fan out snapshots."""

    def __init__(self) -> None:
        self._clients: dict[int, set[WebSocket]] = {}

    async def connect(self, simulation_id: int, websocket: WebSocket) -> None:
        await websocket.accept()
        self._clients.setdefault(simulation_id, set()).add(websocket)

    def disconnect(self, simulation_id: int, websocket: WebSocket) -> None:
        clients = self._clients.get(simulation_id)
        if clients is None:
            return
        clients.discard(websocket)
        if not clients:
            self._clients.pop(simulation_id, None)

    async def broadcast(self, simulation_id: int, message: dict[str, Any]) -> None:
        clients = tuple(self._clients.get(simulation_id, ()))
        for websocket in clients:
            try:
                await websocket.send_json(message)
            except (WebSocketDisconnect, RuntimeError):
                logger.debug("Removing disconnected simulation client %s", simulation_id)
                self.disconnect(simulation_id, websocket)


socket_manager = SimulationSocketManager()


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _get_simulation(db: Session, simulation_id: int | None) -> Simulation:
    simulation = (
        db.get(Simulation, simulation_id)
        if simulation_id is not None
        else db.scalar(select(Simulation).order_by(Simulation.id.desc()).limit(1))
    )
    if simulation is None:
        raise HTTPException(status_code=404, detail="Simulation was not found.")
    return simulation


def _engine_from_record(simulation: Simulation) -> FireSimulation:
    if simulation.engine_state:
        return FireSimulation.from_state(simulation.engine_state)
    if simulation.config:
        return FireSimulation(**simulation.config)
    raise HTTPException(status_code=409, detail="Simulation checkpoint is unavailable.")


def _payload(simulation: Simulation, engine: FireSimulation) -> dict[str, Any]:
    return {
        "simulation_id": simulation.id,
        "forest_id": simulation.forest_id,
        "status": simulation.status,
        "start_time": simulation.start_time.isoformat() if simulation.start_time else None,
        "end_time": simulation.end_time.isoformat() if simulation.end_time else None,
        "step": engine.step_count,
        "fire_state_grid": engine.get_state_grid(),
        "fire_intensity_grid": engine.get_intensity_grid(),
        "metrics": calculate_metrics(engine),
        "error": simulation.error_message,
    }


def _record_step(
    db: Session,
    simulation: Simulation,
    engine: FireSimulation,
    event_type: str,
) -> None:
    db.add(
        SimulationStep(
            simulation_id=simulation.id,
            step=engine.step_count,
            fire_state_grid=engine.get_state_grid(),
            metrics=calculate_metrics(engine),
            event_type=event_type,
            created_at=_utc_now(),
        )
    )


def _build_engine_config(request: SimulationCreateRequest) -> dict[str, Any]:
    if (request.ignition_row is None) != (request.ignition_col is None):
        raise HTTPException(
            status_code=422,
            detail="Provide both ignition_row and ignition_col, or leave both empty.",
        )
    ignition = (
        (request.rows // 2, request.cols // 2)
        if request.ignition_row is None
        else (request.ignition_row, request.ignition_col)
    )
    if not (0 <= ignition[0] < request.rows and 0 <= ignition[1] < request.cols):
        raise HTTPException(status_code=422, detail="Ignition point must be inside the grid.")

    config = request.model_dump(
        exclude={"forest_id", "ignition_row", "ignition_col", "random_seed"}
    )
    config["ignition_points"] = [list(ignition)]
    config["random_seed"] = (
        secrets.randbits(32) if request.random_seed is None else request.random_seed
    )
    return config


def _start_background_task(simulation_id: int) -> None:
    current_task = _background_tasks.get(simulation_id)
    if current_task is not None and not current_task.done():
        return
    _background_tasks[simulation_id] = asyncio.create_task(
        _run_simulation(simulation_id),
        name=f"ignis-simulation-{simulation_id}",
    )


async def _run_simulation(simulation_id: int) -> None:
    try:
        while True:
            with SessionLocal() as db:
                simulation = db.get(Simulation, simulation_id)
                if simulation is None or simulation.status != "running":
                    return

                engine = _engine_from_record(simulation)
                if engine.active_fire_cells == 0:
                    simulation.status = "contained"
                    simulation.end_time = _utc_now()
                else:
                    engine.step()
                    simulation.engine_state = engine.to_state()
                    if engine.active_fire_cells == 0:
                        simulation.status = "contained"
                        simulation.end_time = _utc_now()
                    _record_step(db, simulation, engine, "step")

                speed_multiplier = float(simulation.config.get("speed_multiplier", 1.0))
                step_interval = (
                    engine.step_interval_seconds / speed_multiplier
                    if simulation.status == "running"
                    else 0
                )
                db.commit()
                snapshot = _payload(simulation, engine)

            await socket_manager.broadcast(simulation_id, snapshot)
            if snapshot["status"] != "running":
                return
            await asyncio.sleep(step_interval)
    except asyncio.CancelledError:
        raise
    except Exception:
        logger.exception("Simulation runner failed for simulation %s", simulation_id)
        with SessionLocal() as db:
            simulation = db.get(Simulation, simulation_id)
            if simulation is not None:
                simulation.status = "failed"
                simulation.end_time = _utc_now()
                simulation.error_message = "The simulation stopped unexpectedly. Review server logs."
                db.commit()
                engine = _engine_from_record(simulation)
                await socket_manager.broadcast(
                    simulation_id,
                    _payload(simulation, engine),
                )
        raise
    finally:
        if _background_tasks.get(simulation_id) is asyncio.current_task():
            _background_tasks.pop(simulation_id, None)


def _frontier_cells(
    engine: FireSimulation, include_diagonal_neighbors: bool
) -> list[tuple[int, int]]:
    offsets = (
        (-1, 0), (1, 0), (0, -1), (0, 1),
        (-1, -1), (-1, 1), (1, -1), (1, 1),
    )
    if not include_diagonal_neighbors:
        offsets = offsets[:4]

    frontier: set[tuple[int, int]] = set()
    for row, col in engine.get_burning_cells():
        for row_offset, col_offset in offsets:
            target = row + row_offset, col + col_offset
            if (
                0 <= target[0] < engine.rows
                and 0 <= target[1] < engine.cols
                and engine.grid[target[0]][target[1]] == FireState.UNBURNED
            ):
                frontier.add(target)
    return sorted(frontier)


def _execute_scenario_comparison(
    simulation_id: int, max_steps: int
) -> list[dict[str, Any]]:
    comparison_id = str(uuid.uuid4())
    strategies: tuple[tuple[str, str], ...] = (
        ("Baseline", "baseline"),
        ("Conventional", "conventional"),
        ("Optimized", "optimized"),
    )
    results: list[dict[str, Any]] = []

    with SessionLocal() as db:
        source = db.get(Simulation, simulation_id)
        if source is None:
            raise HTTPException(status_code=404, detail="Simulation was not found.")
        source_engine = _engine_from_record(source)
        source_config = source_engine.to_config()
        source_forest_id = source.forest_id

        for name, strategy in strategies:
            engine = FireSimulation(**source_config)
            child = Simulation(
                forest_id=source_forest_id,
                status="running",
                start_time=_utc_now(),
                config={**source_config, "scenario_type": strategy},
                engine_state=engine.to_state(),
                scenario_type=strategy,
            )
            db.add(child)
            db.flush()
            _record_step(db, child, engine, "initial")

            while engine.active_fire_cells and engine.step_count < max_steps:
                engine.step()
                if strategy == "conventional" and engine.step_count % 3 == 0:
                    frontier = _frontier_cells(engine, include_diagonal_neighbors=False)
                    if frontier:
                        engine.suppress(frontier, effectiveness=0.55)
                elif strategy == "optimized" and engine.active_fire_cells:
                    frontier = _frontier_cells(engine, include_diagonal_neighbors=True)
                    if frontier:
                        engine.suppress(frontier, effectiveness=0.85)

                child.engine_state = engine.to_state()
                _record_step(db, child, engine, "step")

            child.end_time = _utc_now()
            child.status = (
                "contained" if engine.active_fire_cells == 0 else "max_steps_reached"
            )
            summary = calculate_metrics(engine)
            scenario = Scenario(
                comparison_id=comparison_id,
                source_simulation_id=source.id,
                simulation_id=child.id,
                name=name,
                strategy=strategy,
                results=summary,
                created_at=_utc_now(),
            )
            db.add(scenario)
            db.flush()
            results.append(
                {
                    "id": scenario.id,
                    "simulation_id": child.id,
                    "name": name,
                    "strategy": strategy,
                    "status": child.status,
                    "results": summary,
                }
            )

        db.commit()
    return results


@router.post("/simulation/create")
def create_simulation(
    request: SimulationCreateRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Create and persist a seeded simulation and its initial state."""
    config = _build_engine_config(request)
    try:
        engine = FireSimulation(**config)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    simulation = Simulation(
        forest_id=request.forest_id,
        status="created",
        config=engine.to_config(),
        engine_state=engine.to_state(),
        scenario_type="baseline",
    )
    db.add(simulation)
    db.flush()
    _record_step(db, simulation, engine, "initial")
    db.commit()
    db.refresh(simulation)
    return _payload(simulation, engine)


@router.post("/simulation/start")
async def start_simulation(
    request: StartSimulationRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    simulation = _get_simulation(db, request.simulation_id)
    if simulation.status not in ("created", "paused", "running"):
        raise HTTPException(status_code=409, detail="Reset this simulation before starting it.")
    simulation.config = {
        **simulation.config,
        "speed_multiplier": request.speed_multiplier,
    }
    if simulation.start_time is None:
        simulation.start_time = _utc_now()
    simulation.end_time = None
    simulation.error_message = None
    simulation.status = "running"
    db.commit()
    engine = _engine_from_record(simulation)
    _start_background_task(simulation.id)
    snapshot = _payload(simulation, engine)
    await socket_manager.broadcast(simulation.id, snapshot)
    return snapshot


@router.post("/simulation/pause")
async def pause_simulation(
    request: SimulationControlRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    simulation = _get_simulation(db, request.simulation_id)
    if simulation.status == "running":
        simulation.status = "paused"
        db.commit()
    engine = _engine_from_record(simulation)
    snapshot = _payload(simulation, engine)
    await socket_manager.broadcast(simulation.id, snapshot)
    return snapshot


@router.post("/simulation/resume")
async def resume_simulation(
    request: StartSimulationRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    simulation = _get_simulation(db, request.simulation_id)
    if simulation.status != "paused":
        raise HTTPException(status_code=409, detail="Only a paused simulation can be resumed.")
    return await start_simulation(request, db)


@router.post("/simulation/reset")
async def reset_simulation(
    request: SimulationControlRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    simulation = _get_simulation(db, request.simulation_id)
    task = _background_tasks.pop(simulation.id, None)
    if task is not None and not task.done():
        task.cancel()

    try:
        engine = _engine_from_record(simulation)
        engine.reset()
    except ValueError as error:
        raise HTTPException(status_code=409, detail="Simulation configuration is invalid.") from error
    simulation.engine_state = engine.to_state()
    simulation.status = "created"
    simulation.start_time = None
    simulation.end_time = None
    simulation.error_message = None
    _record_step(db, simulation, engine, "reset")
    db.commit()
    snapshot = _payload(simulation, engine)
    await socket_manager.broadcast(simulation.id, snapshot)
    return snapshot


@router.get("/simulation/status")
def get_simulation_status(
    simulation_id: int | None = None,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    simulation = _get_simulation(db, simulation_id)
    return _payload(simulation, _engine_from_record(simulation))


@router.get("/simulation/metrics")
def get_simulation_metrics(
    simulation_id: int | None = None,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    simulation = _get_simulation(db, simulation_id)
    engine = _engine_from_record(simulation)
    return {
        "simulation_id": simulation.id,
        "status": simulation.status,
        "metrics": calculate_metrics(engine),
    }


@router.post("/simulation/speed")
def set_simulation_speed(
    request: StartSimulationRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Change real-time playback speed without changing modelled fire physics."""
    simulation = _get_simulation(db, request.simulation_id)
    simulation.config = {
        **simulation.config,
        "speed_multiplier": request.speed_multiplier,
    }
    db.commit()
    return _payload(simulation, _engine_from_record(simulation))


@router.post("/simulation/suppress")
async def suppress_simulation(
    request: SuppressionRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    simulation = _get_simulation(db, request.simulation_id)
    engine = _engine_from_record(simulation)
    try:
        suppression = engine.suppress(
            [(cell.row, cell.col) for cell in request.cells],
            effectiveness=request.effectiveness,
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    simulation.engine_state = engine.to_state()
    if engine.active_fire_cells == 0 and simulation.status == "running":
        simulation.status = "contained"
        simulation.end_time = _utc_now()
    _record_step(db, simulation, engine, "suppression")
    db.commit()
    response = _payload(simulation, engine)
    response["suppression"] = suppression
    await socket_manager.broadcast(simulation.id, response)
    return response


@router.post("/simulation/scenarios/run")
async def run_scenarios(request: ScenarioRunRequest) -> dict[str, Any]:
    """Run seeded baseline, conventional, and optimized strategies."""
    try:
        scenarios = await run_in_threadpool(
            _execute_scenario_comparison,
            request.simulation_id,
            request.max_steps,
        )
    except HTTPException:
        raise
    return {
        "source_simulation_id": request.simulation_id,
        "scenarios": scenarios,
    }


@router.get("/simulation/scenarios")
def get_scenarios(
    simulation_id: int | None = None,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    simulation = _get_simulation(db, simulation_id)
    simulation_id = simulation.id
    scenarios = db.scalars(
        select(Scenario)
        .where(Scenario.source_simulation_id == simulation_id)
        .order_by(Scenario.created_at.desc(), Scenario.id.desc())
    ).all()
    return {
        "source_simulation_id": simulation_id,
        "scenarios": [
            {
                "id": scenario.id,
                "comparison_id": scenario.comparison_id,
                "simulation_id": scenario.simulation_id,
                "name": scenario.name,
                "strategy": scenario.strategy,
                "results": scenario.results,
                "created_at": scenario.created_at,
            }
            for scenario in scenarios
        ],
    }


@websocket_router.websocket("/ws/ignis/simulation/{simulation_id}")
async def simulation_websocket(websocket: WebSocket, simulation_id: int) -> None:
    with SessionLocal() as db:
        simulation = db.get(Simulation, simulation_id)
        if simulation is None:
            await websocket.close(code=1008, reason="Simulation was not found.")
            return
        snapshot = _payload(simulation, _engine_from_record(simulation))

    await socket_manager.connect(simulation_id, websocket)
    try:
        await websocket.send_json(snapshot)
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        socket_manager.disconnect(simulation_id, websocket)


def recover_interrupted_simulations() -> None:
    """Mark work interrupted by a server restart as paused, retaining checkpoints."""
    with SessionLocal() as db:
        interrupted = db.scalars(
            select(Simulation).where(Simulation.status == "running")
        ).all()
        for simulation in interrupted:
            simulation.status = "paused"
        if interrupted:
            db.commit()
            logger.info("Paused %s interrupted IGNIS simulations", len(interrupted))


async def shutdown_simulations() -> None:
    """Stop runner tasks and persist them as paused during application shutdown."""
    tasks = tuple(_background_tasks.values())
    _background_tasks.clear()
    for task in tasks:
        task.cancel()
    if tasks:
        await asyncio.gather(*tasks, return_exceptions=True)

    with SessionLocal() as db:
        running = db.scalars(
            select(Simulation).where(Simulation.status == "running")
        ).all()
        for simulation in running:
            simulation.status = "paused"
        if running:
            db.commit()
