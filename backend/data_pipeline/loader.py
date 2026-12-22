"""Streaming readers for Fireline CSV, JSON/JSONL, and Parquet resources."""

from __future__ import annotations

import csv
import json
import logging
from pathlib import Path
from typing import Any, Iterator

logger = logging.getLogger("ignis360.data_pipeline.loader")
SUPPORTED_FORMATS = {".csv", ".json", ".jsonl", ".ndjson", ".parquet", ".pq"}
MAX_METADATA_BYTES = 2 * 1024 * 1024
RESOURCE_DIRS = {
    "fire_grid": ("fire_grid", "fire-state", "fire_state"),
    "terrain": ("terrain",),
    "weather": ("weather", "weather_data"),
    "observations": ("observations", "sensors", "sensor_observations"),
    "agents": ("agents", "agent_data", "firefighters"),
    "ground_truth": ("ground_truth", "ground-truth", "labels"),
}
STEP_KEYS = ("step", "event_step", "time_step", "timestep", "checkpoint_step")


class DatasetLoadError(ValueError):
    """A missing or invalid dataset resource, with a useful API-safe message."""


def detect_format(path: Path) -> str:
    if not path.is_file():
        raise DatasetLoadError(f"Dataset file does not exist: {path.name}")
    try:
        with path.open("rb") as file:
            signature = file.read(4)
    except OSError as error:
        raise DatasetLoadError(f"Dataset file cannot be read: {path.name}") from error
    if signature == b"PAR1":
        return "parquet"
    suffix = path.suffix.lower()
    if suffix in {".pq", ".parquet"}:
        return "parquet"
    if suffix in {".jsonl", ".ndjson"}:
        return "jsonl"
    if suffix == ".json":
        return "json"
    if suffix == ".csv":
        return "csv"
    raise DatasetLoadError(f"Unsupported dataset file format: {path.suffix or '(no extension)'}")


def _record(value: Any, row_index: int) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if isinstance(value, list):
        return {"row_index": row_index, "values": value}
    raise DatasetLoadError(f"Dataset row {row_index} must be a JSON object or array.")


def iter_records(path: Path, chunk_size: int = 4096) -> Iterator[dict[str, Any]]:
    """Yield records incrementally; Parquet requires its optional pyarrow reader."""
    if chunk_size < 1:
        raise ValueError("chunk_size must be positive.")
    file_format = detect_format(path)
    if file_format == "csv":
        try:
            with path.open("r", encoding="utf-8-sig", newline="") as file:
                reader = csv.DictReader(file)
                if not reader.fieldnames or any(not name for name in reader.fieldnames):
                    raise DatasetLoadError(f"CSV file has no valid header: {path.name}")
                for row_index, row in enumerate(reader, start=2):
                    if None in row or any(value is None for value in row.values()):
                        raise DatasetLoadError(
                            f"CSV row {row_index} has an inconsistent number of columns."
                        )
                    yield dict(row)
        except UnicodeDecodeError as error:
            raise DatasetLoadError(f"CSV file must use UTF-8 encoding: {path.name}") from error
        except OSError as error:
            raise DatasetLoadError(f"CSV file could not be read: {path.name}") from error
        return

    if file_format == "jsonl":
        try:
            with path.open("r", encoding="utf-8") as file:
                for row_index, line in enumerate(file, start=1):
                    if line.strip():
                        try:
                            yield _record(json.loads(line), row_index)
                        except json.JSONDecodeError as error:
                            raise DatasetLoadError(
                                f"Invalid JSON on line {row_index} of {path.name}."
                            ) from error
        except UnicodeDecodeError as error:
            raise DatasetLoadError(f"JSONL file must use UTF-8 encoding: {path.name}") from error
        except OSError as error:
            raise DatasetLoadError(f"JSONL file could not be read: {path.name}") from error
        return

    if file_format == "json":
        try:
            with path.open("r", encoding="utf-8") as file:
                prefix = ""
                while not prefix and (character := file.read(1)):
                    if not character.isspace():
                        prefix = character
        except (OSError, UnicodeDecodeError) as error:
            raise DatasetLoadError(f"JSON file could not be read: {path.name}") from error
        if prefix == "[":
            try:
                import ijson
            except ImportError as error:
                raise DatasetLoadError("Install ijson to stream JSON array datasets.") from error
            try:
                with path.open("rb") as file:
                    for row_index, value in enumerate(ijson.items(file, "item"), start=1):
                        yield _record(value, row_index)
            except (OSError, ValueError, ijson.JSONError, UnicodeDecodeError) as error:
                raise DatasetLoadError(f"JSON array is invalid: {path.name}") from error
            return
        if prefix == "{":
            try:
                import ijson
            except ImportError as error:
                raise DatasetLoadError("Install ijson to stream structured JSON datasets.") from error
            prefixes = (
                "data.item",
                "records.item",
                "observations.item",
                "agents.item",
                "fire_grid.item",
                "ground_truth.item",
                "terrain.item",
                "weather.item",
                "grid.item",
            )
            for item_prefix in prefixes:
                try:
                    with path.open("rb") as file:
                        iterator = ijson.items(file, item_prefix)
                        first = next(iterator, None)
                        if first is not None:
                            yield _record(first, 1)
                            for row_index, value in enumerate(iterator, start=2):
                                yield _record(value, row_index)
                            return
                except (OSError, ValueError, ijson.JSONError, UnicodeDecodeError) as error:
                    raise DatasetLoadError(f"Structured JSON is invalid: {path.name}") from error
            raise DatasetLoadError(
                f"JSON object {path.name} must contain a data, records, observations, or agents array."
            )
        raise DatasetLoadError(f"JSON file is not an array or supported records object: {path.name}")

    try:
        import pyarrow as pa
        import pyarrow.parquet as parquet
    except ImportError as error:
        raise DatasetLoadError("Install pyarrow to read Parquet datasets.") from error
    try:
        parquet_file = parquet.ParquetFile(path)
        for batch in parquet_file.iter_batches(batch_size=chunk_size):
            yield from batch.to_pylist()
    except (OSError, ValueError, pa.ArrowException) as error:
        raise DatasetLoadError(f"Parquet file is invalid or unreadable: {path.name}") from error


def _step_value(record: dict[str, Any]) -> int | None:
    for key in STEP_KEYS:
        if key in record and record[key] not in (None, ""):
            try:
                return int(record[key])
            except (TypeError, ValueError):
                return None
    return None


class DatasetLoader:
    """Find dataset resources and return streaming iterators over source files."""

    expected_directories = (
        "fire_grid",
        "terrain",
        "weather",
        "observations",
        "agents",
        "ground_truth",
    )

    def __init__(self, dataset_root: str | Path, chunk_size: int = 4096) -> None:
        self.dataset_root = Path(dataset_root).expanduser().resolve()
        self.chunk_size = chunk_size

    def _checked_dataset_path(self, path: str | Path) -> Path:
        candidate = Path(path)
        if not candidate.is_absolute():
            candidate = self.dataset_root / candidate
        candidate = candidate.resolve()
        if candidate != self.dataset_root and self.dataset_root not in candidate.parents:
            raise DatasetLoadError("Dataset path is outside the configured Fireline dataset root.")
        if not candidate.is_dir():
            raise DatasetLoadError(f"Dataset directory was not found: {candidate.name}")
        return candidate

    @staticmethod
    def _metadata(path: Path) -> dict[str, Any]:
        metadata_path = path / "metadata.json"
        if not metadata_path.is_file():
            raise DatasetLoadError(f"{path.name} is missing metadata.json.")
        try:
            if metadata_path.stat().st_size > MAX_METADATA_BYTES:
                raise DatasetLoadError(
                    f"{path.name}/metadata.json exceeds the 2 MB metadata limit."
                )
            with metadata_path.open("r", encoding="utf-8") as file:
                metadata = json.load(file)
        except DatasetLoadError:
            raise
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
            raise DatasetLoadError(f"{path.name}/metadata.json is invalid.") from error
        if not isinstance(metadata, dict):
            raise DatasetLoadError(f"{path.name}/metadata.json must contain a JSON object.")
        dimensions = metadata.get("grid_dimensions", metadata.get("grid_shape"))
        if isinstance(dimensions, (list, tuple)) and list(dimensions) != [64, 64]:
            raise DatasetLoadError("Fireline metadata declares a grid other than 64 by 64.")
        if isinstance(dimensions, dict) and (
            dimensions.get("rows") != 64 or dimensions.get("cols") != 64
        ):
            raise DatasetLoadError("Fireline metadata declares a grid other than 64 by 64.")
        if any(
            key in metadata and metadata[key] != 64
            for key in ("grid_rows", "grid_cols", "rows", "cols")
        ):
            raise DatasetLoadError("Fireline metadata declares a grid other than 64 by 64.")
        return metadata

    def _inventory(self, path: Path) -> dict[str, list[str]]:
        inventory = {}
        for resource in self.expected_directories:
            directory = self._resource_directory(path, resource, required=False)
            files = (
                {
                    file.relative_to(path).as_posix()
                    for file in directory.rglob("*")
                    if file.is_file() and file.suffix.lower() in SUPPORTED_FORMATS
                }
                if directory
                else set()
            )
            root_files = [
                file
                for file in path.iterdir()
                if file.is_file()
                and file.suffix.lower() in SUPPORTED_FORMATS
                and any(
                    file.stem.lower().startswith(alias.lower())
                    for alias in RESOURCE_DIRS[resource]
                )
            ]
            files.update(file.relative_to(path).as_posix() for file in root_files)
            inventory[resource] = sorted(files)
        return inventory

    @staticmethod
    def _resource_directory(
        path: Path, resource: str, required: bool = True
    ) -> Path | None:
        aliases = RESOURCE_DIRS.get(resource)
        if aliases is None:
            raise DatasetLoadError(f"Unsupported Fireline resource: {resource}")
        children = {child.name.lower(): child for child in path.iterdir() if child.is_dir()}
        for alias in aliases:
            if alias.lower() in children:
                return children[alias.lower()]
        if required:
            raise DatasetLoadError(f"Dataset {path.name} is missing its {resource} directory.")
        return None

    @staticmethod
    def _resource_files(path: Path, resource: str) -> list[Path]:
        directory = DatasetLoader._resource_directory(path, resource, required=False)
        files = (
            [
                file
                for file in directory.rglob("*")
                if file.is_file() and file.suffix.lower() in SUPPORTED_FORMATS
            ]
            if directory
            else []
        )
        files.extend(
            file
            for file in path.iterdir()
            if file.is_file()
            and file.suffix.lower() in SUPPORTED_FORMATS
            and any(
                file.stem.lower().startswith(alias.lower())
                for alias in RESOURCE_DIRS[resource]
            )
        )
        files = sorted(set(files))
        if not files:
            raise DatasetLoadError(
                f"Dataset {path.name} has no supported files in its {resource} directory."
            )
        return files

    def _load_dataset_manifest(
        self, dataset_path: str | Path, require_ground_truth: bool
    ) -> dict[str, Any]:
        path = self._checked_dataset_path(dataset_path)
        metadata = self._metadata(path)
        inventory = self._inventory(path)
        missing = [resource for resource, files in inventory.items() if not files]
        if require_ground_truth and not inventory["ground_truth"]:
            missing.append("ground_truth")
        return {
            "name": path.name,
            "path": str(path),
            "metadata": metadata,
            "inventory": inventory,
            "missing_resources": sorted(set(missing)),
            "status": "ready" if not missing else "incomplete",
        }

    def load_cal01(self, path: str | Path = "CAL01") -> dict[str, Any]:
        """Validate and inventory a calibration dataset without materializing it."""
        return self._load_dataset_manifest(path, require_ground_truth=True)

    def load_blind_checkpoint(
        self, path: str | Path, checkpoint_num: int
    ) -> dict[str, Any]:
        if checkpoint_num < 0:
            raise DatasetLoadError("Checkpoint number must be zero or greater.")
        dataset_path = self._checked_dataset_path(path)
        metadata = self._metadata(dataset_path)
        checkpoint_path = dataset_path / f"checkpoint_{checkpoint_num}"
        if not checkpoint_path.is_dir():
            raise DatasetLoadError(
                f"{dataset_path.name} does not contain checkpoint_{checkpoint_num}."
            )
        checkpoint_inventory = self._inventory(checkpoint_path)
        root_inventory = self._inventory(dataset_path)
        inventory = {
            resource: checkpoint_inventory[resource] or root_inventory[resource]
            for resource in self.expected_directories
        }
        inputs_present = any(
            inventory[resource]
            for resource in self.expected_directories
            if resource != "ground_truth"
        )
        if not inputs_present:
            raise DatasetLoadError(f"checkpoint_{checkpoint_num} contains no supported data files.")
        return {
            "name": dataset_path.name,
            "checkpoint": checkpoint_num,
            "path": str(checkpoint_path),
            "dataset_path": str(dataset_path),
            "metadata": metadata,
            "inventory": inventory,
            "checkpoint_inventory": checkpoint_inventory,
            "root_inventory": root_inventory,
            "status": "ready",
        }

    def load_terrain(self, path: str | Path) -> Iterator[dict[str, Any]]:
        dataset_path = self._checked_dataset_path(path)
        yield from self._read_resource(dataset_path, "terrain")

    def load_weather(
        self, path: str | Path, start_step: int | None = None, end_step: int | None = None
    ) -> Iterator[dict[str, Any]]:
        dataset_path = self._checked_dataset_path(path)
        yield from self._read_resource(dataset_path, "weather", start_step, end_step)

    def load_observations(
        self, path: str | Path, start_step: int | None = None, end_step: int | None = None
    ) -> Iterator[dict[str, Any]]:
        dataset_path = self._checked_dataset_path(path)
        yield from self._read_resource(dataset_path, "observations", start_step, end_step)

    def load_agents(
        self, path: str | Path, start_step: int | None = None, end_step: int | None = None
    ) -> Iterator[dict[str, Any]]:
        dataset_path = self._checked_dataset_path(path)
        yield from self._read_resource(dataset_path, "agents", start_step, end_step)

    def load_ground_truth(self, path: str | Path) -> Iterator[dict[str, Any]]:
        dataset_path = self._checked_dataset_path(path)
        yield from self._read_resource(dataset_path, "ground_truth")

    def load_fire_state(self, path: str | Path, step: int) -> Iterator[dict[str, Any]]:
        dataset_path = self._checked_dataset_path(path)
        for record in self._read_resource(dataset_path, "fire_grid", step, step):
            yield record

    def iter_resource_files(self, path: str | Path, resource: str) -> Iterator[Path]:
        dataset_path = self._checked_dataset_path(path)
        yield from self._resource_files(dataset_path, resource)

    def _read_resource(
        self,
        path: Path,
        resource: str,
        start_step: int | None = None,
        end_step: int | None = None,
    ) -> Iterator[dict[str, Any]]:
        if start_step is not None and end_step is not None and end_step < start_step:
            raise DatasetLoadError("end_step must be greater than or equal to start_step.")
        for file in self._resource_files(path, resource):
            for record in iter_records(file, self.chunk_size):
                if start_step is None and end_step is None:
                    yield record
                    continue
                step = _step_value(record)
                if step is None:
                    raise DatasetLoadError(
                        f"{file.name} must include a step field for range-filtered loading."
                    )
                if (start_step is None or step >= start_step) and (
                    end_step is None or step <= end_step
                ):
                    yield record
