# WILDTRACE local model and library setup

WILDTRACE does not ship camera-trap model weights, a species ground-truth
database, or validated call recordings. The image detector therefore returns
HTTP 503 until both local artifacts are configured; it never substitutes a
generic label for an unavailable prediction.

## Image detector

Set `WILDTRACE_MODEL_PATH` to an ONNX object detector and
`WILDTRACE_LABELS_PATH` to a JSON string array whose positions match the
detector's class IDs. The expected model output is rows of
`[x1, y1, x2, y2, confidence, class_id]`; coordinates may be normalized or
expressed in the configured input size. The adapter reports the model label
and bounding box. Still images have behavior `unknown`; distress behavior
requires temporal evidence and is not inferred from a single frame.

## Acoustic library

Set `WILDTRACE_ACOUSTIC_LIBRARY` to a JSON object mapping call labels to
13-value MFCC prototype arrays, for example:

```json
{
  "reviewed_call_label": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
}
```

Prototype values must be computed from reviewed reference recordings using the
same preprocessing. Similarity scores are not calibrated probabilities.
Without a library, recordings are feature-extracted and retained as
unclassified acoustic events. The distress score is an unvalidated signal
review candidate, not a confirmed call. A low-frequency high-pass and adaptive
RMS gate reduce rumble and quiet background; rain and fire-crackle separation
is not validated by this prototype.

The deterministic demo generator marks every generated record
`is_synthetic=true` and `source=synthetic_demo`. Synthetic data is for interface
and pipeline testing only; it is not evidence that a species or behavior was
observed in the field.
