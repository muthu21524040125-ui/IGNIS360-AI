# Biological discovery safeguards

Novelty detection compares submitted feature vectors with caller-supplied
known examples using Isolation Forest and One-Class SVM. Temporary IDs are
feature clusters, not new-species classifications. Model-derived confidence
values are not calibrated taxonomic probabilities.

Behavior and acoustic outputs are flags for expert review. Species activity
windows are configured as broad heuristics, movement thresholds use caller
coordinate units, and acoustic novelty clusters are not species call labels.
Synthetic provenance is preserved and synthetic observations are excluded
from the ecosystem before/after summary.

The ecosystem dashboard computes diversity from recorded observations only.
It does not estimate population abundance, habitat loss, or recovery time.
Before/after record counts may reflect sampling changes rather than an event
effect; no causal claim should be inferred.

No pretrained CNN, local species reference vectors, curated sound-call
library, or validated field behavior data are included. Image embeddings and
calibrated classifications remain unavailable until reviewed artifacts are
provided.
