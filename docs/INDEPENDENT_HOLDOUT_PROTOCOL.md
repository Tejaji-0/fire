# Independent holdout protocol v1

## Purpose and status

This protocol defines a genuinely unused geographic holdout for the frozen leakage-corrected final optimization v2 model. The holdout is South Africa in 2024, within `[24, -30, 30, -24]`. Repository records show no prior South Africa development, model selection, or inspected test scoring. The model, feature policy, and threshold were frozen before this protocol.

The holdout shares calendar year 2024 with earlier work, but it is disjoint by geography, EMIT scenes, physical 5 km cells, and forecast dates. It is an independent model evaluation, not a prospective deployment trial. No NOAA data and no existing labels are modified.

## Frozen inputs

- Model: `artifacts/final_optimization_v2/model.joblib`
- Model SHA-256: `1971062f99cb98a6c32f1ad3487adee4fb93f70eb8f1ed9ea45083394a5f2d02`
- Selection: `artifacts/final_optimization_v2/selection_frozen_before_validation.json`
- Frozen threshold: `0.15419298718664945`
- Feature preparation: `prepare_features` from `scripts.run_final_optimization_v2`
- Earth Engine asset: `NASA/EMIT/L2A/RFL`
- Collection interval: `[2024-01-01, 2024-12-25)`
- Latest allowed prediction date: 2024-12-24
- Grid: 5 km in EPSG:6933
- Metadata-only inventory for the exact label-complete window (2024-01-01 through
	2024-12-25 exclusive): 382 scenes across 11 months. An earlier full-calendar
	query returned 392; preparation failed before publishing any protocol or rows,
	so only this pre-freeze metadata count was corrected.

The config, runner, v2 feature-preparation source, extraction source, model, selection, and canonical cohort are SHA-256 pinned in `protocol.json`. Resume and verification refuse changed inputs.

## Sampling freeze

Earth Engine returns every eligible collection scene sorted by `system:index`, with only scene ID, acquisition time, and actual footprint geometry requested. Polygon and multipolygon footprints are supported. Candidate cell centers must lie in both the actual footprint and the fixed South Africa box.

For each scene, the runner samples up to 48 centers without replacement. The deterministic random seed is the first eight bytes of `SHA256("42:" + scene_id)`. The sampling probability is `min(48, n) / n`. Sampling never reads or conditions on FIRMS outcomes.

Canonical cohort scene IDs and `(grid_x, grid_y, prediction_date)` pairs are excluded and counted. Remaining physical duplicates are resolved by latest acquisition, then lexical scene ID. Records use IDs of the form `holdout-v1:scene:x:y`.

Before feature extraction or label access, the runner writes immutable files under `data/processed/independent_holdout_v1`:

- `protocol.json`
- `sampling_frame_before_features_and_labels.csv`

The sampling CSV has only identifiers, location, acquisition/prediction timing, and sampling probability. Label, outcome, quiet-history, confidence, fire, score, and prediction columns are forbidden.

## Feature extraction and quality

Extraction calls the existing targeted `extract_scene` path in batches of 16 and checkpoints atomically by scene under `features_by_scene`. Resume validates exact sample IDs, order, complete frame coverage, unique rows, and acquisition age in `(0, 30]` days.

`extract_scene` also writes legitimate prepared-source metadata under `data/processed/emit_onset/scenes`. The holdout runner records this expected side effect in `extraction_side_effect_audit.json`; the directory is not required to remain unchanged after preparation.

Quality eligibility is fixed before labels:

- `inside_country` is true using GAUL `ADM0_NAME = South Africa`
- clear fraction is at least 0.5
- vegetation fraction is at least 0.5
- at least 200 of 285 reflectance bands are nonmissing

Quality failures are retained in a pre-label audit and never become outcome-dependent exclusions.

## Score freeze before labels

The runner first verifies all saved v2 artifacts with `verify_saved_artifacts`, loads only the trusted local Joblib model, applies the frozen selected feature list, and writes:

- `artifacts/independent_holdout_v1/scores_frozen_before_labels.csv`
- `artifacts/independent_holdout_v1/score_manifest.json`

The manifest pins model, selection, input-feature, feature-list, and score hashes plus the full-precision threshold and row count. Labels cannot be loaded when label files exist without this manifest. Resume and `--verify-only` reproduce scores from the model to absolute tolerance `1e-10`. The model is never fit and the threshold is never changed.

## Retrospective labels

Only after score freeze may the runner read the two local S-NPP files declared in the config. It verifies exact byte sizes, required schema, whole-file year consistency, and SHA-256 before and after reading. It retains type 0 detections with nominal or high confidence inside the region plus a 0.5 degree indexing buffer, projects detections to EPSG:6933, and deduplicates cell-days.

For prediction date `issue`:

- quiet eligibility requires no target-cell or eight-neighbor detection in `[issue - 30 days, issue)`
- label 1 requires any target-cell detection in `[issue, issue + 7 days)`

Every interval must lie inside verified coverage `[2023-01-01, 2025-01-01)`. All scored rows appear in `label_audit.csv`; only quiet rows enter evaluation. There are no outcome-dependent exclusions.

These labels are retrospective satellite detections. They are not issue-time certified, not wildfire-only, and not independent incident annotations. Type 0 nominal/high filtering does not establish cause, severity, or incident identity.

## One-time evaluation

Evaluation uses the frozen point only. If `evaluation_started.json` exists without `evaluation_complete.json`, automatic evaluation refuses to continue. This avoids silently rescoring after partial inspection.

Reported metrics are precision, recall, accuracy, F1, average precision, ROC AUC, Brier score, TN, FP, FN, TP, support, and prevalence. Acceptance is true only when all conditions hold:

- precision at least 0.90
- recall at least 0.90
- at least 100 positive and 100 negative eligible rows
- at least 30 UTC acquisition-date groups
- both classes present

Uncertainty uses 2,000 acquisition-date group bootstrap replicates with seed 42 and percentile 95% intervals. Invalid metric denominators are counted. Same-day overpasses are conservatively treated as dependent. Reported positive cell-dates, acquisition-date groups, and scenes are explicitly not independent incidents.

Month, scene, and constant-region robustness tables are descriptive. The precision-recall curve is descriptive and cannot select or tune a threshold. Outputs are written under `artifacts/independent_holdout_v1`; figures are `release/figures/independent_holdout_*.png`.

## Commands

Freeze only scene metadata and the outcome-free sampling frame:

```powershell
python -m scripts.run_independent_holdout --prepare-only
```

Continue a frozen run, validating every checkpoint:

```powershell
python -m scripts.run_independent_holdout --resume
```

Start or continue normally:

```powershell
python -m scripts.run_independent_holdout
```

Reproduce saved model scores and evaluation without Earth Engine or FIRMS access:

```powershell
python -m scripts.run_independent_holdout --verify-only
```

Run only synthetic and mocked protocol tests:

```powershell
python -m unittest tests.test_independent_holdout -v
```

No parameter is changed automatically. A failed support gate remains a failed acceptance result even when point precision and recall pass.
