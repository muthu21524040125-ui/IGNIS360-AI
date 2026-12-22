"""Dataset schema, range, sensor-health, conflict, and coverage checks."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime
from math import isfinite
from typing import Any, Iterable

FIRE_STATES = {0, 1, 2, 3}
COORDINATE_KEYS = (("row", "col"), ("y", "x"), ("grid_y", "grid_x"))
STEP_KEYS = ("step", "event_step", "time_step", "timestep")
AVAILABLE_STEP_KEYS = ("available_step", "availability_step", "observed_at_step")
TIMESTAMP_KEYS = ("timestamp", "observed_at", "event_time")
MEASUREMENT_KEYS = ("temperature", "temperature_c", "humidity", "relative_humidity", "wind_speed", "wind_speed_mps", "fire_state", "state")
OUTLIER_RANGES = {
    "temperature": (-80.0, 70.0),
    "temperature_c": (-80.0, 70.0),
    "humidity": (0.0, 100.0),
    "relative_humidity": (0.0, 100.0),
    "wind_speed": (0.0, 150.0),
    "wind_speed_mps": (0.0, 150.0),
    "sensor_confidence": (0.0, 1.0),
    "confidence": (0.0, 1.0),
}


def _first(record: dict[str, Any], keys: tuple[str, ...]) -> Any:
    return next((record[key] for key in keys if key in record), None)


def _number(value: Any) -> float | None:
    try:
        converted = float(value)
    except (TypeError, ValueError):
        return None
    return converted if isfinite(converted) else None


def _integer(value: Any) -> int | None:
    numeric = _number(value)
    if numeric is None or not numeric.is_integer():
        return None
    return int(numeric)


class DataValidator:
    """Validate incoming records while preserving raw values and uncertainty."""

    def __init__(self, rows: int = 64, cols: int = 64) -> None:
        if rows != 64 or cols != 64:
            raise ValueError("The Fireline dataset grid is fixed at 64 by 64 cells.")
        self.rows = rows
        self.cols = cols

    def validate_fire_grid(
        self, grid: Iterable[Iterable[Any]] | Iterable[dict[str, Any]]
    ) -> dict[str, Any]:
        values = list(grid)
        if len(values) != self.rows:
            return {
                "valid": False,
                "errors": [f"Fire grid must have {self.rows} rows; received {len(values)}."],
                "cell_count": sum(len(row) if isinstance(row, (list, tuple)) else 1 for row in values),
            }
        errors = []
        cell_count = 0
        for row_index, row in enumerate(values):
            if isinstance(row, dict):
                state = row.get("state", row.get("fire_state"))
                if state is None:
                    errors.append(f"Fire grid record {row_index} is missing a state.")
                    continue
                states = [state]
            elif isinstance(row, (list, tuple)):
                states = list(row)
                if len(states) != self.cols:
                    errors.append(
                        f"Fire grid row {row_index} must have {self.cols} cells; received {len(states)}."
                    )
            else:
                errors.append(f"Fire grid row {row_index} must be an array or record.")
                continue
            cell_count += len(states)
            for col_index, state in enumerate(states):
                try:
                    numeric = int(state)
                except (TypeError, ValueError):
                    errors.append(f"Fire state at [{row_index}, {col_index}] is not an integer.")
                    continue
                if numeric not in FIRE_STATES or str(state).strip() not in {
                    str(numeric),
                    f"{numeric}.0",
                }:
                    errors.append(f"Fire state at [{row_index}, {col_index}] must be 0, 1, 2, or 3.")
        return {
            "valid": not errors,
            "errors": errors[:100],
            "error_count": len(errors),
            "cell_count": cell_count,
            "shape": [len(values), self.cols],
        }

    def validate_coordinates(self, record: dict[str, Any]) -> dict[str, Any]:
        coordinates = next(
            (
                (record[row_key], record[col_key])
                for row_key, col_key in COORDINATE_KEYS
                if row_key in record and col_key in record
            ),
            None,
        )
        if coordinates is None:
            return {"valid": False, "error": "Grid row/column coordinates are missing."}
        row, col = (_integer(value) for value in coordinates)
        if row is None or col is None:
            return {"valid": False, "error": "Grid coordinates must be whole numbers."}
        if not (0 <= row < self.rows and 0 <= col < self.cols):
            return {"valid": False, "error": "Grid coordinates must be between 0 and 63."}
        return {"valid": True, "row": row, "col": col}

    @staticmethod
    def validate_timestamps(record: dict[str, Any]) -> dict[str, Any]:
        for key in TIMESTAMP_KEYS:
            if key not in record or record[key] in (None, ""):
                continue
            value = record[key]
            if isinstance(value, datetime):
                return {"valid": True, "field": key}
            try:
                datetime.fromisoformat(str(value).replace("Z", "+00:00"))
                return {"valid": True, "field": key}
            except ValueError:
                return {"valid": False, "field": key, "error": "Timestamp is not ISO-8601."}
        return {"valid": True, "field": None, "note": "No timestamp field is present."}

    @staticmethod
    def filter_available_observations(
        records: Iterable[dict[str, Any]], checkpoint_step: int
    ) -> Iterable[dict[str, Any]]:
        """Only release records known and event-dated by the requested checkpoint."""
        if checkpoint_step < 0:
            raise ValueError("Checkpoint step must be zero or greater.")
        for record in records:
            available_value = _first(record, AVAILABLE_STEP_KEYS)
            event_value = _first(record, ("event_step", "step", "time_step", "timestep"))
            if available_value is None or event_value is None:
                continue
            try:
                available_step = int(available_value)
                event_step = int(event_value)
            except (TypeError, ValueError):
                continue
            if (
                available_step <= checkpoint_step
                and event_step <= checkpoint_step
                and available_step >= 0
                and event_step >= 0
            ):
                yield record

    def detect_conflicts(
        self,
        records: Iterable[dict[str, Any]],
        tolerances: dict[str, float] | None = None,
    ) -> list[dict[str, Any]]:
        thresholds = {
            "temperature": 5.0,
            "temperature_c": 5.0,
            "humidity": 15.0,
            "relative_humidity": 15.0,
            "wind_speed": 10.0,
            "wind_speed_mps": 10.0,
            "fire_state": 0.0,
            "state": 0.0,
            **(tolerances or {}),
        }
        readings: dict[tuple[Any, ...], list[dict[str, Any]]] = defaultdict(list)
        for index, record in enumerate(records):
            step = _first(record, STEP_KEYS)
            coordinates = self.validate_coordinates(record)
            if not coordinates["valid"] or step is None:
                continue
            sensor = record.get("sensor_type", record.get("measurement_type", ""))
            for field in MEASUREMENT_KEYS:
                if field in record and record[field] not in (None, ""):
                    key = (step, coordinates["row"], coordinates["col"], field)
                    readings[key].append(
                        {
                            "sensor_id": record.get("sensor_id", record.get("sensor")),
                            "sensor_type": sensor,
                            "value": record[field],
                            "confidence": record.get("confidence", record.get("sensor_confidence")),
                            "record_index": index,
                        }
                    )

        return self._conflicts_from_readings(readings, thresholds)

    @staticmethod
    def _conflicts_from_readings(
        readings: dict[tuple[Any, ...], list[dict[str, Any]]],
        thresholds: dict[str, float],
    ) -> list[dict[str, Any]]:
        conflicts = []
        for (step, row, col, field), values in readings.items():
            if len(values) < 2:
                continue
            parsed = [_number(item["value"]) for item in values]
            if any(value is None for value in parsed):
                different = len({str(item["value"]) for item in values}) > 1
            else:
                different = max(parsed) - min(parsed) > thresholds.get(field, 0)
            if different:
                confidences = [_number(item["confidence"]) for item in values]
                conflicts.append(
                    {
                        "step": step,
                        "row": row,
                        "col": col,
                        "field": field,
                        "severity": min(
                            1.0,
                            (max(parsed) - min(parsed)) / max(thresholds.get(field, 1.0), 1.0)
                            if all(value is not None for value in parsed)
                            else 1.0,
                        ),
                        "readings": values,
                        "resolution": (
                            "Review sensor calibration and source timestamps; "
                            "do not replace the readings automatically."
                        ),
                        "mean_sensor_confidence": (
                            sum(confidences) / len(confidences)
                            if confidences and all(value is not None for value in confidences)
                            else None
                        ),
                    }
                )
        return conflicts

    @staticmethod
    def detect_sensor_failures(
        records: Iterable[dict[str, Any]], expected_steps: Iterable[int] | None = None
    ) -> list[dict[str, Any]]:
        expected = {
            step for value in expected_steps or () if (step := _integer(value)) is not None
        }
        sensor_steps: dict[str, set[int]] = defaultdict(set)
        explicit_failures: dict[str, list[Any]] = defaultdict(list)
        for record in records:
            sensor = str(record.get("sensor_id", record.get("sensor", ""))).strip()
            if not sensor:
                continue
            status = str(record.get("sensor_status", record.get("status", ""))).lower()
            if status in {"failed", "offline", "error", "unavailable"}:
                explicit_failures[sensor].append(_first(record, STEP_KEYS))
            step = _first(record, STEP_KEYS)
            if step is not None:
                normalized_step = _integer(step)
                if normalized_step is not None:
                    sensor_steps[sensor].add(normalized_step)
        failures = [
            {"sensor_id": sensor, "steps": steps, "reason": "explicit_sensor_failure"}
            for sensor, steps in explicit_failures.items()
        ]
        if expected:
            for sensor, observed in sensor_steps.items():
                missing = sorted(expected - observed)
                if missing:
                    failures.append(
                        {
                            "sensor_id": sensor,
                            "steps": missing,
                            "reason": "missing_expected_sensor_steps",
                        }
                    )
        return failures

    @staticmethod
    def detect_outliers(records: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
        outliers = []
        for index, record in enumerate(records):
            for field, (minimum, maximum) in OUTLIER_RANGES.items():
                if field not in record or record[field] in (None, ""):
                    continue
                value = _number(record[field])
                if value is None or value < minimum or value > maximum:
                    outliers.append(
                        {
                            "record_index": index,
                            "field": field,
                            "value": record[field],
                            "expected_range": [minimum, maximum],
                        }
                    )
        return outliers

    def report_data_quality(
        self,
        records: Iterable[dict[str, Any]],
        expected_fields: Iterable[str] = (),
        expected_steps: Iterable[int] | None = None,
    ) -> dict[str, Any]:
        fields = tuple(expected_fields)
        total = missing_values = invalid_coordinates = invalid_timestamps = 0
        seen: set[tuple[Any, ...]] = set()
        duplicates = 0
        sensor_types: Counter[str] = Counter()
        conflict_readings: dict[tuple[Any, ...], list[dict[str, Any]]] = defaultdict(list)
        sensor_steps: dict[str, set[int]] = defaultdict(set)
        sensor_failures: dict[str, list[Any]] = defaultdict(list)
        expected = {
            step for value in expected_steps or () if (step := _integer(value)) is not None
        }
        outlier_count = 0
        outliers = []
        for record in records:
            total += 1
            missing_values += sum(
                field not in record or record[field] in (None, "") for field in fields
            )
            coordinates = self.validate_coordinates(record)
            invalid_coordinates += int(not coordinates["valid"] and any(key in record for keys in COORDINATE_KEYS for key in keys))
            invalid_timestamps += int(not self.validate_timestamps(record)["valid"])
            identity = (
                record.get("sensor_id", record.get("sensor")),
                _first(record, STEP_KEYS),
                coordinates.get("row"),
                coordinates.get("col"),
                record.get("sensor_type", record.get("measurement_type")),
            )
            if identity[0] is not None and identity[1] is not None and coordinates["valid"]:
                duplicates += int(identity in seen)
                seen.add(identity)
            sensor_types[str(record.get("sensor_type", "unknown"))] += 1
            record_outliers = self.detect_outliers([record])
            outlier_count += len(record_outliers)
            if len(outliers) < 100:
                outliers.extend(record_outliers[: 100 - len(outliers)])
            sensor = str(record.get("sensor_id", record.get("sensor", ""))).strip()
            if sensor:
                status = str(record.get("sensor_status", record.get("status", ""))).lower()
                if status in {"failed", "offline", "error", "unavailable"} and len(sensor_failures[sensor]) < 100:
                    sensor_failures[sensor].append(_first(record, STEP_KEYS))
                step_value = _first(record, STEP_KEYS)
                if step_value is not None:
                    step_number = _integer(step_value)
                    if step_number is not None:
                        sensor_steps[sensor].add(step_number)
            if coordinates["valid"] and _first(record, STEP_KEYS) is not None:
                sensor_type = record.get("sensor_type", record.get("measurement_type", ""))
                for field in MEASUREMENT_KEYS:
                    if field in record and record[field] not in (None, ""):
                        key = (
                            _first(record, STEP_KEYS),
                            coordinates["row"],
                            coordinates["col"],
                            field,
                        )
                        if len(conflict_readings[key]) < 100:
                            conflict_readings[key].append(
                                {
                                    "sensor_id": record.get("sensor_id", record.get("sensor")),
                                    "sensor_type": sensor_type,
                                    "value": record[field],
                                    "confidence": record.get("confidence", record.get("sensor_confidence")),
                                    "record_index": total - 1,
                                }
                            )
        conflicts = self._conflicts_from_readings(
            conflict_readings,
            {
                "temperature": 5.0,
                "temperature_c": 5.0,
                "humidity": 15.0,
                "relative_humidity": 15.0,
                "wind_speed": 10.0,
                "wind_speed_mps": 10.0,
                "fire_state": 0.0,
                "state": 0.0,
            },
        )
        failures = [
            {"sensor_id": sensor, "steps": steps, "reason": "explicit_sensor_failure"}
            for sensor, steps in sensor_failures.items()
        ]
        if expected:
            for sensor, observed in sensor_steps.items():
                missing = sorted(expected - observed)
                if missing:
                    failures.append({
                        "sensor_id": sensor,
                        "steps": missing,
                        "reason": "missing_expected_sensor_steps",
                    })
        possible_issues = total * (2 + bool(fields))
        issue_count = (
            invalid_coordinates
            + invalid_timestamps
            + duplicates
            + outlier_count
            + len(conflicts)
            + missing_values
        )
        quality_score = (
            round(max(0.0, 100.0 * (1 - issue_count / possible_issues)), 2)
            if possible_issues
            else None
        )
        return {
            "quality_score": quality_score,
            "score_method": "100 × (1 − detected record issues / checked field count); not a scientific confidence score.",
            "record_count": total,
            "missing_value_count": missing_values,
            "missing_data_percent": (
                round(100 * missing_values / (total * len(fields)), 2)
                if total and fields
                else None
            ),
            "duplicate_count": duplicates,
            "invalid_coordinate_count": invalid_coordinates,
            "invalid_timestamp_count": invalid_timestamps,
            "outlier_count": outlier_count,
            "conflict_count": len(conflicts),
            "sensor_failures": failures,
            "sensor_type_counts": dict(sensor_types),
            "outliers": outliers,
            "conflicts": conflicts[:100],
            "note": "Missing values remain missing; no observation or ground truth is synthesized.",
        }

    def report_coverage(
        self, records: Iterable[dict[str, Any]], sensor_type: str | None = None
    ) -> dict[str, Any]:
        coordinates: set[tuple[int, int]] = set()
        by_sensor_type: Counter[str] = Counter()
        by_cell: Counter[tuple[int, int]] = Counter()
        for record in records:
            kind = str(record.get("sensor_type", "unknown"))
            if sensor_type and kind.lower() != sensor_type.lower():
                continue
            result = self.validate_coordinates(record)
            if not result["valid"]:
                continue
            point = (result["row"], result["col"])
            coordinates.add(point)
            by_cell[point] += 1
            by_sensor_type[kind] += 1
        total_cells = self.rows * self.cols
        return {
            "grid_dimensions": [self.rows, self.cols],
            "covered_cells": len(coordinates),
            "coverage_percent": round(len(coordinates) / total_cells * 100, 2),
            "coverage_gaps": total_cells - len(coordinates),
            "observation_count": sum(by_cell.values()),
            "sensor_type_counts": dict(by_sensor_type),
            "heatmap": [
                {"row": row, "col": col, "observation_count": count}
                for (row, col), count in sorted(by_cell.items())
            ],
            "note": "Cells with no records are uncovered or unreported; coverage is not sensor detection probability.",
        }
