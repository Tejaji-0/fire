# Dataset V2 Results — Incomplete Extraction Fallback

## Status

**90/90 achieved: NO. No Dataset V2 model was trained. Acceptance was not evaluated.**

The full cohort definition remains frozen at 600,000 development opportunities. At report time, 94,008 rows (15.668%) had valid feature checkpoints. Partial rows were not used as a smaller replacement cohort.

## Label-only development audit

Across all frozen 2018–2023 opportunities, WFIGS matching found 1,419 positive rows and 1,499 unique positive incidents before VIIRS observation and lagged-vegetation filtering. Sampled prevalence was 0.2365%; quiet-eligible prevalence was 0.2678%.

These are not final modeling counts. WFIGS discovery is not exact ignition, coordinates and reporting can be uncertain, and locations with no incident record are not proven non-fires.

## Runtime evidence

The original extractor completed 1,625 rows, then showed zero progress/CPU/disk I/O over three snapshots. Initial healthy throughput implied 16.46 hours; wall-clock throughput including the stall implied 15.95 days. Checkpoint resume was hash-verified safe.

A rejected combined-reduction benchmark changed feature semantics and was slower cold. A bounded unchanged-expression benchmark reproduced all 25,000 compared values on 500 rows within 5.7e-14, with zero timeouts, in 2.60 seconds (192.30 rows/s). This benchmark did not guarantee sustained throughput; ongoing checkpoints remain authoritative.

## Acceptance firewall

The sealed 2024 file contains 41,504 deduplicated incidents and SHA-256 `089a3ff470bcbc65dc9de83daf92eb29a302ee900a7de7ef015a5171915d3e5f`. Development code did not open its records. No acceptance metrics exist.

## Existing complete data reuse

Repository inventory identified the event-first EMIT cohort as the best complete development source while Dataset V2 extraction continues. A corrected 540-row development-only run compared logistic regression and `summary_hgb` with incident-grouped OOF, late-year temporal, and leave-region-out checks.

Grouped OOF `summary_hgb` produced precision 0.3352 and recall 0.9944 at one frozen threshold; logistic produced precision 0.3432 and recall 0.9056. Neither achieved joint 90/90. Late-year checks predicted every row positive, confirming that the older event-enriched cohort is diagnostic rather than operational.

This is not a Dataset V2 result and did not use partial V2 rows or held-out labels. See `EXISTING_DATA_INVENTORY.md` and `EXISTING_DATA_REUSE_RESULTS.md`.

## Precision-failure diagnostics

False positives were broad across regions, months, and dependency groups and were not explained by observation quality or feature missingness. Two pre-specified alternatives were tested. Weather/context HGB gave the strongest enriched-development trade-off at precision 0.3475 and recall 0.9556 (TN 37, FP 323, FN 8, TP 172).

On a separate, compatible, non-overlapping 2023 scene-first cohort with three positives and 1,120 negatives, PCA logistic had the highest precision at 0.3348% with recall 1.0000. Thresholds were frozen from event-first grouped OOF before stress scoring. No evaluation reached joint 90/90. See `EXISTING_DATA_DIAGNOSTICS_V2.md`.

## Reproducibility audit

An independent no-training audit reproduced 154 saved metric/confusion values and 84 bootstrap endpoints across 14 evaluation/model cases. Maximum absolute differences were 1.11e-16 for metrics and 1.11e-16 for bootstrap endpoints. Bootstrap intervals condition on saved scores and selected thresholds; they do not include model-refit or threshold-selection uncertainty. Three-positive stress recall remains highly uncertain. See `REPRODUCIBILITY_AUDIT_V3.md`.

## Partial extraction quality

All 340 checkpoint/data pairs reproduce their frozen signatures, hashes, schemas, row counts, and sample IDs. Coverage is sequential: 94,008 rows from 2018-05-01 through 2018-10-20, all in 2018, with no 2019–2023 rows. The partial set is forbidden for training or evaluation.

Observation opportunity equals one for every extracted row and therefore provides no filtering variation in this slice. 996 rows have dynamic source gaps; 864 lack all ERA5 fields and 386 lack all SMAP fields. The next frozen resume batch is `2018_20181021_000000`. See `DATASET_V2_PARTIAL_AUDIT.md`.

## Buffered-control chronological sensitivity

Forensic analysis found 95 of 340 canonical controls in the common-anchor subset had a target-window FIRMS detection in their 3×3 neighborhood. A separate buffered sensitivity removed this ambiguity while preserving two controls per positive and identical anchors.

The OOF-selected combined PCA model produced buffered chronological precision 0.3556 and recall 0.8276. AP changed by -0.0074 versus the paired canonical definition, so predeclared material-improvement criteria failed. No candidate achieved joint 90/90. The cohort remains event-enriched and non-operational. See `BUFFERED_CONTROL_SENSITIVITY_V1.md`.

## Onset identifiability

The event-first target is a future qualifying S-NPP type-0 vegetation-fire cell-date, not verified new wildfire onset. Exact FIRMS acquisition time and incident identity are unavailable, and lead zero is permitted. A preregistered no-training sensitivity required positive lead, 90-day radius-2 quiet history, and complete eligible triplets at the unchanged frozen threshold.

Only 20 of 58 positive rows passed the strict positive rules, and only 15 complete triplets across 11 groups remained. This failed the predeclared 20-event gate, so strict PR/confusion metrics were withheld. Outcome-label identifiability is the primary scientific bottleneck; its performance effect is not estimable from current support. See `ONSET_IDENTIFIABILITY_AUDIT_V1.md`.

## Frozen 90/90 feasibility

Complete rolling-OOF PR curves show no candidate threshold with precision and recall both at least 90%. The best OOF precision at recall >=90% is 36.62%; the best OOF recall at precision >=90% is 10.71%. The selected chronological outer confusion remains TN 29, FP 87, FN 10, TP 48 at its unchanged threshold. See `reports/90_90/THRESHOLD_FEASIBILITY.md` and `reports/90_90/FINAL_RESULTS.md`.

## Local actual-wildfire discovery model

A separate no-Earth-Engine experiment used the complete frozen opportunity frame and causal 2015–2023 WFIGS history. Temporal OOF selected `logistic_c01` before one-time 2023 scoring. At natural prevalence 0.2848%, the frozen result was precision 0.5643%, recall 87.6494%, AP 0.01233, with TN 49,115, FP 38,763, FN 31, and TP 220. This predicts WFIGS wildfire discovery, not ignition, and does not reach 90/90. See `LOCAL_HISTORY_MODEL_V1.md`.

## Local weather augmentation

NASA POWER pre-issue weather improved rolling temporal OOF AP by 21.1% over history logistic. Selected weather HGB precision at recall >=90% was 0.5242%; best precision at recall >=70% was 0.8346%. No 70/70 or 90/90 threshold existed, and no new outer or acceptance evaluation was performed. See `LOCAL_WEATHER_AUGMENTATION_V1.md`.

## Local terrain augmentation

SRTM elevation, slope, aspect, and roughness improved paired weather-HGB AP by only 0.28%. Terrain HGB precision at recall >=90% was 0.5379%; best precision at recall >=70% was 0.8237%. No 70/70 or 90/90 threshold existed. See `LOCAL_TERRAIN_AUGMENTATION_V1.md`.

## Reproduction

```text
python -m scripts.build_dataset_v2 --prepare-only --resume
python -m scripts.resume_dataset_v2_bounded --deadline-ms 120000 --retries 2
python -m scripts.audit_dataset_v2_labels
python -m scripts.build_dataset_v2_fallback_report
python -m scripts.run_existing_data_reuse_evaluation
python -m scripts.run_existing_data_alternatives_v2
python -m scripts.analyze_existing_data_errors_v2
python -m scripts.audit_saved_metrics_v3
python -m scripts.audit_dataset_v2_partial_features
python -m scripts.audit_buffered_control_sensitivity_v1
python -m scripts.audit_onset_identifiability_sensitivity_v1
python -m scripts.build_90_90_evidence
python -m scripts.audit_local_history_model
python -m unittest discover -s tests -v
```

## Blocker and next action

Feature extraction must finish for every frozen 2018–2023 opportunity before label/feature eligibility, cohort construction, temporal OOF training, PR analysis, or confusion metrics are valid. Continue only from verified checkpoints. Do not tune on or open the sealed 2024 labels.
