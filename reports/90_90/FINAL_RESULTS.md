# Final 90/90 Results

## Status

**90/90 demonstrated: NO.** No authorized rolling-OOF candidate has a simultaneous 90% precision / 90% recall threshold, and no deployment-representative untouched evaluation cohort is currently available.

## Best valid frozen candidate

- Model: combined PCA logistic.
- Threshold: 0.27465383749812028.
- Cohort: buffered chronological outer development; event-enriched prevalence 33.33%.
- Support: 58 positive cell-date events, 39 dependency groups.
- Confusion: TN 29, FP 87, FN 10, TP 48.
- Precision 35.56%, recall 82.76%, F1 49.74%, AP 0.4111.

This event-enriched result is not deployment precision. The strongest actual-wildfire discovery model on the natural 2023 western-CONUS opportunity population is regularized logistic regression at threshold 0.001637182383424512: TN 49,115, FP 38,763, FN 31, TP 220; precision 0.5643%, recall 87.6494%, AP 0.01233 at prevalence 0.2848%. It was selected on 2021/2022 temporal OOF before 2023 scoring.

NASA POWER weather augmentation improved rolling temporal OOF AP by 21.1% over history logistic, selecting weather HGB. At its development threshold it produced precision 0.5242% and recall 90.0407% (181,947 TN, 168,124 FP, 98 FN, 886 TP). Best precision at recall >=70% was 0.8346%. No outer or acceptance evaluation was performed.

SRTM terrain improved paired weather-HGB AP by only 0.28%. Weather+terrain HGB reached 0.5379% precision at 90.04% recall and 0.8237% precision at recall >=70%; no 70/70 interval existed. No outer or acceptance evaluation was performed.

## Required constrained trade-offs

- Best rolling-OOF precision at recall >=90%: 36.62% (recall 92.86%).
- Best rolling-OOF recall at precision >=90%: 10.71% (precision 100.00%).
- Natural-prevalence local model best OOF precision at recall >=90%: 0.466%.
- Natural-prevalence local model best OOF recall at precision >=90%: 0.225%.

## Empirical blocker

The event-enriched and natural-prevalence score rankings do not contain a 90/90 operating interval. Strict onset eligibility leaves only 15 complete events. The local wildfire model lacks weather, fuel, terrain, lightning/human ignition, and observation-opportunity features; at high recall it produces tens of thousands of false alerts. Dataset V2 is only 94,008/600,000 rows and extraction is stopped because EECU quota is exhausted.

## Single next experiment

Restore legitimate Earth Engine quota, verify all 340 checkpoints, resume at `2018_20181021_000000`, complete 2018-2023 Dataset V2 feature coverage unchanged, construct observation-eligible natural-prevalence WFIGS development cohorts, freeze temporal OOF model/calibration/threshold, and only then authorize one untouched deployment-relevant evaluation. The sealed 2024 labels remain untouched.

What is proven: baseline metrics and threshold infeasibility on authorized scores. What is provisional: event-enriched model comparisons. What remains blocked: identifiable incident onset, complete natural-prevalence features, and adequate independent positives.
