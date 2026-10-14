# Dataset V2 Audit

Status: **feature extraction incomplete; label-only development audit complete**

This audit covers all 600,000 frozen 2018–2023 uniform opportunities before VIIRS observation and lagged-vegetation eligibility. It is not a substitute for the completed modeling cohort.

| Year | Sampled | Quiet | Positive rows | Unique incidents | Sampled prevalence |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2018 | 100,000 | 89,646 | 197 | 208 | 0.1970% |
| 2019 | 100,000 | 89,242 | 238 | 246 | 0.2380% |
| 2020 | 100,000 | 86,943 | 289 | 301 | 0.2890% |
| 2021 | 100,000 | 87,544 | 222 | 235 | 0.2220% |
| 2022 | 100,000 | 88,439 | 222 | 234 | 0.2220% |
| 2023 | 100,000 | 88,129 | 251 | 275 | 0.2510% |

Total sampled prevalence before observation/vegetation filtering: **0.2365%**.
Quiet-eligible prevalence before observation/vegetation filtering: **0.2678%**.
Unique positive WFIGS incidents represented: **1,499**.

WFIGS discovery is a reported timestamp, not exact ignition. Initial coordinates can be uncertain; records are deduplicated by UniqueFireIdentifier and the earliest valid discovery. No-detection can reflect incomplete incident reporting. VIIRS observation eligibility and vegetation filters remain pending, so these are not final cohort counts.

The sealed 2024 acceptance JSONL was not opened; only its metadata checksum and file size were checked.

## Partial feature extraction audit

The 94,008 preserved rows and 340 checkpoints are hash/signature/sample-ID
valid, but contain only 2018-05-01 through 2018-10-20. All 2019–2023 rows and
the final 11 dates of 2018 are absent. The partial rows are therefore forbidden
for training or evaluation.

All extracted rows pass the implemented VIIRS observation-opportunity rule, so
that rule has no filtering variation in this slice. Dynamic predictor gaps
affect 996 rows: 864 have all ERA5 fields missing, 386 have all SMAP fields
missing, and 254 have both. See `DATASET_V2_PARTIAL_AUDIT.md`.
