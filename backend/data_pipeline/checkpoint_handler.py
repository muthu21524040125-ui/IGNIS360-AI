"""Causality-enforced checkpoint loading and blind-set-safe evaluation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable, Iterator

import numpy as np

from backend.data_pipeline.loader import DatasetLoadError, DatasetLoader
from backend.data_pipeline.validator import DataValidator


class CheckpointHandler:
    """Prevent any event or observation unavailable at a checkpoint from leaking in."""

    def __init__(self, loader: DatasetLoader) -> None:
        self.loader = loader

    @staticmethod
    def get_checkpoint_times(metadata: dict[str, Any]) -> list[dict[str, Any]]:
        entries = metadata.get("checkpoints")
        if isinstance(entries, dict):
            entries = [
                {"checkpoint": key, **(value if isinstance(value, dict) else {"step": value})}
                for key, value in entries.items()
            ]
        elif not isinstance(entries, list):
            step_map = metadata.get("checkpoint_steps")
            entries = (
                [
                    {"checkpoint": key, "step": value}
                    for key, value in step_map.items()
                ]
                if isinstance(step_map, dict)
                else []
            )
        result = []
        for item in entries:
            if not isinstance(item, dict):
                continue
            checkpoint = item.get("checkpoint", item.get("checkpoint_num", item.get("id")))
            step = item.get("step", item.get("checkpoint_step", item.get("time_step")))
            try:
                checkpoint = int(str(checkpoint).removeprefix("checkpoint_"))
                step = int(step)
            except (TypeError, ValueError):
                continue
            result.append(
                {
                    "checkpoint": checkpoint,
                    "step": step,
                    "timestamp": item.get("timestamp", item.get("time")),
                }
            )
        interval = metadata.get("checkpoint_interval_steps")
        if not result and interval is not None:
            try:
                interval_value = int(interval)
            except (TypeError, ValueError):
                interval_value = 0
            if interval_value > 0:
                checkpoints = metadata.get("checkpoint_count")
                if checkpoints is None:
                    checkpoints = metadata.get("num_checkpoints")
                try:
                    count = max(0, int(checkpoints))
                except (TypeError, ValueError):
                    count = 0
                result = [
                    {"checkpoint": index, "step": index * interval_value, "timestamp": None}
                    for index in range(count)
                ]
        return sorted(result, key=lambda item: item["checkpoint"])

    @classmethod
    def checkpoint_step(cls, metadata: dict[str, Any], checkpoint_num: int) -> int:
        for item in cls.get_checkpoint_times(metadata):
            if item["checkpoint"] == checkpoint_num:
                return item["step"]
        raise DatasetLoadError(
            f"Checkpoint {checkpoint_num} has no declared simulation step in metadata."
        )

    def load_at_checkpoint(
        self, dataset_path: str | Path, checkpoint_num: int
    ) -> dict[str, Any]:
        manifest = self.loader.load_blind_checkpoint(dataset_path, checkpoint_num)
        metadata = dict(manifest["metadata"])
        checkpoint_metadata = Path(manifest["path"]) / "metadata.json"
        if checkpoint_metadata.is_file():
            try:
                with checkpoint_metadata.open("r", encoding="utf-8") as file:
                    extra = json.load(file)
            except (OSError, json.JSONDecodeError) as error:
                raise DatasetLoadError(
                    f"checkpoint_{checkpoint_num}/metadata.json is invalid."
                ) from error
            if not isinstance(extra, dict):
                raise DatasetLoadError("Checkpoint metadata must contain a JSON object.")
            metadata.update(extra)
        step = self.checkpoint_step(metadata, checkpoint_num)
        return {**manifest, "checkpoint_step": step, "metadata": metadata}

    def get_checkpoint_times_for_dataset(
        self, dataset_path: str | Path
    ) -> list[dict[str, Any]]:
        manifest = self.loader._load_dataset_manifest(dataset_path, require_ground_truth=False)
        return self.get_checkpoint_times(manifest["metadata"])

    def iter_available_observations(
        self, dataset_path: str | Path, checkpoint_num: int
    ) -> Iterator[dict[str, Any]]:
        yield from self.iter_available_resource(dataset_path, checkpoint_num, "observations")

    def iter_fire_state(
        self, dataset_path: str | Path, checkpoint_num: int
    ) -> Iterator[dict[str, Any]]:
        yield from self.iter_available_resource(dataset_path, checkpoint_num, "fire_grid")

    def iter_available_resource(
        self, dataset_path: str | Path, checkpoint_num: int, resource: str
    ) -> Iterator[dict[str, Any]]:
        checkpoint = self.load_at_checkpoint(dataset_path, checkpoint_num)
        yield from self.iter_resource_at_checkpoint(checkpoint, resource)

    def iter_resource_at_checkpoint(
        self, checkpoint: dict[str, Any], resource: str
    ) -> Iterator[dict[str, Any]]:
        if resource == "ground_truth":
            raise DatasetLoadError("Ground truth is withheld for blind datasets.")
        if resource not in self.loader.expected_directories:
            raise DatasetLoadError(f"Unsupported checkpoint resource: {resource}")
        source_path = (
            Path(checkpoint["path"])
            if checkpoint["checkpoint_inventory"].get(resource)
            else Path(checkpoint["dataset_path"])
        )
        if resource == "fire_grid":
            records = self.loader._read_resource(
                source_path,
                resource,
                checkpoint["checkpoint_step"],
                checkpoint["checkpoint_step"],
            )
        else:
            records = self.loader._read_resource(source_path, resource)
        if resource in {"observations", "weather", "agents", "fire_grid"}:
            yield from DataValidator.filter_available_observations(
                records, checkpoint["checkpoint_step"]
            )
        else:
            yield from records

    def evaluate_at_checkpoint(
        self,
        dataset_path: str | Path,
        checkpoint_num: int,
        predicted_grid: Any,
        dataset_type: str,
    ) -> dict[str, Any]:
        if dataset_type.lower() in {"blind", "blind01", "blind02", "blind_set"}:
            raise DatasetLoadError(
                "Ground-truth evaluation is disabled for blind datasets."
            )
        manifest = self.loader._load_dataset_manifest(
            dataset_path, require_ground_truth=False
        )
        checkpoint_step = self.checkpoint_step(manifest["metadata"], checkpoint_num)
        prediction_source = np.asarray(predicted_grid)
        if prediction_source.shape != (64, 64):
            raise DatasetLoadError("Predicted fire grid must have shape (64, 64).")
        try:
            numeric_prediction = prediction_source.astype(float)
        except (TypeError, ValueError, OverflowError) as error:
            raise DatasetLoadError("Predicted fire grid must contain numeric fire states.") from error
        valid_predictions = (
            np.isfinite(numeric_prediction)
            & (numeric_prediction == np.floor(numeric_prediction))
            & (numeric_prediction >= 0)
            & (numeric_prediction <= 3)
        )
        prediction = np.full((64, 64), -1, dtype=int)
        prediction[valid_predictions] = numeric_prediction[valid_predictions].astype(int)
        truth_records = self.loader.load_ground_truth(manifest["path"])
        truth_grid = np.full((64, 64), -1, dtype=np.int16)
        validator = DataValidator()
        for record in truth_records:
            available = record.get(
                "available_step", record.get("availability_step", record.get("observed_at_step"))
            )
            event_step = record.get("event_step", record.get("step", record.get("time_step")))
            if available is None or event_step is None:
                continue
            try:
                available_step = int(available)
                event_step = int(event_step)
            except (TypeError, ValueError):
                continue
            if (
                available_step > checkpoint_step
                or event_step > checkpoint_step
                or available_step < 0
                or event_step < 0
            ):
                continue
            coordinates = validator.validate_coordinates(record)
            if not coordinates["valid"]:
                continue
            try:
                state = int(record.get("state", record.get("fire_state")))
            except (TypeError, ValueError):
                continue
            if 0 <= state <= 3:
                row, col = coordinates["row"], coordinates["col"]
                existing = truth_grid[row, col]
                truth_grid[row, col] = state if existing in {-1, state} else -2
        valid = truth_grid >= 0
        if not np.any(valid):
            return {
                "checkpoint": checkpoint_num,
                "checkpoint_step": checkpoint_step,
                "evaluated": False,
                "reason": "No ground-truth labels were available at this checkpoint.",
                "metrics": None,
            }
        truth = truth_grid[valid].astype(int)
        prediction_values = prediction[valid].astype(int)
        confusion = np.zeros((4, 4), dtype=int)
        for expected, observed in zip(truth, prediction_values):
            if 0 <= observed <= 3:
                confusion[expected, observed] += 1
        evaluated_count = int(np.sum((prediction_values >= 0) & (prediction_values <= 3)))
        if evaluated_count == 0:
            return {
                "checkpoint": checkpoint_num,
                "checkpoint_step": checkpoint_step,
                "evaluated": False,
                "reason": "Predictions contain no valid fire-state labels.",
                "metrics": None,
            }
        correct = sum(
            int(truth[index] == prediction_values[index])
            for index in range(len(truth))
            if 0 <= prediction_values[index] <= 3
        )
        return {
            "checkpoint": checkpoint_num,
            "checkpoint_step": checkpoint_step,
            "evaluated": True,
            "evaluated_cells": evaluated_count,
            "metrics": {
                "accuracy": correct / evaluated_count,
                "confusion_matrix": confusion.tolist(),
            },
            "note": "Evaluation uses only ground-truth records available by this checkpoint.",
        }

    def compare_checkpoints(
        self,
        dataset_path: str | Path,
        checkpoint_numbers: Iterable[int],
        predictions: dict[int, Any],
        dataset_type: str,
    ) -> list[dict[str, Any]]:
        return [
            self.evaluate_at_checkpoint(
                dataset_path,
                checkpoint_num,
                predictions[checkpoint_num],
                dataset_type,
            )
            if checkpoint_num in predictions
            else {
                "checkpoint": checkpoint_num,
                "evaluated": False,
                "reason": "No prediction grid was supplied for this checkpoint.",
                "metrics": None,
            }
            for checkpoint_num in checkpoint_numbers
        ]
