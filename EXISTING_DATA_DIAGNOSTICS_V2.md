# Existing Data Diagnostics V2

## Scope

This follow-up used development data only. It did not open Dataset V2 sealed
2024 records, reuse South Africa labels, or alter prior artifacts. The original
logistic and `summary_hgb` results remain under
`artifacts/existing_data_reuse_v1/`; new diagnostics are versioned under
`artifacts/existing_data_alternatives_v2/`.

## First actionable finding

False positives are not concentrated in missing or poor-quality observations.
All 540 event-first development rows have complete selected weather and spectral
inputs. Median clear and vegetation fractions are 1.0 for false positives and
true positives. Positive and negative score distributions substantially overlap:
for `summary_hgb`, median scores are 0.348 and 0.326; for logistic, 0.337 and
0.333. The precision failure is therefore a class-separation and sampling
problem, not a missingness filter that can be repaired safely.

Errors are broad rather than localized. At the frozen `summary_hgb` threshold,
false-positive rates are 266/270 in Australia and 89/90 in India, with false
positives in every month. The five largest dependency groups account for only
78/355 false positives, primarily because those groups contain more rows.
`summary_hgb` has one false negative, a complete high-quality Australian
December observation. Logistic has 17 false negatives across both regions and
multiple months.

## Threshold and leakage audit

- All five stratified folds have zero dependency-group overlap and zero scene
  overlap.
- Stratified grouped folds are not chronological: fit partitions extend through
  December while check partitions include early 2023. The separately frozen
  September temporal check avoids that contamination and predicts every row
  positive for both original models.
- Incident-grouped headline thresholds were selected and reported on the same
  development OOF predictions. This is valid for development selection but is
  mildly optimistic as an estimate of thresholded performance.
- Temporal and geographic thresholds were selected only from fit-side grouped
  OOF predictions. Scene-first stress thresholds were frozen on event-first OOF
  before stress labels were scored.
- Original `image_age_days` is missing for all 360 controls and no positives.
  It was not used; age was recomputed from timestamps for every row, with zero
  missing values. Coordinates, IDs, and sampling role were not predictors.

## Development precision-recall trade-offs

| Model | OOF threshold | Precision | Recall | TN / FP / FN / TP | Best precision at recall >=50% | Recall at precision >=90% |
| --- | ---: | ---: | ---: | --- | ---: | ---: |
| Logistic | 0.302771 | 0.3432 | 0.9056 | 48 / 312 / 17 / 163 | 0.3640 | unavailable |
| `summary_hgb` | 0.083878 | 0.3352 | 0.9944 | 5 / 355 / 1 / 179 | 0.3593 | 0.0167 |
| Weather/context HGB | 0.179384 | **0.3475** | **0.9556** | 37 / 323 / 8 / 172 | **0.3755** | unavailable |
| PCA logistic | 0.207067 | 0.3372 | 0.9722 | 16 / 344 / 5 / 175 | 0.3659 | 0.0056 |

Weather/context HGB is the strongest enriched-development point at recall at
least 90%, but its group-bootstrap 95% intervals are only 0.3373–0.3597 for
precision and 0.9239–0.9817 for recall. No development PR curve contains a
joint 90% precision / 90% recall point.

## Compatible negative-rich stress test

The scene-first 2023 cohort uses the same EMIT/weather extraction, seven-day
FIRMS onset target, 30-day quiet history, and quality criteria. Its 1,123 rows
(three positives, 1,120 negatives, 41 scenes) have zero sample, scene,
cell-date, or scene-date overlap with event-first development. It was not merged
because its outcome-independent scene sampling has a different prevalence and
sampling design.

| Model | Frozen threshold | Precision | Recall | TN / FP / FN / TP | Predicted positive rate |
| --- | ---: | ---: | ---: | --- | ---: |
| Logistic | 0.302771 | 0.00325 | 1.000 | 199 / 921 / 0 / 3 | 82.28% |
| `summary_hgb` | 0.083878 | 0.00268 | 1.000 | 5 / 1,115 / 0 / 3 | 99.55% |
| Weather/context HGB | 0.179384 | 0.00103 | 0.333 | 154 / 966 / 2 / 1 | 86.11% |
| PCA logistic | 0.207067 | **0.00335** | 1.000 | 227 / 893 / 0 / 3 | 79.79% |

PCA logistic has the highest stress precision, but 0.335% is not operationally
useful. Its scene-bootstrap 95% precision interval is 0–0.743%; recall is based
on only three positives and is not stable evidence.

## Conclusion

No valid evaluation reaches 90% precision and 90% recall at one threshold. The
best defensible enriched-development trade-off is weather/context HGB at 34.75%
precision and 95.56% recall, while the more deployment-like negative-rich
stress test demonstrates severe precision collapse. Additional model search on
this event-matched cohort is not justified. The next useful evidence is the
completed natural-prevalence Dataset V2 cohort.

Reproduce with:

```text
python -m scripts.run_existing_data_alternatives_v2
python -m scripts.analyze_existing_data_errors_v2
python -m unittest tests.test_existing_data_diagnostics_v2 -v
```
