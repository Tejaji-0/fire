# Event-First Hyperspectral Vegetation-Fire Onset Prediction

**ISEF research paper — research-only retrospective study**

**Student:** Sri Narayana Tejaji Panda

**School:** [SCHOOL NAME]

**Teacher/Mentor:** [TEACHER OR MENTOR]

**Fair/Division:** [FAIR AND CATEGORY]

**Project dates:** [START DATE]–[END DATE]

## Abstract

This study tested whether measured hyperspectral reflectance from NASA's Earth Surface Mineral Dust Source Investigation (EMIT), together with pre-date weather, could improve seven-day prediction of newly observed vegetation-fire onset in approximately 5 km cells. An event-first workflow first identified qualifying fire observations from NASA FIRMS, enforced a 30-day detection-free target neighborhood, then searched for EMIT imagery acquired before forecast time. Each retained positive was paired with two quality-passing controls from the same EMIT scene and forecast date. Weather-only, hyperspectral-only, combined, and random-forest models were compared using train-only preprocessing and validation-selected thresholds. The future-year test sample contained 810 cell-dates but only nine positives. Weather-only average precision was 0.0279, hyperspectral-only was 0.0212, combined was 0.0250, and random forest was 0.0157. The combined model reached 100% recall but only 2.02% precision and a 54.56% false-positive rate. The constant-score average-precision baseline was 0.0111. Therefore, this selected sample did not demonstrate a general hyperspectral benefit or an operationally useful alert model. The negative result is retained because it identifies sampling, label, calibration, and observation-availability requirements for future studies.

## 1. Research Question

Does genuine pre-forecast EMIT hyperspectral reflectance improve discrimination of seven-day observed vegetation-fire onset over weather alone on selected 5 km cells?

## 2. Hypothesis

The preregistered directional hypothesis was that a combined EMIT-plus-weather model would exceed the weather-only model's held-out average precision. Spectral moisture and vegetation information could theoretically add local fuel-state evidence not captured by coarse weather summaries.

## 3. Variables

- **Dependent variable:** at least one qualifying nominal/high-confidence S-NPP FIRMS type-0 detection in the target cell during the seven days beginning at forecast issue time.
- **Primary independent variables:** measured EMIT reflectance bands acquired before issue time and pre-date ERA5-Land weather summaries.
- **Controlled design factors:** 5 km EPSG:6933 grid, 30-day detection-free target/eight-neighbor history, pre-forecast image timing, same-scene/date matched controls, deterministic seed 42, train-only preprocessing, and fixed model families.
- **Comparison groups:** weather-only, hyperspectral-only, combined, and combined-feature random forest.
- **Excluded predictors:** event identifiers, outcome dates, labels, and future/label-derived metadata.

## 4. Background

Active-fire detections observe thermal anomalies; they are not exact ignition timestamps and do not distinguish uncontrolled wildfire from every agricultural or prescribed vegetation fire. EMIT provides calibrated imaging spectroscopy, but its narrow orbital coverage creates sparse overlap with qualifying pre-forecast events. A scientifically useful experiment must therefore separate true measured hyperspectral data from synthetic band interpolation, prevent post-event imagery leakage, and disclose how selected sampling changes prevalence and precision.

## 5. Data Sources

1. **NASA FIRMS VIIRS S-NPP:** observed vegetation-fire detections and quiet-history checks.
2. **NASA EMIT L2A Reflectance v001:** 285 measured reflectance channels with wavelength metadata and quality flags.
3. **ERA5-Land Daily Aggregates:** temperature, dew point, wind components, near-surface soil moisture, and 30-day precipitation.
4. **MCD12Q1:** lagged vegetation screening.

All model inputs precede forecast issue time. Retrospective product retrieval and reanalysis timestamps do not prove operational publication availability.

## 6. Methods

### 6.1 Event-first sampling

FIRMS cell-days were projected to exact 5 km EPSG:6933 cells. Candidate positives required no qualifying detection in the target cell or its eight neighbors during the preceding 30 days. Deterministic lead offsets of zero through six days defined forecast issue dates. EMIT v001 footprint and acquisition metadata were matched before expensive pixel retrieval. Eligible imagery ended before issue time and was no more than 30 days old.

### 6.2 Spectral extraction and quality

The workflow extracted measured `reflectance_0` through `reflectance_284`, recorded wavelength/FWHM metadata, and applied EMIT aggregate and water masks. Cells required country membership, vegetation fraction at least 0.5, clear fraction at least 0.5, and at least 200 nonmissing spectral bands. Bad atmospheric wavelength regions were excluded before spectral PCA.

### 6.3 Controls

Up to two controls were chosen from nearby cells in the same EMIT scene and forecast date. Controls required the same quality tests, quiet 30-day history, and no target-cell FIRMS detection in the seven-day outcome window. Positive groups without two controls were excluded and reported rather than padded.

### 6.4 Splits and leakage controls

A graph connected positives sharing scenes, nearby onset cells within seven days, and reused control cells. Connected components formed split groups. Deterministic hashing assigned 2023 groups to training or validation. The test consisted of separately collected 2024 observations; ambiguous nonisolated future-fire rows were excluded by the versioned protocol. Scene and proximity groups are dependence proxies, not certified incident identities.

### 6.5 Models

Weather and spectra used median imputation and scaling fit on training data only. Spectra used at most 12 principal components. Lightning classifiers used two hidden layers (64 and 32 units), GELU activations, dropout, binary cross-entropy, AdamW, early stopping, and seed 42. The random forest used 300 trees and minimum leaf size five. Thresholds were selected on validation predictions only.

### 6.6 Evaluation

Average precision was the principal ranking metric because positives were rare in the test sample. Precision, recall, false-positive rate, Brier score, PR curves, support counts, and the constant-score prevalence baseline were retained. The test set was evaluated once in the canonical experiment.

## 7. Results

### 7.1 Support

| Split | Rows | Positive cell-dates | Scenes | Groups |
| --- | ---: | ---: | ---: | ---: |
| Training | 450 | 150 | 95 | 90 |
| Validation | 90 | 30 | 18 | 15 |
| Test | 810 | 9 | 50 | 50 |

Three positive groups were excluded because fewer than two verified same-scene controls were available.

### 7.2 Held-out model comparison

| Model | Average precision | Precision | Recall | False-positive rate |
| --- | ---: | ---: | ---: | ---: |
| Weather only | 0.0279 | 0.0185 | 0.6667 | 0.3970 |
| Hyperspectral only | 0.0212 | 0.0137 | 0.5556 | 0.4482 |
| Combined | 0.0250 | 0.0202 | 1.0000 | 0.5456 |
| Random forest | 0.0157 | 0.0116 | 1.0000 | 0.9563 |

Test prevalence was 9/810 = 0.0111, which is also the constant-score average-precision baseline. Weather-only had the highest average precision. Combined did not exceed weather-only, so the hypothesis was not supported in this sample.

### 7.3 Leakage-corrected post-study development experiment

A bounded follow-up compared six fixed logistic, histogram-gradient-boosting,
and Extra Trees candidates using five-fold scene/group-aware training OOF
predictions. An initial run was invalidated because the source `image_age_days`
field was populated for every positive and missing for every control; its missing
indicator encoded case/control role. The corrected version derived image age
uniformly from issue and acquisition timestamps for every row.

The corrected training-OOF comparison selected a weather/context plus spectral-
summary gradient booster. At its OOF-frozen threshold, reused 2023 validation
produced 34.57% precision, 93.33% recall, 38.89% accuracy, and 50.45% F1 (TP 28,
FP 53, FN 2, TN 7; 30 positives across 15 proxy groups). No validation threshold
reached 80% or 90% precision. The already-inspected 2024 test was not scored for
this new candidate, so this result is development evidence and not acceptance.

### 7.4 Independent South Africa acceptance gate

After the model, preprocessing, and threshold were frozen, an outcome-independent
2024 South Africa frame was sampled from 382 EMIT scenes. Model scores for 8,774
quality-eligible rows were frozen before FIRMS files were read. The final quiet-
history-eligible evaluation contained 6,496 cell-dates, 25 positives, and 61
acquisition-date groups. Precision was 0.381%, recall 92.0%, accuracy 7.44%, and
F1 0.759% (TP 23, FP 6,011, FN 2, TN 460). Precision's group-bootstrap 95%
interval was approximately 0.197%–0.566%. The 100-positive support gate and the
90/90 gate both failed. This holdout is now sealed against further tuning.

## 8. Discussion

The combined model's perfect recall does not imply useful forecasting: approximately 98% of its positive predictions were false positives at the validation-selected threshold. The event-matched training/validation sample had one positive per two controls, whereas test prevalence was 1.11%. Thresholds learned under enriched prevalence therefore did not transfer as calibrated operational thresholds.

The result does not prove that imaging spectroscopy can never help fire-onset research. It shows that this EMIT overlap, target definition, feature summary, and sample size did not establish a benefit. Sparse positive support, selected regional coverage, uncertain observation opportunity, heterogeneous agricultural/prescribed fires, and proxy incident grouping all limit inference.

## 9. Conclusion

The experiment successfully built a leakage-aware, genuine-hyperspectral comparison and produced a reproducible negative result. It did not produce an operational fire-warning system, meet 80% precision/80% recall, or establish worldwide validity. Independent evaluation confirmed severe false-positive transfer under natural prevalence. Future work should reserve another representative untouched test before development, model satellite observation opportunity, obtain incident-level labels, verify issue-time data availability, and collect substantially more independent positive events.

## 10. Risk, Safety, and Ethics

This retrospective software study did not involve human participants, vertebrate animals, culturing biological agents, controlled substances, firearms, radiation, or field ignition. The public demonstration disables operational predictions and labels scores as uncalibrated research outputs. Emergency decisions must not use this system.

## 11. Reproducibility

- Fixed seed: 42.
- Canonical trainer: `train_event_first_onset.py`.
- Prepared cohort and acquisition metadata: `data/processed/event_first_onset` and `data/processed/emit_onset`.
- Sealed model cohort, predictions, metrics, checksums, and models: `artifacts/event_first_onset`.
- Executable notebooks: `notebooks/01_isef_release_workflow.ipynb` and `notebooks/02_results_and_figures.ipynb`.
- Tests: focused `unittest` suite and browser validation.

## 12. Limitations

- Only nine positive test cell-dates were available.
- Cell-dates are not proven independent fire incidents.
- FIRMS type-0 labels include agricultural/prescribed vegetation fires.
- No detection is not confirmed absence or proof of clear observation.
- Test geography and EMIT coverage are not worldwide representative.
- Reanalysis and retrieval timestamps do not prove operational availability.
- The selected test has already been inspected and cannot be reused as a new acceptance set.

## References

1. [NASA FIRMS — Fire Information for Resource Management System](https://firms.modaps.eosdis.nasa.gov/)
2. [NASA/JPL EMIT L2A Reflectance Dataset](https://developers.google.com/earth-engine/datasets/catalog/NASA_EMIT_L2A_RFL)
3. [Copernicus ERA5-Land Daily Aggregates](https://developers.google.com/earth-engine/datasets/catalog/ECMWF_ERA5_LAND_DAILY_AGGR)
4. Friedl, M., and Sulla-Menashe, D. MCD12Q1 MODIS/Terra+Aqua Land Cover Type.

## Required Student Completion

Before submission, replace every bracketed identity/date placeholder, attach the applicable fair forms, document mentor/AI assistance according to local fair rules, and retain the original research log and source-access records.
