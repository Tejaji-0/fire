# True Event-Lightning Access Blocker V1

## Required source

A valid next experiment requires event timestamps, coordinates, quality/error,
and observation-coverage metadata for Western CONUS during May-October
2018-2023. Predictors must be computable strictly before issue time over 6-hour,
1-day, 3-day, and 7-day windows.

## Sources checked

| Source | Finding |
| --- | --- |
| NLDN | Appropriate event-level network, but historical bulk access is licensed and no authorized files are available in this project. |
| NASA CMR | No public NLDN collection covering the study years was found. |
| GOES LCFA | Valid event data, but continuous six-season acquisition is approximately 1.4 TB and hundreds of thousands of objects. |
| GOES gridded L3 | Begins 2023-04-14 and is larger per unit time; absent for 2018-2022 training. |
| NOAA MRMS | Lightning-jump and probability products in the public bucket begin 2022-07-21; no historical density family covers the frozen folds. |
| ISS LIS | Covers the years but has intermittent orbital sampling; no-report cannot serve as no-lightning without overpass opportunity. |
| Google BigQuery | Public metadata endpoint requires Google Cloud authentication; no project-authorized modern event table is available. |
| NOAA ISD | Open, timestamped thunder reports with station coverage; tested as a proxy, not called lightning events. |

## Completed proxy result

The ISD extraction streamed 31.56 GB across 3,392 available station-years and
retained 59,145 thunder reports. Fourteen coverage-aware 1/3/7-day features were
built for all 529,943 opportunities. Full-model AP increased from 0.01868 to
0.01896; precision at 90% recall increased from 0.591% to 0.600%. Neither 70/70
nor 90/90 was achieved.

## Blocker

All accessible, temporally valid open proxies have now been tested. Continued
modeling requires delivery of data satisfying
`NLDN_EVENT_DATA_REQUIREMENTS.md` or equivalent licensed event data. The sealed
2024/2025 cohorts must remain untouched until that source is integrated and one
model, horizon, and threshold are frozen. The primary 90/90 target remains
unchanged and unmet.
