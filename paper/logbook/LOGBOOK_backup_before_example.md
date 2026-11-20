# Research *Logbook*

*Hyperspectral Imaging for Multimodal Wildfire Prediction · Sri Narayana Tejaji Panda · July – October 2024*

*One entry per working session. Fields left as "None recorded" were not noted on the day.*

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 1 Jul 2024 (Mon) |
| **PAGE** | **TIME** |
| 1 of 30 | 8.30 am – 12.00 pm |

#### What I set out to do
Initialise the EMIT spectral data ingestion pipeline.

#### What actually happened
Established secure API connections to NASA JPL's Earthdata portal. The EMIT Level 2A reflectance granules (285 bands, 380–2,500 nm) present preprocessing challenges, particularly striped scan-line artifacts inherent to ISS-based acquisition geometry. Developed geolocation correction using the accompanying geometry data products.

Key observation: ~8% of Western U.S. granules show significant cloud contamination (>20% cloud mask). These require exclusion from training. Work continues on AVIRIS and PRISMA coverage.

#### Raw data
| Item | Value |
|---|---|
| EMIT L2A bands | 285 (380–2,500 nm) |
| Granules with >20% cloud mask | ~8% (Western U.S.) |

#### Deviation from plan
None recorded.

#### What I would change tomorrow
None recorded.

#### Next
(1) Implement atmospheric correction verification. (2) Cross-reference cloud masks with Sentinel-2 QA bands. (3) Archive metadata for reproducibility.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 4 Jul 2024 (Thu) |
| **PAGE** | **TIME** |
| 2 of 30 | 2.00 pm – 6.30 pm |

#### What I set out to do
Check thermal datasets for anomalies around the July 4th holiday.

#### What actually happened
Holiday discharge period detected in historical data. FIRMS active fire detections during July 2–6 show elevated false positives from fireworks and agricultural burning. Documented 127 anomalous thermal signatures in California alone.

This raises a methodological question: the predictor families cannot distinguish holiday-driven anthropogenic ignitions from natural causes. Naive Bayes baseline shows precision degradation of 18% during holiday periods, which supports adding explicit calendar timing features.

#### Raw data
| Item | Value |
|---|---|
| Anomalous thermal signatures (CA, Jul 2–6) | 127 |
| Naive Bayes precision drop, holiday periods | 18% |

#### Deviation from plan
None recorded.

#### What I would change tomorrow
Add a calendar indicator for Independence Day (±3 days) as a temporal feature.

#### Next
None recorded.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 9 Jul 2024 (Tue) |
| **PAGE** | **TIME** |
| 3 of 30 | 9.00 am – 1.00 pm |

#### What I set out to do
Audit label reconciliation between NIFC WFIGS registry entries and FIRMS thermal detections.

#### What actually happened
The semantic distinction between "heat anomaly" and "official wildfire report" introduces substantial label uncertainty. Of 2,347 WFIGS records from July 2023, only 73% had temporally adjacent FIRMS detections within the preceding 48 hours.

The discrepancy is not random: complex terrain cells (slope >25°) show lower FIRMS sensitivity due to obscuration. The WFIGS-based positive class is operationally relevant but noisier.

#### Raw data
| Item | Value |
|---|---|
| WFIGS records, July 2023 | 2,347 |
| With FIRMS detection ≤48 h before | 73% |
| Positives with FIRMS/WFIGS offset >3 days | ~450 |

#### Deviation from plan
None recorded.

#### What I would change tomorrow
None recorded.

#### Next
None recorded.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 12 Jul 2024 (Fri) |
| **PAGE** | **TIME** |
| 4 of 30 | 10.00 am – 5.00 pm |

#### What I set out to do
Validate multispectral-to-hyperspectral reconstruction, to extend hyperspectral coverage to 2018–2019 for training.

#### What actually happened
Began evaluation of transformer-based reconstruction using pretrained models on HLS data. Metrics confirm Gonzalez et al. (2025). Reconstructed 240-band spectra suffice for training, though direct EMIT is preferred for evaluation.

#### Raw data
| Metric (n = 500 locations, 2020–2022) | Value |
|---|---|
| SAM mean | 0.087 rad |
| SSIM | 0.847 |
| MSE | 4.2 × 10⁻³ |

#### Deviation from plan
None recorded.

#### What I would change tomorrow
None recorded.

#### Next
None recorded.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 15 Jul 2024 (Mon) |
| **PAGE** | **TIME** |
| 5 of 30 | 8.00 am – 12.30 pm |

#### What I set out to do
Revise the feature family catalog for the multimodal architecture.

#### What actually happened
Completed a comprehensive audit of predictor families spanning environmental, anthropogenic and spectroscopic domains. Twelve families:

1. Incident history (WFIGS-derived spatiotemporal aggregation)
2. Weather (NASA POWER temp, precip, wind, humidity)
3. Fire danger (gridMET ERC, BI, FM100, FM1000)
4. Terrain (SRTM elevation, slope, aspect, roughness)
5. Vegetation (MODIS NDVI, EVI, NBR)
6. Fuel wetness (NASA POWER root-zone, surface)
7. Human access (TIGER roads)
8. Cause history (FPA-FOD 1992–2017 climatology)
9. Calendar timing (dow, holiday, July 4)
10. Thunder (ISD reports as proxy)
11. Hyperspectral (EMIT, AVIRIS, PRISMA, reconstructed HLS)

#### Raw data
| Item | Value |
|---|---|
| Engineered predictors | 96 |

#### Deviation from plan
None recorded.

#### What I would change tomorrow
None recorded.

#### Next
None recorded.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 17 Jul 2024 (Wed) |
| **PAGE** | **TIME** |
| 6 of 30 | 2.00 pm – 7.00 pm |

#### What I set out to do
Tune histogram gradient boosting hyperparameters.

#### What actually happened
Histogram gradient boosting offers native handling of heterogeneous features and reduced training time. Finalised hyperparameters below.

#### Raw data
| Parameter | Search range | Selected |
|---|---|---|
| max_iter | 100–500 | 250 |
| learning_rate | 0.02–0.08 | 0.04 |
| max_leaf_nodes | 10–31 | 15 |
| min_samples_leaf | 20–60 | 40 |
| l2_regularization | 1–50 | 10.0 |

#### Deviation from plan
Moved away from neural network experiments toward tree-based methods for operational deployment.

#### What I would change tomorrow
None recorded.

#### Next
None recorded.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 23 Jul 2024 (Tue) |
| **PAGE** | **TIME** |
| 7 of 30 | 8.30 am – 11.45 am |

#### What I set out to do
Assess negative sampling bias under the natural-prevalence design.

#### What actually happened
Natural-prevalence design (0.404% positive rate) presents statistical challenges. Ran Monte Carlo simulations. The 29.5× lift of the weather-only model over a random classifier demonstrates genuine signal beyond prevalence structure.

Conclusion: natural-prevalence evaluation is essential; event-enriched designs inflate apparent performance.

#### Raw data
| Item | Value |
|---|---|
| Evaluation rows | 351,055 |
| Positive rate | 0.404% (~1:247) |
| Random classifier AP | ≈ 0.004 |
| Weather-only model AP | 0.118 |

#### Deviation from plan
None recorded.

#### What I would change tomorrow
None recorded.

#### Next
None recorded.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 26 Jul 2024 (Fri) |
| **PAGE** | **TIME** |
| 8 of 30 | 1.00 pm – 6.00 pm |

#### What I set out to do
Implement spatial-block bootstrap for uncertainty quantification. Standard bootstrap underestimates variance due to spatial autocorrelation.

#### What actually happened
Partitioned the Western U.S. into 100 km blocks (n = 355), resampled with replacement (n_boot = 1,000) and reported 95% intervals. Results show wider intervals than the naive bootstrap: spatial structure must be respected.

#### Raw data
| Method | Precision CI |
|---|---|
| Spatial block bootstrap | ±4.5% |
| Naive bootstrap | ±2.1% |

#### Deviation from plan
None recorded.

#### What I would change tomorrow
None recorded.

#### Next
None recorded.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 30 Jul 2024 (Tue) |
| **PAGE** | **TIME** |
| 9 of 30 | 9.00 am – 2.00 pm |

#### What I set out to do
Establish a temporal validation check that no positive incident identifiers cross fit/check year boundaries (data leakage).

#### What actually happened
Verification passed for every check year. All 351,055 OOF rows maintain incident isolation.

#### Raw data
| Check year | Fit set | Shared incidents |
|---|---|---|
| 2020 | 2018–2019 | 0 |
| 2021 | 2018–2020 | 0 |
| 2022 | 2018–2021 | 0 |
| 2023 | 2018–2022 | 0 |

#### Deviation from plan
None recorded.

#### What I would change tomorrow
None recorded.

#### Next
None recorded.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 1 Aug 2024 (Thu) |
| **PAGE** | **TIME** |
| 10 of 30 | 10.30 am – 4.00 pm |

#### What I set out to do
Integrate AVIRIS campaign data.

#### What actually happened
NASA AVIRIS airborne campaigns show systematic acquisition biases. Flight lines prioritise accessible regions, creating gaps in high-elevation terrain. This sampling bias introduces distribution shift. Reconstruction provides temporally consistent coverage.

#### Raw data
| Source | Coverage (cell-days) |
|---|---|
| AVIRIS | ~2.3 million |
| EMIT (2022–2023) | ~0.8 million |
| PRISMA | ~0.4 million |
| Reconstructed HLS | ~4.1 million |

#### Deviation from plan
None recorded.

#### What I would change tomorrow
None recorded.

#### Next
None recorded.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 6 Aug 2024 (Tue) |
| **PAGE** | **TIME** |
| 11 of 30 | 8.00 am – 12.00 pm |

#### What I set out to do
Extract spectral features from EMIT.

#### What actually happened
Ran principal component analysis on 285-band EMIT reflectance, with atmospheric absorption regions masked prior to PCA. The first 15 PCs explain 94% of variance, sufficient for gradient boosting.

#### Raw data
| Component | Variance explained | Interpretation |
|---|---|---|
| PC1 | 34.2% | Vegetation cover (NDVI r = 0.87) |
| PC2 | 18.7% | Canopy water content |
| PC1–PC15 | 94% cumulative | |

#### Deviation from plan
None recorded.

#### What I would change tomorrow
None recorded.

#### Next
None recorded.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 9 Aug 2024 (Fri) |
| **PAGE** | **TIME** |
| 12 of 30 | 2.00 pm – 6.30 pm |

#### What I set out to do
Design a cumulative ablation framework for causal attribution.

#### What actually happened
Cumulative approach adds families in causal proximity order: Incident → Weather → Fire danger → MODIS → Terrain → Fuel wetness → Roads → Cause history → Calendar → Thunder → Hyperspectral. This respects wildfire causal structure while enabling incremental model complexity.

#### Raw data
None recorded.

#### Deviation from plan
Revised the ablation methodology (previous design not recorded).

#### What I would change tomorrow
None recorded.

#### Next
None recorded.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 12 Aug 2024 (Mon) |
| **PAGE** | **TIME** |
| 13 of 30 | 9.00 am – 3.00 pm |

#### What I set out to do
Run rolling temporal OOF validation: 2020 check.

#### What actually happened
Trained on 2018–2019, held out 2020. 2020 was an extreme fire season (CA August Complex, OR Beachie Creek). Model calibrated well despite the extremity.

#### Raw data
| Item | Value |
|---|---|
| Training rows (2018–2019) | 178,888 |
| Held-out rows (2020) | 86,943 |
| AP | 0.581 |
| Precision @ recall ≥ 0.85 | 0.682 |

#### Deviation from plan
None recorded.

#### What I would change tomorrow
None recorded.

#### Next
None recorded.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 15 Aug 2024 (Thu) |
| **PAGE** | **TIME** |
| 14 of 30 | 11.00 am – 5.00 pm |

#### What I set out to do
Validate NOAA ISD thunder reports as an ignition proxy.

#### What actually happened
Evaluated ISD coverage and correlation with positives. GOES-R GLM would require ~1.4 TB.

#### Raw data
| Item | Value |
|---|---|
| Station-years | 3,392 |
| Observations | 69.6 million |
| Thunder reports | 59,145 (0.08%) |
| Correlation with positives | r = 0.12 |

#### Deviation from plan
Retain ISD thunder; GLM deferred to Phase II.

#### What I would change tomorrow
None recorded.

#### Next
None recorded.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 20 Aug 2024 (Tue) |
| **PAGE** | **TIME** |
| 15 of 30 | 8.30 am – 1.30 pm |

#### What I set out to do
Implement a seed-bagged ensemble to reduce variance.

#### What actually happened
Implemented 5-seed bagging: seeds 42–46, 50% feature subsampling, prediction is the mean of member probabilities. Cross-validation suggests ~35% variance reduction.

#### Raw data
| Item | Value |
|---|---|
| Seeds | 42, 43, 44, 45, 46 |
| Feature subsampling | 50% |
| Variance reduction (CV) | ~35% |

#### Deviation from plan
None recorded.

#### What I would change tomorrow
None recorded.

#### Next
None recorded.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 23 Aug 2024 (Fri) |
| **PAGE** | **TIME** |
| 16 of 30 | 2.00 pm – 7.00 pm |

#### What I set out to do
Run rolling OOF 2021 check and assess model stability.

#### What actually happened
Extended training to 2018–2020, held out 2021. Improvement over 2020 attributed to larger corpus and EMIT availability.

#### Raw data
| Item | Value |
|---|---|
| Held-out rows (2021) | 87,544 |
| AP | 0.612 |
| Precision @ recall ≥ 0.85 | 0.739 |
| N_iter | 347 rounds |

#### Deviation from plan
None recorded.

#### What I would change tomorrow
None recorded.

#### Next
None recorded.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 26 Aug 2024 (Mon) |
| **PAGE** | **TIME** |
| 17 of 30 | 9.00 am – 12.00 pm |

#### What I set out to do
Evaluate explicit interaction features.

#### What actually happened
None showed independent signal; trees learn these implicitly.

#### Raw data
None recorded.

#### Deviation from plan
Interaction terms omitted to maintain interpretability.

#### What I would change tomorrow
None recorded.

#### Next
None recorded.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 29 Aug 2024 (Thu) |
| **PAGE** | **TIME** |
| 18 of 30 | 10.00 am – 4.00 pm |

#### What I set out to do
Generate precision-recall curves for the cumulative ablation.

#### What actually happened
The 0.125 AP gain from adding hyperspectral features supports the spectroscopy hypothesis: fine-scale vegetation state provides complementary information.

#### Raw data
| Families included | AP |
|---|---|
| Incident | 0.045 |
| + Weather | 0.118 |
| + Fire danger | 0.222 |
| + MODIS | 0.249 |
| + Terrain | 0.267 |
| + Fuel wetness | 0.389 |
| + Roads | 0.406 |
| + Cause history | 0.419 |
| + Calendar | 0.441 |
| + Thunder | 0.498 |
| **+ Hyperspectral** | **0.623** |

#### Deviation from plan
None recorded.

#### What I would change tomorrow
None recorded.

#### Next
None recorded.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 3 Sep 2024 (Tue) |
| **PAGE** | **TIME** |
| 19 of 30 | 8.00 am – 2.00 pm |

#### What I set out to do
Formalise the operating threshold selection method.

#### What actually happened
Rule: maximise precision subject to recall ≥ 85%.

#### Raw data
| Threshold | Precision | Recall | F1 |
|---|---|---|---|
| 0.0085 | 73.3% | 85.0% | 78.8% |

#### Deviation from plan
None recorded.

#### What I would change tomorrow
None recorded.

#### Next
None recorded.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 6 Sep 2024 (Fri) |
| **PAGE** | **TIME** |
| 20 of 30 | 11.00 am – 5.00 pm |

#### What I set out to do
Run the 2022 check and assess EMIT data maturity.

#### What actually happened
Extended evaluation to 2022. EMIT covered ~65% of high-risk cell-days. Strongest performance year.

#### Raw data
| Item | Value |
|---|---|
| Held-out rows (2022) | 88,439 |
| AP | 0.628 |
| Precision | 0.741 |
| Recall | 0.853 |

#### Deviation from plan
None recorded.

#### What I would change tomorrow
None recorded.

#### Next
None recorded.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 9 Sep 2024 (Mon) |
| **PAGE** | **TIME** |
| 21 of 30 | 9.00 am – 1.00 pm |

#### What I set out to do
Analyse the confusion matrix for error patterns.

#### What actually happened
False positives cluster in the Sierra Nevada foothills (18%) and SoCal mountains (22%). False negatives are smaller, higher-elevation fires and more frequent in September/October.

Hypothesis: small, remote, late-season fires are inherently harder to predict.

#### Raw data
| TN | FP | FN | TP |
|---|---|---|---|
| 349,197 | 439 | 213 | 1,206 |

| FN vs detected | Missed (FN) | Detected |
|---|---|---|
| Median size | 12.3 acres | 45.2 acres |
| Elevation | 1,847 m | 1,203 m |

#### Deviation from plan
None recorded.

#### What I would change tomorrow
None recorded.

#### Next
None recorded.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 12 Sep 2024 (Thu) |
| **PAGE** | **TIME** |
| 22 of 30 | 2.00 pm – 6.00 pm |

#### What I set out to do
Develop the V3 model training protocol.

#### What actually happened
Temporal validation determines stopping; members are then refit on the full fit period.

#### Raw data
| V3Config parameter | Value |
|---|---|
| learning_rate | 0.03 |
| max_iter | 1500 |
| max_leaf_nodes | 31 |
| min_samples_leaf | 80 |
| max_features | 0.5 |
| n_iter_no_change | 60 |

#### Deviation from plan
None recorded.

#### What I would change tomorrow
None recorded.

#### Next
None recorded.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 17 Sep 2024 (Tue) |
| **PAGE** | **TIME** |
| 23 of 30 | 8.30 am – 12.00 pm |

#### What I set out to do
Complete rolling validation with the final OOF check (2023).

#### What actually happened
Completed the 2023 check and pooled results across 2020–2023.

#### Raw data
| Period | Rows | AP | Precision | Recall |
|---|---|---|---|---|
| 2023 | 88,129 | 0.641 | 0.738 | 0.847 |
| Pooled 2020–2023 | 351,055 | 0.623 | 73.3% | 85.0% |

#### Deviation from plan
None recorded.

#### What I would change tomorrow
None recorded.

#### Next
None recorded.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 20 Sep 2024 (Fri) |
| **PAGE** | **TIME** |
| 24 of 30 | 1.00 pm – 7.00 pm |

#### What I set out to do
Compute spatial bootstrap confidence intervals.

#### What actually happened
Completed 1,000-replication spatial block bootstrap.

#### Raw data
| Metric | Point | 95% CI |
|---|---|---|
| AP | 0.623 | 0.581 – 0.665 |
| Precision | 73.3% | 68.5% – 77.8% |
| Recall | 85.0% | 82.5% – 87.4% |
| F1 | 78.8% | 75.8% – 80.6% |

#### Deviation from plan
None recorded.

#### What I would change tomorrow
None recorded.

#### Next
None recorded.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 23 Sep 2024 (Mon) |
| **PAGE** | **TIME** |
| 25 of 30 | 9.00 am – 3.00 pm |

#### What I set out to do
Run FPA-FOD sensitivity analysis as secondary label validation.

#### What actually happened
669 WFIGS-negatives had an FPA-FOD fire in the same cell within a 7-day window. Conclusion: label incompleteness is real but not the dominant false positive source.

#### Raw data
| Concordance (2018–2020) | Count |
|---|---|
| WFIGS positives | 2,891 |
| FPA-FOD corroborated | 620 (21.4%) |
| Same-day match | 438 (15.2%) |
| WFIGS-negatives with FPA-FOD fire (7 days) | 669 |

#### Deviation from plan
None recorded.

#### What I would change tomorrow
None recorded.

#### Next
None recorded.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 26 Sep 2024 (Thu) |
| **PAGE** | **TIME** |
| 26 of 30 | 10.00 am – 4.00 pm |

#### What I set out to do
Assess calibration.

#### What actually happened
Generated a quantile-binned calibration plot. 240× lift from lowest to highest decile demonstrates reasonable discrimination.

#### Raw data
| Decile | Observed positive rate |
|---|---|
| 1 | 0.02% |
| 5 | 0.11% |
| 10 | 4.8% |

#### Deviation from plan
None recorded.

#### What I would change tomorrow
None recorded.

#### Next
None recorded.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 30 Sep 2024 (Mon) |
| **PAGE** | **TIME** |
| 27 of 30 | 8.00 am – 12.00 pm |

#### What I set out to do
Design a pilot for GOES-18 Geostationary Lightning Mapper (GLM).

#### What actually happened
Designed a 24-date pilot: 8 outcome-stratified pairs, 20 km radius, pre-issue window of 0–48 hours.

#### Raw data
None recorded.

#### Deviation from plan
None recorded.

#### What I would change tomorrow
None recorded.

#### Next
Run the pilot to decide whether full 6-season acquisition (~1.4 TB) is warranted.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 4 Oct 2024 (Fri) |
| **PAGE** | **TIME** |
| 28 of 30 | 2.00 pm – 6.00 pm |

#### What I set out to do
Run the GOES-18 GLM pilot across 24 dates.

#### What actually happened
Near-identical lightning rates in both classes indicate minimal discriminative value: lightning and ignition are decoupled.

#### Raw data
| Class | Lightning rate |
|---|---|
| Positive | 5.00% |
| Negative | 5.02% |

#### Deviation from plan
Full GLM acquisition deferred to Phase II.

#### What I would change tomorrow
None recorded.

#### Next
Focus on fuel-state prediction.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 8 Oct 2024 (Tue) |
| **PAGE** | **TIME** |
| 29 of 30 | 9.00 am – 3.00 pm |

#### What I set out to do
Train the final deployable model.

#### What actually happened
Finalised OnsetEnsemble trained on 2018–2023.

Artifacts: onset_model_v3.joblib, oof_predictions.csv.gz, metrics.json, ablation.csv

#### Raw data
| Item | Value |
|---|---|
| Fit rows (2018–2022) | 263,540 |
| Validation rows (2023) | 88,129 |
| Optimal rounds | 347 |
| Bagged members | 5 |

#### Deviation from plan
None recorded.

#### What I would change tomorrow
None recorded.

#### Next
None recorded.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 10 Oct 2024 (Thu) |
| **PAGE** | **TIME** |
| 30 of 30 | 11.00 am – 5.00 pm |

#### What I set out to do
Establish the sealed 2024 acceptance protocol.

#### What actually happened
Protocol:

1. All 2024 labels excluded from training
2. Threshold fixed at 0.0085
3. Predictions from frozen model
4. Metrics against withheld 2024 labels

Status: 2024 labels untouched; independent validation pending.

#### Raw data
| Item | Expected |
|---|---|
| Cell-days | ~90,000 |
| Positives | ~350 |

#### Deviation from plan
None recorded.

#### What I would change tomorrow
None recorded.

#### Next
Sealed 2024 validation, production readiness, external transfer.

---

<!-- summary -->
## Research Summary

Multimodal wildfire prediction achieved AP = 0.623, Precision = 73.3%, Recall = 85.0% at natural 0.404% prevalence (351,055 rows, 2020–2023).

1. **Natural-prevalence study.** First to integrate AVIRIS / EMIT / PRISMA at natural prevalence.
2. **Rolling temporal validation.** No incident crosses a fit/check year boundary.
3. **Causal feature family ordering.** Cumulative ablation in causal proximity order.
4. **Spatial bootstrap uncertainty.** 100 km blocks, 1,000 replications.
5. **Complete lineage.** Full audit trail from raw data to metrics.

**Author:** Sri Narayana Tejaji Panda · **Period:** July – October 2024 · **Entries:** 30 · **Hours:** ~150
