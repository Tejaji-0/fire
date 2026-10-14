# Onset Identifiability Audit V1

## Finding

The current event-first target is identifiable as **future observed vegetation-
fire detection**, not verified new wildfire onset. The local FIRMS index retains
only 5 km cell, date, type-0 filtering, and nominal/high-confidence filtering.
It discards acquisition time and has no physical incident identifier. Issue dates
are derived backward from the future detection with hash-assigned lead 0–6 days.

This is the highest-impact remaining scientific bottleneck because strict onset
eligibility cannot be evaluated with adequate positive support, regardless of
model architecture.

## Identifiability and availability audit

| Concern | Evidence | Severity | Falsifiable test | Result |
| --- | --- | --- | --- | --- |
| Positive target semantics | `data/pipeline/label_emit_onset.py:index_archive` stores only cell/date; `match_onsets_to_emit.py:candidates` hashes a cell-date as `event_id`. Type-0 includes non-wildfire vegetation fires. | Critical | Require positive lead and 90-day radius-2 quiet history using the frozen FIRMS index. | Only 20/58 outer positives pass both; the target is not verified wildfire onset. |
| Within-day ordering | FIRMS `acq_date` is retained but acquisition time is discarded; 13/58 outer positives have lead 0. | Critical | Exclude lead-0 positives without changing scores or threshold. | Positive support falls before any performance test. |
| Prior/recurrent activity | Canonical quiet history is 30 days and radius 1. | Critical | Query radius 2 for 90 days before the observed positive date. | 33/58 positives have prior activity; eight also have lead 0. |
| Negative eligibility | Controls are detection-free under a finite index/window; no-detection does not certify observation opportunity. | High | Apply the same 90-day radius-2 history test to controls and retain complete triplets. | 51/116 controls have prior activity; only 15 complete triplets remain. They are not confirmed non-fire opportunities. |
| Outcome anchoring | `prediction_date = observed_onset_date - hash(event_id)%7`. | Critical | Use only already frozen chronological predictions; prohibit refitting/rethresholding. | Threshold remained unchanged; the sensitivity failed support before metrics. |
| EMIT timing | `match_event` requires scene end before issue and age <=30 days. | Low computational leakage; high operational uncertainty | Verify metadata timing and prospectively measure publication latency. | Computational timing passes; operational availability is unverified. |
| ERA5 timing | `extract_scene` uses `[issue-30d, issue)`. | Low computational leakage; high operational uncertainty | Confirm issue-date exclusion and prospectively record availability. | Window excludes issue date; retrospective publication latency is unverified. |
| MODIS timing | Land cover is acquisition-year minus two. | Low leakage; moderate semantic mismatch | Compare acquisition and issue years around January. | Conservative but not consistently issue-year minus two. |
| Dependency isolation | Union groups connect shared scenes, nearby positive cell-dates, and reused control cells. | Moderate residual incident uncertainty | Seven-day-gap chronological group/scene-disjoint split. | Group/scene overlap is zero, but no physical incident IDs exist. |
| Sampling/prevalence | Event-first cohorts are one positive to two selected controls. | Critical for precision | Compare to natural-prevalence opportunities without merging populations. | Negative-rich stress precision collapsed; Dataset V2 remains incomplete. |
| Geography/season | Development is Australia/India 2023; strict outer period is October onward. | High | Multi-year, multi-region natural-prevalence temporal evaluation. | Not available in complete verified data. |

## Preregistered experiment

`onset_identifiability_sensitivity_v1` used only the 174 frozen buffered outer
predictions for the pre-outer-selected combined PCA logistic model. The threshold
remained 0.2746538374981203. No fitting, calibration, candidate selection, or
threshold selection occurred.

Strict eligibility required:

- Positive lead between one and six days.
- No qualifying FIRMS event within radius two cells during the 90 days before
  the positive observed date.
- No qualifying FIRMS event within radius two cells during the 90 days before
  each control issue date.
- One eligible positive and both eligible buffered controls in an event triplet.

The preregistered gate required at least 20 positive events and five dependency
groups. Material bottleneck criteria and 90/90 rules were frozen before querying
the history windows.

## Result

| Stage | Events/rows |
| --- | ---: |
| Frozen outer positive events | 58 |
| Positive lead 1–6 | 45 |
| Positive 90-day radius-2 quiet | 25 |
| Positives passing both | 20 |
| Complete triplets with eligible controls | **15** |
| Strict dependency groups | 11 |

The 20-event support gate failed. Precision-recall curves, confusion matrices,
and group uncertainty for the strict subset were therefore withheld. The
protocol was not relaxed after observing support.

This result confirms outcome-label identifiability as a primary bottleneck but
does not estimate how much strict labels would improve performance. No 90/90
claim is possible.

## Confirmed facts

- The model predicts a future qualifying FIRMS detection, not verified ignition.
- Exact within-day ordering and physical incident association are unavailable.
- Zero-day leads and prior radius-2 activity affect much of the outer positive
  support.
- Strict controls remain detection-free examples, not confirmed non-fire
  opportunities, because observation availability is unknown.
- No model was trained and no historical label was changed.

## Unresolved evidence

A valid wildfire-onset experiment needs incident-linked wildfire identifiers,
discovery/ignition timestamps, observation-opportunity history for every quiet
day and negative, natural-prevalence opportunities, prospective feature
availability timestamps, and substantially more independent strict positives.

Dataset V2 is designed around WFIGS incident discoveries and natural sampling,
but its feature extraction is stopped at the nonrepresentative 2018 partial
slice. After EECU quota restoration, resume unchanged from
`2018_20181021_000000`; do not train until 2018–2023 coverage is complete.

Artifacts under `artifacts/onset_identifiability_sensitivity_v1/` contain the
preregistration, frozen per-row predictions, row eligibility, support flow,
withheld-metric rationale, forensic audit, and hashes.

```text
python -m scripts.run_onset_identifiability_sensitivity_v1
python -m scripts.audit_onset_identifiability_sensitivity_v1
python -m unittest tests.test_onset_identifiability_sensitivity_v1 -v
```
