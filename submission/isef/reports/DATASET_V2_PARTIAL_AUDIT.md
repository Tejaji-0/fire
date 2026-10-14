# Dataset V2 Partial Extraction Audit

## Scope

This is a label-free pipeline diagnostic over the 94,008 rows preserved before
Earth Engine EECU quota exhaustion. It does not build labels, train a model,
select features or thresholds, access South Africa, or open sealed 2024 records.

## Integrity

All 340 checkpoint JSON files have exactly one matching feature CSV. Every
checkpoint signature matches the frozen config, source manifest, and sampling
manifest. Every CSV SHA-256, row count, schema, and frozen batch sample-ID set
matches. The files contain 94,008 unique sample IDs and one 50-feature schema.

The next frozen batch is `2018_20181021_000000`. Resume must use the unchanged
bounded command after quota restoration:

```text
python -u -B -m scripts.resume_dataset_v2_bounded --deadline-ms 120000 --retries 2
```

## Coverage and bias

Extraction is deterministic and sequential, not a representative subsample:

- Present: 94,008/100,000 frozen 2018 opportunities (94.008%).
- Date span: 2018-05-01 through 2018-10-20.
- Complete dates: 173; partially completed dates: zero.
- Missing 2018 dates: October 21–31 (5,992 rows).
- 2019–2023: zero extracted rows.

State proportions remain close to the frozen 2018 sample; the maximum absolute
share difference is 0.041 percentage points. This does not remove the decisive
year/date-order bias. These rows are invalid for training, model selection,
temporal evaluation, prevalence estimation, or class-performance claims.

## Observation opportunity

`observation_opportunity` is non-null and equals one for all 94,008 rows. Thus
the frozen VIIRS rule has no filtering variation in the extracted 2018 slice.
This passes the implemented rule but must not be interpreted as proof of a
clear active-fire view; the protocol already defines it as a limited audit
proxy, not a predictor.

## Feature missingness

No infinite values were found. Dynamic missingness is sparse but structured:

- 996 rows (1.06%) have at least one ERA5 or SMAP value missing.
- 864 rows have all 36 ERA5 values missing.
- 386 rows have all six SMAP values missing.
- 254 rows have both complete ERA5-family and SMAP-family gaps.

Affected rows are concentrated in CA, WA, OR, UT, and five NV rows and are
distributed across dates; no date has more than 12 affected rows. This is
consistent with coarse-grid spatial/coastal edge coverage rather than a failed
daily extraction. The conclusion is diagnostic, not causal. The frozen training
pipeline may impute these values only after complete cohort construction; rows
must not be selectively dropped now.

## Scientific consequence

The partial extraction is hash-safe and resume-ready but scientifically
nonrepresentative. Its only valid uses are checkpoint integrity, extraction
coverage, observation-rule, missingness, and quota/resume diagnostics. The next
scientifically valid experiment remains completion of the unchanged 2018–2023
natural-prevalence cohort followed by the frozen temporal protocol.

Machine-readable evidence is under `artifacts/dataset_v2_partial_audit_v1/`.

```text
python -m scripts.audit_dataset_v2_partial_features
python -m unittest tests.test_dataset_v2_partial_audit -v
```
