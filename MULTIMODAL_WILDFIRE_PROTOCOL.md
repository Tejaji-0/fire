# Multimodal Wildfire Protocol V1

## Frozen objective

Predict official WFIGS wildfire discovery in a Western-US 5 km opportunity
population without positive enrichment. Candidate horizons are 1 hour, 24 hours,
3 days, and 7 days. Horizon, model, and threshold are selected only from rolling
temporal development checks through 2023. Data from 2024 and 2025 are prohibited
during development; 2025 is reserved for future one-time acceptance.

The primary success gate is at least 90% precision and 90% recall simultaneously
at one frozen threshold under natural prevalence. Selection maximizes precision
subject to recall of at least 90%. The 70/70 gate is an interim milestone only.
Failure to meet either gate remains a reportable result.

## Primary hypothesis

The existing history, weather, terrain, and wetness models lack direct ignition
opportunity and current vegetation-condition information. Pre-cutoff lightning,
human-access proxies, published fire-danger indices, and lagged multispectral
vegetation features will be tested for temporal OOF improvement. Hyperspectral
features are an incremental mechanistic substudy because EMIT coverage is too
sparse to support continuous regional prediction.

## Required comparisons

1. Incident history only.
2. Published fire-danger index only.
3. Weather plus incident history.
4. Full model without multispectral features.
5. Full model without hyperspectral features.
6. Full multimodal model on rows where each optional modality is available.

Precision-recall curves, calibration, threshold tradeoffs, confusion matrices,
lead-time performance, ablations, year sensitivity, geographic sensitivity, and
incident-group bootstrap intervals are required. External satellite-detection
tasks for Canada, Australia, Mediterranean Europe, and India must be reported
separately from the official-discovery primary task. South Africa cannot be
reused for tuning or model selection.

## Claim boundary

Passing 70/70 would establish only that the preregistered metric gate was met on
the specified evaluation. A production-ready claim additionally requires
external reliability, latency, drift, calibration, failure-mode, and operational
monitoring evidence. No emergency-use claim is permitted from development OOF.
