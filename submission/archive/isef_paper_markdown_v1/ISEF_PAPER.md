# Event-First Hyperspectral Vegetation-Fire Prediction and Onset Identifiability

ISEF research paper — research-only retrospective study

**Student:** Sri Narayana Tejaji Panda

**School:** [SCHOOL NAME]

**Teacher/Mentor:** [TEACHER OR MENTOR]

**Fair/Division:** [FAIR AND CATEGORY]

**Project dates:** [START DATE]–[END DATE]

## Abstract

This study tested whether measured NASA EMIT hyperspectral reflectance and pre-date weather could predict a qualifying NASA FIRMS vegetation-fire detection within seven days in approximately 5 km cells. The canonical future-year test contained 810 cell-dates but only nine positives; weather-only average precision was 0.0279, compared with 0.0212 for hyperspectral-only and 0.0250 for combined features. A later preregistered chronological sensitivity used 170 common positive anchors and buffered controls. Its development-selected combined PCA logistic model reached 35.56% precision and 82.76% recall (29 TN, 87 FP, 10 FN, 48 TP) on 58 October-onward positive events across 39 dependency groups, still far below simultaneous 90% precision and recall. A separate local-only model used WFIGS wildfire incident discoveries and 529,943 natural-prevalence western-US opportunities. Temporal OOF selected regularized logistic regression before one-time 2023 scoring; it reached 0.564% precision and 87.65% recall (49,115 TN, 38,763 FP, 31 FN, 220 TP; prevalence 0.285%). A forensic audit showed that the original FIRMS target is a date-level vegetation-fire detection, not verified wildfire ignition, while WFIGS discovery is also not ignition time. Natural-prevalence Dataset V2 weather/fuel extraction stopped at 94,008/600,000 rows after Earth Engine quota exhaustion. No candidate contained a simultaneous 90% precision/90% recall threshold. The project therefore produced reproducible negative results and a specific data requirement, not an operational predictor.

## 1. Research Question

Does genuine pre-forecast EMIT hyperspectral reflectance improve discrimination of seven-day observed vegetation-fire detection over weather alone, and can the available labels support a defensible new-wildfire-onset claim?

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

### 6.7 Chronological label sensitivities

Historical canonical artifacts were preserved. A separate buffered-control
sensitivity removed controls within one grid cell of their anchor or with a
target-window FIRMS detection in their 3×3 neighborhood. Union dependency groups
were split chronologically: fit target windows ended by September 30 and outer
issues began October 1. Five candidates were declared before scoring, and model
and threshold selection used only rolling chronological OOF predictions.

A second preregistered audit used the frozen selected model and threshold without
training. Strict onset eligibility required positive lead 1–6 days, 90-day
radius-2 detection-free history for positives and controls, and complete event
triplets. A minimum of 20 positive events was required before performance metrics.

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

### 7.5 Buffered-control chronological sensitivity

In the common 170-anchor cohort, 95/340 canonical controls had a qualifying
target-window FIRMS detection in their 3×3 neighborhood. Cleaning this ambiguity
did not materially improve the preregistered selected model. Combined PCA
logistic changed from AP 0.4185, precision 0.3456, and recall 0.8103 under the
canonical definition to AP 0.4111, precision 0.3556, and recall 0.8276 under the
buffered definition. The AP change was -0.0074 with a paired dependency-group
bootstrap 95% interval of [-0.0695, 0.0665].

Spectral-only PCA logistic produced the best observed buffered outer trade-off,
36.30% precision and 91.38% recall (TN 23, FP 93, FN 5, TP 53), but it was not
selected before outer scoring and was not promoted post hoc. No candidate reached
90% precision and 90% recall at one threshold.

### 7.6 Onset identifiability and Dataset V2

The local FIRMS index stores a 5 km cell and date but not exact acquisition time
or physical incident identity. Among 58 frozen outer positives, 13 had zero-day
lead and 33 had prior radius-2 activity within 90 days; eight failed both tests.
Only 20 positives passed both strict positive rules, and control-history checks
left 15 complete triplets across 11 groups. This failed the preregistered minimum
of 20 events, so strict PR curves, confusion metrics, and uncertainty were
withheld rather than computed from inadequate support.

Dataset V2 uses WFIGS wildfire incident discoveries and natural sampling, but
feature extraction stopped after 94,008 sequential 2018 rows because Earth
Engine quota was exhausted. Hashes and resume state were verified; the partial
slice was never used for model development.

### 7.7 Frozen 90/90 threshold feasibility

An independent no-training gate recomputed full PR curves from all authorized
rolling chronological OOF scores. No candidate had a threshold with precision
and recall both at least 90%. Across predeclared candidates, the highest OOF
precision while retaining recall at least 90% was 36.62% at 92.86% recall. The
highest OOF recall while retaining precision at least 90% was 10.71% at 100%
precision. Thus calibration or threshold adjustment cannot create the missing
ranking information.

### 7.8 Local actual-wildfire discovery model

To avoid Earth Engine, an isolated local experiment acquired WFIGS history for
2015–2017 and combined it with verified 2018–2023 development incidents. Causal
features included prior incident counts ending before the quiet-history window,
calendar harmonics, location, and state. The complete cohort contained 529,943
quiet-history opportunities and 1,419 positives. Temporal OOF checks used 2021
and 2022; candidate and threshold were frozen before one-time 2023 scoring.

The selected regularized logistic model evaluated on 88,129 2023 opportunities
with 251 positives and 275 unique incident IDs. At threshold 0.00163718, it
produced TN 49,115, FP 38,763, FN 31, and TP 220: precision 0.564%, recall
87.65%, AP 0.01233, and ROC AUC 0.8066 at 0.285% prevalence. Spatial-block
bootstrap intervals were 0.491%–0.641% precision and 83.17%–92.05% recall.
Balanced logistic and HGB reached 92.03% recall but only 0.560% and 0.551%
precision. No local candidate had a simultaneous 90/90 threshold.

### 7.9 Local weather augmentation

NASA POWER daily weather was downloaded locally for 355 100-km blocks without
Earth Engine. Temperature, precipitation, wind, and humidity features used
1/3/7/30-day windows ending at issue−2 days. Four rolling temporal checks covered
2020–2023; no new outer or acceptance evaluation was performed.

Weather HGB improved pooled temporal-OOF AP from 0.01252 to 0.01516 (21.1%),
below the preregistered 50% material-improvement criterion. At the high-recall
threshold, precision was 0.524% and recall 90.04% (TN 181,947, FP 168,124, FN
98, TP 886). Best precision at recall at least 70% was 0.835%; no candidate
reached 70/70 or 90/90.

### 7.10 Local terrain augmentation

OpenTopography SRTMGL3 provided elevation, slope, aspect, and roughness for all
123,962 frozen cells. Added to identical WFIGS+weather rolling OOF rows, terrain
increased HGB AP from 0.01381 to 0.01385 (0.28%). High-recall precision was
0.538%, and precision at recall at least 70% was 0.824%. No 70/70 or 90/90
threshold existed, and no outer or acceptance evaluation was performed.

## 8. Discussion

The combined model's perfect recall does not imply useful forecasting: approximately 98% of its positive predictions were false positives at the validation-selected threshold. The event-matched training/validation sample had one positive per two controls, whereas test prevalence was 1.11%. Thresholds learned under enriched prevalence therefore did not transfer as calibrated operational thresholds.

The result does not prove that imaging spectroscopy can never help fire-onset research. It shows that this EMIT overlap, target definition, feature summary, and sample size did not establish a benefit. Sparse positive support, selected regional coverage, uncertain observation opportunity, heterogeneous agricultural/prescribed fires, and proxy incident grouping all limit inference.

The strongest remaining bottleneck is outcome identifiability. The current target
is future observed vegetation-fire activity after a finite quiet interval, not a
verified ignition. The buffered experiment showed that nearby-control
contamination was real but not dominant. The strict-history experiment could not
estimate performance because adequate complete event support disappeared.
The full threshold-feasibility calculation independently confirms that no saved
candidate ranking approaches the simultaneous 90/90 gate.
The complete local WFIGS experiment further shows that historical recurrence and
calendar/location context improve ranking above prevalence but cannot control
false positives. Missing weather, fuel, terrain, observation, and ignition-cause
information is therefore an empirical feature limitation, not only a threshold
or class-weight problem.
Coarse pre-issue weather produced a measurable but insufficient gain, narrowing
the remaining need to finer fuel, terrain, ignition, and observation evidence.
Static terrain produced almost no incremental gain, leaving fuel/ignition and
label/observation information as the highest-value missing evidence.

## 9. Conclusion

The experiment successfully built leakage-aware hyperspectral and local wildfire-discovery comparisons and produced reproducible negative results. It did not produce an operational fire-warning system, achieve 90% precision and 90% recall at one frozen threshold, or establish worldwide validity. The strongest preselected event-enriched chronological result was 35.56% precision and 82.76% recall, but the more deployment-relevant local WFIGS model reached only 0.564% precision and 87.65% recall. Independent evaluation and natural-prevalence modeling both confirmed severe false-positive failure, while strict onset eligibility lacked adequate support. Future work requires ignition/discovery labels with observation history, weather/fuel/terrain and ignition-source predictors available at issue time, a completed multi-year cohort, and an untouched acceptance set frozen before model development.

## 10. Risk, Safety, and Ethics

This retrospective software study did not involve human participants, vertebrate animals, culturing biological agents, controlled substances, firearms, radiation, or field ignition. The public demonstration disables operational predictions and labels scores as uncalibrated research outputs. Emergency decisions must not use this system.

## 11. Reproducibility

- Fixed seed: 42.
- Canonical trainer: `train_event_first_onset.py`.
- Prepared cohort and acquisition metadata: `data/processed/event_first_onset` and `data/processed/emit_onset`.
- Sealed model cohort, predictions, metrics, checksums, and models: `artifacts/event_first_onset`.
- Executable notebooks: `notebooks/01_isef_release_workflow.ipynb` and `notebooks/02_results_and_figures.ipynb`.
- Tests: focused `unittest` suite and browser validation.
- Final chronological sensitivity: `artifacts/buffered_control_sensitivity_v1`.
- Frozen no-training onset audit: `artifacts/onset_identifiability_sensitivity_v1`.
- Natural-prevalence protocol and signed partial checkpoints: `config/dataset_v2.json` and `data/processed/dataset_v2` (not included in the minimal submission package).
- Complete local-only wildfire-discovery model: `artifacts/local_history_model_v1`.

## 12. Limitations

- Only nine positive test cell-dates were available.
- Cell-dates are not proven independent fire incidents.
- FIRMS type-0 labels include agricultural/prescribed vegetation fires.
- No detection is not confirmed absence or proof of clear observation.
- Test geography and EMIT coverage are not worldwide representative.
- Reanalysis and retrieval timestamps do not prove operational availability.
- The selected test has already been inspected and cannot be reused as a new acceptance set.
- Event-first issue dates are outcome-anchored and include zero-day lead.
- Exact FIRMS acquisition time and physical incident identity are unavailable in the local label index.
- Strict onset sensitivity retained only 15 complete triplets, below its support gate.
- Dataset V2 is incomplete and Earth Engine quota must be restored before unchanged checkpoint resume.

## References

1. [NASA FIRMS — Fire Information for Resource Management System](https://firms.modaps.eosdis.nasa.gov/)
2. [NASA/JPL EMIT L2A Reflectance Dataset](https://developers.google.com/earth-engine/datasets/catalog/NASA_EMIT_L2A_RFL)
3. [Copernicus ERA5-Land Daily Aggregates](https://developers.google.com/earth-engine/datasets/catalog/ECMWF_ERA5_LAND_DAILY_AGGR)
4. Friedl, M., and Sulla-Menashe, D. MCD12Q1 MODIS/Terra+Aqua Land Cover Type.

## Required Student Completion

Before submission, replace every bracketed identity/date placeholder, attach the applicable fair forms, document mentor/AI assistance according to local fair rules, and retain the original research log and source-access records.
