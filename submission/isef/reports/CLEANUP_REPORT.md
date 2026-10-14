# Completed Cleanup Report

## Included in `submission/isef`

The generated package contains the paper source/PDF, abstract, project summary,
forms checklist, README, final reports, environment/provenance/disclosure files,
frozen configurations, focused source, tests, and complete compact artifacts for
the buffered chronological and onset-identifiability experiments. The package
manifest provides SHA-256 and byte size for every included file.

## Retained in the research repository

No historical evidence was moved or deleted. The following remain available but
outside the minimal package:

- Canonical event-first model/data artifacts and notebooks.
- Invalidated leakage evidence and corrected optimization artifacts.
- Consumed South Africa holdout and score-before-label audit.
- Existing-data reuse and alternatives, reproducibility v3, and runtime audits.
- Raw/prepared data caches and the FIRMS index.
- Dataset V2 frozen samples, 94,008 signed feature rows, and quota-stop evidence.
- The complete local-history generated cohort cache (approximately 158 MiB) and
	isolated 2015–2017 WFIGS source files; compact selected evidence is packaged.
- NASA POWER's 210 hashed raw responses, 907,380-row weather table, and six
	generated weather-augmented cohorts; compact selected OOF evidence is packaged.
- The partial, unused Open-Meteo cache and rejected transport response are
	retained as failed acquisition evidence and excluded from modeling/submission.
- All source, tests, configs, reports, logs, and manifests.

## Removed

Only seven ignored bytecode-cache directories were deleted after package
verification:

| Directory | Reason |
| --- | --- |
| `__pycache__` | Reproducible Python bytecode |
| `data/__pycache__` | Reproducible Python bytecode |
| `data/pipeline/__pycache__` | Reproducible Python bytecode |
| `labels/__pycache__` | Reproducible Python bytecode |
| `models/__pycache__` | Reproducible Python bytecode |
| `scripts/__pycache__` | Reproducible Python bytecode |
| `tests/__pycache__` | Reproducible Python bytecode |

Total removed: 45 untracked files, 322,904 bytes. Git reported zero tracked
files under these paths. No temporary/backup files were found.

## Not removed

No raw data, canonical data, checkpoint, model, prediction, notebook, report,
test, source file, staged change, user work, or audit evidence was deleted. The
20+ GiB data tree remains because it contains source/prepared material and the
resume-safe Dataset V2 state; package size was reduced through exclusion rather
than destructive repository cleanup.

SQLite `firms_5km.sqlite-wal` and `firms_5km.sqlite-shm` sidecars were retained
because they may contain database journal state and were not demonstrably safe
to delete. They are excluded from the submission package.

## Git status

Cleanup and package changes are not committed. The existing staged index was
preserved without reset, checkout, clean, or unstaging.

The exact modified/untracked path inventory is in `GIT_STATUS_REPORT.md`.
