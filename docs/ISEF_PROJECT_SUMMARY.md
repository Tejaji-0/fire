# Project Summary

## Research question

Can measured pre-forecast hyperspectral reflectance improve seven-day
vegetation-fire detection prediction, and do the available labels support a
claim about new wildfire onset?

## Methods

- Projected qualifying FIRMS detections to 5 km cells.
- Matched EMIT scenes ending before issue time and pre-date ERA5-Land weather.
- Kept related scenes, nearby detections, and reused cells in dependency groups.
- Compared weather-only, spectral-only, combined, and conservative tree models.
- Selected candidates and thresholds from development predictions before
  chronological evaluation.
- Preserved historical results and versioned every label sensitivity.

## Principal findings

- No scientifically valid evaluation achieved 90% precision and 90% recall at
  one frozen threshold.
- The selected chronological combined model reached 35.56% precision and 82.76%
  recall on an event-enriched cohort with 58 positive events and 39 groups.
- Nearby-control contamination existed but did not materially explain failure.
- The target represents future observed vegetation-fire detection, not verified
  wildfire ignition. Strict eligibility left only 15 complete event triplets.
- Natural-prevalence Dataset V2 is incomplete and was not used for training.
- A complete local WFIGS discovery model used 529,943 opportunities but reached
  only 0.564% precision and 87.65% recall because 38,763 false positives remained.
- NASA POWER weather improved temporal AP by 21.1%, but precision at 90% recall
  remained 0.524%; weather did not solve false alerts.
- SRTM terrain improved weather-HGB AP by only 0.28% and still had no 70/70 point.

## Significance

The project demonstrates why high recall alone is unsafe for rare-event alerting
and provides a reproducible design for future incident-linked,
observation-aware wildfire research. It is research-only and must not guide
emergency decisions.
