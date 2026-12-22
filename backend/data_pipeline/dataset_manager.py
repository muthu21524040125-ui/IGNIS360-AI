"""Dataset discovery, active selection, and bounded metadata caching."""

from __future__ import annotations

from collections import OrderedDict
from threading import RLock
from typing import Any

from backend.data_pipeline.checkpoint_handler import CheckpointHandler
from backend.data_pipeline.loader import DatasetLoadError, DatasetLoader

STANDARD_DATASETS = ("CAL01", "BLIND01", "BLIND02")


class DatasetManager:
    def __init__(
        self,
        loader: DatasetLoader,
        checkpoint_handler: CheckpointHandler | None = None,
        cache_size: int = 16,
    ) -> None:
        if cache_size < 1:
            raise ValueError("Dataset cache size must be positive.")
        self.loader = loader
        self.checkpoint_handler = checkpoint_handler or CheckpointHandler(loader)
        self.cache_size = cache_size
        self._metadata_cache: OrderedDict[str, dict[str, Any]] = OrderedDict()
        self._lock = RLock()
        self.active_dataset: str | None = None
        self.active_checkpoint: int | None = None

    def _remember(self, name: str, manifest: dict[str, Any]) -> None:
        self._metadata_cache[name] = manifest
        self._metadata_cache.move_to_end(name)
        while len(self._metadata_cache) > self.cache_size:
            self._metadata_cache.popitem(last=False)

    def list_datasets(self) -> list[dict[str, Any]]:
        root = self.loader.dataset_root
        directories = (
            {child.name.lower(): child.name for child in root.iterdir() if child.is_dir()}
            if root.is_dir()
            else {}
        )
        names = list(STANDARD_DATASETS)
        names.extend(
            name for key, name in sorted(directories.items()) if key not in {n.lower() for n in names}
        )
        results = []
        for name in names:
            path = root / name
            if not path.is_dir():
                results.append(
                    {
                        "name": name,
                        "available": False,
                        "status": "missing",
                        "error": f"Dataset {name} is not present under the configured dataset root.",
                    }
                )
                continue
            try:
                manifest = self.loader._load_dataset_manifest(
                    path, require_ground_truth=name.upper() == "CAL01"
                )
            except DatasetLoadError as error:
                results.append(
                    {
                        "name": name,
                        "available": True,
                        "status": "invalid",
                        "error": str(error),
                    }
                )
                continue
            with self._lock:
                self._remember(name, manifest)
            if name.upper().startswith("BLIND"):
                manifest["inventory"] = dict(manifest["inventory"])
                manifest["inventory"]["ground_truth"] = []
            results.append(
                {
                    "name": name,
                    "available": True,
                    "status": manifest["status"],
                    "metadata": manifest["metadata"],
                    "inventory": manifest["inventory"],
                    "missing_resources": manifest["missing_resources"],
                    "active": self.active_dataset == name,
                }
            )
        return results

    def get_dataset_metadata(self, name: str) -> dict[str, Any]:
        dataset_name = self._normalize_name(name)
        with self._lock:
            cached = self._metadata_cache.get(dataset_name)
            if cached:
                self._metadata_cache.move_to_end(dataset_name)
                return dict(cached)
        manifest = self.loader._load_dataset_manifest(
            dataset_name, require_ground_truth=dataset_name.upper() == "CAL01"
        )
        with self._lock:
            self._remember(dataset_name, manifest)
        return dict(manifest)

    def load_dataset(
        self, name: str, checkpoint_num: int | None = None
    ) -> dict[str, Any]:
        dataset_name = self._normalize_name(name)
        is_blind = dataset_name.upper().startswith("BLIND")
        if is_blind:
            if checkpoint_num is None:
                raise DatasetLoadError("A checkpoint number is required for blind datasets.")
            loaded = self.checkpoint_handler.load_at_checkpoint(dataset_name, checkpoint_num)
        else:
            loaded = self.get_dataset_metadata(dataset_name)
            if checkpoint_num is not None:
                raise DatasetLoadError("Checkpoints are available only for blind datasets.")
        with self._lock:
            self.active_dataset = dataset_name
            self.active_checkpoint = checkpoint_num
            self._remember(dataset_name, loaded)
        return dict(loaded)

    def switch_dataset(
        self, name: str, checkpoint_num: int | None = None
    ) -> dict[str, Any]:
        return self.load_dataset(name, checkpoint_num)

    def unload_dataset(self, name: str | None = None) -> dict[str, Any]:
        with self._lock:
            if name is not None:
                dataset_name = self._normalize_name(name)
                self._metadata_cache.pop(dataset_name, None)
            else:
                dataset_name = self.active_dataset
                if dataset_name:
                    self._metadata_cache.pop(dataset_name, None)
            if name is None or dataset_name == self.active_dataset:
                self.active_dataset = None
                self.active_checkpoint = None
            return {
                "unloaded": dataset_name,
                "active_dataset": self.active_dataset,
                "active_checkpoint": self.active_checkpoint,
            }

    def get_active_dataset(self) -> dict[str, Any] | None:
        with self._lock:
            if self.active_dataset is None:
                return None
            return {
                "name": self.active_dataset,
                "checkpoint": self.active_checkpoint,
            }

    @staticmethod
    def _normalize_name(name: str) -> str:
        value = name.strip()
        if not value or value in {".", ".."} or "/" in value or "\\" in value:
            raise DatasetLoadError("Dataset name must be a single directory name.")
        return value
