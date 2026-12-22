"""Optional ONNX wildlife detector adapter with explicit missing-model errors."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


class SpeciesModelUnavailable(RuntimeError):
    """Raised when an image model or its label map has not been configured."""


SPECIES_GROUPS = {
    "mammal": {
        "deer", "bear", "elk", "moose", "bison", "fox", "wolf", "cougar",
        "rabbit", "hare", "boar", "raccoon", "lynx", "otter", "badger",
    },
    "bird": {
        "eagle", "hawk", "owl", "falcon", "vulture", "raptor", "ground_bird",
        "pheasant", "grouse", "turkey", "crow", "raven",
    },
    "reptile": {"snake", "lizard", "turtle", "tortoise", "crocodile"},
    "amphibian": {"frog", "toad", "salamander", "newt"},
}


def species_group(species: str) -> str:
    normalized = species.strip().lower().replace(" ", "_")
    if normalized.endswith("_bear") or normalized in {"black_bear", "brown_bear"}:
        return "mammal"
    if normalized in {"songbird", "ground_bird"}:
        return "bird"
    for group, names in SPECIES_GROUPS.items():
        if normalized in names:
            return group
    return "unclassified"


class SpeciesDetector:
    """Run a local ONNX object detector using OpenCV's DNN inference engine.

    The ONNX model must return rows ``[x1, y1, x2, y2, confidence, class_id]``.
    Coordinates may be normalized to 0..1 or be pixels in the configured
    network input size. A pre-trained file is intentionally not bundled:
    predictions are unavailable until a compatible local model and matching
    JSON label array are supplied with WILDTRACE_MODEL_PATH and
    WILDTRACE_LABELS_PATH.
    """

    def __init__(
        self,
        model_path: str | Path | None = None,
        labels_path: str | Path | None = None,
        confidence_threshold: float = 0.35,
        input_size: int = 640,
    ) -> None:
        if not 0 <= confidence_threshold <= 1:
            raise ValueError("confidence_threshold must be between 0 and 1.")
        if input_size < 32:
            raise ValueError("input_size must be at least 32 pixels.")
        self.model_path = Path(
            model_path or os.getenv("WILDTRACE_MODEL_PATH", "")
        ) if (model_path or os.getenv("WILDTRACE_MODEL_PATH")) else None
        self.labels_path = Path(
            labels_path or os.getenv("WILDTRACE_LABELS_PATH", "")
        ) if (labels_path or os.getenv("WILDTRACE_LABELS_PATH")) else None
        self.confidence_threshold = confidence_threshold
        self.input_size = input_size
        self._network: Any = None
        self._labels: list[str] | None = None

    @property
    def ready(self) -> bool:
        return bool(
            self._network is not None
            and self._labels is not None
            and self._labels
        )

    def load_model(self) -> None:
        if not self.model_path or not self.model_path.is_file():
            raise SpeciesModelUnavailable(
                "No pretrained wildlife ONNX model is configured. "
                "Set WILDTRACE_MODEL_PATH to a compatible local model."
            )
        if not self.labels_path or not self.labels_path.is_file():
            raise SpeciesModelUnavailable(
                "No wildlife model label map is configured. "
                "Set WILDTRACE_LABELS_PATH to a JSON array matching the model."
            )

        try:
            import cv2
        except ImportError as error:
            raise SpeciesModelUnavailable(
                "OpenCV is required for wildlife image inference."
            ) from error

        with self.labels_path.open("r", encoding="utf-8") as label_file:
            labels = json.load(label_file)
        if not isinstance(labels, list) or not labels or not all(
            isinstance(label, str) and label.strip() for label in labels
        ):
            raise SpeciesModelUnavailable("The model label map must be a non-empty JSON string array.")

        try:
            network = cv2.dnn.readNetFromONNX(str(self.model_path))
        except cv2.error as error:
            raise SpeciesModelUnavailable("The configured ONNX model could not be loaded.") from error
        self._network = network
        self._labels = [label.strip() for label in labels]

    def detect(self, image_bytes: bytes) -> list[dict[str, Any]]:
        """Return thresholded animal detections; never invent labels on failure."""
        if not image_bytes:
            raise ValueError("The uploaded image is empty.")
        if not self.ready:
            self.load_model()

        import cv2
        import numpy

        image_buffer = numpy.frombuffer(image_bytes, dtype=numpy.uint8)
        image = cv2.imdecode(image_buffer, cv2.IMREAD_COLOR)
        if image is None:
            raise ValueError("The uploaded file is not a supported image.")

        height, width = image.shape[:2]
        blob = cv2.dnn.blobFromImage(
            image,
            scalefactor=1 / 255.0,
            size=(self.input_size, self.input_size),
            swapRB=True,
            crop=False,
        )
        self._network.setInput(blob)
        output = self._network.forward()
        rows = output.reshape(-1, output.shape[-1])
        detections = []

        for values in rows:
            if len(values) != 6:
                raise SpeciesModelUnavailable(
                    "The ONNX detector output must use six values per detection."
                )
            x1, y1, x2, y2, confidence, class_id = (float(value) for value in values)
            label_index = int(class_id)
            if (
                confidence < self.confidence_threshold
                or label_index < 0
                or label_index >= len(self._labels)
            ):
                continue

            if max(abs(x1), abs(y1), abs(x2), abs(y2)) <= 1.0:
                x1, x2 = x1 * width, x2 * width
                y1, y2 = y1 * height, y2 * height
            else:
                x1, x2 = x1 * width / self.input_size, x2 * width / self.input_size
                y1, y2 = y1 * height / self.input_size, y2 * height / self.input_size

            left = max(0, min(width, round(min(x1, x2))))
            top = max(0, min(height, round(min(y1, y2))))
            right = max(0, min(width, round(max(x1, x2))))
            bottom = max(0, min(height, round(max(y1, y2))))
            if right <= left or bottom <= top:
                continue

            species = self._labels[label_index]
            detections.append(
                {
                    "species": species,
                    "species_group": species_group(species),
                    "confidence": min(1.0, max(0.0, confidence)),
                    "bounding_box": {
                        "x": left,
                        "y": top,
                        "width": right - left,
                        "height": bottom - top,
                    },
                    "behavior": "unknown",
                    "behavior_note": (
                        "A still image cannot establish distress or movement behavior."
                    ),
                }
            )
        return detections


detector = SpeciesDetector()
