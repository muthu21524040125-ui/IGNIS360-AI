"""Seeded stochastic cellular automaton for prototype wildfire experiments.

This model is deliberately qualitative, not a physical fire-spread solver.
Each cell is homogeneous during a step, uses a single vegetation type and fuel
moisture value, and burns for a configurable number of steps. Wind, weather,
vegetation, density, and elevation modify an empirical ignition probability;
the model does not resolve fuels, fire-line intensity, spotting, atmospheric
coupling, or real terrain raster data. Elevation values are assumed to be
metres, and each grid cell is assumed to have a square footprint.

Wind direction is the direction the wind travels toward, in degrees clockwise
from north. A step is a model time interval, not a calibrated real-world
duration. Results must not be used as operational forecasts.
"""

from __future__ import annotations

import math
import random
from enum import IntEnum
from typing import Any, Iterable, Sequence


class FireState(IntEnum):
    """Cell state identifiers, stored as integers in persisted grids."""

    UNBURNED = 0
    BURNING = 1
    BURNED = 2
    SUPPRESSED = 3


VEGETATION_SPREAD_RATES: dict[str, float] = {
    "grassland": 1.3,
    "shrubland": 1.1,
    "forest": 1.0,
    "wetland": 0.45,
    "bare": 0.0,
}

_NEIGHBORS = tuple(
    (row_offset, column_offset)
    for row_offset in (-1, 0, 1)
    for column_offset in (-1, 0, 1)
    if row_offset != 0 or column_offset != 0
)


class FireSimulation:
    """Run a reproducible stochastic cellular-automaton fire simulation."""

    UNBURNED = FireState.UNBURNED
    BURNING = FireState.BURNING
    BURNED = FireState.BURNED
    SUPPRESSED = FireState.SUPPRESSED

    def __init__(
        self,
        rows: int = 40,
        cols: int = 40,
        ignition_points: Sequence[Sequence[int]] | None = None,
        random_seed: int = 0,
        wind_speed_mps: float = 5.0,
        wind_direction_degrees: float = 0.0,
        temperature_celsius: float = 25.0,
        relative_humidity_percent: float = 35.0,
        fuel_moisture_percent: float = 15.0,
        vegetation_type: str = "forest",
        vegetation_density: float = 0.7,
        elevation_grid: Sequence[Sequence[float]] | None = None,
        cell_size_meters: float = 30.0,
        base_spread_probability: float = 0.18,
        burn_duration_steps: int = 3,
        step_duration_seconds: float = 60.0,
        step_interval_seconds: float = 0.5,
        resource_budget: float = 500.0,
        resource_units_per_cell: float = 1.0,
    ) -> None:
        self._validate_number("wind speed", wind_speed_mps, minimum=0)
        self._validate_number("temperature", temperature_celsius)
        self._validate_number(
            "relative humidity", relative_humidity_percent, minimum=0, maximum=100
        )
        self._validate_number(
            "fuel moisture", fuel_moisture_percent, minimum=0, maximum=100
        )
        self._validate_number("vegetation density", vegetation_density, minimum=0, maximum=1)
        self._validate_number("wind direction", wind_direction_degrees)
        self._validate_number(
            "base spread probability", base_spread_probability, minimum=0, maximum=1
        )
        self._validate_number("cell size", cell_size_meters, minimum=0.001)
        self._validate_number("step duration", step_duration_seconds, minimum=0.001)
        self._validate_number("step interval", step_interval_seconds, minimum=0.001)
        self._validate_number("resource budget", resource_budget, minimum=0)
        self._validate_number("resource units per cell", resource_units_per_cell, minimum=0)

        if isinstance(rows, bool) or not isinstance(rows, int) or rows < 1:
            raise ValueError("rows must be a positive integer.")
        if isinstance(cols, bool) or not isinstance(cols, int) or cols < 1:
            raise ValueError("cols must be a positive integer.")
        if (
            isinstance(burn_duration_steps, bool)
            or not isinstance(burn_duration_steps, int)
            or burn_duration_steps < 1
        ):
            raise ValueError("burn_duration_steps must be a positive integer.")
        if isinstance(random_seed, bool) or not isinstance(random_seed, int):
            raise ValueError("random_seed must be an integer.")
        if vegetation_type not in VEGETATION_SPREAD_RATES:
            choices = ", ".join(VEGETATION_SPREAD_RATES)
            raise ValueError(f"vegetation_type must be one of: {choices}.")

        self.rows = rows
        self.cols = cols
        self.random_seed = random_seed
        self.wind_speed_mps = float(wind_speed_mps)
        self.wind_direction_degrees = float(wind_direction_degrees) % 360
        self.temperature_celsius = float(temperature_celsius)
        self.relative_humidity_percent = float(relative_humidity_percent)
        self.fuel_moisture_percent = float(fuel_moisture_percent)
        self.vegetation_type = vegetation_type
        self.vegetation_density = float(vegetation_density)
        self.cell_size_meters = float(cell_size_meters)
        self.base_spread_probability = float(base_spread_probability)
        self.burn_duration_steps = burn_duration_steps
        self.step_duration_seconds = float(step_duration_seconds)
        self.step_interval_seconds = float(step_interval_seconds)
        self.resource_budget = float(resource_budget)
        self.resource_units_per_cell = float(resource_units_per_cell)
        self.elevation_grid = self._validate_elevation_grid(elevation_grid)
        self.ignition_points = self._validate_ignition_points(ignition_points)

        self.grid = [
            [FireState.UNBURNED for _ in range(self.cols)]
            for _ in range(self.rows)
        ]
        self._burn_age = [[0 for _ in range(self.cols)] for _ in range(self.rows)]
        for row, col in self.ignition_points:
            self.grid[row][col] = FireState.BURNING

        self.step_count = 0
        self.newly_ignited_cells = 0
        self.containment_step: int | None = None
        self.resource_units_used = 0.0
        self.suppression_count = 0

    @staticmethod
    def _validate_number(
        label: str,
        value: float,
        minimum: float | None = None,
        maximum: float | None = None,
    ) -> None:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{label} must be a number.")
        if not math.isfinite(value):
            raise ValueError(f"{label} must be finite.")
        if minimum is not None and value < minimum:
            raise ValueError(f"{label} must be at least {minimum}.")
        if maximum is not None and value > maximum:
            raise ValueError(f"{label} must be no more than {maximum}.")

    def _validate_elevation_grid(
        self, elevation_grid: Sequence[Sequence[float]] | None
    ) -> list[list[float]]:
        if elevation_grid is None:
            return [[0.0 for _ in range(self.cols)] for _ in range(self.rows)]
        if len(elevation_grid) != self.rows or any(
            len(row) != self.cols for row in elevation_grid
        ):
            raise ValueError("elevation_grid dimensions must match rows and cols.")

        validated: list[list[float]] = []
        for row in elevation_grid:
            validated_row = []
            for elevation in row:
                self._validate_number("elevation", elevation)
                validated_row.append(float(elevation))
            validated.append(validated_row)
        return validated

    def _validate_ignition_points(
        self, ignition_points: Sequence[Sequence[int]] | None
    ) -> list[tuple[int, int]]:
        if ignition_points is None:
            ignition_points = [(self.rows // 2, self.cols // 2)]
        if not ignition_points:
            raise ValueError("At least one ignition point is required.")

        points: set[tuple[int, int]] = set()
        for point in ignition_points:
            if len(point) != 2:
                raise ValueError("Each ignition point must contain a row and column.")
            row, col = point
            if (
                isinstance(row, bool)
                or isinstance(col, bool)
                or not isinstance(row, int)
                or not isinstance(col, int)
                or not (0 <= row < self.rows and 0 <= col < self.cols)
            ):
                raise ValueError("Ignition points must be inside the grid.")
            points.add((row, col))
        return sorted(points)

    @property
    def total_cells(self) -> int:
        return self.rows * self.cols

    @property
    def active_fire_cells(self) -> int:
        return sum(state == FireState.BURNING for row in self.grid for state in row)

    @property
    def remaining_resource_units(self) -> float:
        return max(0.0, self.resource_budget - self.resource_units_used)

    def spread_probability(
        self, source: tuple[int, int], destination: tuple[int, int]
    ) -> float:
        """Return one-neighbor ignition probability for this prototype model.

        The base probability is multiplied by transparent empirical factors:
        wind alignment is exp(0.035 * wind speed * directional alignment),
        temperature is exp(0.012 * (temperature - 20 C)), humidity is
        max(0.2, 1.2 - RH/100), fuel moisture is max(0.15, 1.15 - moisture/100),
        vegetation uses the table above, and density is 0.25 + 1.5*density.
        Upslope is calculated from elevation gain over horizontal cell distance
        with a capped exp(2 * rise / distance) multiplier. Factors are clipped
        to keep this toy model numerically bounded. Probabilities from multiple
        burning neighbors combine as 1 - product(1 - p_neighbor).
        """
        source_row, source_col = source
        destination_row, destination_col = destination
        row_delta = destination_row - source_row
        col_delta = destination_col - source_col
        distance_in_cells = math.hypot(row_delta, col_delta)
        if distance_in_cells == 0 or max(abs(row_delta), abs(col_delta)) != 1:
            return 0.0

        direction_radians = math.radians(self.wind_direction_degrees)
        wind_x = math.sin(direction_radians)
        wind_y = math.cos(direction_radians)
        direction_x = col_delta / distance_in_cells
        direction_y = -row_delta / distance_in_cells
        alignment = direction_x * wind_x + direction_y * wind_y
        wind_factor = min(
            3.0, max(0.25, math.exp(0.035 * self.wind_speed_mps * alignment))
        )
        temperature_factor = min(
            2.5, max(0.25, math.exp(0.012 * (self.temperature_celsius - 20.0)))
        )
        humidity_factor = max(
            0.2, 1.2 - self.relative_humidity_percent / 100.0
        )
        moisture_factor = max(0.15, 1.15 - self.fuel_moisture_percent / 100.0)
        vegetation_factor = VEGETATION_SPREAD_RATES[self.vegetation_type]
        density_factor = 0.25 + 1.5 * self.vegetation_density

        elevation_gain = (
            self.elevation_grid[destination_row][destination_col]
            - self.elevation_grid[source_row][source_col]
        )
        horizontal_distance = self.cell_size_meters * distance_in_cells
        slope_factor = min(
            3.0,
            math.exp(2.0 * max(0.0, elevation_gain) / horizontal_distance),
        )
        factors = (
            wind_factor,
            temperature_factor,
            humidity_factor,
            moisture_factor,
            vegetation_factor,
            density_factor,
            slope_factor,
        )
        probability = self.base_spread_probability * math.prod(factors)
        return min(0.95, max(0.0, probability))

    def step(self) -> list[list[int]]:
        """Advance one simultaneous cellular-automaton step."""
        burning_sources = [
            (row_index, col_index)
            for row_index, row in enumerate(self.grid)
            for col_index, state in enumerate(row)
            if state == FireState.BURNING
        ]
        if not burning_sources:
            self.newly_ignited_cells = 0
            if self.containment_step is None:
                self.containment_step = self.step_count
            return self.get_state_grid()

        ignition_probabilities: dict[tuple[int, int], float] = {}
        for source in burning_sources:
            for row_offset, col_offset in _NEIGHBORS:
                target = (source[0] + row_offset, source[1] + col_offset)
                target_row, target_col = target
                if not (0 <= target_row < self.rows and 0 <= target_col < self.cols):
                    continue
                if self.grid[target_row][target_col] != FireState.UNBURNED:
                    continue
                probability = self.spread_probability(source, target)
                previous_no_ignition = 1.0 - ignition_probabilities.get(target, 0.0)
                combined_probability = 1.0 - previous_no_ignition * (1.0 - probability)
                ignition_probabilities[target] = combined_probability

        rng = random.Random(self.random_seed + self.step_count * 104729)
        newly_ignited = [
            target
            for target, probability in sorted(ignition_probabilities.items())
            if rng.random() < probability
        ]

        for row, col in burning_sources:
            self._burn_age[row][col] += 1
            if self._burn_age[row][col] >= self.burn_duration_steps:
                self.grid[row][col] = FireState.BURNED

        for row, col in newly_ignited:
            self.grid[row][col] = FireState.BURNING
            self._burn_age[row][col] = 0

        self.step_count += 1
        self.newly_ignited_cells = len(newly_ignited)
        if self.active_fire_cells == 0 and self.containment_step is None:
            self.containment_step = self.step_count
        return self.get_state_grid()

    def suppress(
        self,
        cells: Iterable[Sequence[int]],
        effectiveness: float = 0.8,
    ) -> dict[str, int | float]:
        """Attempt suppression on selected cells using abstract resource units.

        A resource cost is charged for each eligible cell treated, whether or
        not stochastic effectiveness succeeds. Burned cells remain burned and
        cannot be re-ignited or converted by suppression.
        """
        self._validate_number("suppression effectiveness", effectiveness, 0, 1)
        normalized_cells: set[tuple[int, int]] = set()
        for cell in cells:
            if len(cell) != 2:
                raise ValueError("Each suppression cell must contain a row and column.")
            row, col = cell
            if (
                isinstance(row, bool)
                or isinstance(col, bool)
                or not isinstance(row, int)
                or not isinstance(col, int)
                or not (0 <= row < self.rows and 0 <= col < self.cols)
            ):
                raise ValueError("Suppression cells must be inside the grid.")
            normalized_cells.add((row, col))

        self.suppression_count += 1
        rng = random.Random(
            self.random_seed
            + 1_000_003 * (self.step_count + 1)
            + self.suppression_count
        )
        attempted = 0
        suppressed = 0
        resources_before = self.resource_units_used

        for row, col in sorted(normalized_cells):
            if self.grid[row][col] not in (FireState.UNBURNED, FireState.BURNING):
                continue
            cost = self.resource_units_per_cell
            if self.remaining_resource_units + 1e-12 < cost:
                break
            attempted += 1
            self.resource_units_used += cost
            if rng.random() < effectiveness:
                self.grid[row][col] = FireState.SUPPRESSED
                self._burn_age[row][col] = 0
                suppressed += 1

        if self.active_fire_cells == 0 and self.containment_step is None:
            self.containment_step = self.step_count

        return {
            "cells_attempted": attempted,
            "cells_suppressed": suppressed,
            "resources_consumed": self.resource_units_used - resources_before,
            "resources_available": self.remaining_resource_units,
        }

    def reset(self) -> None:
        """Restore the initial grid while preserving the original seed/config."""
        replacement = type(self)(**self.to_config())
        self.__dict__.update(replacement.__dict__)

    def get_state_grid(self) -> list[list[int]]:
        return [[int(state) for state in row] for row in self.grid]

    def get_intensity_grid(self) -> list[list[float]]:
        """Expose burn age as a visual intensity proxy, not fire-line intensity."""
        return [
            [
                min(1.0, self._burn_age[row][col] / self.burn_duration_steps)
                if self.grid[row][col] == FireState.BURNING
                else 0.0
                for col in range(self.cols)
            ]
            for row in range(self.rows)
        ]

    def get_burning_cells(self) -> list[tuple[int, int]]:
        return [
            (row_index, col_index)
            for row_index, row in enumerate(self.grid)
            for col_index, state in enumerate(row)
            if state == FireState.BURNING
        ]

    def to_config(self) -> dict[str, Any]:
        """Return JSON-serializable constructor options."""
        return {
            "rows": self.rows,
            "cols": self.cols,
            "ignition_points": [list(point) for point in self.ignition_points],
            "random_seed": self.random_seed,
            "wind_speed_mps": self.wind_speed_mps,
            "wind_direction_degrees": self.wind_direction_degrees,
            "temperature_celsius": self.temperature_celsius,
            "relative_humidity_percent": self.relative_humidity_percent,
            "fuel_moisture_percent": self.fuel_moisture_percent,
            "vegetation_type": self.vegetation_type,
            "vegetation_density": self.vegetation_density,
            "elevation_grid": self.elevation_grid,
            "cell_size_meters": self.cell_size_meters,
            "base_spread_probability": self.base_spread_probability,
            "burn_duration_steps": self.burn_duration_steps,
            "step_duration_seconds": self.step_duration_seconds,
            "step_interval_seconds": self.step_interval_seconds,
            "resource_budget": self.resource_budget,
            "resource_units_per_cell": self.resource_units_per_cell,
        }

    def to_state(self) -> dict[str, Any]:
        """Return a complete checkpoint suitable for JSON database storage."""
        return {
            "version": 1,
            "config": self.to_config(),
            "fire_state_grid": self.get_state_grid(),
            "burn_age": self._burn_age,
            "step_count": self.step_count,
            "newly_ignited_cells": self.newly_ignited_cells,
            "containment_step": self.containment_step,
            "resource_units_used": self.resource_units_used,
            "suppression_count": self.suppression_count,
        }

    @classmethod
    def from_state(cls, state: dict[str, Any]) -> FireSimulation:
        """Restore a checkpoint without changing its deterministic seed."""
        if state.get("version") != 1 or not isinstance(state.get("config"), dict):
            raise ValueError("Unsupported or incomplete simulation checkpoint.")
        simulation = cls(**state["config"])
        grid = state.get("fire_state_grid")
        burn_age = state.get("burn_age")
        if (
            not isinstance(grid, list)
            or len(grid) != simulation.rows
            or any(not isinstance(row, list) or len(row) != simulation.cols for row in grid)
            or not isinstance(burn_age, list)
            or len(burn_age) != simulation.rows
            or any(
                not isinstance(row, list) or len(row) != simulation.cols
                for row in burn_age
            )
        ):
            raise ValueError("Simulation checkpoint grid dimensions are invalid.")

        try:
            simulation.grid = [
                [FireState(value) for value in row]
                for row in grid
            ]
        except ValueError as error:
            raise ValueError("Simulation checkpoint contains an unknown fire state.") from error
        simulation._burn_age = [
            [int(value) for value in row]
            for row in burn_age
        ]
        simulation.step_count = int(state.get("step_count", 0))
        simulation.newly_ignited_cells = int(state.get("newly_ignited_cells", 0))
        containment_step = state.get("containment_step")
        simulation.containment_step = (
            None if containment_step is None else int(containment_step)
        )
        simulation.resource_units_used = float(state.get("resource_units_used", 0.0))
        simulation.suppression_count = int(state.get("suppression_count", 0))
        return simulation

    def run_until_contained(self, max_steps: int = 300) -> int:
        """Run synchronously until no active cells remain or the step limit hits."""
        if isinstance(max_steps, bool) or not isinstance(max_steps, int) or max_steps < 1:
            raise ValueError("max_steps must be a positive integer.")
        steps_run = 0
        while self.active_fire_cells and steps_run < max_steps:
            self.step()
            steps_run += 1
        return steps_run
