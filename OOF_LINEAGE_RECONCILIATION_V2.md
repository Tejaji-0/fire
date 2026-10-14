# OOF Lineage Reconciliation V2

## Populations

| Population | Years | Rows | Positives | Negatives | Prevalence |
| --- | --- | ---: | ---: | ---: | ---: |
| Full fit cohort | 2018–2023 | 529,943 | 1,419 | 528,524 | 0.2678% |
| Pooled rolling OOF | 2020–2023 | 351,055 | 984 | 350,071 | 0.2803% |

The difference is entirely the frozen rolling-fold design. The first check year
is 2020, so 2018–2019 (178,888 rows) are training-only and correctly have no OOF
prediction. No row was excluded from OOF because of MODIS availability, weather
availability, label, or geography. All 11 states occur in both populations;
state shares differ only slightly because two years are absent from OOF.

Every OOF row has exactly one prediction from each of five candidates, and every
non-OOF row has zero. Each model fit uses years strictly earlier than its check
year. No positive incident identifier overlaps a fold's fit and check sets.
Spatial blocks can recur in different years by design; this is temporal OOF,
not geographic holdout.

## Recomputed selected result

For `weather_modis_hgb` at threshold `0.0012551429229061706`:

| TN | FP | FN | TP | Precision | Recall | AP |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 188,947 | 161,124 | 98 | 886 | 0.5469% | 90.0407% | 0.0139154 |

All five AP values, PR curves, and threshold matrices were independently
recomputed from saved row scores. Class 1 is positive and every row has weight
one. A previously documented one-row float-serialization boundary is handled by
the persisted decision and does not change the conclusion.

Candidate and threshold selection both used the pooled OOF labels. No outer,
2024, 2025, or South Africa labels were used. Therefore these are valid
development OOF metrics for this population, but not untouched deployment
validation. The threshold estimate is not from a separate calibration set.

## Row lineage

`artifacts/local_opportunity_lineage_v2/complete_row_lineage.csv.gz` contains
every fit-cohort row with source IDs, date-only issue semantics, cell and state,
label rule, horizon, minimum lead, MODIS observation date/availability, all five
OOF scores and decisions where eligible, fit-year provenance, and an explicit
exclusion reason otherwise. Unknown ignition times and fire-observation histories
remain unknown rather than inferred.

The target is future WFIGS discovery, not verified ignition. Minimum nominal
lead is zero days. Negative rows lack sufficient active-fire observation evidence
because FIRMS swath opportunity was not part of the population. Documented
containment intervals identify some continuing fires, but this does not justify
removing or relabeling difficult negatives.

The 47-row deterministic trace sample spans every TP/FP/FN/TN class and check
year, plus known-active, missing-MODIS, and FIRMS-linked cases. Supported classes
include continuing fire, later satellite detection, satellite detection before
registry discovery, ambiguous incident, and negative without sufficient
observation evidence. No row is classified as verified ignition.

## Interpretation and next experiment

The sub-1% precision is not explained by duplicate rows, class inversion,
weighting, join errors, prediction multiplicity, or the fit/OOF population
difference. It reflects weak ranking at natural prevalence under an ambiguous
discovery-proxy target. Event-enriched EMIT results remain a separate experiment
and are not comparable deployment estimates.

The next experiment requires a temporally valid ignition-opportunity source,
preferably authorized event-level lightning observations. A small FPA-FOD pilot
is the fallback for independent incident corroboration once its official archive
is accessible. No acceptance scoring or new model fit is justified before source
timing, inference availability, and coverage are established. The 90/90 target
remains unmet and unchanged.
