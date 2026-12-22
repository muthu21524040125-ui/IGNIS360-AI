"""Synthetic test fixtures for Fireline parsing, causality, and checkpoint APIs.

The temporary records here are test data only and are not Fireline source data.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.data_pipeline.checkpoint_handler import CheckpointHandler
from backend.data_pipeline.dataset_manager import DatasetManager
from backend.data_pipeline.feature_engineer import FeatureEngineer
from backend.data_pipeline.loader import DatasetLoadError, DatasetLoader, iter_records
from backend.data_pipeline.preprocessor import DataPreprocessor
from backend.data_pipeline.validator import DataValidator
from backend.database import Base, get_db


class FirelinePipelineTests(unittest.TestCase):
    def test_csv_json_jsonl_and_parquet_load_incrementally(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            csv_path = root / "records.csv"
            csv_path.write_text("row,col,state\n1,2,1\n", encoding="utf-8")
            json_path = root / "records.json"
            json_path.write_text('[{"row":3,"col":4,"state":2}]', encoding="utf-8")
            jsonl_path = root / "records.jsonl"
            jsonl_path.write_text('{"row":5,"col":6,"state":3}\n', encoding="utf-8")

            self.assertEqual(next(iter_records(csv_path))["state"], "1")
            self.assertEqual(next(iter_records(json_path))["state"], 2)
            self.assertEqual(next(iter_records(jsonl_path))["state"], 3)

            import pyarrow as pa
            import pyarrow.parquet as parquet

            parquet_path = root / "records.parquet"
            parquet.write_table(
                pa.Table.from_pylist([{"row": 7, "col": 8, "state": 1}]),
                parquet_path,
            )
            self.assertEqual(next(iter_records(parquet_path))["row"], 7)

    def test_causal_filter_excludes_delayed_and_future_events(self) -> None:
        records = [
            {"event_step": 4, "available_step": 5, "reading": "available at checkpoint"},
            {"event_step": 4, "available_step": 6, "reading": "arrives later"},
            {"event_step": 6, "available_step": 4, "reading": "future event"},
            {"event_step": 3, "reading": "availability unknown"},
        ]
        visible = list(DataValidator.filter_available_observations(records, 5))

        self.assertEqual([item["reading"] for item in visible], ["available at checkpoint"])

    def test_validation_reports_conflicts_coverage_and_sensor_ranges(self) -> None:
        validator = DataValidator()
        observations = [
            {
                "sensor_id": "s1",
                "sensor_type": "temperature",
                "event_step": 1,
                "available_step": 1,
                "row": 2,
                "col": 3,
                "temperature_c": 10,
                "confidence": 0.8,
            },
            {
                "sensor_id": "s2",
                "sensor_type": "temperature",
                "event_step": 1,
                "available_step": 1,
                "row": 2,
                "col": 3,
                "temperature_c": 25,
                "confidence": 0.6,
            },
        ]

        quality = validator.report_data_quality(observations)
        coverage = validator.report_coverage(observations, "temperature")

        self.assertEqual(quality["conflict_count"], 1)
        self.assertEqual(coverage["covered_cells"], 1)
        self.assertEqual(coverage["observation_count"], 2)
        self.assertEqual(validator.validate_coordinates({"row": 64, "col": 0})["valid"], False)
        self.assertEqual(
            validator.validate_fire_grid([[0] * 64 for _ in range(64)])["valid"],
            True,
        )

    def test_preprocessing_preserves_missing_values_and_grid_shape(self) -> None:
        processor = DataPreprocessor()
        result = processor.handle_missing_values(
            [{"sensor_id": "s1", "temperature_c": None}],
            fields=("temperature_c",),
        )
        grid = processor.create_fire_grid_array(
            [{"row": 2, "col": 3, "step": 4, "state": 1}], step=4
        )

        self.assertIsNone(result["records"][0]["temperature_c"])
        self.assertEqual(result["missing_value_count_before"], 1)
        self.assertEqual(grid.shape, (64, 64))
        self.assertEqual(int(grid[2, 3]), 1)
        self.assertEqual(processor.normalize_humidity(40), 0.4)

    def test_spatial_features_count_neighbors_without_grid_wraparound(self) -> None:
        grid = np.zeros((64, 64), dtype=np.int8)
        grid[0, 63] = 1
        grid[1, 0] = 1
        features = FeatureEngineer.create_spatial_features(0, 0, grid)

        self.assertEqual(features["neighboring_burning_cells"], 1)
        self.assertEqual(features["distance_to_nearest_fire_cell"], 1)

    def test_checkpoint_evaluation_uses_only_available_calibration_labels(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cal01 = root / "CAL01"
            ground_truth = cal01 / "ground_truth"
            ground_truth.mkdir(parents=True)
            (cal01 / "metadata.json").write_text(
                json.dumps({"checkpoints": [{"checkpoint": 0, "step": 5}]}),
                encoding="utf-8",
            )
            (ground_truth / "labels.csv").write_text(
                "row,col,event_step,available_step,state\n"
                "0,0,5,5,0\n"
                "0,1,6,5,1\n"
                "0,2,5,6,1\n",
                encoding="utf-8",
            )
            handler = CheckpointHandler(DatasetLoader(root))
            prediction = np.zeros((64, 64), dtype=int)

            result = handler.evaluate_at_checkpoint(
                cal01, 0, prediction, dataset_type="CAL01"
            )

            self.assertTrue(result["evaluated"])
            self.assertEqual(result["evaluated_cells"], 1)
            self.assertEqual(result["metrics"]["accuracy"], 1.0)
            with self.assertRaises(DatasetLoadError):
                handler.evaluate_at_checkpoint(
                    cal01, 0, prediction, dataset_type="BLIND01"
                )

    def test_blind_checkpoint_api_filters_unavailable_records_and_persists(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            blind = root / "BLIND01"
            checkpoint = blind / "checkpoint_0"
            (checkpoint / "fire_grid").mkdir(parents=True)
            (blind / "observations").mkdir()
            (blind / "ground_truth").mkdir()
            (blind / "ground_truth" / "labels.csv").write_text(
                "row,col,step,available_step,state\n0,0,5,5,1\n",
                encoding="utf-8",
            )
            (blind / "metadata.json").write_text(
                json.dumps({"checkpoints": [{"checkpoint": 0, "step": 5}]}),
                encoding="utf-8",
            )
            (checkpoint / "fire_grid" / "fire.csv").write_text(
                "row,col,step,available_step,state\n0,0,5,5,1\n",
                encoding="utf-8",
            )
            (blind / "observations" / "observations.csv").write_text(
                "sensor_id,row,col,event_step,available_step,value\n"
                "s1,1,1,4,5,seen\n"
                "s2,1,2,4,6,late\n"
                "s3,1,3,6,4,future\n"
                "s4,1,4,3,,unknown\n",
                encoding="utf-8",
            )

            import backend.api.datasets as dataset_api

            previous = (
                dataset_api.settings.fireline_dataset_dir,
                dataset_api.loader,
                dataset_api.checkpoint_handler,
                dataset_api.dataset_manager,
            )
            engine = create_engine(
                "sqlite://",
                connect_args={"check_same_thread": False},
                poolclass=StaticPool,
            )
            Base.metadata.create_all(engine)
            session_factory = sessionmaker(bind=engine, autoflush=False)

            def override_db():
                with session_factory() as session:
                    yield session

            app = FastAPI()
            app.include_router(dataset_api.router)
            app.dependency_overrides[get_db] = override_db
            dataset_api.settings.fireline_dataset_dir = root
            dataset_api.loader = DatasetLoader(root)
            dataset_api.checkpoint_handler = CheckpointHandler(dataset_api.loader)
            dataset_api.dataset_manager = DatasetManager(
                dataset_api.loader, dataset_api.checkpoint_handler
            )
            try:
                with TestClient(app) as client:
                    response = client.get(
                        "/api/datasets/BLIND01/checkpoint/0/observations"
                    )
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(
                        [item["value"] for item in response.json()["items"]],
                        ["seen"],
                    )
                    self.assertEqual(response.json()["checkpoint_step"], 5)
                    fire_response = client.get(
                        "/api/datasets/BLIND01/fire-state?checkpoint_num=0"
                    )
                    self.assertEqual(fire_response.status_code, 200)
                    self.assertEqual(len(fire_response.json()["items"]), 1)
                    metadata_response = client.get("/api/datasets/BLIND01/metadata")
                    self.assertEqual(
                        metadata_response.json()["inventory"]["ground_truth"], []
                    )
                    self.assertEqual(
                        client.get("/api/datasets/BLIND01/observations").status_code,
                        422,
                    )
                    self.assertEqual(
                        client.get(
                            "/api/datasets/BLIND01/statistics"
                        ).status_code,
                        422,
                    )
                    self.assertEqual(
                        client.get(
                            "/api/datasets/BLIND01/features/spatial?step=5"
                        ).status_code,
                        422,
                    )
                    quality_response = client.get(
                        "/api/datasets/BLIND01/quality?checkpoint_num=0"
                    )
                    self.assertEqual(quality_response.status_code, 200)
                    self.assertEqual(quality_response.json()["record_count"], 1)
                    coverage_response = client.get(
                        "/api/datasets/BLIND01/coverage?checkpoint_num=0"
                    )
                    self.assertEqual(coverage_response.status_code, 200)
                    self.assertEqual(coverage_response.json()["covered_cells"], 1)
                    blind_import = client.post(
                        "/api/datasets/BLIND01/preprocess?checkpoint_num=0"
                    )
                    self.assertEqual(blind_import.status_code, 200, blind_import.text)
                    self.assertEqual(
                        blind_import.json()["persisted_records"]["observations"], 1
                    )
                    self.assertEqual(
                        blind_import.json()["persisted_records"]["ground_truth"],
                        "withheld",
                    )
                    self.assertEqual(
                        client.post(
                            "/api/datasets/BLIND01/export?resource=ground_truth&format=json"
                        ).status_code,
                        404,
                    )
                    self.assertEqual(
                        client.post(
                            "/api/datasets/BLIND01/export?resource=observations&format=json"
                        ).status_code,
                        422,
                    )
                    exported = client.post(
                        "/api/datasets/BLIND01/export?resource=observations&format=json&checkpoint_num=0"
                    )
                    self.assertEqual(exported.status_code, 200, exported.text)
                    self.assertEqual([item["value"] for item in exported.json()], ["seen"])
                    cal01 = root / "CAL01"
                    (cal01 / "observations").mkdir(parents=True)
                    (cal01 / "ground_truth").mkdir()
                    (cal01 / "metadata.json").write_text(
                        json.dumps(
                            {
                                "required_observation_fields": ["temperature_c"],
                                "checkpoints": [{"checkpoint": 0, "step": 1}],
                            }
                        ),
                        encoding="utf-8",
                    )
                    (cal01 / "observations" / "observations.csv").write_text(
                        "sensor_id,sensor_type,row,col,event_step,available_step,temperature_c\n"
                        "s1,temperature,1,2,1,1,20\n",
                        encoding="utf-8",
                    )
                    (cal01 / "ground_truth" / "labels.csv").write_text(
                        "row,col,step,available_step,state\n1,2,1,1,1\n",
                        encoding="utf-8",
                    )
                    imported = client.post("/api/datasets/CAL01/preprocess")
                    self.assertEqual(imported.status_code, 200, imported.text)
                    self.assertEqual(imported.json()["persisted_records"]["observations"], 1)
                    self.assertEqual(imported.json()["persisted_records"]["ground_truth"], 1)
                with session_factory() as session:
                    from backend.data_pipeline.models import GroundTruth, Observation

                    self.assertEqual(session.query(Observation).count(), 2)
                    self.assertEqual(session.query(GroundTruth).count(), 1)
            finally:
                (
                    dataset_api.settings.fireline_dataset_dir,
                    dataset_api.loader,
                    dataset_api.checkpoint_handler,
                    dataset_api.dataset_manager,
                ) = previous
                engine.dispose()


if __name__ == "__main__":
    unittest.main()
