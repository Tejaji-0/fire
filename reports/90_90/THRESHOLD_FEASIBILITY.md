# Threshold Feasibility

No buffered rolling-OOF candidate contains a threshold with precision >=90% and recall >=90% simultaneously: **False**.

The strongest rolling-OOF precision subject to recall >=90% is 36.6197% at recall 92.8571% for `combined_pca_logistic` (buffered cohort).

The strongest rolling-OOF recall subject to precision >=90% is 10.7143% at precision 100.0000% for `combined_pca_logistic` (buffered cohort).

For the preselected combined model, rolling-OOF best precision at recall >=90% is 36.6197%; best recall at precision >=90% is 10.7143%. Its outer curve is descriptive only and cannot change the frozen candidate or threshold.

Calibration or rethresholding cannot repair this ranking failure. Full values are in `artifacts/90_90_evidence_v1/threshold_feasibility.csv`, with curves and the 90% gate in `precision_recall_feasibility.png`.

For the natural-prevalence local WFIGS model, best temporal-OOF precision at recall >=90% is 0.4656%; best recall at precision >=90% is 0.2252%. No local candidate has a joint interval.
