"""Focused tests for WILDTRACE audio and discovery analysis."""

from __future__ import annotations

import math
import struct
import unittest
import wave
from datetime import datetime, timezone
from io import BytesIO

from backend.discovery.acoustic_novelty import AcousticNoveltyDetector
from backend.discovery.behavior_anomaly import BehaviorAnomalyDetector
from backend.discovery.ecosystem_analysis import EcosystemAnalyzer
from backend.discovery.novelty_detector import NoveltyDetector
from backend.wildtrace.acoustic_processor import AcousticProcessor
from backend.wildtrace.movement_tracker import MovementTracker
from backend.wildtrace.species_detector import SpeciesDetector, SpeciesModelUnavailable
from backend.discovery.novelty_detector import NoveltyModelUnavailable


def make_wav() -> bytes:
    sample_rate = 8000
    output = BytesIO()
    with wave.open(output, "wb") as audio_file:
        audio_file.setnchannels(1)
        audio_file.setsampwidth(2)
        audio_file.setframerate(sample_rate)
        samples = [
            struct.pack("<h", int(12000 * math.sin(2 * math.pi * 440 * index / sample_rate)))
            for index in range(sample_rate // 3)
        ]
        audio_file.writeframes(b"".join(samples))
    return output.getvalue()


class WildtraceDiscoveryTests(unittest.TestCase):
    def test_acoustic_processor_extracts_features_without_fabricating_call_labels(self) -> None:
        result = AcousticProcessor().analyze(make_wav())

        self.assertEqual(len(result["mfcc"]), 13)
        self.assertGreater(result["frame_count"], 0)
        self.assertIsNone(result["species_call"])
        self.assertEqual(result["distress_call_status"], "unvalidated_candidate")
        self.assertIn("adaptive RMS gate", result["noise_filter"])

    def test_acoustic_novelty_groups_similar_features(self) -> None:
        detector = AcousticNoveltyDetector(similarity_threshold=0.9)
        first = detector.assign_call_id([1.0, 0.0])
        second = detector.assign_call_id([0.99, 0.01])

        self.assertEqual(first["call_id"], second["call_id"])
        self.assertEqual(second["observations_count"], 2)

    def test_movement_tracks_normalize_naive_timestamps(self) -> None:
        tracker = MovementTracker()
        tracks = tracker.build_tracks(
            [
                {"id": 1, "species": "deer", "x": 1, "y": 2, "timestamp": datetime(2026, 1, 1)},
                {"id": 2, "species": "deer", "x": 3, "y": 2, "timestamp": datetime(2026, 1, 1, 0, 0, 2)},
            ]
        )

        self.assertEqual(len(tracks), 1)
        self.assertEqual(tracks[0]["movement_vector"]["speed"], 1.0)
        self.assertEqual(tracks[0]["end_time"].tzinfo, timezone.utc)

    def test_movement_tracker_keeps_synthetic_and_observed_tracks_separate(self) -> None:
        timestamp = datetime(2026, 1, 1, tzinfo=timezone.utc)
        tracks = MovementTracker().build_tracks(
            [
                {"id": 1, "species": "deer", "x": 1, "y": 2, "timestamp": timestamp, "is_synthetic": False},
                {"id": 2, "species": "deer", "x": 2, "y": 2, "timestamp": timestamp.replace(minute=1), "is_synthetic": True},
            ]
        )

        self.assertEqual(len(tracks), 2)
        self.assertEqual({track["is_synthetic"] for track in tracks}, {True, False})

    def test_behavior_flags_are_review_candidates_and_keep_synthetic_provenance(self) -> None:
        detector = BehaviorAnomalyDetector(rapid_speed_threshold=5)
        anomaly = detector.detect_movement(
            [
                {
                    "species": "deer",
                    "end_time": datetime.now(timezone.utc),
                    "summary": {"movement_vector": {"speed": 10}, "predicted_next_position": {"x": 4, "y": 5}},
                    "is_synthetic": True,
                }
            ]
        )[0]

        self.assertEqual(anomaly["anomaly_type"], "rapid_movement_review")
        self.assertTrue(anomaly["synthetic"])

    def test_ecosystem_summary_does_not_infer_habitat_loss(self) -> None:
        summary = EcosystemAnalyzer().compare_periods(["fox", "deer"], ["fox"])

        self.assertEqual(summary["richness_change"], -1)
        self.assertIsNone(summary["habitat_loss"])
        self.assertEqual(summary["after"]["sample_count"], 1)

    def test_novelty_detector_checks_reference_count_before_optional_dependencies(self) -> None:
        with self.assertRaisesRegex(ValueError, "At least eight"):
            NoveltyDetector().fit([[0.0, 1.0]] * 7)

    def test_image_inference_and_embeddings_fail_explicitly_without_local_artifacts(self) -> None:
        detector = SpeciesDetector(
            model_path="missing-local-model.onnx",
            labels_path="missing-local-labels.json",
        )
        with self.assertRaisesRegex(SpeciesModelUnavailable, "No pretrained wildlife"):
            detector.detect(b"image bytes")
        with self.assertRaisesRegex(NoveltyModelUnavailable, "pretrained CNN"):
            NoveltyDetector.extract_image_embedding(b"image bytes")


if __name__ == "__main__":
    unittest.main()
