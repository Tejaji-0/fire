# FINAL RESULTS — Independent Acceptance Decision

## Decision

**90/90 achieved: NO. Acceptance status: NOT ACCEPTED.**

The frozen leakage-corrected `summary_hgb` model and threshold `0.154192987187` were evaluated once on an outcome-independent South Africa 2024 holdout. Precision was **0.003812**, recall **0.920000**, accuracy **0.074353**, and F1 **0.007592**. Confusion matrix: TN 460, FP 6011, FN 2, TP 23.

The holdout contained 6496 eligible cell-dates, 25 positives, 6471 negatives, and 61 acquisition-date groups. Only 13 date groups and 22 scenes contained positives. Independent incident count is unknown. The minimum 100-positive gate failed.

Approximate acquisition-date-group bootstrap 95% intervals were precision [0.0019670782690221437, 0.0056632657585156026], recall [0.8333333333333334, 1.0], and F1 [0.0039257322950861, 0.011255830044297444].

## Frozen development result

The same model/threshold produced precision 0.345679 and recall 0.933333 on reused, event-enriched validation. It was frozen before South Africa FIRMS labels were read. Version 1 remains invalidated because image-age missingness encoded case/control role.

## Why precision collapsed

Development prevalence was 33.3%; independent holdout prevalence was 0.3849%. The frozen model predicted 92.89% of holdout rows positive. Observed false-positive rate was 92.89%. At 0.3849% prevalence, 90% precision with 90% recall would require false-positive rate no higher than approximately 0.0386%. The observed rate is therefore orders of magnitude too high.

The descriptive holdout PR curve was not used for threshold selection. Best precision while recall remained at least 90% was 0.4024%; no post-hoc threshold is accepted.

## Distribution shift and errors

South Africa was unseen during training (training regions: Australia and India). The largest standardized feature shifts are recorded in `FINAL_METRICS.json`. The model retained high recall but classified 6,011 negatives as positive. This confirms that matched-control development discrimination does not transfer to natural-prevalence deployment sampling.

## Reproduction

```text
python -m scripts.run_final_optimization_v2 --verify-only
python -m scripts.run_independent_holdout --verify-only
python -m scripts.build_acceptance_report
python -m unittest discover -s tests -p test_*.py -v
```

Checkpoint: `artifacts/final_optimization_v2/model.joblib`

SHA-256: `1971062f99cb98a6c32f1ad3487adee4fb93f70eb8f1ed9ea45083394a5f2d02`

## Highest-information next experiment

Build a new observation-aware development cohort sampled at natural prevalence across multiple unused countries/years, with ignition-source or incident labels and substantially more than 100 positive events; reserve another country/year before development.

No further tuning may use this South Africa holdout. A subsequent model requires a newly reserved country/year evaluation set.
