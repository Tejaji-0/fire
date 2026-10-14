# ISEF Submission Package

## Research question

Can measured pre-forecast NASA EMIT hyperspectral reflectance and weather
predict a qualifying vegetation-fire detection within seven days, and do the
available labels support a claim about new wildfire onset?

## Principal result

No valid evaluation achieved 90% precision and 90% recall at the same frozen
threshold. The pre-outer-selected chronological combined PCA logistic model
reached 35.56% precision and 82.76% recall (TN 29, FP 87, FN 10, TP 48) on an
event-enriched October-onward cohort containing 58 positive cell-dates across
39 dependency groups. This is not deployment precision.

The leading scientific bottleneck is label identifiability. The target is a
future date-level FIRMS type-0 vegetation-fire detection, not verified wildfire
ignition. A preregistered strict-history sensitivity retained only 15 complete
event triplets, below its 20-event support gate, so strict performance metrics
were withheld.

A separate actual-wildfire discovery model used 529,943 natural-prevalence WFIGS
opportunities with temporal selection and no Earth Engine. Its frozen 2023 result
was 0.564% precision and 87.65% recall (49,115 TN, 38,763 FP, 31 FN, 220 TP).
This is the strongest deployment-relevant local result and also fails 90/90.

NASA POWER weather improved rolling temporal AP by 21.1%, but precision at 90%
recall remained 0.524% and no 70/70 threshold existed. This model is frozen only
for a future authorized evaluation; no outer or acceptance scoring was performed.

## Package contents

- `paper/`: paper source/PDF, abstract, and project summary.
- `forms/`: rules/forms checklist; signed official forms are not fabricated.
- `reports/`: final results, bottlenecks, and focused scientific audits.
- `code/`: frozen experiment/audit scripts and configurations.
- `artifacts/`: compact frozen predictions, thresholds, curves, matrices,
  model artifacts, eligibility audits, and inner manifests.
- `tests/`: focused metric/split/threshold tests.
- `environment/`: dependencies, environment, citation, provenance, and AI
  assistance disclosure.
- `manifest.json`: SHA-256 and byte size for every package file.

Raw data, the 20+ GiB local cache, Dataset V2 checkpoints, consumed South Africa
holdout, and sealed acceptance labels are intentionally excluded. Provenance and
acquisition instructions replace redistributed source data.

## Independent verification

From this directory with Python 3.10+ and dependencies installed:

```powershell
python verify_submission.py
python -m unittest discover -s tests -q
```

The verifier checks every package hash and independently reproduces frozen
threshold decisions, confusion counts, precision, recall, and strict-support
counts from row-level CSV files.

## Manual completion before fair submission

- Replace school, mentor, fair/category, and project-date placeholders.
- Obtain the official forms and truthful signatures required by the affiliated
  fair/SRC; do not backdate forms.
- Confirm which ISEF rules year applies and run the official Rules Wizard.
- Complete the official abstract/category entry if required.
- Review and submit the AI-assistance disclosure under current fair policy.

`operationally_ready` remains false and `acceptance_evaluated` remains false.
This software must not guide emergency decisions.
