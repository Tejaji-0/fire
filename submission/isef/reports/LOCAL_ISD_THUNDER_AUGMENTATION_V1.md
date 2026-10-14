# Local ISD Thunder Augmentation V1

NOAA Global Hourly ISD was streamed for 572 frozen Western-US stations over
2018-2023. Of 3,432 requested station-years, 3,392 were available and 40 were
explicitly missing. The extractor streamed 31.56 GB, parsed 69,576,933 hourly or
synoptic rows, found 5,969,510 present-weather-code rows, and retained 59,145
thunder reports.

Fourteen predictors summarize reporting-station coverage and strictly pre-issue
thunder reports within 50, 100, and 200 km over 1, 3, and 7 days. A thunder
report is an atmospheric timing proxy, not an event-level lightning detection;
no-report is not treated as verified no-lightning.

| Candidate | AP | Precision at recall >=90% | Precision at recall >=70% | 70/70 | 90/90 |
| --- | ---: | ---: | ---: | --- | --- |
| Full baseline HGB | 0.01868 | 0.591% | **1.049%** | No | No |
| Thunder context HGB | 0.00712 | 0.383% | 0.494% | No | No |
| Full + thunder HGB | **0.01896** | **0.600%** | 1.007% | No | No |
| Full + thunder logistic | 0.01705 | 0.586% | 0.914% | No | No |

Thunder features improve AP by 1.50% and precision at 90% recall by only 0.009
percentage point. They do not resolve ignition timing or false-positive burden.
No outer, acceptance, 2024, 2025, or South Africa evaluation was performed.
