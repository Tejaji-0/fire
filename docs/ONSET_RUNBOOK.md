# Canonical Event-First EMIT Runbook

## Fast artifact-only reproduction

1. Install dependencies: `python -m pip install -r requirements.txt`.
2. Open and run the two notebooks in `notebooks/` from top to bottom.
3. Run the VS Code task **Validate ISEF release**.
4. Run **Build ISEF paper and manifest**.
5. Run **Onset research demo** and open [the local atlas](http://127.0.0.1:8876/).

Artifact-only reproduction does not require Earth Engine credentials and does not
refit models or select new thresholds.

## Full extraction and model workflow

Full acquisition requires authenticated Earth Engine access to the user's own
research project and local FIRMS archives. Never print or copy credentials into
this repository.

1. Run **Extract event-matched EMIT cells**.
2. Verify `data/processed/event_first_onset/pre_forecast_scene_matches.csv` and
   all `spectral_candidates/` checkpoints are complete.
3. Run **Finish event-first research model**. It creates controls, refreshes
   labels, trains fixed ablations, evaluates once, and generates the report/poster.
4. Preserve any existing evaluated artifact directory before defining a new
   experiment. The trainer deliberately refuses overwrite.

## Canonical evidence

- `artifacts/event_first_onset/model_cohort.csv`
- `artifacts/event_first_onset/feasibility.json`
- `artifacts/event_first_onset/evaluation.json`
- `artifacts/event_first_onset/test_predictions.csv`
- `artifacts/event_first_onset/production_readiness.json`
- `release/manifest.json`

The cohort SHA-256 in `evaluation.json` must match the cohort file. Support counts
must match `feasibility.json`. The release builder fails if paper values differ
from sealed metrics.

## Interpretation

This is a selected retrospective research sample, not a public warning service.
The combined model did not improve average precision over weather alone. Only
nine positive test cell-dates were available. Labels include vegetation fires
that may be agricultural or prescribed, and no-detection does not prove absence.
