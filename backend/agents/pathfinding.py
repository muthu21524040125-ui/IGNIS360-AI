"""Grid path planning that avoids blocked and currently burning cells."""

from __future__ import annotations

import heapq
from typing import Iterable

Point = tuple[int, int]


def astar_path(
    start: Point,
    goal: Point,
    blocked: Iterable[Point],
    rows: int = 20,
    cols: int = 20,
) -> list[Point]:
    if not (0 <= start[0] < rows and 0 <= start[1] < cols):
        raise ValueError("Start point is outside the planning grid.")
    if not (0 <= goal[0] < rows and 0 <= goal[1] < cols):
        raise ValueError("Goal point is outside the planning grid.")
    blocked_cells = set(blocked)
    if goal in blocked_cells:
        return []
    frontier: list[tuple[int, Point]] = [(0, start)]
    previous: dict[Point, Point] = {}
    cost: dict[Point, int] = {start: 0}
    while frontier:
        _, current = heapq.heappop(frontier)
        if current == goal:
            path = [goal]
            while path[-1] != start:
                path.append(previous[path[-1]])
            return list(reversed(path))
        for neighbor in (
            (current[0] - 1, current[1]),
            (current[0] + 1, current[1]),
            (current[0], current[1] - 1),
            (current[0], current[1] + 1),
        ):
            if not (0 <= neighbor[0] < rows and 0 <= neighbor[1] < cols):
                continue
            if neighbor in blocked_cells:
                continue
            next_cost = cost[current] + 1
            if next_cost >= cost.get(neighbor, rows * cols + 1):
                continue
            cost[neighbor] = next_cost
            previous[neighbor] = current
            heuristic = abs(goal[0] - neighbor[0]) + abs(goal[1] - neighbor[1])
            heapq.heappush(frontier, (next_cost + heuristic, neighbor))
    return []
