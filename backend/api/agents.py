"""HTTP API for planning and monitoring virtual, non-connected agents."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.agents.models import AgentEvent, AgentRecord, AgentTask
from backend.agents.pathfinding import astar_path
from backend.agents.strategies import select_available_agent, should_replan
from backend.agents.virtual_agent import VirtualAgent
from backend.database import get_db

router = APIRouter(prefix="/api/agents", tags=["Virtual agents"])
_blocked: set[tuple[int, int]] = set()
_agents = {
    "FF-01": VirtualAgent("FF-01", "firefighter", (1, 1), 100.0),
    "DR-01": VirtualAgent("DR-01", "drone", (2, 1), 80.0),
    "RS-01": VirtualAgent("RS-01", "rescue", (18, 18), 6.0),
}
_state_restored = False


class DispatchRequest(BaseModel):
    kind: Literal["firefighter", "drone", "rescue"]
    target: tuple[int, int]
    notes: str | None = Field(default=None, max_length=1000)


class HazardUpdateRequest(BaseModel):
    blocked_cells: list[tuple[int, int]] = Field(max_length=400)
    simulation_id: int | None = Field(default=None, gt=0)


class SuppressionTaskRequest(BaseModel):
    task_id: str
    effectiveness: float = Field(default=0.8, ge=0, le=1)


def _persist_agent(db: Session, agent: VirtualAgent) -> None:
    now = datetime.now(timezone.utc)
    record = db.get(AgentRecord, agent.agent_id)
    if record is None:
        record = AgentRecord(
            id=agent.agent_id,
            kind=agent.kind,
            status=agent.status,
            x=agent.position[0],
            y=agent.position[1],
            resource_units=agent.resource_units,
            updated_at=now,
        )
        db.add(record)
    else:
        record.status = agent.status
        record.x, record.y = agent.position
        record.resource_units = agent.resource_units
        record.updated_at = now


def _event(
    db: Session, agent_id: str | None, event_type: str, details: dict[str, Any]
) -> None:
    db.add(
        AgentEvent(
            agent_id=agent_id,
            event_type=event_type,
            details=details,
            created_at=datetime.now(timezone.utc),
        )
    )


def _restore_state(db: Session) -> None:
    global _blocked, _state_restored
    if _state_restored:
        return
    records = db.scalars(select(AgentRecord)).all()
    for record in records:
        agent = _agents.get(record.id)
        if agent:
            agent.position = (record.x, record.y)
            agent.resource_units = record.resource_units
            agent.status = record.status
    latest_hazards = db.scalar(
        select(AgentEvent)
        .where(AgentEvent.event_type == "hazards_updated")
        .order_by(AgentEvent.created_at.desc())
        .limit(1)
    )
    if latest_hazards:
        _blocked = {
            (int(row), int(col))
            for row, col in latest_hazards.details.get("blocked_cells", [])
        }
    active_tasks = db.scalars(
        select(AgentTask).where(AgentTask.status.in_(("assigned", "replanned", "arrived")))
    ).all()
    for task in active_tasks:
        agent = _agents.get(task.assigned_agent_id or "")
        if not agent:
            continue
        agent.active_task_id = task.id
        if task.status == "arrived":
            agent.status = "working"
            agent.path = [agent.position]
        else:
            goal = (task.target[0], task.target[1])
            agent.path = astar_path(agent.position, goal, _blocked)
            agent.status = "enroute" if agent.path else "replan_required"
    _state_restored = True


@router.get("/status")
def agent_status(db: Session = Depends(get_db)) -> dict[str, Any]:
    _restore_state(db)
    records = db.scalars(select(AgentRecord)).all()
    tasks = db.scalars(
        select(AgentTask).order_by(AgentTask.created_at.desc()).limit(100)
    ).all()
    events = db.scalars(
        select(AgentEvent).order_by(AgentEvent.created_at.desc()).limit(100)
    ).all()
    return {
        "agents": [
            {
                "id": agent.agent_id,
                "kind": agent.kind,
                "status": agent.status,
                "position": agent.position,
                "resource_units": agent.resource_units,
                "path": agent.path,
                "active_task_id": agent.active_task_id,
            }
            for agent in _agents.values()
        ],
        "persisted_agent_count": len(records),
        "tasks": [
            {
                "id": task.id,
                "kind": task.kind,
                "status": task.status,
                "assigned_agent_id": task.assigned_agent_id,
                "target": task.target,
                "notes": task.notes,
            }
            for task in tasks
        ],
        "events": [
            {
                "agent_id": event.agent_id,
                "event_type": event.event_type,
                "details": event.details,
                "created_at": event.created_at.isoformat(),
            }
            for event in events
        ],
        "mode": "virtual_simulation_only",
        "grid": {
            "rows": 20,
            "cols": 20,
            "blocked_cells": [list(point) for point in sorted(_blocked)],
        },
    }


@router.post("/dispatch")
def dispatch_task(
    request: DispatchRequest, db: Session = Depends(get_db)
) -> dict[str, Any]:
    _restore_state(db)
    try:
        target = (int(request.target[0]), int(request.target[1]))
        astar_path(target, target, _blocked)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    agent = select_available_agent(_agents.values(), request.kind, target)
    if agent is None:
        raise HTTPException(
            status_code=409, detail="No available virtual agent matches this task."
        )
    task_id = str(uuid.uuid4())
    if not agent.assign(task_id, target, _blocked):
        raise HTTPException(status_code=409, detail="No safe route exists on the current grid.")
    task = AgentTask(
        id=task_id,
        kind=request.kind,
        status="assigned",
        assigned_agent_id=agent.agent_id,
        target=list(target),
        notes=request.notes,
        created_at=datetime.now(timezone.utc),
    )
    db.add(task)
    _persist_agent(db, agent)
    _event(db, agent.agent_id, "task_assigned", {"task_id": task_id, "target": target})
    db.commit()
    return {
        "task_id": task_id,
        "agent_id": agent.agent_id,
        "path": agent.path,
        "status": agent.status,
        "mode": "virtual_simulation_only",
    }


@router.post("/advance")
def advance_agents(db: Session = Depends(get_db)) -> dict[str, Any]:
    _restore_state(db)
    results = []
    for agent in _agents.values():
        result = agent.advance(_blocked)
        results.append(result)
        if result["moved"]:
            _event(db, agent.agent_id, "agent_moved", {"position": result["position"]})
        if agent.active_task_id:
            task = db.get(AgentTask, agent.active_task_id)
            if task and agent.status == "working":
                task.status = "arrived"
        _persist_agent(db, agent)
    db.commit()
    return {"updates": results, "mode": "virtual_simulation_only"}


@router.post("/hazards")
def update_hazards(
    request: HazardUpdateRequest, db: Session = Depends(get_db)
) -> dict[str, Any]:
    global _blocked
    _restore_state(db)
    if request.simulation_id is not None:
        from backend.api.ignis import _engine_from_record, _get_simulation
        from backend.ignis.fire_engine import FireState

        simulation = _get_simulation(db, request.simulation_id)
        engine = _engine_from_record(simulation)
        checked = {
            (
                round(row * 19 / max(1, engine.rows - 1)),
                round(col * 19 / max(1, engine.cols - 1)),
            )
            for row in range(engine.rows)
            for col in range(engine.cols)
            if engine.grid[row][col] in (FireState.BURNING, FireState.BURNED)
        }
    else:
        checked = set()
    for row, col in request.blocked_cells:
        if not (0 <= row < 20 and 0 <= col < 20):
            raise HTTPException(
                status_code=422, detail="Hazard cells must be inside the 20x20 grid."
            )
        checked.add((row, col))
    _blocked = checked
    _event(db, None, "hazards_updated", {"blocked_cells": [list(point) for point in sorted(_blocked)]})
    replanned = []
    for agent in _agents.values():
        if not agent.active_task_id or not should_replan(agent, _blocked):
            continue
        task = db.get(AgentTask, agent.active_task_id)
        if task is None:
            continue
        goal = (task.target[0], task.target[1])
        path = astar_path(agent.position, goal, _blocked)
        if path:
            agent.path = path
            agent.status = "enroute"
            task.status = "replanned"
        else:
            agent.status = "replan_required"
            task.status = "blocked"
        _persist_agent(db, agent)
        _event(db, agent.agent_id, "route_replanned", {"task_id": task.id, "path": path})
        replanned.append(
            {"agent_id": agent.agent_id, "path": path, "status": agent.status}
        )
    db.commit()
    return {"replanned": replanned, "blocked_cells": len(_blocked)}


@router.post("/suppress")
async def suppress_from_agent(
    request: SuppressionTaskRequest, db: Session = Depends(get_db)
) -> dict[str, Any]:
    _restore_state(db)
    task = db.get(AgentTask, request.task_id)
    if task is None or task.kind != "firefighter":
        raise HTTPException(status_code=404, detail="Firefighter mission was not found.")
    if task.status != "arrived":
        raise HTTPException(status_code=409, detail="Firefighter must arrive before suppression.")
    agent = _agents.get(task.assigned_agent_id or "")
    if agent is None:
        raise HTTPException(status_code=409, detail="The virtual firefighter state is unavailable.")

    from backend.api.ignis import (
        _engine_from_record,
        _get_simulation,
        _payload,
        _record_step,
        socket_manager,
    )
    from backend.ignis.fire_engine import FireState
    from backend.ignis.models import Simulation

    simulation = db.scalar(
        select(Simulation).order_by(Simulation.id.desc()).limit(1)
    )
    if simulation is None:
        raise HTTPException(status_code=404, detail="No wildfire simulation is available.")
    if simulation.status == "running":
        raise HTTPException(status_code=409, detail="Pause the wildfire simulation before agent suppression.")
    simulation = _get_simulation(db, simulation.id)
    engine = _engine_from_record(simulation)
    row, col = task.target
    row = round(row * max(1, engine.rows - 1) / 19)
    col = round(col * max(1, engine.cols - 1) / 19)
    if engine.grid[row][col] != FireState.BURNING:
        raise HTTPException(
            status_code=409,
            detail="The firefighter mission target does not map to an active fire cell.",
        )
    try:
        result = engine.suppress([(row, col)], effectiveness=request.effectiveness)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    simulation.engine_state = engine.to_state()
    _record_step(db, simulation, engine, "agent_suppression")
    task.status = "completed"
    agent.status = "available"
    agent.active_task_id = None
    agent.path = []
    _persist_agent(db, agent)
    _event(db, agent.agent_id, "fire_suppressed", {"task_id": task.id, **result})
    db.commit()
    response = _payload(simulation, engine)
    response["suppression"] = result
    await socket_manager.broadcast(simulation.id, response)
    return response


@router.post("/tasks/{task_id}/complete")
def complete_task(task_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    _restore_state(db)
    task = db.get(AgentTask, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Agent task was not found.")
    if task.status != "arrived":
        raise HTTPException(status_code=409, detail="Task can only be completed after agent arrival.")
    task.status = "completed"
    agent = _agents.get(task.assigned_agent_id or "")
    if agent:
        agent.status = "available"
        agent.active_task_id = None
        agent.path = []
        _persist_agent(db, agent)
    _event(db, task.assigned_agent_id, "task_completed", {"task_id": task_id})
    db.commit()
    return {"task_id": task_id, "status": task.status}


@router.get("/strategies")
def agent_strategies() -> dict[str, Any]:
    return {
        "allocation": "nearest available agent of requested type",
        "pathfinding": "A* with four-direction movement; blocked cells excluded",
        "conflict_resolution": "single-task assignment per agent; route replan on hazard intersection",
        "optimization": "not trained; heuristic baseline only",
        "physical_devices_connected": False,
    }
