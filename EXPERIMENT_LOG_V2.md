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
