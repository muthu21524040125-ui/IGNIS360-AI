"""Evidence-oriented classification metrics used by training and comparison."""

from __future__ import annotations

import random
from math import ceil
from typing import Any, Sequence


def classification_metrics(
    actual: Sequence[str], predicted: Sequence[str], seed: int = 42
) -> dict[str, Any]:
    if not actual or len(actual) != len(predicted):
        raise ValueError("Actual and predicted labels must have equal non-zero lengths.")
    labels = sorted(set(actual) | set(predicted))
    confusion = {label: {other: 0 for other in labels} for label in labels}
    for expected, observed in zip(actual, predicted):
        confusion[expected][observed] += 1
    correct = sum(actual[index] == predicted[index] for index in range(len(actual)))
    per_class = {}
    for label in labels:
        true_positive = confusion[label][label]
        false_positive = sum(confusion[other][label] for other in labels if other != label)
        false_negative = sum(confusion[label][other] for other in labels if other != label)
        precision = true_positive / (true_positive + false_positive) if true_positive + false_positive else 0
        recall = true_positive / (true_positive + false_negative) if true_positive + false_negative else 0
        per_class[label] = {
            "precision": precision,
            "recall": recall,
            "f1": 2 * precision * recall / (precision + recall) if precision + recall else 0,
            "support": sum(confusion[label].values()),
        }
    accuracy = correct / len(actual)
    randomizer = random.Random(seed)
    bootstrap_accuracy = []
    for _ in range(500):
        indexes = [randomizer.randrange(len(actual)) for _ in range(len(actual))]
        bootstrap_accuracy.append(
            sum(actual[index] == predicted[index] for index in indexes) / len(indexes)
        )
    bootstrap_accuracy.sort()

    def percentile(fraction: float) -> float:
        index = max(0, min(len(bootstrap_accuracy) - 1, ceil(fraction * len(bootstrap_accuracy)) - 1))
        return bootstrap_accuracy[index]

    return {
        "accuracy": accuracy,
        "precision_macro": sum(item["precision"] for item in per_class.values()) / len(labels),
        "recall_macro": sum(item["recall"] for item in per_class.values()) / len(labels),
        "f1_macro": sum(item["f1"] for item in per_class.values()) / len(labels),
        "labels": labels,
        "confusion_matrix": confusion,
        "per_class": per_class,
        "sample_count": len(actual),
        "accuracy_95_percent_interval": [
            percentile(0.025),
            percentile(0.975),
        ],
        "uncertainty_method": "percentile bootstrap over held-out rows (500 resamples, deterministic seed)",
        "limitations": "Scores describe this split only; they are not field accuracy estimates.",
    }


def binary_curves(
    actual_codes: Sequence[int], positive_probabilities: Sequence[float], positive_label: str
) -> dict[str, Any]:
    if len(actual_codes) != len(positive_probabilities) or not actual_codes:
        raise ValueError("Binary curve inputs must have equal non-zero lengths.")
    positives = sum(code == 1 for code in actual_codes)
    negatives = len(actual_codes) - positives
    if not positives or not negatives:
        raise ValueError("Binary ROC and precision-recall curves require both classes in the test split.")
    ordered = sorted(
        zip(positive_probabilities, actual_codes),
        key=lambda item: item[0],
        reverse=True,
    )
    if any(not 0 <= score <= 1 for score, _ in ordered):
        raise ValueError("Positive-class probabilities must be in [0, 1].")
    roc = [{"false_positive_rate": 0.0, "true_positive_rate": 0.0, "threshold": 1.0}]
    precision_recall = []
    true_positive = 0
    false_positive = 0
    previous_score = None
    for score, actual in ordered:
        if previous_score is not None and score != previous_score:
            roc.append({
                "false_positive_rate": false_positive / negatives,
                "true_positive_rate": true_positive / positives,
                "threshold": float(previous_score),
            })
            precision_recall.append({
                "precision": true_positive / max(1, true_positive + false_positive),
                "recall": true_positive / positives,
                "threshold": float(previous_score),
            })
        if actual == 1:
            true_positive += 1
        else:
            false_positive += 1
        previous_score = score
    roc.append({
        "false_positive_rate": 1.0,
        "true_positive_rate": 1.0,
        "threshold": float(previous_score or 0),
    })
    precision_recall.append({
        "precision": true_positive / max(1, true_positive + false_positive),
        "recall": 1.0,
        "threshold": 0.0,
    })
    area = sum(
        (roc[index]["false_positive_rate"] - roc[index - 1]["false_positive_rate"])
        * (roc[index]["true_positive_rate"] + roc[index - 1]["true_positive_rate"])
        / 2
        for index in range(1, len(roc))
    )
    return {
        "roc_auc": area,
        "roc_curve": roc,
        "precision_recall_curve": precision_recall,
        "positive_class": positive_label,
    }
