# Local Road-Access Augmentation V1

2018 Census TIGER primary and secondary roads were frozen before the modeling
period and converted to six 1 km raster-derived features: distance to any and
primary roads plus 5 km and 20 km road-pixel fractions. The source contains
27,809 line features across the 11 states and covers all 123,962 frozen cells.

| Candidate | AP | Precision at recall >=90% | Precision at recall >=70% | 70/70 | 90/90 |
| --- | ---: | ---: | ---: | --- | --- |
| Road context HGB | 0.00877 | 0.417% | 0.581% | No | No |
| Weather + MODIS HGB | 0.01392 | 0.547% | 0.884% | No | No |
| Weather + MODIS + roads HGB | **0.01636** | **0.581%** | **0.919%** | No | No |
| Weather + MODIS + roads logistic | 0.01505 | 0.530% | 0.867% | No | No |

Roads improve AP by 17.54% over the frozen weather+MODIS baseline, showing a
modest human-access association. They do not supply event timing: precision
remains below 1% at both high-recall constraints. No outer, acceptance, 2024,
2025, or South Africa evaluation was performed.
