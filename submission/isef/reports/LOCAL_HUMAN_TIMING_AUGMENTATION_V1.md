# Local Human-Timing Augmentation V1

Six issue-time features were preregistered after road access and cause history
showed modest signal: cyclic day of week, weekend, US federal holiday, July 4,
and a +/-3-day July 4 window. All values are known before issue time.

| Candidate | AP | Precision at recall >=90% | Precision at recall >=70% | 70/70 | 90/90 |
| --- | ---: | ---: | ---: | --- | --- |
| Full baseline HGB | 0.01868 | **0.591%** | **1.049%** | No | No |
| Timing context HGB | 0.00559 | 0.325% | 0.404% | No | No |
| Full + timing HGB | **0.01892** | 0.587% | 1.018% | No | No |
| Full + timing logistic | 0.01700 | 0.583% | 0.930% | No | No |

Timing improves AP by only 1.30% and worsens precision at both high-recall
constraints. The frozen full baseline remains selected. No outer, acceptance,
2024, 2025, or South Africa evaluation was performed.
