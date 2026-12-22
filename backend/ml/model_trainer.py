"""Optional scikit-learn training implementation for labeled feature tables."""

from __future__ import annotations

import math
import math
import pickle
from pathlib import Path
from typing import Any

from backend.ml.dataset_manager import DatasetValidationError
from backend.ml.evaluation import binary_curves, classification_metrics


class TrainingDependencyUnavailable(RuntimeError):
    """Raised when optional ML packages are missing."""


def _numeric_or_category(value: str) -> float | str:
    try:
        number = float(value)
    except ValueError:
        return value
    if not math.isfinite(number):
        raise DatasetValidationError("Feature values must be finite numbers or categories.")
    return number


def transform_features(
    rows: list[dict[str, str]], target_column: str
) -> list[dict[str, float | str]]:
    return [
        {
            key: _numeric_or_category(value)
            for key, value in row.items()
            if key != target_column
        }
        for row in rows
    ]


def train_classifier(
    rows: list[dict[str, str]],
    target_column: str,
    algorithm: str,
    model_path: Path,
    seed: int = 42,
) -> dict[str, Any]:
    try:
        from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
        from sklearn.feature_extraction import DictVectorizer
        from sklearn.metrics import accuracy_score
        from sklearn.model_selection import train_test_split
        from sklearn.preprocessing import LabelEncoder
    except ImportError as error:
        raise TrainingDependencyUnavailable(
            "Install the configured NumPy and scikit-learn dependencies before training."
        ) from error

    if not rows or target_column not in rows[0]:
        raise DatasetValidationError("Select an existing target column.")
    if len(rows) < 10:
        raise DatasetValidationError("At least ten labeled rows are required for training.")
    if len(rows) > 50_000:
        raise DatasetValidationError("Training is limited to 50,000 rows per run.")
    labels = [str(row[target_column]).strip() for row in rows]
    if any(not label for label in labels) or len(set(labels)) < 2:
        raise DatasetValidationError("The target column must contain at least two non-empty classes.")
    features = transform_features(rows, target_column)
    if not features[0]:
        raise DatasetValidationError("At least one feature column is required.")
    vectorizer = DictVectorizer(sparse=True)
    matrix = vectorizer.fit_transform(features)
    if matrix.shape[1] > 10_000:
        raise DatasetValidationError("The expanded feature table exceeds 10,000 columns.")
    if algorithm == "gradient_boosting":
        if matrix.shape[1] > 2_000:
            raise DatasetValidationError(
                "Gradient boosting is limited to 2,000 expanded features."
            )
        matrix = matrix.toarray()
    label_encoder = LabelEncoder()
    encoded_labels = label_encoder.fit_transform(labels)
    classes = set(encoded_labels)
    class_counts = [sum(value == item for value in encoded_labels) for item in classes]
    minimum_class_count = min(class_counts)
    test_count = math.ceil(len(rows) * 0.25)
    if minimum_class_count < 2:
        raise DatasetValidationError(
            "Each target class needs at least two rows for a stratified holdout."
        )
    if test_count < len(classes) or len(rows) - test_count < len(classes):
        raise DatasetValidationError(
            "Not enough rows to place every target class in both train and test splits."
        )
    train_x, test_x, train_y, test_y = train_test_split(
        matrix,
        encoded_labels,
        test_size=0.25,
        random_state=seed,
        stratify=encoded_labels,
    )
    if algorithm == "random_forest":
        model = RandomForestClassifier(
            n_estimators=200, class_weight="balanced", random_state=seed
        )
    elif algorithm == "gradient_boosting":
        model = GradientBoostingClassifier(random_state=seed)
    elif algorithm == "xgboost":
        try:
            from xgboost import XGBClassifier
        except ImportError as error:
            raise TrainingDependencyUnavailable(
                "Install XGBoost to use the selected training algorithm."
            ) from error
        model = XGBClassifier(
            n_estimators=200,
            max_depth=4,
            learning_rate=0.05,
            objective="multi:softprob" if len(set(encoded_labels)) > 2 else "binary:logistic",
            eval_metric="mlogloss",
            random_state=seed,
            n_jobs=1,
        )
    else:
        raise DatasetValidationError("Choose random_forest, gradient_boosting, or xgboost.")

    model.fit(train_x, train_y)
    predicted_labels = label_encoder.inverse_transform(model.predict(test_x).astype(int))
    actual_labels = label_encoder.inverse_transform(test_y.astype(int))
    metrics = classification_metrics(
        [str(value) for value in actual_labels],
        [str(value) for value in predicted_labels],
    )
    metrics["train_sample_count"] = int(train_x.shape[0])
    metrics["test_sample_count"] = int(test_x.shape[0])
    metrics["seed"] = seed
    metrics["algorithm"] = algorithm
    metrics["feature_count"] = int(matrix.shape[1])
    metrics["feature_names"] = vectorizer.get_feature_names_out().tolist()
    metrics["estimator_accuracy"] = float(accuracy_score(test_y, model.predict(test_x)))
    if len(label_encoder.classes_) == 2 and len(set(test_y)) == 2:
        probabilities = model.predict_proba(test_x)[:, 1]
        metrics.update(
            binary_curves(
                [int(value) for value in test_y],
                [float(value) for value in probabilities],
                str(label_encoder.classes_[1]),
            )
        )
    model_path.parent.mkdir(parents=True, exist_ok=True)
    with model_path.open("wb") as file:
        pickle.dump(
            {"vectorizer": vectorizer, "model": model, "label_encoder": label_encoder},
            file,
            protocol=pickle.HIGHEST_PROTOCOL,
        )
    return metrics
