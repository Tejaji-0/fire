# Event-First EMIT Vegetation-Fire Onset Study

Canonical ISEF research package for a retrospective seven-day vegetation-fire
onset experiment using genuine NASA EMIT reflectance and pre-date weather.

## Result

The future-year sampled test contained **810 cell-dates and nine positives**.
Weather-only average precision was **0.0279**; EMIT-only was **0.0212**; combined
was **0.0250**. The combined model did not beat weather alone. Its 100% recall
came with 2.02% precision and a 54.56% false-positive rate.

**Conclusion:** this selected sample does not establish a general hyperspectral
benefit or an operational fire-warning model. Operational alerts are disabled.

### Final leakage-corrected optimization

Six fixed grouped candidates were compared without rescoring the inspected 2024
test. An initial perfect result was invalidated because image-age missingness
encoded case/control role. After deriving image age uniformly, the selected
`summary_hgb` model reached **34.57% precision and 93.33% recall** on reused,
event-enriched validation (TP 28, FP 53, FN 2, TN 7). This is development-only,
not independent acceptance; neither 80/80 nor 90/90 was achieved. See
[FINAL_RESULTS.md](FINAL_RESULTS.md) and [FINAL_METRICS.json](FINAL_METRICS.json).

### Independent South Africa acceptance gate

The frozen v2 model was evaluated once on an outcome-independent 2024 South
Africa holdout: **0.381% precision, 92.0% recall**, TP 23, FP 6,011, FN 2,
TN 460 across 6,496 eligible cell-dates. Only 25 positives were available, below
the 100-positive support gate. **Acceptance failed; no further tuning may use this
holdout.** See [EXPERIMENT_LOG.md](EXPERIMENT_LOG.md).

## ISEF deliverables

- [Final paper](docs/ISEF_PAPER.md)
- [Canonical detailed report](docs/EVENT_FIRST_ONSET_PAPER.md)
- [Submission checklist](release/ISEF_CHECKLIST.md)
- [Cohort/provenance notebook](notebooks/01_isef_release_workflow.ipynb)
- [Results/figures notebook](notebooks/02_results_and_figures.ipynb)
- [Interactive research atlas](web/onset/index.html)
- [Poster PDF](artifacts/event_first_onset/poster.pdf)

Run **Build ISEF paper and manifest** to produce the final PDF and checksummed
release manifest. Replace all identity/date placeholders before submission.

## Setup

```powershell
git lfs install
git lfs pull
python -m pip install -r requirements.txt
```

Prepared-artifact reproduction does not require credentials. New Earth Engine
extraction requires the user's own authenticated research project.

Canonical models, prepared event-first/EMIT evidence, predictions, and PDFs use
Git LFS. Raw archives remain local and excluded. Before pushing, run
`git lfs fsck` and confirm `git lfs ls-files` lists the release payload.

## Validate

Use the VS Code tasks:

1. **Validate ISEF release**
2. **Build ISEF paper and manifest**
3. **Onset research demo**

Then open `http://127.0.0.1:8876/`.

## Reproduce acquisition and training

1. **Extract event-matched EMIT cells**
2. **Finish event-first research model**

The canonical pipeline is intentionally fail-closed: incomplete extraction,
stale cohort hashes, split leakage, or overwritten evaluation artifacts stop the
workflow.

## Repository layout

| Path | Purpose |
| --- | --- |
| `data/pipeline/` | Event matching, EMIT extraction, controls, labels |
| `train_event_first_onset.py` | Canonical ablation training/evaluation |
| `models/onset_classifier.py` | Shared Lightning classifier and metrics |
| `artifacts/event_first_onset/` | Sealed cohort, models, results, predictions, poster |
| `notebooks/` | Executable reproducibility workflows |
| `docs/` | Final and canonical research papers |
| `web/onset/` | Accessible evidence-first map |
| `tests/` | Focused canonical regression tests |
| `release/` | Final PDF, figures, tables, manifest, checklist |

## Scientific scope

FIRMS type-0 labels may include agricultural or prescribed vegetation fires and
are not exact ignition timestamps. Lack of detection is not proof of absence.
The test sample is not worldwide representative and has only nine positives.
Scores are uncalibrated research outputs, not operational probabilities.
