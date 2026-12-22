"""Derived metrics for the IGNIS prototype simulation."""

from __future__ import annotations

from typing import Any

from backend.ignis.fire_engine import FireSimulation, FireState


def calculate_metrics(simulation: FireSimulation) -> dict[str, Any]:
    """Calculate all reported metrics from the current simulation checkpoint.

    Burned-area percentage includes both burned and actively burning cells.
    Protected-area percentage counts unburned and suppressed cells. Resource
    quantities are abstract model units, not equipment, water, or crew-hours.
    Time is modelled from configured step duration, not wall-clock time.
    """
    counts = {state: 0 for state in FireState}
    for row in simulation.grid:
        for state in row:
            counts[state] += 1

    total_cells = simulation.total_cells
    consumed_cells = counts[FireState.BURNED] + counts[FireState.BURNING]
    protected_cells = counts[FireState.UNBURNED] + counts[FireState.SUPPRESSED]
    containment_steps = simulation.containment_step

    return {
        "total_cells": total_cells,
        "total_burned_cells": counts[FireState.BURNED],
        "burned_area_percent": consumed_cells / total_cells * 100,
        "fire_spread_rate_cells_per_step": simulation.newly_ignited_cells,
        "active_fire_cells": counts[FireState.BURNING],
        "suppressed_cells": counts[FireState.SUPPRESSED],
        "time_to_containment_steps": containment_steps,
        "time_to_containment_seconds": (
            containment_steps * simulation.step_duration_seconds
            if containment_steps is not None
            else None
        ),
        "time_elapsed_seconds": simulation.step_count * simulation.step_duration_seconds,
        "resource_consumption": simulation.resource_units_used,
        "resource_units_available": simulation.remaining_resource_units,
        "protected_area_percent": protected_cells / total_cells * 100,
    }
