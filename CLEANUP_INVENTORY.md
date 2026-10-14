# Cleanup Inventory and Dry Run

Generated before any deletion. Current worktree changes are preserved.

## Required in the minimal ISEF submission

- Final paper source/PDF, abstract, project summary, forms checklist, and README.
- Final scientific reports for buffered chronology, onset identifiability,
  reproducibility, and Dataset V2 partial status.
- Frozen configs, scripts, row-level predictions, thresholds, PR curves,
  confusion matrices, audits, tests, environment, citation, and manifests.

## Required in the research repository for full reproduction

- Canonical source under `data/pipeline`, `labels`, `models`, and `scripts`.
- Verified prepared EMIT/event-first data, FIRMS index, model artifacts,
  checkpoints, tests, configs, and historical manifests.
- Signed Dataset V2 checkpoints and frozen sampling/source manifests.

## Historical evidence worth retaining outside the submission

- Canonical event-first checkpoints and test predictions.
- Invalidated leakage experiment and corrected final optimization artifacts.
- Consumed South Africa evaluation and its score-before-label audit.
- Existing-data reuse/alternative experiments and v3 metric reproduction.
- Runtime snapshots, quota-stop evidence, and experiment logs.

## Reproducible generated output excluded from submission

- Full 1,948-file research release, HTML rendering, figures not referenced by
  the minimal paper, notebook outputs, model checkpoints not needed to reproduce
  reported tables, and local browser/demo assets.
- Raw and prepared data caches are referenced by provenance instead of copied.

## Confirmed disposable clutter

Seven ignored `__pycache__` directories containing 45 bytecode files were
approved and deleted after the staged package passed independent verification:

- `__pycache__`
- `data/__pycache__`
- `data/pipeline/__pycache__`
- `labels/__pycache__`
- `models/__pycache__`
- `scripts/__pycache__`
- `tests/__pycache__`

No `.tmp`, `.temp`, `.bak`, or editor-backup files were found. Only the listed
bytecode caches were removed (322,904 bytes total) after independent package validation.
No data, source, model, prediction, report, notebook, checkpoint, log, or audit
artifact is approved for deletion.

See `CLEANUP_REPORT.md` for the completed included/retained/removed inventory.

