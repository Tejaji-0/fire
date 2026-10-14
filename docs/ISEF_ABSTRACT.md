# Abstract

This project tested whether pre-date NASA EMIT hyperspectral reflectance and
weather could predict a qualifying NASA FIRMS vegetation-fire detection within
seven days in 5 km cells. The canonical future-year test had 810 rows but only
nine positives; weather-only average precision was 0.0279, compared with 0.0212
for hyperspectral-only and 0.0250 for combined features. A later preregistered,
dependency-group-disjoint chronological sensitivity used 170 positive anchors
and buffered controls. The development-selected combined PCA logistic model
reached 35.56% precision and 82.76% recall (29 TN, 87 FP, 10 FN, 48 TP) on 58
October-onward positive events across 39 groups. No candidate achieved 90%
precision and 90% recall at one frozen threshold.

A label audit found that the target was a date-level type-0 vegetation-fire
detection, not verified wildfire ignition: exact acquisition time and incident
identity were unavailable, 13/58 positives had zero-day lead, and 33/58 had
prior radius-2 activity within 90 days. A preregistered strict-onset sensitivity
retained only 15 complete event triplets, below its 20-event requirement, so
strict performance was withheld. A natural-prevalence WFIGS-based dataset was
designed, but Earth Engine quota exhaustion stopped weather/fuel extraction at
94,008/600,000 verified rows. A separate local-only WFIGS discovery model used
529,943 complete opportunities and selected logistic regression by 2021/2022
temporal OOF before 2023 evaluation. It achieved 0.564% precision and 87.65%
recall (220 TP, 38,763 FP, 31 FN, 49,115 TN) at 0.285% prevalence. Thus local
incident history improved ranking but not alert precision. The study identifies
label validity and missing causal weather/fuel/ignition information as the main
limitations. NASA POWER weather improved temporal-OOF AP by 21.1%, but precision
at 90% recall remained 0.524% and no 70/70 threshold existed. The study does not
claim an operational predictor.
