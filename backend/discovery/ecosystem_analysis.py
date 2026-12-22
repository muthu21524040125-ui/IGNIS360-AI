"""Biodiversity and ecosystem-disruption summaries from observed records."""

from __future__ import annotations

import math
from collections import Counter
from typing import Any, Iterable


class EcosystemAnalyzer:
    """Calculate sample diversity and before/after changes without extrapolation."""

    @staticmethod
    def biodiversity_index(species_records: Iterable[str]) -> dict[str, Any]:
        counts = Counter(species_records)
        total = sum(counts.values())
        if total == 0:
            return {
                "species_richness": 0,
                "shannon_diversity": None,
                "simpson_diversity": None,
                "sample_count": 0,
            }
        proportions = [count / total for count in counts.values()]
        shannon = -sum(value * math.log(value) for value in proportions if value > 0)
        simpson = 1 - sum(value * value for value in proportions)
        return {
            "species_richness": len(counts),
            "shannon_diversity": shannon,
            "simpson_diversity": simpson,
            "sample_count": total,
        }

    def compare_periods(
        self,
        before_records: Iterable[str],
        after_records: Iterable[str],
    ) -> dict[str, Any]:
        before = self.biodiversity_index(before_records)
        after = self.biodiversity_index(after_records)
        before_count = before["sample_count"]
        after_count = after["sample_count"]
        return {
            "before": before,
            "after": after,
            "richness_change": after["species_richness"] - before["species_richness"],
            "sample_count_change_percent": (
                (after_count - before_count) / before_count * 100
                if before_count
                else None
            ),
            "habitat_loss": None,
            "recovery_timeline": None,
            "limitations": (
                "Observation counts are not population estimates. Habitat area and "
                "longitudinal recovery data are required for habitat-loss or recovery estimates."
            ),
        }
