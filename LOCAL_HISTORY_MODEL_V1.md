# Local WFIGS History Model V1

## Objective

Train an actual wildfire-incident discovery predictor using only local resources,
without Earth Engine, the sealed 2024 acceptance set, or the consumed South
Africa holdout.

The target is a WFIGS `IncidentTypeCategory='WF'` discovery in the target 5 km
cell during `[issue, issue+7 days)`, conditional on no discovery in the cell or
its eight neighbors during the preceding 30 days. This is incident discovery,
not verified ignition time.

## Data and causal features

The experiment used the complete frozen 2018–2023 uniform opportunity frame:
529,943 quiet-history rows and 1,419 positives. Pre-2018 WFIGS history was
downloaded into an isolated namespace:

| Year | Downloaded | Deduplicated |
| --- | ---: | ---: |
| 2015 | 19,638 | 19,480 |
| 2016 | 19,798 | 19,779 |
| 2017 | 25,119 | 25,083 |

Features use only information ending before the 30-day quiet window: prior WFIGS
counts at 5/25/100 km radii for 31–90, 91–365, and 366–1095 days, days since the
last pre-quiet incident, calendar harmonics, coordinates, and state. Signed
Dataset V2 config/source/sampling hashes remained unchanged.

## Evaluation protocol

- Temporal OOF: fit 2018–2020/check 2021 and fit 2018–2021/check 2022.
- Candidate and threshold selected from pooled temporal OOF only.
- Frozen outer evaluation: fit 2018–2022, evaluate 2023 once.
- 2023 support: 88,129 rows, 251 positives, 275 unique incident IDs, 355
  100-km spatial blocks, prevalence 0.2848%.
- Uncertainty: 1,000 spatial-block bootstrap replicates.

Candidates were climatology, regularized logistic regression, balanced logistic
regression, and conservative early-stopping histogram gradient boosting.

## Results

| Candidate | Precision | Recall | AP | TN / FP / FN / TP |
| --- | ---: | ---: | ---: | --- |
| Climatology | 0.0000% | 0.0000% | 0.00285 | 87,878 / 0 / 251 / 0 |
| Selected logistic | **0.5643%** | 87.6494% | 0.01233 | 49,115 / 38,763 / 31 / 220 |
| Balanced logistic | 0.5601% | 92.0319% | 0.01496 | 46,867 / 41,011 / 20 / 231 |
| Histogram gradient boosting | 0.5512% | 92.0319% | **0.01590** | 46,202 / 41,676 / 20 / 231 |

The pre-outer-selected regularized logistic model used threshold
`0.001637182383424512`. Its spatial-block bootstrap 95% intervals were
0.4905%–0.6409% precision and 83.17%–92.05% recall.

The best descriptive outer precision while retaining recall at least 90% was
0.6016% for histogram gradient boosting. No candidate had any threshold with
90% precision and 90% recall. Calibration did not change ranking and slightly
worsened the selected model's Brier score.

## Interpretation

Historical incident recurrence and seasonal/location context improve ranking
over prevalence (selected AP is about 4.3 times prevalence), but they do not
provide enough information to suppress false positives at operational recall.
The natural base rate makes the requirement stringent: tens of thousands of
false alerts remain.

This is the strongest valid actual-wildfire discovery model trained locally, but
it is not production-ready. Weather, fuel, terrain, lightning/human ignition,
and observation-opportunity evidence are absent. WFIGS discovery remains a
reported timestamp rather than ignition.

## Reproduction

```text
python -m scripts.download_local_wfigs_history --verify-only
python -m scripts.build_local_history_cohort
python -m scripts.train_local_history_model
python -m scripts.audit_local_history_model
python -m unittest tests.test_local_history_model -v
```

The large generated feature cache remains local and excluded from submission.
Compact selected row predictions, models, curves, metrics, and hashes are under
`artifacts/local_history_model_v1/`.
