"""Deterministic resource-allocation baselines and an optional tabular Q learner."""

from __future__ import annotations

import random
import math
from typing import Any, Sequence


def greedy_resource_plan(
    needs: Sequence[dict[str, Any]], available_units: float
) -> dict[str, Any]:
    if available_units < 0:
        raise ValueError("Available resource units cannot be negative.")
    for item in needs:
        priority = float(item.get("priority", 0))
        required = float(item.get("required_units", 0))
        if not math.isfinite(priority) or not math.isfinite(required) or priority < 0 or required < 0:
            raise ValueError("Task priority and required units must be finite and non-negative.")
    ranked = sorted(
        needs,
        key=lambda item: (
            float(item.get("priority", 0)) / max(float(item.get("required_units", 0)), 1e-9)
        ),
        reverse=True,
    )
    allocations = []
    remaining = available_units
    for item in ranked:
        request = max(0.0, float(item.get("required_units", 0)))
        allocated = min(request, remaining)
        allocations.append(
            {
                "task_id": item.get("task_id"),
                "allocated_units": allocated,
                "unmet_units": request - allocated,
            }
        )
        remaining -= allocated
    return {
        "allocations": allocations,
        "remaining_units": remaining,
        "strategy": "greedy_priority_per_unit_baseline",
        "trained": False,
    }


def train_q_policy(
    transitions: Sequence[tuple[str, str, float, str]],
    actions: Sequence[str],
    episodes: int = 100,
    seed: int = 42,
) -> dict[str, Any]:
    if not transitions or not actions or episodes < 1:
        raise ValueError("Transitions, actions, and a positive episode count are required.")
    if any(not math.isfinite(float(reward)) for _, _, reward, _ in transitions):
        raise ValueError("Transition rewards must be finite values.")
    rng = random.Random(seed)
    q_values: dict[tuple[str, str], float] = {}
    for _ in range(episodes):
        shuffled = list(transitions)
        rng.shuffle(shuffled)
        for state, action, reward, next_state in shuffled:
            current = q_values.get((state, action), 0.0)
            next_value = max((q_values.get((next_state, choice), 0.0) for choice in actions), default=0.0)
            q_values[(state, action)] = current + 0.1 * (reward + 0.9 * next_value - current)
    policy: dict[str, str] = {}
    states = sorted({state for state, _, _, _ in transitions})
    for state in states:
        policy[state] = max(actions, key=lambda action: q_values.get((state, action), 0.0))
    return {
        "policy": policy,
        "q_values": [
            {"state": state, "action": action, "value": value}
            for (state, action), value in sorted(q_values.items())
        ],
        "seed": seed,
        "episodes": episodes,
        "note": "Policy is only as valid as the supplied transition and reward data.",
    }
