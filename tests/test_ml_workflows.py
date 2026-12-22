"""Dataset, evaluation, and resource-planning workflow tests."""

from __future__ import annotations

import unittest
import tempfile
from pathlib import Path

from backend.ml.dataset_manager import (
    DatasetValidationError,
    deterministic_split,
    parse_csv,
)
from backend.ml.evaluation import binary_curves, classification_metrics
from backend.ml.resource_optimizer import greedy_resource_plan, train_q_policy
from backend.ml.model_trainer import train_classifier


class DatasetWorkflowTests(unittest.TestCase):
    def test_csv_parser_returns_named_records_and_columns(self) -> None:
        rows, columns = parse_csv(b"species,temp\nowl,10\nfox,12\n")

        self.assertEqual(columns, ["species", "temp"])
        self.assertEqual(rows[1], {"species": "fox", "temp": "12"})

    def test_csv_parser_rejects_malformed_rows_and_empty_data(self) -> None:
        with self.assertRaises(DatasetValidationError):
            parse_csv(b"a,b\n1,2,3\n")
        with self.assertRaises(DatasetValidationError):
            parse_csv(b"a,b\n")

    def test_split_is_deterministic_and_keeps_each_row_once(self) -> None:
        first = deterministic_split(23, 0.2, 42)
        second = deterministic_split(23, 0.2, 42)

        self.assertEqual(first, second)
        self.assertEqual(len(first["test_indices"]), 5)
        self.assertEqual(sorted(first["train_indices"] + first["test_indices"]), list(range(23)))

    def test_metrics_include_confusion_matrix_and_accuracy_uncertainty(self) -> None:
        metrics = classification_metrics(["fox", "owl", "fox", "owl"], ["fox", "fox", "fox", "owl"])

        self.assertEqual(metrics["accuracy"], 0.75)
        self.assertEqual(metrics["confusion_matrix"]["owl"]["fox"], 1)
        self.assertEqual(len(metrics["accuracy_95_percent_interval"]), 2)

    def test_binary_curves_require_two_classes_and_report_auc(self) -> None:
        curves = binary_curves([0, 0, 1, 1], [0.1, 0.4, 0.35, 0.8], "present")

        self.assertAlmostEqual(curves["roc_auc"], 0.75)
        self.assertEqual(curves["positive_class"], "present")
        with self.assertRaises(ValueError):
            binary_curves([1, 1], [0.5, 0.6], "present")

    def test_greedy_plan_never_allocates_more_than_available(self) -> None:
        result = greedy_resource_plan(
            [
                {"task_id": "low", "priority": 1, "required_units": 5},
                {"task_id": "high", "priority": 10, "required_units": 8},
            ],
            6,
        )

        self.assertEqual(result["allocations"][0]["task_id"], "high")
        self.assertEqual(sum(item["allocated_units"] for item in result["allocations"]), 6)

    def test_q_policy_is_seeded_and_rejects_nonfinite_rewards(self) -> None:
        data = [("low", "allocate", 1.0, "done")]
        first = train_q_policy(data, ["allocate", "hold"], episodes=5, seed=7)
        second = train_q_policy(data, ["allocate", "hold"], episodes=5, seed=7)

        self.assertEqual(first, second)
        with self.assertRaises(ValueError):
            train_q_policy([("low", "allocate", float("nan"), "done")], ["allocate"])

    def test_classifier_trains_and_persists_a_local_artifact(self) -> None:
        rows = [
            {"species": "owl" if index % 2 else "fox", "size": str(index % 2), "weight": str(index)}
            for index in range(40)
        ]
        with tempfile.TemporaryDirectory() as directory:
            artifact_path = Path(directory) / "model.pkl"
            metrics = train_classifier(rows, "species", "random_forest", artifact_path, seed=9)

            self.assertTrue(artifact_path.is_file())
            self.assertEqual(metrics["sample_count"], 10)
            self.assertIn("accuracy_95_percent_interval", metrics)
            self.assertIn("roc_curve", metrics)


if __name__ == "__main__":
    unittest.main()
