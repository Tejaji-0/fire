# Existing Data Reuse Evaluation

## Scope

The fastest complete candidate was the 540-row 2023 event-first development
pool: 180 positives, 360 matched controls, 180 positive event IDs, 105
dependency groups, and two regions. This is a post-hoc development experiment,
not independent acceptance and not natural deployment prevalence.

The original `image_age_days` field was missing for all 360 controls and present
for all positives. It was excluded and recomputed uniformly as prediction time
minus acquisition time for every row. Coordinates, IDs, labels, outcomes, and
sampling-role fields were forbidden predictors.

Two fixed models were run: 14-input weather/context logistic regression and the
24-input corrected `summary_hgb`. Thresholds came only from grouped OOF scores
on the relevant fit data. Precision and recall below use the same persisted
threshold for each row.

## Incident-grouped OOF

| Model | Threshold | Precision | Recall | F1 | TN / FP / FN / TP | AP | Group-bootstrap 95% precision / recall |
| --- | ---: | ---: | ---: | ---: | --- | ---: | --- |
| Logistic | 0.302771 | 0.3432 | 0.9056 | 0.4977 | 48 / 312 / 17 / 163 | 0.3559 | [0.3314, 0.3556] / [0.8485, 0.9524] |
| `summary_hgb` | 0.083878 | 0.3352 | 0.9944 | 0.5014 | 5 / 355 / 1 / 179 | 0.3670 | [0.3327, 0.3387] / [0.9810, 1.0000] |

Neither model reached joint 90% precision and 90% recall.

## Temporal and geographic diagnostics

The fixed late-year check used groups wholly before 2023-09-01 for fitting and
groups wholly on/after the cutoff for checking; four crossing groups were
excluded. It contained 246 rows, 82 positives, and 49 dependency groups. Both
models predicted all rows positive: precision 0.3333, recall 1.0000, F1 0.5000,
TN/FP/FN/TP 0/164/0/82.

Leave-region-out checks also failed to transfer reliably:

| Check region | Model | Threshold | Precision | Recall | F1 | TN / FP / FN / TP |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| Australia | Logistic | 0.244487 | 0.3342 | 0.9926 | 0.5000 | 3 / 267 / 1 / 134 |
| Australia | `summary_hgb` | 0.142864 | 0.3398 | 0.9111 | 0.4950 | 31 / 239 / 12 / 123 |
| India | Logistic | 0.307410 | 0.3333 | 0.3778 | 0.3542 | 56 / 34 / 28 / 17 |
| India | `summary_hgb` | 0.048084 | 0.3333 | 1.0000 | 0.5000 | 0 / 90 / 0 / 45 |

## Interpretation

The complete older data are useful for development diagnostics, but the models
remain near the enriched 33.3% base rate and do not discriminate robustly over
time or geography. These results agree with the one-time South Africa failure
and do not justify a 90/90 or operational claim. Dataset V2 extraction should
continue from checkpoints; its partial rows were not used here.

Reproduce with:

```text
python -m scripts.run_existing_data_reuse_evaluation
python -m unittest tests.test_existing_data_reuse -v
```

Machine-readable metrics, row-level scores with persisted thresholds, models,
and hashes are under `artifacts/existing_data_reuse_v1/`.

## Follow-up diagnostics

Two pre-specified alternatives, a leakage/threshold audit, full development PR
curves, and a disjoint negative-rich stress test are reported in
`EXISTING_DATA_DIAGNOSTICS_V2.md`. No model reached joint 90/90; the stress test
confirmed severe precision collapse at frozen thresholds.
