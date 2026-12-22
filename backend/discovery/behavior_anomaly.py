"""Review-oriented movement, acoustic, co-occurrence, and temporal anomaly flags."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Iterable


class BehaviorAnomalyDetector:
    """Flag high-deviation observations for expert review; not a diagnosis."""

    def __init__(self, rapid_speed_threshold: float = 8.0) -> None:
        if rapid_speed_threshold <= 0:
            raise ValueError("rapid_speed_threshold must be positive.")
        self.rapid_speed_threshold = rapid_speed_threshold

    @staticmethod
    def _robust_z_score(value: float, values: list[float]) -> float:
        if len(values) < 3:
            return 0.0
        ordered = sorted(values)
        median = ordered[len(ordered) // 2]
        deviations = sorted(abs(item - median) for item in values)
        mad = deviations[len(deviations) // 2]
        if mad == 0:
            return 0.0
        return 0.6745 * (value - median) / mad

    def detect_movement(self, tracks: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
        records = list(tracks)
        speeds = [
            float(track.get("summary", {}).get("movement_vector", {}).get("speed", 0))
            for track in records
        ]
        anomalies = []
        for track, speed in zip(records, speeds):
            robust_score = abs(self._robust_z_score(speed, speeds))
            if speed >= self.rapid_speed_threshold or robust_score >= 3.5:
                anomalies.append(
                    {
                        "timestamp": track.get("end_time"),
                        "x": (track.get("summary", {}).get("predicted_next_position") or {}).get("x"),
                        "y": (track.get("summary", {}).get("predicted_next_position") or {}).get("y"),
                        "anomaly_type": "rapid_movement_review",
                        "severity": min(1.0, max(0.0, speed / self.rapid_speed_threshold / 2)),
                        "description": "Movement differs from configured review thresholds; verify context.",
                        "species": track.get("species"),
                        "synthetic": bool(track.get("is_synthetic", False)),
                    }
                )
        return anomalies

    def detect_acoustic(self, events: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
        records = list(events)
        rates = [
            float(event.get("features", {}).get("zero_crossing_rate", 0))
            for event in records
        ]
        anomalies = []
        for event, rate in zip(records, rates):
            robust_score = abs(self._robust_z_score(rate, rates))
            distress_score = float(event.get("distress_candidate_score", 0))
            if robust_score >= 3.5 or distress_score >= 0.8:
                anomalies.append(
                    {
                        "timestamp": event.get("timestamp"),
                        "x": event.get("x"),
                        "y": event.get("y"),
                        "anomaly_type": "acoustic_signal_review",
                        "severity": min(1.0, max(distress_score, robust_score / 6)),
                        "description": "Acoustic feature outlier; inspect the recording before interpretation.",
                        "synthetic": bool(event.get("is_synthetic", False)),
                    }
                )
        return anomalies

    @staticmethod
    def detect_unusual_cooccurrence(
        observations: Iterable[dict[str, Any]], window_seconds: float = 300
    ) -> list[dict[str, Any]]:
        records = sorted(observations, key=lambda item: item["timestamp"])
        anomalies = []
        for index, first in enumerate(records):
            nearby = [
                second
                for second in records[index + 1 :]
                if (second["timestamp"] - first["timestamp"]).total_seconds() <= window_seconds
                and first.get("species") != second.get("species")
            ]
            species_set = {first.get("species")} | {item.get("species") for item in nearby}
            if len(species_set) >= 4:
                anomalies.append(
                    {
                        "timestamp": first["timestamp"],
                        "x": first.get("x"),
                        "y": first.get("y"),
                        "anomaly_type": "species_cooccurrence_review",
                        "severity": min(1.0, (len(species_set) - 3) / 4),
                        "description": "Multiple species recorded in one time window; check sensor and context.",
                        "species": sorted(str(item) for item in species_set),
                        "synthetic": all(
                            bool(item.get("is_synthetic", False))
                            for item in [first, *nearby]
                        ),
                    }
                )
        return anomalies

    @staticmethod
    def temporal_activity_score(
        timestamp: datetime, nocturnal: bool
    ) -> dict[str, Any]:
        hour = timestamp.hour
        expected = hour < 6 or hour >= 19 if nocturnal else 6 <= hour < 19
        return {
            "expected_activity_window": bool(expected),
            "review_flag": not expected,
            "note": "Activity windows are coarse heuristics and require species-specific local evidence.",
        }
