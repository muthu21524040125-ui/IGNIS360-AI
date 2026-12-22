"""Unsupervised novelty scoring with Isolation Forest and One-Class SVM."""

from __future__ import annotations

import math
from typing import Any, Sequence


class NoveltyModelUnavailable(RuntimeError):
    """Raised when optional unsupervised-learning dependencies are missing."""


class NoveltyDetector:
    """Combine Isolation Forest and One-Class SVM scores for novelty review."""

    def __init__(
        self,
        unknown_threshold: float = 0.65,
        contamination: float = 0.05,
        cluster_radius: float = 1.0,
    ) -> None:
        if not 0 < unknown_threshold < 1:
            raise ValueError("unknown_threshold must be between 0 and 1.")
        if not 0 < contamination <= 0.5:
            raise ValueError("contamination must be greater than 0 and at most 0.5.")
        if cluster_radius <= 0:
            raise ValueError("cluster_radius must be positive.")
        self.unknown_threshold = unknown_threshold
        self.contamination = contamination
        self.cluster_radius = cluster_radius
        self._isolation_forest: Any = None
        self._one_class_svm: Any = None
        self._numpy: Any = None
        self._known_min = 0.0
        self._known_max = 1.0
        self._feature_count = 0
        self._temporary_centroids: list[tuple[str, list[float]]] = []

    @staticmethod
    def _validate_features(features: Sequence[Sequence[float]]) -> list[list[float]]:
        rows = [list(row) for row in features]
        if len(rows) < 8:
            raise ValueError("At least eight known feature vectors are required.")
        width = len(rows[0])
        if width == 0 or any(len(row) != width for row in rows):
            raise ValueError("Feature vectors must be non-empty and have equal length.")
        if any(
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            for row in rows
            for value in row
        ):
            raise ValueError("Feature vectors must contain finite numeric values.")
        return rows

    def fit(self, known_features: Sequence[Sequence[float]]) -> None:
        rows = self._validate_features(known_features)
        try:
            import numpy as np
            from sklearn.ensemble import IsolationForest
            from sklearn.svm import OneClassSVM
        except ImportError as error:
            raise NoveltyModelUnavailable(
                "Install NumPy and scikit-learn to fit novelty detectors."
            ) from error

        matrix = np.asarray(rows, dtype=float)
        forest = IsolationForest(
            n_estimators=100,
            contamination=self.contamination,
            random_state=0,
        )
        svm = OneClassSVM(nu=self.contamination, kernel="rbf", gamma="scale")
        forest.fit(matrix)
        svm.fit(matrix)
        training_scores = -forest.score_samples(matrix)
        self._known_min = float(training_scores.min())
        self._known_max = float(training_scores.max())
        self._feature_count = matrix.shape[1]
        self._isolation_forest = forest
        self._one_class_svm = svm
        self._numpy = np

    def assign_temporary_id(self, features: Sequence[float]) -> str:
        vector = [float(value) for value in features]
        for temporary_id, centroid in self._temporary_centroids:
            if self._distance(vector, centroid) <= self.cluster_radius:
                return temporary_id
        temporary_id = f"UNK_{len(self._temporary_centroids) + 1:03d}"
        self._temporary_centroids.append((temporary_id, vector))
        return temporary_id

    @staticmethod
    def _distance(first: Sequence[float], second: Sequence[float]) -> float:
        if len(first) != len(second):
            return math.inf
        return math.sqrt(sum((left - right) ** 2 for left, right in zip(first, second)))

    def classify(self, features: Sequence[float]) -> dict[str, Any]:
        if self._isolation_forest is None or self._one_class_svm is None:
            raise RuntimeError("Fit the novelty detector on known examples before classification.")
        vector = [float(value) for value in features]
        if len(vector) != self._feature_count or any(
            not math.isfinite(value) for value in vector
        ):
            raise ValueError("The feature vector must match the trained width and contain finite values.")
        matrix = self._numpy.asarray([vector], dtype=float)
        forest_score = float(-self._isolation_forest.score_samples(matrix)[0])
        score_range = max(1e-9, self._known_max - self._known_min)
        forest_novelty = max(0.0, min(1.0, (forest_score - self._known_min) / score_range))
        svm_margin = float(self._one_class_svm.decision_function(matrix)[0])
        svm_novelty = 1.0 / (1.0 + math.exp(max(-60.0, min(60.0, svm_margin * 5))))
        confidence = (forest_novelty + svm_novelty) / 2
        is_unknown = (
            self._one_class_svm.predict(matrix)[0] < 0
            or confidence >= self.unknown_threshold
        )
        return {
            "is_unknown": bool(is_unknown),
            "unknown_confidence": confidence,
            "isolation_forest_score": forest_score,
            "one_class_svm_margin": svm_margin,
            "temporary_id": self.assign_temporary_id(vector) if is_unknown else None,
            "uncertainty_note": "Novelty score is not a taxonomic probability.",
        }

    def cluster_unknowns(
        self, observations: Sequence[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        clusters: dict[str, list[dict[str, Any]]] = {}
        for observation in observations:
            temporary_id = self.assign_temporary_id(observation["features"])
            clusters.setdefault(temporary_id, []).append(observation)
        return [
            {"temporary_id": key, "observations": values, "count": len(values)}
            for key, values in sorted(clusters.items())
        ]

    @staticmethod
    def extract_image_embedding(image_bytes: bytes, embedder: Any = None) -> list[float]:
        """Use a supplied pretrained CNN embedder; never substitute invented features."""
        if embedder is None:
            raise NoveltyModelUnavailable(
                "A configured pretrained CNN embedding model is required for image novelty."
            )
        embedding = embedder(image_bytes)
        vector = [float(value) for value in embedding]
        if not vector or any(not math.isfinite(value) for value in vector):
            raise ValueError("The image embedder returned an invalid feature vector.")
        return vector
