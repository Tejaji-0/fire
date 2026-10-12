# Experiment Log

## Canonical event-first study

- Target: seven-day S-NPP observed vegetation-fire onset after a 30-day quiet
  target/eight-neighbor history on 5 km cells.
- Development: 450 training rows / 150 positives / 90 proxy groups; 90 reused
  validation rows / 30 positives / 15 proxy groups.
- Existing inspected 2024 sample: 810 rows / 9 positives. Weather-only AP 0.0279;
  combined precision 2.02%, recall 100%. Not reused for new candidate scoring.

## Final optimization v1 — invalidated

- Six fixed grouped candidates appeared to achieve perfect OOF and validation.
- Audit found `image_age_days` present for all positives and missing for all
  controls. The imputer missingness indicator encoded case/control role.
- Preserved under `artifacts/final_optimization_v1`; not eligible evidence.

## Final optimization v2 — leakage corrected

- Same candidates, folds, seed, and selection rules.
- Image age derived uniformly from issue/acquisition timestamps for every row.
- Selected `summary_hgb`, threshold 0.15419298718664945.
- Reused validation: precision 34.57%, recall 93.33%, TP 28, FP 53, FN 2,
  TN 7. No 80/80 or 90/90 threshold; acceptance not attempted.
- Cross-sensor NOAA-20 audit explained only one of 53 false positives.
- Positive top-ranked within matched triplet for 36.7% of events versus 33.3%
  random baseline, indicating weak local signal.

## Independent holdout v1 — South Africa 2024

- Model, features, threshold, and hashes frozen before holdout labels.
- Metadata-only sampling: 382 scenes, 16,810 unique cell/date rows; zero overlap
  with canonical scenes or cell/dates. No FIRMS files read at protocol freeze.
- Quality eligible/model scored before labels: 8,774 rows.
- Quiet-history eligible final evaluation: 6,496 rows / 25 positives / 61
  acquisition-date groups.
- One-time frozen-threshold result: precision 0.381%, recall 92.0%, accuracy 7.44%,
  F1 0.759%; TN 460, FP 6,011, FN 2, TP 23.
- Positive-support gate (minimum 100) failed; 90/90 precision/recall gate failed.
- Approximate group-bootstrap 95% intervals: precision 0.197%–0.566%, recall
  83.3%–100%, F1 0.393%–1.126%.
- Holdout prevalence 0.385% versus matched-development prevalence 33.3%; observed
  FPR 92.89%. Result preserved and sealed; no subsequent tuning is permitted.

## Acceptance decision

**NOT ACCEPTED. 90/90 was not achieved.** The current matched development cohort
is unsuitable for estimating natural-prevalence deployment precision. The next
model requires a newly constructed, observation-aware multi-country development
cohort with incident/ignition evidence, substantially more positive events, and
another country/year reserved before development.
