# Research *Logbook*

 Project: *Hyperspectral Imaging for Multimodal Wildfire Prediction. · Sri Narayana Tejaji Panda.*


---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 6 Jul 2026 (Sat) |
| **PAGE** | **TIME** |
| 1 of 30 | 10.00 am – 1.15 pm |

#### What I set out to do
Write down my research question as it stands today, before I start reading too much, and list which data I think I need.

#### What actually happened
First version of my question: *"Can satellite images that see hundreds of colours (hyperspectral) tell us where a wildfire will start tomorrow?"* I know this is too vague: "where" needs a grid, and "start" needs a definition.

Read about NASA EMIT (on the ISS since 2022), AVIRIS (airplane) and PRISMA (Italian satellite). Made a first list of other things that probably matter: weather, dryness of fuel, terrain, roads (people start fires), and past fires.

#### Raw data
| Source | What it gives | Access? |
|---|---|---|
| EMIT L2A | 285-band reflectance, 380–2,500 nm | Earthdata login needed |
| FIRMS | Satellite hot-spot detections | Open |
| WFIGS (NIFC) | Official wildfire reports | Open |

#### Deviation from plan
None — this is Day 1.

#### What I would change tomorrow
Keep a separate page for paper references with links; I already lost one tab.

#### Next
Make an Earthdata account and try downloading one EMIT file.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 7 Jul 2026 (Sun) |
| **PAGE** | **TIME** |
| 2 of 30 | 3.00 pm – 7.00 pm |

#### What I set out to do
Download EMIT granules for the Western U.S. and check whether they are usable.

#### What actually happened
Earthdata API connection worked on the third try (token expired the first time). Opened the first granules: clear striping along scan lines, from the way the ISS sensor scans. Used the geometry files that come with each granule to fix the geolocation.

Wrote a quick script to check the cloud mask. About 8% of Western U.S. granules have more than 20% cloud. I will exclude those from training rather than try to repair them.

#### Raw data
| Item | Value |
|---|---|
| Bands per granule | 285 |
| Granules with >20% cloud | ~8% |

#### Deviation from plan
None.

#### What I would change tomorrow
Save the metadata (granule ID, date, cloud %) into a CSV as I download, not afterwards.

#### Next
Cross-check cloud masks against Sentinel-2 QA bands. Work out how to define "fire start" properly.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 13 Jul 2026 (Sat) |
| **PAGE** | **TIME** |
| 3 of 30 | 11.00 am – 12.00 pm (review session) · 4.00 pm – 6.00 pm |

#### What I set out to do
Review my own research question in a structured session. Sharpen the question and sort out forms.

#### What actually happened
**Review notes.** My question needs a unit: I settled on *grid cell × day* across the Western U.S., predicting whether a new wildfire (WFIGS report) starts in that cell the next day. Also decided: evaluate at the *real* rate of fires (very rare), not a balanced dataset, because balanced data makes models look better than they are.

**Ethics/safety.** Project uses only public satellite and government data — no humans, animals or hazardous materials. Filled Research Plan (Form 1A) and checklist forms today.

Revised question: *"Does adding hyperspectral vegetation data to weather, fuel and terrain data improve next-day prediction of new wildfire starts, at natural prevalence?"*

#### Raw data
None — planning session.

#### Deviation from plan
Changed the question from "where will fires start" to a cell-day prediction. Changed evaluation from balanced to natural prevalence.

#### What I would change tomorrow
Write down questions to resolve before the session; I forgot to settle compute needs.

#### Next
Look at FIRMS data around July 4th — holiday fireworks may show up as hot spots.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 14 Jul 2026 (Sun) |
| **PAGE** | **TIME** |
| 4 of 30 | 2.30 pm – 6.30 pm |

#### What I set out to do
Check FIRMS thermal detections around the July 4th holiday in past years.

#### What actually happened
The holiday effect is real. FIRMS detections for July 2–6 have many extra hot spots from fireworks and agricultural burning — 127 anomalous signatures in California alone. My data can't tell a human-caused holiday ignition from a natural one.

Tried a quick Naive Bayes baseline to see how much it matters: precision drops by 18% during holiday periods.

#### Raw data
| Item | Value |
|---|---|
| Anomalous thermal signatures (CA, Jul 2–6) | 127 |
| Naive Bayes precision drop, holiday periods | 18% |

#### Deviation from plan
Not planned — added a "calendar" feature group to the plan because of this.

#### What I would change tomorrow
Should have checked other holidays too, not only July 4th.

#### Next
Add calendar features: day of week, holiday flag, July 4th ± 3 days. Then compare WFIGS reports with FIRMS.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 17 Jul 2026 (Wed) |
| **PAGE** | **TIME** |
| 5 of 30 | 7.00 pm – 9.15 pm |

#### What I set out to do
Check how well official WFIGS fire reports match FIRMS satellite detections.

#### What actually happened
Short session after school. Of 2,347 WFIGS records from July 2023, only 73% had a FIRMS detection in the 48 hours before. The misses are not random: steep cells (slope >25°) have fewer FIRMS detections, probably because terrain hides the fire from the satellite.

Decision: use WFIGS as the label (it's what fire agencies actually act on), but remember it is noisier.

#### Raw data
| Item | Value |
|---|---|
| WFIGS records, July 2023 | 2,347 |
| With FIRMS detection ≤48 h before | 73% |
| Positives with FIRMS/WFIGS offset >3 days | ~450 |

#### Deviation from plan
None.

#### What I would change tomorrow
Plot the mismatches on a map instead of only counting them — the slope pattern was only visible by luck.

#### Next
Pilot: can I make hyperspectral-like data for years before EMIT existed?

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 20 Jul 2026 (Sat) |
| **PAGE** | **TIME** |
| 6 of 30 | 9.30 am – 1.00 pm · 3.00 pm – 5.30 pm |

#### What I set out to do
Pilot: reconstruct hyperspectral spectra from multispectral HLS images using a pretrained transformer model, so that 2018–2021 (before EMIT) can be used for training.

#### What actually happened
First run crashed — out of memory on my laptop at batch size 64. Dropped to 8 and it worked but slowly. Tested on 500 locations from 2020–2022 where real spectra exist to compare against.

Results are good enough for *training*, but I will only use real EMIT spectra for *testing*, so reconstruction errors can't make the results look better.

#### Raw data
| Metric (n = 500 locations) | Value |
|---|---|
| SAM (mean spectral angle) | 0.087 rad |
| SSIM | 0.847 |
| MSE | 4.2 × 10⁻³ |

#### Deviation from plan
Planned 2,000 pilot locations; did 500 because of memory/time.

#### What I would change tomorrow
Test with a tiny batch first before launching a long run.

#### Next
Write the full list of feature groups.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 21 Jul 2026 (Sun) |
| **PAGE** | **TIME** |
| 7 of 30 | 4.00 pm – 8.00 pm |

#### What I set out to do
List all predictor families and the features in each.

#### What actually happened
Ended up with 11 families, 96 features in total:

1. Incident history (past WFIGS fires nearby)
2. Weather (NASA POWER: temperature, rain, wind, humidity)
3. Fire danger (gridMET ERC, BI, FM100, FM1000)
4. Terrain (SRTM elevation, slope, aspect, roughness)
5. Vegetation (MODIS NDVI, EVI, NBR)
6. Fuel wetness (NASA POWER root-zone and surface moisture)
7. Human access (TIGER roads)
8. Cause history (FPA-FOD 1992–2017)
9. Calendar timing (from Entry 4)
10. Thunder (NOAA ISD reports)
11. Hyperspectral (EMIT, AVIRIS, PRISMA, reconstructed HLS)

#### Raw data
| Item | Value |
|---|---|
| Families | 11 |
| Engineered features | 96 |

#### Deviation from plan
Calendar and thunder families were not in my Day-1 list.

#### What I would change tomorrow
Nothing major — but I should note the exact API query and version for each data source next to the feature, so every number stays reproducible.

#### Next
Choose a model.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 27 Jul 2026 (Sat) |
| **PAGE** | **TIME** |
| 8 of 30 | 10.00 am – 2.00 pm |

#### What I set out to do
Train a small neural network on the features.

#### What actually happened
The neural network was slow and overfit quickly; it also needed every feature scaled and gaps filled. Switched to histogram gradient boosting (scikit-learn), which handles mixed feature types and missing values by itself and trains in minutes. Ran a small search.

#### Raw data
| Parameter | Search range | Selected |
|---|---|---|
| max_iter | 100–500 | 250 |
| learning_rate | 0.02–0.08 | 0.04 |
| max_leaf_nodes | 10–31 | 15 |
| min_samples_leaf | 20–60 | 40 |
| l2_regularization | 1–50 | 10.0 |

#### Deviation from plan
Planned a neural network; switched to gradient boosting. Reason: speed, missing-data handling, easier to explain.

#### What I would change tomorrow
Try the simple model first next time.

#### Next
Work out what a "good" score even means when fires are this rare.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 28 Jul 2026 (Sun) |
| **PAGE** | **TIME** |
| 9 of 30 | 3.00 pm – 6.15 pm |

#### What I set out to do
Understand what scores are meaningful at the natural fire rate.

#### What actually happened
Only 0.404% of cell-days have a new fire (about 1 in 247). Simulated a random classifier: its average precision (AP) is ≈ 0.004 — basically the fire rate. A weather-only model gets AP = 0.118, which is 29.5× better than random. So there is real signal.

This confirms the natural-prevalence decision: if I had balanced the data, the numbers would look much higher but mean less.

#### Raw data
| Item | Value |
|---|---|
| Evaluation rows | 351,055 |
| Positive rate | 0.404% (~1:247) |
| Random classifier AP | ≈ 0.004 |
| Weather-only AP | 0.118 |

#### Deviation from plan
None.

#### What I would change tomorrow
Write down the arithmetic linking the random baseline to the class rate, so I remember why the numbers are what they are when writing up.

#### Next
Make sure test years never leak into training.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 3 Aug 2026 (Sat) |
| **PAGE** | **TIME** |
| 10 of 30 | 10.30 am – 2.30 pm |

#### What I set out to do
Set up rolling yearly test splits and check for data leakage.

#### What actually happened
Design: train on all years before the test year, test on that year (2020, 2021, 2022, 2023). Wrote a script that checks no fire incident ID appears in both the training and test part. A big fire can last weeks, so this matters. All four splits passed.

#### Raw data
| Test year | Training years | Shared incidents |
|---|---|---|
| 2020 | 2018–2019 | 0 |
| 2021 | 2018–2020 | 0 |
| 2022 | 2018–2021 | 0 |
| 2023 | 2018–2022 | 0 |

#### Deviation from plan
None.

#### What I would change tomorrow
Run this check automatically every time I rebuild the dataset.

#### Next
Look at how much hyperspectral coverage each source really gives.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 4 Aug 2026 (Sun) |
| **PAGE** | **TIME** |
| 11 of 30 | 5.00 pm – 8.00 pm |

#### What I set out to do
Count hyperspectral coverage per source.

#### What actually happened
AVIRIS flight lines favour easy-to-reach areas, so high mountains are under-covered — that's a sampling bias. EMIT only exists from 2022. The reconstructed HLS data gives the most even coverage across years, which is why the pilot in Entry 6 matters.

#### Raw data
| Source | Coverage (cell-days) |
|---|---|
| AVIRIS | ~2.3 million |
| EMIT (2022–2023) | ~0.8 million |
| PRISMA | ~0.4 million |
| Reconstructed HLS | ~4.1 million |

#### Deviation from plan
None.

#### What I would change tomorrow
I only counted totals — split the coverage by month as well, since the balance across the fire season matters as much as the total.

#### Next
Reduce 285 bands to a few useful features.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 7 Aug 2026 (Wed) |
| **PAGE** | **TIME** |
| 12 of 30 | 7.30 pm – 9.30 pm |

#### What I set out to do
Run PCA on EMIT reflectance.

#### What actually happened
First attempt gave strange components — forgot to remove the water-vapour absorption bands, where the signal is mostly noise. Masked those and re-ran. PC1 tracks vegetation cover (correlates with NDVI, r = 0.87); PC2 looks like canopy water. First 15 PCs keep 94% of the variance.

#### Raw data
| Component | Variance | Interpretation |
|---|---|---|
| PC1 | 34.2% | Vegetation cover |
| PC2 | 18.7% | Canopy water |
| PC1–15 | 94% cumulative | |

#### Deviation from plan
Re-ran after masking absorption bands.

#### What I would change tomorrow
Mask bad bands as the first step in the pipeline, always.

#### Next
Plan the ablation experiment.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 10 Aug 2026 (Sat) |
| **PAGE** | **TIME** |
| 13 of 30 | 11.00 am – 11.45 am (design session) · 2.00 pm – 4.30 pm |

#### What I set out to do
Design how to show *which* data helps.

#### What actually happened
**Design notes.** My first idea was to remove one family at a time (leave-one-out). After thinking it through, I chose a cumulative ablation instead: add families one by one in the order they act on a fire (what has happened → weather → fuel → landscape → people → spectra), so each step shows what it adds on top of the earlier ones.

Agreed order: Incident → Weather → Fire danger → MODIS → Terrain → Fuel wetness → Roads → Cause history → Calendar → Thunder → Hyperspectral.

#### Raw data
None — design session.

#### Deviation from plan
Ablation method changed from leave-one-out to cumulative.

#### What I would change tomorrow
Write the design and reasoning into a short README before coding it, so the implementation can be checked against the plan.

#### Next
Quick test of interaction features.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 11 Aug 2026 (Sun) |
| **PAGE** | **TIME** |
| 14 of 30 | 3.30 pm – 6.00 pm |

#### What I set out to do
Test whether hand-made interaction features (e.g. wind × dryness) help.

#### What actually happened
Added several products of feature pairs. None improved results on validation. Gradient-boosted trees already combine features through their splits, so these were redundant.

#### Raw data
None worth recording — all differences were within run-to-run noise.

#### Deviation from plan
Dropped interaction terms to keep the model easier to explain.

#### What I would change tomorrow
Write down the exact numbers even when the answer is "no effect".

#### Next
Look at thunder data as a lightning proxy.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 15 Aug 2026 (Thu, school holiday) |
| **PAGE** | **TIME** |
| 15 of 30 | 10.00 am – 4.00 pm |

#### What I set out to do
Check NOAA ISD weather station thunder reports as a lightning proxy.

#### What actually happened
Downloaded 3,392 station-years (69.6 million observations). Thunder is rare: 0.08% of reports. Correlation with fire starts is weak but present (r = 0.12). Real lightning data (GOES-R GLM) would be about 1.4 TB — too big for me right now.

#### Raw data
| Item | Value |
|---|---|
| Station-years | 3,392 |
| Observations | 69.6 million |
| Thunder reports | 59,145 (0.08%) |
| Correlation with positives | r = 0.12 |

#### Deviation from plan
Use ISD thunder now; GLM lightning postponed.

#### What I would change tomorrow
Keep the station IDs and quality-control flags in the saved file — I discarded them after parsing, and I may need them again.

#### Next
Fix my confidence intervals — nearby cells are not independent.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 17 Aug 2026 (Sat) |
| **PAGE** | **TIME** |
| 16 of 30 | 10.00 am – 1.30 pm |

#### What I set out to do
Write a spatial block bootstrap for confidence intervals.

#### What actually happened
Normal bootstrap treats every cell-day as independent, but neighbouring cells share weather and fires. Split the Western U.S. into 100 km blocks (355 blocks) and resampled whole blocks, 1,000 times. Tested on an early model: intervals are about twice as wide as the naive bootstrap. The naive one was too confident.

#### Raw data
| Method | Precision CI |
|---|---|
| Spatial block | ±4.5% |
| Naive | ±2.1% |

#### Deviation from plan
None.

#### What I would change tomorrow
Test a couple of other block sizes (e.g. 50 km, 200 km) to make sure the intervals aren't sensitive to the 100 km choice.

#### Next
Make the model more stable between runs.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 18 Aug 2026 (Sun) |
| **PAGE** | **TIME** |
| 17 of 30 | 2.00 pm – 7.00 pm |

#### What I set out to do
Reduce run-to-run variation; finalise the model settings before running any test year.

#### What actually happened
Results changed noticeably with the random seed. Built a 5-seed ensemble (each member sees 50% of features; final prediction = average). Variance dropped by ~35% in cross-validation.

Also set the final ("V3") configuration: the number of boosting rounds is chosen by early stopping on the most recent training year, then each member is refit on all training years.

#### Raw data
| V3 setting | Value |
|---|---|
| Seeds | 42–46 |
| learning_rate | 0.03 |
| max_iter (cap) | 1500 |
| max_leaf_nodes / min_samples_leaf | 31 / 80 |
| max_features | 0.5 |
| n_iter_no_change | 60 |

#### Deviation from plan
V3 replaces the settings from Entry 8. Fixed *before* opening any test year.

#### What I would change tomorrow
Write down the library versions (Python, scikit-learn) next to the settings, since a settings file alone won't reproduce results after an update.

#### Next
Run the 2020 test year.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 24 Aug 2026 (Sat) |
| **PAGE** | **TIME** |
| 18 of 30 | 10.00 am – 3.00 pm |

#### What I set out to do
First test year: train 2018–2019, test 2020.

#### What actually happened
2020 was an extreme season (August Complex in California, Beachie Creek in Oregon), so I expected the model to struggle. It held up reasonably.

#### Raw data
| Item | Value |
|---|---|
| Training rows | 178,888 |
| Test rows (2020) | 86,943 |
| AP | 0.581 |
| Precision @ recall ≥ 0.85 | 0.682 |

#### Deviation from plan
None.

#### What I would change tomorrow
Save predictions per row, not only summary metrics — I'll need them later.

#### Next
2021 test year.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 25 Aug 2026 (Sun) |
| **PAGE** | **TIME** |
| 19 of 30 | 3.00 pm – 7.00 pm |

#### What I set out to do
Train 2018–2020, test 2021.

#### What actually happened
Better than 2020. Probably because there is one more training year, and 2021 was a less extreme season. (EMIT did not exist yet, so hyperspectral data here is reconstructed HLS and AVIRIS only.)

#### Raw data
| Item | Value |
|---|---|
| Test rows (2021) | 87,544 |
| AP | 0.612 |
| Precision @ recall ≥ 0.85 | 0.739 |
| Boosting rounds chosen | 347 |

#### Deviation from plan
Re-ran 2020 with per-row predictions saved (from Entry 18 note). Metrics unchanged.

#### What I would change tomorrow
Write down my guess about *why* 2021 did better as a short note in the results file, so I don't re-derive it later from memory.

#### Next
Decide the alert threshold rule before seeing more results.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 31 Aug 2026 (Sat) |
| **PAGE** | **TIME** |
| 20 of 30 | 11.00 am – 1.00 pm |

#### What I set out to do
Fix a threshold rule in advance, so I can't tune it to look good later.

#### What actually happened
Missing a fire is worse than a false alarm, so rule: **choose the threshold with the highest precision while recall stays ≥ 85%**, computed on pooled test predictions once all four years are done. Written down today, before 2022 and 2023 results.

#### Raw data
None — rule definition.

#### Deviation from plan
None.

#### What I would change tomorrow
Short session — school test on Monday.

#### Next
2022 test year.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 1 Sep 2026 (Sun) |
| **PAGE** | **TIME** |
| 21 of 30 | 4.00 pm – 7.30 pm |

#### What I set out to do
Train 2018–2021, test 2022.

#### What actually happened
First year with real EMIT data (EMIT covers ~65% of high-risk cell-days from August). Best year so far.

#### Raw data
| Item | Value |
|---|---|
| Test rows (2022) | 88,439 |
| AP | 0.628 |
| Precision | 0.741 |
| Recall | 0.853 |

#### Deviation from plan
None.

#### What I would change tomorrow
Make the comparison plots (per-year AP, PR curves) as each year finishes, instead of leaving them all for the end.

#### Next
2023 test year and pooled results.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 7 Sep 2026 (Sat) |
| **PAGE** | **TIME** |
| 22 of 30 | 10.00 am – 2.30 pm |

#### What I set out to do
Train 2018–2022, test 2023, then pool all four test years and apply the threshold rule from Entry 20.

#### What actually happened
2023 was the best single year. Pooled 2020–2023 and applied the rule: threshold = 0.0085.

#### Raw data
| Period | Rows | AP | Precision | Recall | F1 |
|---|---|---|---|---|---|
| 2023 | 88,129 | 0.641 | 0.738 | 0.847 | — |
| Pooled 2020–23 | 351,055 | 0.623 | 73.3% | 85.0% | 78.8% |

#### Deviation from plan
None.

#### What I would change tomorrow
Set a random seed for every stage (sampling, threshold sweep) so the pooled numbers can be regenerated exactly.

#### Next
Look at what the model gets wrong.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 8 Sep 2026 (Sun) |
| **PAGE** | **TIME** |
| 23 of 30 | 3.00 pm – 6.30 pm |

#### What I set out to do
Study errors in the pooled confusion matrix.

#### What actually happened
False alarms cluster in the Sierra Nevada foothills (18%) and Southern California mountains (22%). Missed fires are smaller, higher up and more often in September/October.

My guess: small, remote, late-season fires are harder because they have less warning signal. Can't prove it yet.

#### Raw data
| TN | FP | FN | TP |
|---|---|---|---|
| 349,197 | 439 | 213 | 1,206 |

| | Missed fires | Detected fires |
|---|---|---|
| Median size | 12.3 acres | 45.2 acres |
| Median elevation | 1,847 m | 1,203 m |

#### Deviation from plan
None.

#### What I would change tomorrow
Draw the false alarms and misses as maps, not only tables — spatial tables hide patterns in the same way the FIRMS mismatch did (Entry 5).

#### Next
Run the full cumulative ablation (Entry 13 design).

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 11 Sep 2026 (Wed) |
| **PAGE** | **TIME** |
| 24 of 30 | 6.30 pm – 9.30 pm (runs left overnight) |

#### What I set out to do
Cumulative ablation on the pooled test years.

#### What actually happened
Started the 11 runs at 6.30 pm, left them overnight, checked results before school. Hyperspectral gives the largest single jump (+0.125 AP), which is the main finding for my hypothesis. Fuel wetness was the second-biggest jump.

#### Raw data
| Added family | AP | | Added family | AP |
|---|---|---|---|---|
| Incident | 0.045 | | Roads | 0.406 |
| Weather | 0.118 | | Cause history | 0.419 |
| Fire danger | 0.222 | | Calendar | 0.441 |
| MODIS | 0.249 | | Thunder | 0.498 |
| Terrain | 0.267 | | **Hyperspectral** | **0.623** |
| Fuel wetness | 0.389 | | | |

#### Deviation from plan
None.

#### What I would change tomorrow
Note down the runtime of each ablation step; I'll need the estimates when planning future runs.

#### Next
Confidence intervals for the final numbers.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 14 Sep 2026 (Sat) |
| **PAGE** | **TIME** |
| 25 of 30 | 10.00 am – 1.00 pm |

#### What I set out to do
Spatial block bootstrap (Entry 16) on the final pooled predictions.

#### What actually happened
1,000 replications took about 2 hours. All intervals are well above the random baseline (AP ≈ 0.004).

#### Raw data
| Metric | Value | 95% CI |
|---|---|---|
| AP | 0.623 | 0.581 – 0.665 |
| Precision | 73.3% | 68.5% – 77.8% |
| Recall | 85.0% | 82.5% – 87.4% |
| F1 | 78.8% | 75.8% – 80.6% |

#### Deviation from plan
None.

#### What I would change tomorrow
Save the bootstrap replicate values (not just the final intervals), so I can plot or re-summarise them without a 2-hour re-run.

#### Next
Check calibration.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 15 Sep 2026 (Sun) |
| **PAGE** | **TIME** |
| 26 of 30 | 4.00 pm – 6.00 pm |

#### What I set out to do
Check whether higher predicted risk really means more fires.

#### What actually happened
Sorted predictions into 10 equal groups (deciles). The real fire rate rises steadily, from 0.02% in the lowest group to 4.8% in the highest — a 240× difference.

#### Raw data
| Decile | Observed fire rate |
|---|---|
| 1 (lowest risk) | 0.02% |
| 5 | 0.11% |
| 10 (highest risk) | 4.8% |

#### Deviation from plan
None.

#### What I would change tomorrow
Record all 10 deciles, not just three.

#### Next
Are my labels missing fires? Check against FPA-FOD.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 21 Sep 2026 (Sat) |
| **PAGE** | **TIME** |
| 27 of 30 | 10.30 am – 2.00 pm |

#### What I set out to do
Compare WFIGS labels with the FPA-FOD fire database (2018–2020) to see how many "false alarms" were real fires that WFIGS missed.

#### What actually happened
Only 21.4% of WFIGS fires were found in FPA-FOD. 669 of my "no fire" cells had an FPA-FOD fire within 7 days. So labels are incomplete, but this explains only part of the 439 false alarms.

#### Raw data
| Item | Count |
|---|---|
| WFIGS positives | 2,891 |
| Also in FPA-FOD | 620 (21.4%) |
| Same-day match | 438 (15.2%) |
| WFIGS-negatives with FPA-FOD fire (7 days) | 669 |

#### Deviation from plan
None.

#### What I would change tomorrow
Write down the matching rule (radius, time window, size floor) I actually used — I tuned it while going and only the final numbers are recorded.

#### Next
Design a small lightning pilot before deciding on the 1.4 TB download.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 22 Sep 2026 (Sun) |
| **PAGE** | **TIME** |
| 28 of 30 | 3.00 pm – 5.30 pm |

#### What I set out to do
Design a GOES-18 lightning (GLM) pilot.

#### What actually happened
Design: 24 dates (8 pairs, matched fire / no-fire days), lightning within 20 km in the 0–48 hours before. If fire days show clearly more lightning, the full download is worth it.

#### Raw data
None — design only.

#### Deviation from plan
None.

#### What I would change tomorrow
Fix the criteria that would make me accept or reject the full download *in writing* now, before seeing any pilot numbers.

#### Next
Run the pilot next weekend.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 28 Sep 2026 (Sat) |
| **PAGE** | **TIME** |
| 29 of 30 | 10.00 am – 3.00 pm |

#### What I set out to do
Run the GLM pilot.

#### What actually happened
Lightning rates were almost identical for fire and no-fire cases. At this scale, lightning flashes alone don't separate them. Surprising, since ISD thunder helped in the ablation (Entry 24) — maybe thunder reports carry other weather information. Something to check later.

#### Raw data
| Class | Lightning rate |
|---|---|
| Fire | 5.00% |
| No fire | 5.02% |

#### Deviation from plan
Full GLM download cancelled for this phase. Focus on fuel state instead.

#### What I would change tomorrow
Write the negative result down properly now, while the details are fresh — it's easy to skim over a "nothing happened" finding.

#### Next
Train the final model; lock the 2026 test.

---

<!-- entry -->
| PROJECT | DATE |
|---|---|
| Hyperspectral Wildfire Prediction | 5 Oct 2026 (Sat) |
| **PAGE** | **TIME** |
| 30 of 30 | 10.00 am – 2.00 pm |

#### What I set out to do
Train the final model and seal 2026 as an untouched test year.

#### What actually happened
Trained the final ensemble on 2018–2022 with 2023 for early stopping. Saved the model, predictions, metrics and ablation table.

Sealed-2026 rules (written before opening any 2026 labels): no 2026 labels in training; threshold stays 0.0085; model frozen; score once against 2026 labels. Emailed the rules to myself so there is a dated copy.

#### Raw data
| Item | Value |
|---|---|
| Fit rows (2018–2022) | 263,540 |
| Early-stop rows (2023) | 88,129 |
| Rounds / members | 347 / 5 |
| Expected 2026 size | ~90,000 cell-days, ~350 fires |

#### Deviation from plan
None.

#### What I would change tomorrow
Copy the final model, dataset and logs to an external drive; everything currently lives on one laptop.

#### Next
Score sealed 2026 once labels are released. Start poster.

---

<!-- summary -->
## Research Summary

At the natural fire rate (0.404%, 351,055 cell-days, 2020–2023), the model reached AP = 0.623 [0.581–0.665], precision 73.3% and recall 85.0%. Adding hyperspectral data gave the largest single gain (+0.125 AP).
