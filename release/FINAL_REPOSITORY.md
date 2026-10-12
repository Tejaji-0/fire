# Final Repository Contents

## Canonical study

Event-first genuine-EMIT vegetation-fire onset comparison by **Sri Narayana
Tejaji Panda**. The measured result is retained honestly: combined EMIT+weather
did not exceed weather-only average precision in the selected future-year sample.
This repository is research-only and not operationally validated.

## Included in Git / Git LFS

- Canonical source, focused tests, accessible frontend, notebooks, papers, and
  release scripts in ordinary Git.
- `artifacts/event_first_onset/**` in Git LFS, including trained checkpoints,
  preprocessors, predictions, cohort, evaluation, poster, and training records.
- `data/processed/event_first_onset/**` in Git LFS.
- `data/processed/emit_onset/**` in Git LFS, including measured EMIT exports,
  scene metadata, labels, and the local 5-km FIRMS index.
- Final paper PDF in Git LFS.
- Leakage-corrected final optimization v2 checkpoint, preprocessing pipeline,
  OOF predictions, validation predictions, calibration diagnostics, figures,
  exact final metrics, and the explicitly invalidated v1 audit.
- A SHA-256/byte-size release manifest covering every canonical included file.

## Excluded

- `data/raw/**` remains local and ignored. It is approximately 20.97 GB and is
  not required for artifact-only reproduction; full acquisition requires source
  downloads under provider terms.
- Superseded LFMC, old occurrence, post-hoc target searches, smoke data, failed
  runs, caches, and duplicate generated artifacts were removed. Git history is
  the recovery path for previously tracked source.
- Credentials, tokens, Earth Engine state, and local environment secrets are not
  included.

## Manual submission steps

1. Fill school, teacher/mentor, fair/category, and project-date placeholders.
2. Execute both notebooks in a working clean VS Code kernel.
3. Confirm local ISEF forms and assistance disclosures.
4. Test the booth machine; the Leaflet basemap requires network access.
5. Commit and push with Git LFS installed, then verify `git lfs ls-files` and
   GitHub release download behavior.
