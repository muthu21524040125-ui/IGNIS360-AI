"""Temporary clustering of unlabelled acoustic feature vectors."""

from __future__ import annotations

import math
from typing import Any, Iterable


class AcousticNoveltyDetector:
    """Group similar feature vectors without claiming a species identity."""

    def __init__(self, similarity_threshold: float = 0.9) -> None:
        if not 0 < similarity_threshold <= 1:
            raise ValueError("similarity_threshold must be greater than 0 and at most 1.")
        self.similarity_threshold = similarity_threshold
        self._centroids: list[tuple[str, list[float], int]] = []

    @staticmethod
    def _similarity(first: list[float], second: list[float]) -> float:
        if len(first) != len(second) or not first:
            return 0.0
        dot = sum(left * right for left, right in zip(first, second))
        first_norm = math.sqrt(sum(value * value for value in first))
        second_norm = math.sqrt(sum(value * value for value in second))
        if first_norm == 0 or second_norm == 0:
            return 0.0
        return dot / (first_norm * second_norm)

    def assign_call_id(self, features: Iterable[float]) -> dict[str, Any]:
        vector = [float(value) for value in features]
        if not vector or any(not math.isfinite(value) for value in vector):
            raise ValueError("Acoustic features must be finite numeric values.")
        best_index = None
        best_score = -1.0
        for index, (_, centroid, _) in enumerate(self._centroids):
            score = self._similarity(vector, centroid)
            if score > best_score:
                best_index, best_score = index, score
        if best_index is not None and best_score >= self.similarity_threshold:
            call_id, centroid, count = self._centroids[best_index]
            self._centroids[best_index] = (
                call_id,
                [
                    float(left + (right - left) / (count + 1))
                    for left, right in zip(centroid, vector)
                ],
                count + 1,
            )
            return {
                "call_id": call_id,
                "similarity": best_score,
                "observations_count": count + 1,
                "novelty_status": "cluster_match",
            }
        call_id = f"CALL_{len(self._centroids) + 1:03d}"
        self._centroids.append((call_id, vector, 1))
        return {
            "call_id": call_id,
            "similarity": max(0.0, best_score),
            "observations_count": 1,
            "novelty_status": "unclassified_cluster",
        }

    def cluster(self, events: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
        grouped: dict[str, list[dict[str, Any]]] = {}
        for event in events:
            result = self.assign_call_id(event["features"]["mfcc"])
            grouped.setdefault(result["call_id"], []).append(
                {**event, "novelty": result}
            )
        return [
            {"call_id": call_id, "events": values, "count": len(values)}
            for call_id, values in sorted(grouped.items())
        ]
