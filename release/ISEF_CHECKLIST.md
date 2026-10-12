# ISEF Submission Checklist

## Student completion required

- [ ] Student name is filled; replace the remaining school, teacher/mentor, fair/category, and project-date placeholders.
- [ ] Confirm current ISEF/local-fair form requirements with the adult sponsor.
- [ ] Attach the original research plan, approval dates, and research log.
- [ ] Disclose mentor, software, and AI assistance according to fair policy.
- [ ] Verify every public-data license/terms citation remains current.

## Scientific package

- [x] Research question, hypothesis, variables, methods, results, conclusion, and limitations.
- [x] Genuine EMIT data identified separately from multispectral data.
- [x] Negative result and failed operational target retained.
- [x] Train/validation/test support and sampling differences disclosed.
- [x] No operational or worldwide accuracy claim.
- [x] Saved cohort and result integrity hashes verified.
- [x] Post-study optimization records the invalidated leakage run and corrected development result without rescoring the inspected test.
- [x] Independent South Africa evaluation was sampled outcome-independently,
  scored before label access, evaluated once, and failed the precision/support gates.

## Reproducibility

- [x] Fixed seed and environment recorded.
- [x] Two executable notebooks use repository-relative paths.
- [ ] Execute both notebooks in a clean VS Code kernel before submission; the current editor kernel did not start during release preparation.
- [x] Generated metric table and PR figure derive from sealed artifacts.
- [x] Release manifest contains SHA-256 and byte size.
- [x] Focused automated tests and browser checks available.

## Demonstration

- [x] Accessible filters and visible loading/error states.
- [x] Observed labels and three model score layers are distinct.
- [x] Research-only warning and low-support warning remain visible.
- [x] Operational prediction endpoint refuses requests.
- [ ] Test the booth computer offline; basemap tiles require network access.

## Safety review

This retrospective software/data study does not involve human participants,
vertebrate animals, biological culturing, controlled substances, firearms,
radiation, or field ignition. Confirm this classification with the local fair;
local rules control.
