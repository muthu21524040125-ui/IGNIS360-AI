"""Spatial, temporal, resource, and wildlife features for future models."""

from __future__ import annotations

from collections import Counter, defaultdict
from math import hypot, radians, sin, cos
from typing import Any, Iterable

import numpy as np

from backend.data_pipeline.validator import DataValidator, _first, STEP_KEYS


class FeatureEngineer:
    """Create per-cell features without fitting a model or inventing labels."""

    @staticmethod
    def _grid(values: Any, name: str) -> np.ndarray:
        array = np.asarray(values)
        if array.shape != (64, 64):
            raise ValueError(f"{name} must have shape (64, 64); received {array.shape}.")
        return array

    @staticmethod
    def create_spatial_features(
        row: int,
        col: int,
        fire_grid: Any,
        burning_locations: Iterable[tuple[int, int]] | None = None,
    ) -> dict[str, Any]:
        if not (0 <= row < 64 and 0 <= col < 64):
            raise ValueError("Spatial feature coordinates must be between 0 and 63.")
        grid = FeatureEngineer._grid(fire_grid, "fire_grid")
        if burning_locations is None:
            burning_locations = [
                (int(r), int(c)) for r, c in np.argwhere(grid == 1)
            ]
        neighbors = []
        for row_offset in (-1, 0, 1):
            for col_offset in (-1, 0, 1):
                if row_offset == 0 and col_offset == 0:
                    continue
                neighbor_row, neighbor_col = row + row_offset, col + col_offset
                if 0 <= neighbor_row < 64 and 0 <= neighbor_col < 64:
                    neighbors.append(int(grid[neighbor_row, neighbor_col]))
        distance = min(
            (hypot(row - fire_row, col - fire_col) for fire_row, fire_col in burning_locations),
            default=None,
        )
        return {
            "row": row,
            "col": col,
            "distance_to_nearest_fire_cell": distance,
            "neighboring_burning_cells": sum(state == 1 for state in neighbors),
            "neighboring_burned_cells": sum(state == 2 for state in neighbors),
            "neighboring_suppressed_cells": sum(state == 3 for state in neighbors),
            "distance_to_grid_edge_cells": min(row, col, 63 - row, 63 - col),
        }

    def extract_fire_spread_features(
        self,
        fire_grid: Any,
        terrain: Any | None = None,
        weather: dict[str, Any] | None = None,
        vegetation_type: Any | None = None,
        vegetation_density: Any | None = None,
        fuel_moisture: Any | None = None,
    ) -> list[dict[str, Any]]:
        states = self._grid(fire_grid, "fire_grid")
        elevation = self._grid(terrain, "terrain") if terrain is not None else None
        vegetation = (
            self._grid(vegetation_type, "vegetation_type")
            if vegetation_type is not None
            else None
        )
        density = (
            self._grid(vegetation_density, "vegetation_density")
            if vegetation_density is not None
            else None
        )
        moisture = (
            self._grid(fuel_moisture, "fuel_moisture")
            if fuel_moisture is not None
            else None
        )
        weather_grids = {
            key: self._grid(value, key)
            for key, value in (weather or {}).items()
            if value is not None
        }
        if elevation is not None:
            gradient_y, gradient_x = np.gradient(elevation.astype(float))
            slope = np.hypot(gradient_y, gradient_x)
        else:
            slope = None
        burning = [(int(row), int(col)) for row, col in np.argwhere(states == 1)]
        features = []
        for row in range(64):
            for col in range(64):
                feature = self.create_spatial_features(row, col, states, burning)
                feature["fire_state"] = int(states[row, col])
                if elevation is not None:
                    value = float(elevation[row, col])
                    feature["elevation"] = value if np.isfinite(value) else None
                    value = float(slope[row, col])
                    feature["slope"] = value if np.isfinite(value) else None
                if vegetation is not None:
                    value = vegetation[row, col]
                    feature["vegetation_type"] = str(value) if value is not None else None
                if density is not None:
                    value = float(density[row, col])
                    feature["vegetation_density"] = value if np.isfinite(value) else None
                if moisture is not None:
                    value = float(moisture[row, col])
                    feature["fuel_moisture"] = value if np.isfinite(value) else None
                for key, grid in weather_grids.items():
                    value = grid[row, col]
                    try:
                        numeric = float(value)
                    except (TypeError, ValueError):
                        feature[key] = None
                    else:
                        feature[key] = numeric if np.isfinite(numeric) else None
                wind_direction = feature.get(
                    "wind_direction_degrees", feature.get("wind_direction")
                )
                try:
                    direction = radians(float(wind_direction))
                except (TypeError, ValueError):
                    feature["wind_direction_sin"] = None
                    feature["wind_direction_cos"] = None
                else:
                    feature["wind_direction_sin"] = sin(direction)
                    feature["wind_direction_cos"] = cos(direction)
                features.append(feature)
        return features

    def extract_resource_features(
        self, agents: Iterable[dict[str, Any]], fire_grid: Any
    ) -> list[dict[str, Any]]:
        grid = self._grid(fire_grid, "fire_grid")
        burning = [(int(row), int(col)) for row, col in np.argwhere(grid == 1)]
        results = []
        validator = DataValidator()
        for agent in agents:
            coordinates = validator.validate_coordinates(agent)
            if not coordinates["valid"]:
                continue
            row, col = coordinates["row"], coordinates["col"]
            nearest_fire = min(
                (hypot(row - fire_row, col - fire_col) for fire_row, fire_col in burning),
                default=None,
            )
            fuel = agent.get("fuel_level", agent.get("fuel", agent.get("resource_units")))
            try:
                fuel_value = float(fuel) if fuel is not None else None
            except (TypeError, ValueError):
                fuel_value = None
            results.append(
                {
                    "agent_id": agent.get("agent_id", agent.get("id")),
                    "agent_type": agent.get("agent_type", agent.get("kind")),
                    "row": row,
                    "col": col,
                    "fuel_level": fuel_value,
                    "nearest_fire_distance_cells": nearest_fire,
                    "step": _first(agent, STEP_KEYS),
                }
            )
        return results

    def extract_species_features(
        self,
        observations: Iterable[dict[str, Any]],
        grid_shape: tuple[int, int] = (64, 64),
    ) -> dict[str, Any]:
        if grid_shape != (64, 64):
            raise ValueError("Species feature grids must be 64 by 64.")
        validator = DataValidator()
        counts: Counter[str] = Counter()
        cells: dict[str, set[tuple[int, int]]] = defaultdict(set)
        records = 0
        for observation in observations:
            species = observation.get("species", observation.get("label"))
            if not species:
                continue
            counts[str(species)] += 1
            coordinates = validator.validate_coordinates(observation)
            if coordinates["valid"]:
                cells[str(species)].add((coordinates["row"], coordinates["col"]))
            records += 1
        return {
            "grid_shape": list(grid_shape),
            "observation_count": records,
            "species_counts": dict(counts),
            "species_occupied_cells": {
                species: len(occupied) for species, occupied in cells.items()
            },
            "note": "Observation counts are not population estimates.",
        }

    @staticmethod
    def create_lagged_features(
        records: Iterable[dict[str, Any]],
        fields: Iterable[str],
        lag_steps: Iterable[int] = (1, 2, 3),
        group_key: str = "sensor_id",
    ) -> list[dict[str, Any]]:
        lags = tuple(sorted(set(int(value) for value in lag_steps)))
        if any(value < 1 for value in lags):
            raise ValueError("Lag steps must be positive integers.")
        grouped: dict[Any, list[dict[str, Any]]] = defaultdict(list)
        for record in records:
            grouped[record.get(group_key)].append(dict(record))
        output = []
        for group_records in grouped.values():
            group_records.sort(key=lambda item: int(_first(item, STEP_KEYS) or 0))
            for index, record in enumerate(group_records):
                for field in fields:
                    for lag in lags:
                        previous = index - lag
                        record[f"{field}_lag_{lag}"] = (
                            group_records[previous].get(field) if previous >= 0 else None
                        )
                output.append(record)
        output.sort(key=lambda item: int(_first(item, STEP_KEYS) or 0))
        return output
