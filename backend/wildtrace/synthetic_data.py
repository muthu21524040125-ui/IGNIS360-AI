"""Deterministic demo records; all returned records are marked synthetic."""

from __future__ import annotations

import math
import random
from datetime import datetime, timedelta, timezone
from typing import Any


DEMO_SPECIES = (
    "deer",
    "black_bear",
    "elk",
    "raptor",
    "ground_bird",
    "snake",
    "frog",
)

HABITAT_PREFERENCES = {
    "deer": {"forest": 0.85, "grassland": 0.7, "wetland": 0.45},
    "black_bear": {"forest": 0.95, "grassland": 0.25, "wetland": 0.5},
    "elk": {"forest": 0.7, "grassland": 0.9, "wetland": 0.3},
    "raptor": {"forest": 0.55, "grassland": 0.8, "wetland": 0.45},
    "ground_bird": {"forest": 0.75, "grassland": 0.65, "wetland": 0.7},
    "snake": {"forest": 0.45, "grassland": 0.6, "wetland": 0.65},
    "frog": {"forest": 0.4, "grassland": 0.25, "wetland": 0.95},
}


def generate_observations(
    count: int = 40,
    seed: int = 41,
    fire_x: float = 50.0,
    fire_y: float = 50.0,
    fire_radius: float = 20.0,
    vegetation_type: str = "forest",
    timestamp: datetime | None = None,
) -> list[dict[str, Any]]:
    """Create labelled demo data reflecting scenario inputs, not field biology."""
    if count < 0 or fire_radius < 0:
        raise ValueError("count and fire_radius must not be negative.")
    if vegetation_type not in {"forest", "grassland", "wetland"}:
        raise ValueError("vegetation_type must be forest, grassland, or wetland.")
    rng = random.Random(seed)
    base_time = timestamp or datetime.now(timezone.utc)
    observations = []

    for _ in range(count):
        species = rng.choice(DEMO_SPECIES)
        preference = HABITAT_PREFERENCES[species][vegetation_type]
        angle = rng.random() * math.tau
        fleeing_distance = fire_radius + rng.expovariate(1 / max(1.0, fire_radius))
        x = min(100.0, max(0.0, fire_x + math.cos(angle) * fleeing_distance))
        y = min(100.0, max(0.0, fire_y + math.sin(angle) * fleeing_distance))
        hour = rng.randrange(24)
        nocturnal = species in {"black_bear", "snake", "frog"}
        time_fit = 0.8 if (hour < 6 or hour >= 19) == nocturnal else 0.65
        confidence = min(
            0.99,
            max(0.2, rng.betavariate(8, 3) * preference * time_fit + 0.2),
        )
        observations.append(
            {
                "timestamp": base_time - timedelta(minutes=rng.randrange(0, 180)),
                "x": x,
                "y": y,
                "species": species,
                "confidence": confidence,
                "behavior": "simulated_displacement" if fleeing_distance > fire_radius else "simulated",
                "source": "synthetic_demo",
                "is_synthetic": True,
            }
        )
    return sorted(observations, key=lambda item: item["timestamp"])


def generate_acoustic_events(
    count: int = 20,
    seed: int = 73,
    center_x: float = 50.0,
    center_y: float = 50.0,
    timestamp: datetime | None = None,
) -> list[dict[str, Any]]:
    """Create explicitly synthetic event metadata without fabricated audio calls."""
    if count < 0:
        raise ValueError("count must not be negative.")
    rng = random.Random(seed)
    base_time = timestamp or datetime.now(timezone.utc)
    return [
        {
            "timestamp": base_time - timedelta(minutes=rng.randrange(0, 180)),
            "x": center_x + rng.gauss(0, 20),
            "y": center_y + rng.gauss(0, 20),
            "species_call": None,
            "confidence": None,
            "event_type": "unclassified_synthetic_sound_event",
            "source": "synthetic_demo",
            "is_synthetic": True,
        }
        for _ in range(count)
    ]
