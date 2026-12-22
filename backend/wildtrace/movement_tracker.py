"""Position-based movement estimates and candidate corridor helpers."""

from __future__ import annotations

import math
from datetime import timezone
from typing import Any, Iterable


class MovementTracker:
    """Estimate tracks with nearest-neighbor association and linear extrapolation.

    Coordinates use caller-provided map units. Speed thresholds are configurable
    and do not diagnose distress; rapid movement is only a review candidate.
    """

    def __init__(self, association_radius: float = 25.0) -> None:
        if association_radius <= 0:
            raise ValueError("association_radius must be positive.")
        self.association_radius = association_radius

    @staticmethod
    def _distance(first: dict[str, Any], second: dict[str, Any]) -> float:
        return math.hypot(float(second["x"]) - float(first["x"]), float(second["y"]) - float(first["y"]))

    def build_tracks(
        self,
        observations: Iterable[dict[str, Any]],
        rapid_movement_threshold: float = 8.0,
    ) -> list[dict[str, Any]]:
        ordered = sorted(
            (
                {
                    **item,
                    "timestamp": (
                        item["timestamp"].replace(tzinfo=timezone.utc)
                        if item["timestamp"].tzinfo is None
                        else item["timestamp"]
                    ),
                }
                for item in observations
            ),
            key=lambda item: (item["timestamp"], item.get("id", 0)),
        )
        tracks: list[dict[str, Any]] = []

        for observation in ordered:
            candidates = [
                track
                for track in tracks
                if track["species"] == observation["species"]
                and track["is_synthetic"] == bool(observation.get("is_synthetic", False))
                and track["positions"][-1]["timestamp"] < observation["timestamp"]
                and self._distance(track["positions"][-1], observation)
                <= self.association_radius
            ]
            if candidates:
                track = min(
                    candidates,
                    key=lambda item: self._distance(item["positions"][-1], observation),
                )
            else:
                track = {
                    "track_id": f"track-{observation.get('id', len(tracks) + 1)}",
                    "species": observation["species"],
                    "is_synthetic": bool(observation.get("is_synthetic", False)),
                    "positions": [],
                }
                tracks.append(track)
            track["positions"].append(
                {
                    "id": observation.get("id"),
                    "is_synthetic": observation.get("is_synthetic", False),
                    "x": float(observation["x"]),
                    "y": float(observation["y"]),
                    "timestamp": observation["timestamp"],
                }
            )

        for track in tracks:
            positions = track["positions"]
            velocity = self._velocity(positions[-2], positions[-1]) if len(positions) > 1 else None
            track.update(
                {
                    "start_time": positions[0]["timestamp"],
                    "end_time": positions[-1]["timestamp"],
                    "movement_vector": velocity,
                    "predicted_next_position": self._predict_next(positions),
                    "behavior_candidate": (
                        "rapid_movement_review"
                        if velocity and velocity["speed"] >= rapid_movement_threshold
                        else "unclassified"
                    ),
                }
            )
        return tracks

    @staticmethod
    def _velocity(first: dict[str, Any], second: dict[str, Any]) -> dict[str, float] | None:
        first_time = first["timestamp"]
        second_time = second["timestamp"]
        elapsed = (second_time - first_time).total_seconds()
        if elapsed <= 0:
            return None
        dx = second["x"] - first["x"]
        dy = second["y"] - first["y"]
        return {
            "x": dx / elapsed,
            "y": dy / elapsed,
            "speed": math.hypot(dx, dy) / elapsed,
            "direction_degrees": math.degrees(math.atan2(dy, dx)) % 360,
        }

    def _predict_next(self, positions: list[dict[str, Any]]) -> dict[str, float] | None:
        if len(positions) < 2:
            return None
        first, last = positions[-2], positions[-1]
        velocity = self._velocity(first, last)
        if velocity is None:
            return None
        interval = (last["timestamp"] - first["timestamp"]).total_seconds()
        return {
            "x": last["x"] + velocity["x"] * interval,
            "y": last["y"] + velocity["y"] * interval,
        }

    @staticmethod
    def herd_groups(
        observations: Iterable[dict[str, Any]], group_radius: float = 30.0
    ) -> list[list[int]]:
        remaining = list(observations)
        groups: list[list[int]] = []
        while remaining:
            seed = remaining.pop(0)
            group = [seed]
            frontier = [seed]
            while frontier:
                current = frontier.pop()
                joined = [
                    item
                    for item in remaining
                    if item["species"] == seed["species"]
                    and math.hypot(item["x"] - current["x"], item["y"] - current["y"])
                    <= group_radius
                ]
                for item in joined:
                    remaining.remove(item)
                    group.append(item)
                    frontier.append(item)
            if len(group) > 1:
                groups.append([int(item["id"]) for item in group if item.get("id") is not None])
        return groups
