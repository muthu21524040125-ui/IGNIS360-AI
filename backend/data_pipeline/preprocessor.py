"""Explicit, reproducible preprocessing that preserves missing observations."""

from __future__ import annotations

from collections import defaultdict
from typing import Any, Iterable

import numpy as np

from backend.data_pipeline.validator import DataValidator, _first, STEP_KEYS


class DataPreprocessor:
    """Normalize domain values without inventing labels or hidden observations."""

    temperature_range_c = (-50.0, 70.0)
    wind_speed_range_mps = (0.0, 150.0)
    humidity_range_percent = (0.0, 100.0)

    @staticmethod
    def _normalize(value: Any, limits: tuple[float, float]) -> float | None:
        if value is None or value == "":
            return None
        try:
            numeric = float(value)
        except (TypeError, ValueError):
            return None
        if not np.isfinite(numeric):
            return None
        low, high = limits
        return float(np.clip((numeric - low) / (high - low), 0.0, 1.0))

    def normalize_temperature(self, value: Any) -> float | None:
        return self._normalize(value, self.temperature_range_c)

    def normalize_wind_speed(self, value: Any) -> float | None:
        return self._normalize(value, self.wind_speed_range_mps)

    def normalize_humidity(self, value: Any) -> float | None:
        return self._normalize(value, self.humidity_range_percent)

    @staticmethod
    def handle_missing_values(
        records: Iterable[dict[str, Any]],
        strategy: str = "preserve",
        fields: Iterable[str] = (),
    ) -> dict[str, Any]:
        if strategy not in {"preserve", "drop", "forward_fill"}:
            raise ValueError("Missing-value strategy must be preserve, drop, or forward_fill.")
        selected_fields = tuple(fields)
        source = [dict(record) for record in records]
        missing_count = sum(
            field not in record or record[field] in (None, "")
            for record in source
            for field in selected_fields
        )
        if strategy == "preserve":
            output = source
        elif strategy == "drop":
            output = [
                record
                for record in source
                if all(record.get(field) not in (None, "") for field in selected_fields)
            ]
        else:
            last_values: dict[tuple[Any, str], Any] = {}
            output = []
            for record in source:
                sensor = record.get("sensor_id", record.get("sensor"))
                for field in selected_fields:
                    if record.get(field) not in (None, ""):
                        last_values[(sensor, field)] = record[field]
                    elif (sensor, field) in last_values:
                        record[field] = last_values[(sensor, field)]
                        record[f"{field}_imputed"] = True
                output.append(record)
        return {
            "records": output,
            "strategy": strategy,
            "missing_value_count_before": missing_count,
            "rows_before": len(source),
            "rows_after": len(output),
            "note": (
                "Imputed fields are explicitly tagged and must not be used as ground truth."
                if strategy == "forward_fill"
                else "No missing values were fabricated."
            ),
        }

    @staticmethod
    def smooth_temporal_data(
        records: Iterable[dict[str, Any]],
        fields: Iterable[str],
        window_size: int = 3,
    ) -> list[dict[str, Any]]:
        if window_size < 1:
            raise ValueError("Smoothing window size must be positive.")
        field_names = tuple(fields)
        grouped: dict[Any, list[dict[str, Any]]] = defaultdict(list)
        for record in records:
            sensor = record.get("sensor_id", record.get("sensor"))
            grouped[sensor].append(dict(record))
        output = []
        for sensor_records in grouped.values():
            sensor_records.sort(
                key=lambda record: (
                    int(_first(record, STEP_KEYS) or 0),
                    str(record.get("timestamp", "")),
                )
            )
            for index, record in enumerate(sensor_records):
                left = max(0, index - window_size + 1)
                for field in field_names:
                    values = []
                    for item in sensor_records[left : index + 1]:
                        try:
                            value = float(item[field])
                        except (KeyError, TypeError, ValueError):
                            continue
                        if np.isfinite(value):
                            values.append(value)
                    record[f"{field}_smoothed"] = (
                        float(sum(values) / len(values)) if values else None
                    )
                output.append(record)
        output.sort(
            key=lambda record: (
                int(_first(record, STEP_KEYS) or 0),
                str(record.get("sensor_id", record.get("sensor", ""))),
            )
        )
        return output

    @staticmethod
    def align_observations(
        observations: Iterable[dict[str, Any]], checkpoint_step: int
    ) -> list[dict[str, Any]]:
        return list(
            DataValidator().filter_available_observations(observations, checkpoint_step)
        )

    @staticmethod
    def create_fire_grid_array(
        records: Iterable[dict[str, Any]], step: int | None = None
    ) -> np.ndarray:
        grid = np.full((64, 64), -1, dtype=np.int8)
        validator = DataValidator()
        for record in records:
            record_step = _first(record, STEP_KEYS)
            if step is not None and record_step is not None and int(record_step) != step:
                continue
            coordinates = validator.validate_coordinates(record)
            if not coordinates["valid"]:
                continue
            state = record.get("state", record.get("fire_state"))
            try:
                value = int(state)
            except (TypeError, ValueError):
                continue
            if 0 <= value <= 3 and str(state).strip() in {str(value), f"{value}.0"}:
                grid[coordinates["row"], coordinates["col"]] = value
        return grid

    @staticmethod
    def create_weather_grid(
        records: Iterable[dict[str, Any]], field: str, step: int | None = None
    ) -> np.ndarray:
        grid = np.full((64, 64), np.nan, dtype=np.float32)
        validator = DataValidator()
        for record in records:
            record_step = _first(record, STEP_KEYS)
            if step is not None and record_step is not None and int(record_step) != step:
                continue
            coordinates = validator.validate_coordinates(record)
            if not coordinates["valid"]:
                continue
            try:
                value = float(record[field])
            except (KeyError, TypeError, ValueError):
                continue
            if np.isfinite(value):
                grid[coordinates["row"], coordinates["col"]] = value
        return grid

    def normalize_all(
        self, records: Iterable[dict[str, Any]]
    ) -> dict[str, Any]:
        normalized = list(self.iter_normalized(records))
        counts = {"temperature": 0, "wind_speed": 0, "humidity": 0}
        for record in normalized:
            for field, key in (
                ("temperature_normalized", "temperature"),
                ("wind_speed_normalized", "wind_speed"),
                ("humidity_normalized", "humidity"),
            ):
                counts[key] += int(record[field] is not None)
        return {
            "records": normalized,
            "normalized_value_counts": counts,
            "note": "Original measurements are preserved alongside normalized values.",
        }

    def iter_normalized(
        self, records: Iterable[dict[str, Any]]
    ) -> Iterable[dict[str, Any]]:
        for source in records:
            record = dict(source)
            for keys, output_key, method in (
                (("temperature_c", "temperature"), "temperature_normalized", self.normalize_temperature),
                (("wind_speed_mps", "wind_speed"), "wind_speed_normalized", self.normalize_wind_speed),
                (("relative_humidity", "humidity"), "humidity_normalized", self.normalize_humidity),
            ):
                field = next((key for key in keys if key in record), None)
                if field is None:
                    record[output_key] = None
                    continue
                record[output_key] = method(record[field])
            yield record
