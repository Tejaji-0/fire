# Scientific Reproducibility Audit V3

## Scope

This audit trained no model and accessed neither Dataset V2 sealed 2024 labels
nor the South Africa holdout. It independently recomputed evidence from saved
v1/v2 predictions, thresholds, reports, and manifests.

## Metric reproduction

All 14 saved evaluation/model cases were audited, covering event-enriched
incident-grouped OOF, late-year temporal, leave-region-out, and negative-rich
scene-first stress evaluations.

- 154 reported metric/confusion values reproduced with maximum absolute
  difference $1.11\times10^{-16}$.
- 84 group-bootstrap interval endpoints reproduced with maximum absolute
  difference $1.11\times10^{-16}$.
- All bootstrap invalid-denominator replicate counts matched.
- Every persisted prediction equals `score >= persisted row threshold`.
- No saved evaluation achieves 90% precision and 90% recall at one threshold.

CSV readers can round a score exactly on the decision boundary differently from
the JSON threshold. Reproduction must use the persisted per-row `threshold` and
`predicted` columns; those columns reproduce all saved decisions and intervals.

## Bootstrap audit

The implementation correctly performs a seeded percentile cluster bootstrap:
it samples dependency groups for event-first evaluations and scenes for the
stress cohort with replacement, preserving every row within a selected cluster.
Precision, recall, and F1 use correct denominators, and zero-denominator
replicates are counted and excluded.

The intervals are conditional on saved scores and a selected threshold. They do
not include model-refit, fold-assignment, or threshold-selection uncertainty.
This matters especially for incident-grouped headline metrics, whose thresholds
were selected and reported on the same development OOF predictions.

Stress recall has only three positives. For models with 3/3 detected positives,
the valid scene-bootstrap replicates report recall [1,1], while the independent
Clopper-Pearson support reference is [0.292,1.000]. The latter is not group-aware
but makes the sparse-support uncertainty visible. Neither interval supports an
operational recall claim.

## Threshold and selection audit

- Incident-grouped thresholds were selected from the same event-enriched OOF
  scores used for reported thresholded metrics. These are development-selection
  results and mildly optimistic as performance estimates.
- Late-year thresholds were selected only from pre-September fit-side grouped
  OOF scores before scoring the later check partition.
- Leave-region-out thresholds were selected only from grouped OOF in the other
  region before scoring the held-out region.
- Every scene-first stress threshold exactly equals its corresponding
  event-first OOF threshold and was not changed after stress labels.
- Weather/context HGB is correctly identified as the highest event-enriched OOF
  precision among models with recall at least 90%.
- PCA logistic is correctly identified as the highest stress precision, though
  its precision is only 0.335%.

## Distinct evidence populations

Event-enriched development has 540 rows, 180 positives, 105 dependency groups,
and 33.3% sampled prevalence. Its strongest selected point is weather/context
HGB: precision 0.3475, recall 0.9556, TN 37, FP 323, FN 8, TP 172. Its cluster
bootstrap 95% intervals are precision [0.3373,0.3597] and recall [0.9239,0.9817].

The negative-rich scene-first stress cohort has 1,123 disjoint rows, three
positives, 1,120 negatives, 41 scenes, and 0.267% prevalence. Its best precision
is PCA logistic: precision 0.00335, recall 1.0, TN 227, FP 893, FN 0, TP 3. The
scene-bootstrap precision interval is [0,0.00743]; sparse positive support makes
recall highly uncertain. These populations are not merged or compared as if
they shared prevalence.

## Chronology and extraction

Stratified grouped OOF has zero dependency-group and scene overlap, but it is
not chronological: fit folds extend through December while checks include early
2023. The dedicated late-year check is chronological and both original models
predict every row positive (TN 0, FP 164, FN 0, TP 82).

Dataset V2 extraction was deliberately stopped after Earth Engine EECU quota
exhaustion. All 94,008 rows across 340 signed checkpoints are preserved, no
extractor remains active, and cohort/label/feature semantics are unchanged.

## Conclusion

Established: saved metrics, confusion matrices, thresholds, and bootstrap
calculations are internally reproducible; no valid evaluation reaches joint
90/90; precision collapses under negative-rich sampling.

Uncertain: operational precision/recall, stress recall with three positives,
and full training/threshold uncertainty are not resolved by current artifacts.

Strongest defensible result: weather/context HGB at 34.75% precision and 95.56%
recall on event-enriched development, explicitly not operational evidence.

Next scientifically valid experiment: after EECU quota restoration, resume the
unchanged Dataset V2 checkpoints, complete the natural-prevalence cohort, run
the frozen temporal development protocol, and keep 2024 acceptance sealed until
all model and threshold choices are final.

Reproduce with:

```text
python -m scripts.audit_saved_metrics_v3
python -m unittest tests.test_reproducibility_audit_v3 -v
```
