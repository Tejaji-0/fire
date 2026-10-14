# Local Ignition-Climatology Augmentation V1

FPA-FOD records from 1992-2017 were frozen before the model period and converted
to 12 cell-month features: nearest historical Natural/lightning-proxy, human,
and unknown-cause incidents plus annualized counts within 20, 50, and 100 km.
The feature table contains 743,772 cell-month rows from 658,495 source records.

`Natural` is the normalized FPA-FOD category used as a lightning proxy; it is
not asserted to be verified lightning for every record. These are historical
climatology features, not event-level ignition observations.

| Candidate | AP | Precision at recall >=90% | Precision at recall >=70% | 70/70 | 90/90 |
| --- | ---: | ---: | ---: | --- | --- |
| Cause context HGB | 0.01591 | 0.498% | 0.843% | No | No |
| Weather + MODIS + roads HGB | 0.01636 | 0.581% | 0.919% | No | No |
| Full + cause HGB | **0.01868** | **0.591%** | **1.049%** | No | No |
| Full + cause logistic | 0.01717 | 0.581% | 0.921% | No | No |

Cause climatology improves AP by 14.22% over the road-augmented baseline. The
gain remains far below the preregistered gates because static historical risk
does not identify when an ignition will occur. No outer, acceptance, 2024, 2025,
or South Africa evaluation was performed.
