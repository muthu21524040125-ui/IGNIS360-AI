"""Task allocation and avoidance strategies for virtual agents."""

from __future__ import annotations

from typing import Iterable

from backend.agents.virtual_agent import VirtualAgent


def select_available_agent(
    agents: Iterable[VirtualAgent], kind: str, target: tuple[int, int]
) -> VirtualAgent | None:
    candidates = [agent for agent in agents if agent.kind == kind and agent.status == "available"]
    if not candidates:
        return None
    return min(
        candidates,
        key=lambda agent: abs(agent.position[0] - target[0])
        + abs(agent.position[1] - target[1]),
    )


def should_replan(agent: VirtualAgent, blocked: set[tuple[int, int]]) -> bool:
    return any(point in blocked for point in agent.path)
