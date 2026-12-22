"""Synthetic feature-only fixtures for testing novelty pipelines."""

from __future__ import annotations

import random
from typing import Any


def generate_feature_examples(seed: int = 121, count: int = 24) -> list[dict[str, Any]]:
    """Create anonymous numerical vectors; no species labels or behavior claims."""
    if count < 0 or count > 1000:
        raise ValueError("count must be between 0 and 1000.")
    rng = random.Random(seed)
    return [
        {
            "features": [rng.gauss(0, 1) for _ in range(13)],
            "synthetic": True,
            "label": None,
        }
        for _ in range(count)
    ]
