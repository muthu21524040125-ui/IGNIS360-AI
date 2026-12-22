"""A device-free agent model with explicit state and simulated movement."""

from __future__ import annotations

from dataclasses import dataclass, field

from backend.agents.pathfinding import Point, astar_path


@dataclass
class VirtualAgent:
    agent_id: str
    kind: str
    position: Point
    resource_units: float
    status: str = "available"
    path: list[Point] = field(default_factory=list)
    active_task_id: str | None = None

    def assign(self, task_id: str, goal: Point, blocked: set[Point]) -> bool:
        path = astar_path(self.position, goal, blocked)
        if not path:
            return False
        self.path = path
        self.active_task_id = task_id
        self.status = "enroute"
        return True

    def advance(self, blocked: set[Point]) -> dict[str, object]:
        if self.status != "enroute" or len(self.path) < 2:
            if self.status == "enroute":
                self.status = "working"
            return {"agent_id": self.agent_id, "moved": False, "position": self.position}
        next_point = self.path[1]
        if next_point in blocked:
            self.path = []
            self.status = "replan_required"
            return {"agent_id": self.agent_id, "moved": False, "position": self.position}
        self.position = next_point
        self.path = self.path[1:]
        self.resource_units = max(0.0, self.resource_units - 0.1)
        if len(self.path) <= 1:
            self.status = "working"
        return {"agent_id": self.agent_id, "moved": True, "position": self.position}
