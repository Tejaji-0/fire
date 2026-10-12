# Event-First Hyperspectral Vegetation-Fire Onset Study

## Abstract

This retrospective experiment evaluates measured EMIT reflectance and prior
weather for seven-day observed vegetation-fire onset on 5 km cells. Event-first
metadata matching was used to locate imagery acquired before forecast time.
The retained training set contained 450 rows and
the test set contained 810 rows with 9
positive onsets. Combined-model average precision (0.0250) did not exceed weather-only average precision (0.0279) in this selected test sample. The combined model's precision was 2.02%, recall was 100.00%, and false-positive rate was 54.56%. There were only 9 positive cell-dates; these are not certified independent fire incidents. This experiment does not establish a general hyperspectral benefit. High recall alone is not evidence of a useful warning system. The system is a research demonstration, not
an operational forecast or a globally validated wildfire model.

## Status

Research model trained: **True**. Production-ready wildfire
prediction: **False**. The 80% precision/80% recall goal is a research target,
not a guaranteed outcome or deployment approval criterion.

## Method

The acquisition strategy was amended from scene-first sampling to event-first
metadata matching after the original sample yielded few positive onsets. A
bounded seeded reservoir of 2023 FIRMS cell-days is screened for a thirty-day
quiet neighborhood. Forecast dates are assigned at deterministic offsets zero
to six days before onset; every outcome is within the next seven days. The quiet
rule is checked before both forecast and observed onset. This predicts an
observed isolated vegetation-fire onset, not a verified ignition timestamp.

EMIT v001 footprint/time metadata are matched before retrieving pixels. Imagery
must precede forecast time and be at most thirty days old. Initial screening
identified 357 metadata matches, not 357 independent or usable fires. Only
matched 5 km EPSG:6933 cells are extracted with measured spectra, native-scale
quality masks and pre-date weather context. No synthetic spectral expansion is
used. Country checks and spectral/vegetation quality filters determine usable
examples.

Each accepted positive requires two quality-passing non-fire controls from the
same image and forecast date. Controls pass local FIRMS quiet-history and future
window checks. Lack of detection is not proof of clear satellite observations.
Groups without two accepted controls are excluded and audited, not padded.

Shared scenes and spatially neighboring onsets within seven days form connected
groups. A deterministic group hash assigns training/validation membership; all
controls stay with their anchor. These groups are proxies, not verified incident
identities. The test uses separately collected 2024 scene observations, excluding
ambiguous nonisolated future fires. The selection is not globally representative
and differs from the event-enriched training/validation sample.

Weather-only, hyperspectral-only and combined Lightning models use train-only
imputation/scaling and spectral PCA. Checkpoints and thresholds use validation
only. A random-forest baseline shares the combined preprocessing. Input features
exclude event IDs, future fire dates, labels and label-derived metadata.

## Actual Support

```json
{
  "train": {
    "rows": 450,
    "positives": 150,
    "scenes": 95,
    "groups": 90
  },
  "validation": {
    "rows": 90,
    "positives": 30,
    "scenes": 18,
    "groups": 15
  },
  "test": {
    "rows": 810,
    "positives": 9,
    "scenes": 50,
    "groups": 50
  }
}
```

## Measured Results

| Model | Test average precision | Precision | Recall | False-positive rate |
| --- | ---: | ---: | ---: | ---: |
| weather_only | 0.0279 | 0.0185 | 0.6667 | 0.3970 |
| hyperspectral_only | 0.0212 | 0.0137 | 0.5556 | 0.4482 |
| combined | 0.0250 | 0.0202 | 1.0000 | 0.5456 |
| random_forest | 0.0157 | 0.0116 | 1.0000 | 0.9563 |


## Interpretation And Sampling Bias

Combined-model average precision (0.0250) did not exceed weather-only average precision (0.0279) in this selected test sample. The combined model's precision was 2.02%, recall was 100.00%, and false-positive rate was 54.56%. There were only 9 positive cell-dates; these are not certified independent fire incidents. This experiment does not establish a general hyperspectral benefit. High recall alone is not evidence of a useful warning system.

The selected test prevalence is 1.11%; this is also the constant-score
average-precision baseline. Training and validation instead have two matched
controls per positive. Thresholds selected on those enriched validation data
are not calibrated for natural fire prevalence. These different sampling
schemes limit threshold transfer, precision comparisons and probability claims.
The complete test table is reported without selecting a favorable region or
threshold after inspecting test performance.

These numbers, when available, describe the sampled experiment only. A low
positive-event count yields substantial uncertainty. They cannot establish
worldwide precision, real-world fire probabilities, or readiness for emergency
decisions. No change in software status substitutes for representative and
prospective scientific validation.

## Release Blockers

- Labels include agricultural/prescribed vegetation fires and are not confirmed wildfire-only incidents.
- Validation is event-enriched; the sampled future-year observations are not representative global deployment data.
- Reanalysis and retrospectively retrieved imagery do not establish operational issue-time availability.
- Independent incident identities, prospective shadow testing, operational calibration and alert-response procedures are missing.

## Reproduction

Run the VS Code task **Finish event-first research model**, which depends on
**Extract event-matched EMIT cells**. It reuses complete extraction/control files
and refuses to overwrite an already evaluated model run. Model artifacts,
preprocessing, source cohort hash and the release decision live under
`artifacts/event_first_onset`.

## Sources

- NASA FIRMS: https://firms.modaps.eosdis.nasa.gov/download/
- NASA EMIT reflectance: https://developers.google.com/earth-engine/datasets/catalog/NASA_EMIT_L2A_RFL
- ERA5-Land: https://developers.google.com/earth-engine/datasets/catalog/ECMWF_ERA5_LAND_DAILY_AGGR
