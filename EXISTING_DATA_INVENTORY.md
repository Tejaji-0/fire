# Existing Data Inventory

Generated 2026-10-10 without opening Dataset V2 sealed 2024 records.

## Repository formats

The relevant tree contains 4,184 CSV files (21.58 GB), eight Joblib files
(2.42 MB), six development JSONL files (86.70 MB), and one SQLite cache
(30.71 MB), excluding the sealed acceptance payload. No Parquet, Feather,
Arrow, NumPy, or additional database files were found.

## Ranked usability

| Rank | Dataset | Rows / columns | Dates | Labels and prevalence | Feature/provenance status | Legitimate use |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | `artifacts/event_first_onset/model_cohort.csv` | 1,350 / 318; development 540; logistic 14 inputs; summary HGB 24 inputs | 2023-01-23 to 2024-11-28 | Full: 189 positive, 1,161 negative (14.0%); development: 180/360 (33.3%) | Complete EMIT/weather features, label provenance, 155 dependency groups, SHA-256 `8c5913c...abd2` | **Best complete training candidate.** Development only; event-enriched and not deployment prevalence. The inspected 2024 test cannot be reused for selection. |
| 2 | `data/processed/independent_holdout_v1/` | 16,810 sampled / 304; 8,774 quality eligible / 306; 6,496 evaluated | 2024-01-08 to 2024-12-22 | 25 positive, 6,471 negative (0.3849%) | Complete, outcome-free South Africa sampling; scores frozen before labels; 61 acquisition-date groups | **Independent evaluation only.** Already evaluated once; never train, tune, calibrate, or select with it. Positive-support gate failed. |
| 3 | `data/processed/emit_onset/onset_cohort.csv` | 1,935 / 307 | 2023-01-08 to 2024-11-28 | 14 positive, 1,921 negative (0.7235%) | Complete scene-first EMIT/weather table; 91 scenes; FIRMS SQLite provenance | Extraction and data-quality diagnostics only. Fourteen positives are inadequate for reliable model selection or independent evaluation. |
| 4 | `data/processed/dataset_v2/` | 600,000 frozen opportunities; 51-column feature batches; 82,126 rows extracted at inventory time | 2018-2023 | Pre-filter audit: 1,419 positive rows, 598,581 negative/unmatched rows (0.2365%); 1,499 unique incidents | Strongest provenance and natural sampling; WFIGS, VIIRS observation audit, ERA5, SMAP, MODIS, SRTM; extraction incomplete | **Best eventual dataset, not currently trainable.** Partial batches are temporally ordered working data and cannot replace the frozen cohort. |
| 5 | `data/processed/event_first_onset/` | 6,407 positive candidates; 357 metadata matches; per-event control/spectral tables | 2023 | Candidate positives only until final cohort construction | Source and matching provenance retained | Rebuild/audit intermediate only; outcome-driven candidate selection prevents unbiased evaluation. |

## Artifacts and prior evidence

- `artifacts/final_optimization_v2/` is the corrected grouped development
  experiment. It recomputes `image_age_days` for every row and contains a
  verified `summary_hgb` checkpoint, OOF predictions, reused-validation
  predictions, calibration, bootstrap, and error analyses.
- `artifacts/final_optimization_v1/` is invalid evidence. Original
  `image_age_days` missingness identified every matched control and must never
  be reintroduced.
- `artifacts/event_first_onset/` contains the canonical Lightning checkpoints,
  preprocessors, random forest, predictions, cohort, and evaluation report.
- `artifacts/independent_holdout_v1/` contains scores frozen before labels and
  the one-time South Africa evaluation. It is not a development source.
- `data/processed/emit_onset/firms_5km.sqlite` is a 30.71 MB FIRMS label cache,
  not an additional independent cohort.

## Scientific ranking

Dataset V2 has the strongest eventual data-generating process because sampling
precedes labels and preserves natural prevalence, but it is incomplete. The
event-first cohort is therefore the fastest defensible complete development
dataset. Its results cannot establish operational wildfire precision because
its positive prevalence was deliberately enriched to 33.3%, FIRMS type-0
captures vegetation fires rather than verified wildfire ignition, and controls
are event/scene matched.

The 2024 Dataset V2 file remains sealed. No acceptance source was used for this
inventory, model selection, threshold selection, or training.
