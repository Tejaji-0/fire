# Dataset V2 Protocol

Version: `dataset_v2_v1`  
Frozen configuration: `config/dataset_v2.json`  
Status: implementation complete; external preparation, acquisition, extraction, training, and acceptance evaluation not run

## Scientific Question

Dataset V2 estimates the probability that at least one WFIGS wildfire (`IncidentTypeCategory='WF'`) is reported as discovered in a western-CONUS 5 km cell during `[issue, issue + 7 days)`, conditional on no WFIGS wildfire discovery in that cell or its eight adjacent cells during `[issue - 30 days, issue)`. WFIGS discovery is a reported incident timestamp, not exact ignition.

The study measures performance on the declared natural population. It does not enrich positives, event-match controls, infer an active-fire detection label, or claim that a valid satellite observation proves clear visibility to an active-fire algorithm.

## Frozen Population

- States: Arizona, California, Colorado, Idaho, Montana, Nevada, New Mexico, Oregon, Utah, Washington, and Wyoming.
- Geometry: `TIGER/2018/States`, snapshotted before labels and hashed.
- Grid: 5,000 m cells in `EPSG:6933`; cell centroids must fall inside the frozen state geometry.
- Dates: every calendar date from May 1 through October 31, 184 dates per year.
- Train years: 2018-2022.
- Development year: 2023, evaluated once after train-OOF selection is frozen.
- Acceptance year: 2024. Sampling and feature extraction are allowed, but labels remain sealed during development.
- Vegetated land: lag-2-year MODIS land-cover eligibility, evaluated after the unbiased state-grid sample is frozen.

For each year, exactly 100,000 cell/date opportunities are sampled uniformly without replacement using seed `42 + year`. Sampling occurs before any WFIGS record is opened. For $N_y$ candidate cells, the inclusion probability is

$$
\pi_y = \frac{100000}{184N_y}.
$$

There is no positive enrichment. Samples are stored separately by year with geometry, candidate-cell count, seed, inclusion probability, and SHA-256 provenance.

## Incident Source

The incident source is the public NIFC-hosted ArcGIS WFIGS historic feature service:

- Service: <https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/WFIGS_Incident_Locations/FeatureServer/0>
- ArcGIS item: *WFIGS Fire Incident Locations Historic*, item `11518e416b6d43cba432ab6aa022b2e4`, <https://www.arcgis.com/home/item.html?id=11518e416b6d43cba432ab6aa022b2e4>
- Native point geometry: EPSG:4269; requests specify `outSR=4326`.
- Public-data disclaimer: the dataset is dynamic and provided without warranty; users are responsible for determining fitness for use. The exact service, item, provider, and disclaimer are recorded in the config and per-download metadata.

Verified WF counts at protocol authoring were 22,633 (2018), 25,451 (2019), 33,402 (2020), 36,907 (2021), 37,815 (2022), 37,162 (2023), and 41,513 (2024). Every actual download performs its own exact count prequery.

Each annual query uses the fixed predicate `IncidentTypeCategory = 'WF'` and a half-open discovery-year range. It requests only the frozen fields, point geometry, `f=json`, `returnGeometry=true`, `outSR=4326`, and `orderByFields=OBJECTID`. Pages use `resultOffset` and a maximum of 2,000 records. The builder rejects service errors, schema drift, early pagination termination, final-page `exceededTransferLimit`, count mismatch, duplicate `OBJECTID`, invalid coordinates, invalid dates, and query-year mismatch.

Records with missing `UniqueFireIdentifier` are excluded. Duplicate identifiers retain the earliest valid discovery with a valid point. Raw normalized JSONL, retrieval UTC, exact source metadata, count, exclusions, and SHA-256 are retained. Development records are under `data/raw/dataset_v2/development/`. The 2024 label file is isolated at `data/raw/dataset_v2/acceptance_sealed/2024.jsonl`; only its hash may appear in development manifests.

## Observation Opportunity

NASA `NASA/VIIRS/002/VNP09GA` is a daily product available from 2012 onward, produced by NASA Land SIPS. M5 and M7 reflectance are approximately 500 m; `num_observations_1km` and quality metadata are 1 km. Source documentation: <https://developers.google.com/earth-engine/datasets/catalog/NASA_VIIRS_002_VNP09GA>.

The first time-sorted issue-day image is reduced at each 5 km centroid. A valid observation opportunity requires all of:

1. `num_observations_1km > 0`.
2. M5 has a valid mask.
3. M7 has a valid mask.

M5, M7, and derived NDVI are retained only for audit. Issue-day VIIRS values and the observation flag are forbidden predictors because they occur after the predictor cutoff. This eligibility proxy does not prove that an active-fire algorithm had a cloud-free or otherwise usable view.

## Predictors And Time Cutoff

Every predictor ends no later than `issue - 2 days`. The builder fails when a predictor source date exceeds that cutoff.

| Source | Frozen use | Resolution / caveat | Documentation / license |
| --- | --- | --- | --- |
| `ECMWF/ERA5_LAND/DAILY_AGGR` | 1/3/7/30-day means for temperature, dewpoint, 10 m u/v wind, and layer-1 soil water; rain sums; maximum temperature, wind speed, and VPD | Approximately 11 km reanalysis | <https://developers.google.com/earth-engine/datasets/catalog/ECMWF_ERA5_LAND_DAILY_AGGR>, Copernicus C3S/CAMS license |
| `NASA/SMAP/SPL4SMGP/008` | 1/7/30-day surface and root-zone soil-moisture means | Approximately 11 km L4 model-assimilated product, not a pure measurement | <https://developers.google.com/earth-engine/datasets/catalog/NASA_SMAP_SPL4SMGP_008>, NASA open data |
| `USGS/SRTMGL1_003` | Elevation and slope | 30 m static terrain | <https://developers.google.com/earth-engine/datasets/catalog/USGS_SRTMGL1_003>, public domain |
| `MODIS/061/MCD12Q1` | Lag-2 land cover and vegetation eligibility | 500 m annual classification | <https://developers.google.com/earth-engine/datasets/catalog/MODIS_061_MCD12Q1>, NASA LP DAAC open data |

Dynamic World is explicitly omitted from the initial V2 implementation because of extraction cost. No feature may use future data.

## Resumable Extraction

Only the explicit `--extract-features` runner initializes Earth Engine. Opportunities are grouped by issue date and sent as centroid `FeatureCollection` batches of 500. Each response must contain exactly one row for every requested `sample_id`; omitted, duplicate, or unexpected IDs fail the batch. Science values may be null, but observation-opportunity fields may not be null.

Each checkpoint signs the config SHA-256, source-manifest SHA-256, sampling-manifest SHA-256, and feature-batch SHA-256. `--resume` verifies all signatures and bytes before skipping work. Changed inputs cannot silently reuse a checkpoint.

## Labels And Cohort

Only 2018-2023 development incident files may be opened by `--build-development`. Incidents are indexed to the EPSG:6933 5 km grid. For each observed, vegetated opportunity:

- Outcome is positive when an incident discovery occurs in the target cell during `[issue, issue + 7 days)`.
- Quiet history requires no incident discovery in the target cell or eight neighbors during `[issue - 30 days, issue)`.
- The same incident ID is deduplicated before indexing and is listed in `outcome_incident_ids` for support accounting.
- Duplicate cell/date opportunities are forbidden.

The audit table retains every sampled row and exclusion reason. The modeling cohort retains only observation-valid, vegetated, quiet-history rows. Reports include natural prevalence, missingness, exclusions, train/development positive rows, and unique positive incidents.

## Dependence And Model Selection

Rows receive a 100 km EPSG:6933 spatial block. The primary outer checks are forward in time:

- fit 2018-2020, check 2021;
- fit 2018-2021, check 2022.

These annual checks have no overlapping temporal windows. Spatial-block diagnostics are reported separately. Five-fold `StratifiedGroupKFold` by 100 km block is used for cross-fitted calibration diagnostics. Development 2023 and acceptance 2024 are never candidate-selection inputs.

Frozen candidates are regularized logistic regression (`C=0.1`, `C=1`), a separate class-weighted logistic candidate, histogram gradient boosting, Extra Trees, Random Forest, and optional CatBoost only when already installed. Numeric median imputation, scaling, and categorical land-cover one-hot encoding are fit inside each training partition.

For each candidate, pooled temporal OOF scores select the threshold that maximizes recall subject to precision at least 0.90. If no such point exists, selection maximizes precision subject to recall at least 0.90. If neither constraint set exists, training fails closed and records the best tradeoff in the error. Candidate choice uses only train OOF results. The winner and threshold are frozen before one 2023 evaluation.

Sigmoid and isotonic calibration are cross-fitted on train OOF scores and reported separately. Calibration cannot alter candidate or threshold selection. Metrics always use the natural sampled prevalence.

## Acceptance Firewall

The development trainer contains no acceptance evaluator. `--evaluate-acceptance` fails closed. No development function may import from or read:

- `artifacts/independent_holdout_v1`
- `data/processed/independent_holdout_v1`
- `data/raw/dataset_v2/acceptance_sealed/2024.jsonl`

A future acceptance runner must be separately frozen after model, threshold, calibration, code, config, cohort, and checksums are final. Until then every V2 result must state `acceptance_evaluated: false` and must not claim operational readiness.

## Commands

These commands are intentionally separate; there is no automatic mode:

```powershell
python -m scripts.build_dataset_v2 --prepare-only --resume
python -m scripts.build_dataset_v2 --download-incidents --years 2018 2019 2020 2021 2022 2023
python -m scripts.build_dataset_v2 --download-incidents --years 2024
python -m scripts.build_dataset_v2 --extract-features --years 2018 2019 2020 2021 2022 2023 2024 --resume
python -m scripts.build_dataset_v2 --build-development
python -m scripts.train_dataset_v2
python -m unittest tests.test_dataset_v2 -v
```

The 2024 download command writes only to the sealed location. Do not run development inspection tools against that file.
