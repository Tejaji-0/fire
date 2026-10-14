# Dataset V2 Experiment Log

## 2026-10-10: Protocol And Implementation Freeze

- Created isolated version `dataset_v2_v1`.
- Froze western-CONUS 5 km natural-population sampling, 2018-2022 train, 2023 development, and sealed 2024 acceptance roles.
- Added strict WFIGS ArcGIS pagination, schema, count, coordinate, year, and deduplication checks.
- Added VIIRS issue-day observation eligibility and a strict issue-minus-2-day predictor cutoff.
- Added resumable signed Earth Engine checkpoints and development-only label construction.
- Added temporal OOF model selection, spatial-block diagnostics, cross-fitted calibration, and one-use development evaluation.
- Added synthetic policy tests. No external download, extraction, real training, development evaluation, or acceptance evaluation was run.

## Immutable Rules

- Do not edit or overwrite prior artifacts or results.
- Do not read the existing independent holdout for V2 development.
- Do not open the 2024 V2 label file during development.
- Do not tune candidates or thresholds using 2023 or 2024.
- Record every future run, failure, amendment, and checksum here before interpreting results.

## Run Entries

### 2026-10-10: Sampling and incident acquisition

- Froze 123,962 western-state 5 km cells and 100,000 uniform May–October
  cell/date opportunities for each year 2018–2024 before labels.
- Inclusion probability is 0.0043842327557603 for every sampled year.
- Downloaded and validated WFIGS 2018–2023 development incidents.
- Downloaded 2024 into the separate sealed acceptance path; development code
  tests prove it cannot open that file.

### 2026-10-10: Development feature extraction runtime audit

- Started one resumable 2018–2023 extraction process; no duplicate launched.
- Five checkpoints / 1,625 rows completed, all hash-valid and unique.
- Initial healthy burst: 10.10 rows/s; uninterrupted projected ETA 16.46 h.
- Process then stalled for over one hour inside an unbounded Earth Engine request.
- Three snapshots across 231.6 s measured zero new rows, zero CPU growth, and
  zero process disk I/O. Wall-clock projected ETA including stall: 15.95 days.
- Resume verification took 0.086 s, found zero duplicate/out-of-frame IDs, and
  established that completed work will be preserved.
- Benchmarked a combined-reduction alternative on 32 frozen development rows:
  current 5.88 s, combined cold 35.60 s. Outputs differed for terrain, land
  cover, and SMAP because projection semantics changed. Optimization rejected.
- Added a bounded deadline/retry resume adapter that refuses to run while any
  extractor is active. It was tested but not executed; the active job was not
  interrupted by this audit.

### 2026-10-10: Urgent bounded recovery and fallback

- Confirmed the original worker remained at 1,625 rows with no CPU/disk progress;
  stopped only its Python child and PowerShell wrapper after resume integrity was
  established.
- Bounded unchanged-expression benchmark on the exact saved 500-row batch:
  2.60 s (192.30 rows/s), one attempt, zero timeouts, zero null observation flags,
  and all 25,000 compared values equal within 5.7e-14.
- Started one bounded resume process with a 120 s request deadline and two
  transient retries. No duplicate process was launched.
- Sustained checkpoint throughput was much lower than the cached benchmark;
  extraction remained incomplete at the fallback-report deadline.
- Completed a development-only label audit over all 600,000 frozen opportunities:
  1,419 positive rows and 1,499 unique WFIGS incidents before observation and
  vegetation filtering; sampled prevalence 0.2365%.
- Published `FINAL_RESULTS_V2.md` and `FINAL_METRICS_V2.*` as
  `feature_extraction_incomplete`. No model was trained and 2024 acceptance
  records remained sealed.

### 2026-10-10: Existing-data inventory and bounded reuse

- Inventoried 4,184 CSVs, eight Joblib artifacts, six development JSONLs, and
  one SQLite cache; no Parquet or Feather datasets were present.
- Ranked the 1,350-row event-first cohort as the best complete training source,
  while retaining Dataset V2 as the strongest eventual natural-prevalence design.
- Recomputed `image_age_days` uniformly and trained only fixed logistic and
  `summary_hgb` candidates on 540 complete 2023 development rows.
- Added incident-grouped OOF, fit-side-thresholded late-year, and
  leave-region-out diagnostics. Grouped OOF precision/recall were 0.3432/0.9056
  for logistic and 0.3352/0.9944 for `summary_hgb`; no check reached joint 90/90.
- Did not access the inspected canonical test, South Africa labels, partial V2
  rows, or sealed 2024 acceptance records for model or threshold selection.

### 2026-10-10: Precision-failure diagnosis and two bounded alternatives

- Saved development false-positive/false-negative slices by region, month, and
  dependency group plus quality, missingness, overlap, and full PR-curve audits.
- Verified zero group/scene overlap and uniform timestamp-derived image age.
  Recorded that stratified grouped folds are not chronological and that the
  separate September temporal check predicts every row positive.
- Verified errors are not concentrated in observation quality or missing data;
  positive and negative score distributions overlap strongly.
- Identified 1,123 compatible scene-first 2023 rows with three positives, 1,120
  negatives, 41 scenes, and zero sample/scene/cell-date overlap. Kept this
  sampling design separate and froze thresholds before scoring its labels.
- Tested only two existing pre-specified candidates: weather/context HGB and
  12-component PCA logistic. Best grouped OOF trade-off was weather/context HGB
  at precision 0.3475 and recall 0.9556 (TN 37, FP 323, FN 8, TP 172).
- On the negative-rich stress cohort, best precision was PCA logistic at 0.00335
  with recall 1.0 (TN 227, FP 893, FN 0, TP 3). No candidate reached joint 90/90.
- Dataset V2 extraction remained active and unchanged. Sealed acceptance and
  South Africa holdout data were not accessed.
- Follow-up runtime snapshot: 90,693/600,000 rows, 6.95 rows/s sustained,
  6.79 rows/s over the latest 50 checkpoints, and approximately 20.4 hours ETA;
  exactly one wrapper/worker pair remained active.
- Earth Engine EECU quota was then reported completely exhausted. Stopped only
  worker PID 58172 and wrapper PID 74112. Final state: 94,008/600,000 rows,
  340 signed checkpoints, zero active extractors, and checkpoint state preserved.

### 2026-10-10: Independent saved-evidence reproducibility audit

- Trained no models and accessed neither sealed acceptance nor South Africa data.
- Recomputed 154 metric/confusion values across 14 saved evaluation/model cases;
  maximum absolute difference was 1.11e-16.
- Independently reproduced 84 seeded cluster-bootstrap endpoints; maximum
  absolute difference was 1.11e-16 and all invalid-replicate counts matched.
- Verified persisted per-row thresholds and predictions are authoritative at
  floating-point boundary rows; applying JSON thresholds to default-parsed CSV
  scores can change those exact-boundary decisions.
- Confirmed threshold-source descriptions and no joint 90/90 result. Documented
  that bootstrap intervals omit model-refit/threshold-selection uncertainty and
  that three-positive stress recall remains highly uncertain.

### 2026-10-10: Label-free partial extraction quality audit

- Verified all 340 checkpoint/data pairs against frozen signatures, SHA-256
  hashes, schemas, row counts, and exact sample-ID batches: 94,008 unique rows.
- Confirmed deterministic coverage only for 2018-05-01 through 2018-10-20:
  173 complete dates, zero partial dates, no 2019–2023 rows. Training remains
  prohibited; next batch is `2018_20181021_000000`.
- State composition differs from the full frozen 2018 sample by at most 0.041
  percentage points, but this does not correct temporal/year-order bias.
- Observation opportunity equals one for every extracted row, providing no
  filtering variation in this slice and no clear-view guarantee.
- Found 996 rows with dynamic source gaps: 864 all-ERA5, 386 all-SMAP, and 254
  missing both families. No labels, models, acceptance, or holdout data were used.

### 2026-10-10: Buffered-control chronological sensitivity

- Preserved canonical labels and froze a separate sensitivity requiring control
  distance >=2 cells and no target-window FIRMS detection in the control 3×3.
- Found 95/340 canonical controls in the common 170-anchor subset with a future
  3×3 detection. Preserved candidates supplied two buffered controls for 170
  anchors; canonical and buffered cohorts retained identical 33.3% prevalence.
- Used union dependency groups, a seven-day temporal gap, and October-onward
  outer evaluation: 88 fit events/55 groups, 58 evaluation events/39 groups,
  zero group or scene overlap, and 24 crossing events excluded.
- Froze five candidates and thresholds from three rolling chronological OOF
  windows before outer scoring. No held-out, South Africa, acceptance, or
  partial Dataset V2 rows were used.
- OOF selected combined PCA logistic. Canonical outer precision/recall/AP were
  0.3456/0.8103/0.4185; buffered were 0.3556/0.8276/0.4111.
- Predeclared contamination criteria failed: AP delta -0.0074 (paired group
  bootstrap 95% [-0.0695,0.0665]), precision delta +0.0100, recall 0.8276.
- Best observed buffered candidate was spectral PCA logistic at 0.3630 precision
  and 0.9138 recall, but it was not selected pre-outer and was not promoted.
- Independent saved-prediction audit reproduced all ten outer confusion/metric
  cases within 2.78e-17. No candidate reached joint 90/90.

### 2026-10-10: Onset-identifiability preregistered sensitivity

- Traced the target to date-only S-NPP type-0 FIRMS detections. Exact acquisition
  time and physical incident identity are discarded; issue date is derived from
  the future detection and permits lead zero.
- Preregistered a no-training sensitivity over the frozen buffered chronological
  outer predictions: positive lead 1–6, 90-day radius-2 quiet history for
  positives/controls, complete triplets, minimum 20 positive events/5 groups.
- Preserved the selected combined PCA model and persisted threshold exactly;
  no fitting, calibration, model selection, or rethresholding occurred.
- Of 58 positives, 13 had zero-day lead, 33 had prior radius-2 activity, and
  eight failed both. Fifty-one of 116 controls had prior radius-2 activity.
- Only 20 positive rows passed both conditions and only 15 complete triplets
  across 11 groups remained. The preregistered support gate failed.
- Withheld strict PR curves, confusion metrics, and group uncertainty rather
  than relaxing the protocol. No acceptance, South Africa, canonical test, or
  partial Dataset V2 data were accessed.

### 2026-10-10: Frozen 90/90 feasibility gate

- Reproduced the selected buffered chronological combined PCA result from saved
  row predictions: threshold 0.2746538374981203, TN 29, FP 87, FN 10, TP 48,
  precision 0.3556, recall 0.8276, AP 0.4111.
- Computed complete PR curves for all five candidates on buffered/canonical
  rolling chronological OOF and outer scores; outer curves were descriptive and
  could not change the frozen candidate or threshold.
- No rolling-OOF candidate had a simultaneous 90/90 threshold. Maximum precision
  at recall >=0.90 was 0.3662 (recall 0.9286); maximum recall at precision >=0.90
  was 0.1071 (precision 1.0).
- Generated the requested baseline, ledger, threshold-feasibility, label-validity,
  and final-results reports plus row-level selected predictions and curve figure.
- Trained no model, changed no threshold, and accessed neither acceptance nor the
  consumed South Africa holdout.

### 2026-10-10: Local-only WFIGS wildfire-discovery model

- Downloaded 64,555 WFIGS records for 2015–2017 into an isolated namespace;
  deduplicated counts were 19,480, 19,779, and 25,083. Signed Dataset V2 hashes
  remained unchanged and no Earth Engine/acceptance/South Africa data were used.
- Built complete causal history features for all 600,000 frozen opportunities;
  after the 30-day quiet rule, 529,943 rows and 1,419 positives remained.
- Selected among climatology, regularized/balanced logistic, and conservative
  HGB using pooled temporal OOF (2021 and 2022) before one-time 2023 scoring.
- Frozen logistic threshold 0.00163718 produced TN 49,115, FP 38,763, FN 31,
  TP 220; precision 0.00564, recall 0.8765, AP 0.01233, prevalence 0.00285.
- Balanced logistic/HGB reached recall 0.9203 but precision remained about
  0.0056. No candidate had a joint 90/90 threshold; calibration did not improve
  ranking. The experiment is actual WFIGS discovery prediction, not ignition.

### 2026-10-10: Local NASA POWER weather augmentation

- Open-Meteo ERA5 bulk acquisition was rate-limited and retained as an unused,
  resumable failed source attempt. A separately versioned NASA POWER protocol
  completed 210 annual tile/parameter responses and 907,380 block-days.
- Built issue−2-day 1/3/7/30-day temperature, precipitation, wind, and humidity
  windows for all complete local WFIGS cohorts.
- Used four rolling temporal OOF checks (2020–2023) and no outer/acceptance
  evaluation. Weather HGB improved AP from 0.01252 to 0.01516 (21.1%), below the
  preregistered 50% material criterion.
- Frozen weather HGB OOF point: threshold 0.00122624, TN 181,947, FP 168,124,
  FN 98, TP 886, precision 0.00524, recall 0.9004. No 70/70 or 90/90 threshold.
- No Earth Engine, sealed acceptance, or South Africa data were used.

### 2026-10-10: Local OpenTopography terrain augmentation

- Downloaded 20 SRTMGL3 tiles (755 MB) using the rotated key without storing it;
  derived elevation, slope, aspect, roughness, and nodata indicators for all
  123,962 frozen cells.
- Ran paired rolling temporal OOF on identical WFIGS+NASA POWER rows. Terrain
  HGB AP was 0.01385 versus 0.01381 for weather HGB, a 0.28% relative gain.
- Terrain HGB precision was 0.00538 at recall 0.9004; best precision at recall
  >=0.70 was 0.00824. No 70/70 or 90/90 threshold and no outer evaluation.

### 2026-10-11: Regional weekly (100 km block-week) aggregation

- Registered `config/regional_weekly_v1.json` before computing labels. Built a
  complete unsampled cohort: 355 blocks x 26 May–October weeks x 2018–2023 =
  55,380 rows from raw WFIGS (WF only, deduplicated) and NASA POWER block weather.
- Primary target (>=1 incident) prevalence 47.6% in development. Selected HGB on
  pooled rolling OOF 2020–2022: AP 0.880, precision 70.7% at recall 90.0%.
- One-time frozen 2023 evaluation: precision 69.9%, recall 88.6%, AP 0.873
  (TN 3,232, FP 1,656, FN 494, TP 3,848). Persistence baseline 71.6%/72.1%.
- Secondary busy-week target (>=5): 2023 precision 43.2%, recall 90.0%, AP 0.763.
- 70/70 reached on OOF for the primary target; 90/90 not reached. Sealed 2024
  not opened; 2023 now consumed for this task. See `REGIONAL_WEEKLY_V1.md`.
