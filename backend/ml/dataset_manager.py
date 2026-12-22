"""Validate local CSV datasets and prepare deterministic record splits."""

from __future__ import annotations

import csv
import io
from collections import Counter
from pathlib import Path
from typing import Any


class DatasetValidationError(ValueError):
    """Raised when an uploaded dataset is malformed or unsupported."""


def parse_csv(content: bytes, max_rows: int = 100_000) -> tuple[list[dict[str, str]], list[str]]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise DatasetValidationError("CSV datasets must use UTF-8 encoding.") from error
    reader = csv.DictReader(io.StringIO(text))
    columns = reader.fieldnames or []
    if not columns or any(not name for name in columns):
        raise DatasetValidationError("A CSV header with named columns is required.")
    if len(columns) > 2000:
        raise DatasetValidationError("CSV datasets cannot exceed 2000 columns.")
    if len(set(columns)) != len(columns):
        raise DatasetValidationError("CSV column names must be unique.")
    rows = []
    for row_number, row in enumerate(reader, start=2):
        if row_number > max_rows + 1:
            raise DatasetValidationError(f"Dataset cannot exceed {max_rows} rows.")
        if None in row or any(value is None for value in row.values()):
            raise DatasetValidationError(f"CSV row {row_number} has an inconsistent number of columns.")
        if not any((value or "").strip() for value in row.values()):
            continue
        rows.append({key: value.strip() for key, value in row.items()})
    if not rows:
        raise DatasetValidationError("The dataset has a header but no data rows.")
    return rows, columns


def load_records(path: Path) -> tuple[list[dict[str, str]], list[str]]:
    if path.suffix.lower() != ".csv":
        raise DatasetValidationError(
            "Training requires a labeled CSV of feature columns and a target column."
        )
    try:
        content = path.read_bytes()
    except OSError as error:
        raise DatasetValidationError("The stored dataset file is unavailable.") from error
    return parse_csv(content)


def preview(rows: list[dict[str, str]], columns: list[str], limit: int = 20) -> dict[str, Any]:
    summaries = {}
    for column in columns:
        values = [row[column] for row in rows]
        try:
            for value in values:
                float(value)
        except ValueError:
            counts = Counter(values)
            if len(counts) <= 1000:
                summaries[column] = dict(counts.most_common(50))
    return {
        "columns": columns,
        "row_count": len(rows),
        "preview": rows[: max(1, min(limit, 100))],
        "categorical_value_counts": summaries,
    }


def deterministic_split(row_count: int, test_fraction: float, seed: int) -> dict[str, Any]:
    if row_count < 2:
        raise DatasetValidationError("At least two rows are required for a train/test split.")
    if not 0.1 <= test_fraction <= 0.5:
        raise DatasetValidationError("Test fraction must be between 0.1 and 0.5.")
    import random

    indexes = list(range(row_count))
    random.Random(seed).shuffle(indexes)
    test_count = max(1, min(row_count - 1, round(row_count * test_fraction)))
    return {
        "train_indices": sorted(indexes[test_count:]),
        "test_indices": sorted(indexes[:test_count]),
        "seed": seed,
    }
