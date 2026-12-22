"""Transfer-learning adapter that requires supplied, reviewed embeddings."""

from __future__ import annotations

from typing import Any, Sequence


class SpeciesClassifier:
    """Train a small classifier on frozen pretrained embeddings."""

    def fit(
        self,
        embeddings: Sequence[Sequence[float]],
        labels: Sequence[str],
    ) -> dict[str, Any]:
        if len(embeddings) != len(labels) or len(embeddings) < 8:
            raise ValueError("Provide at least eight embeddings with matching species labels.")
        try:
            from sklearn.linear_model import LogisticRegression
            from sklearn.calibration import CalibratedClassifierCV
            from sklearn.preprocessing import StandardScaler
            from sklearn.pipeline import make_pipeline
        except ImportError as error:
            raise RuntimeError("Install scikit-learn to train the embedding classifier.") from error
        classifier = make_pipeline(
            StandardScaler(),
            CalibratedClassifierCV(
                LogisticRegression(class_weight="balanced", max_iter=1000),
                cv=3,
            ),
        )
        classifier.fit(embeddings, labels)
        return {
            "model": classifier,
            "classes": list(classifier.classes_),
            "feature_count": len(embeddings[0]),
            "note": "Requires validated pretrained image embeddings; not an end-to-end CNN.",
        }
