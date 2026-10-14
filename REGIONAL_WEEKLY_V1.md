# Regional Weekly Wildfire-Activity Forecast V1

The WFIGS discovery target was aggregated from 5 km cell-days to complete
100 km block-weeks: will at least one WFIGS wildfire incident be discovered
anywhere in the block during [issue, issue+7)? This is a coarser task than
cell-level discovery and says nothing about where in the block a fire starts.

The protocol (`config/regional_weekly_v1.json`) was registered before labels
were computed. The cohort is unsampled: 355 western-CONUS blocks x 26 May–October
weeks x 2018–2023 = 55,380 block-weeks. Features use data through issue−2 days:
block and neighbor WFIGS counts, same-window counts in the prior three years,
NASA POWER 1/3/7/30-day weather, calendar, location, and state. Candidates were
selected on pooled rolling OOF (2020–2022) by precision at recall >=90%; model
and threshold were frozen, refit on 2018–2022, and 2023 was scored once.
The sealed 2024 file was not opened.

## Primary target: any incident (2023 prevalence 47.0%)

| Evaluation | AP | Precision | Recall | TN | FP | FN | TP |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Rolling OOF, HGB (threshold 0.3228) | 0.880 | 70.7% | 90.0% | | | | |
| **2023 frozen HGB** | **0.873** | **69.9%** | **88.6%** | 3,232 | 1,656 | 494 | 3,848 |
| 2023 persistence (any incident in prior 7 days) | | 71.6% | 72.1% | | | | |
| 2023 always positive | 0.470 | 47.0% | 100% | | | | |

2023 block-bootstrap 95% intervals: precision 67.7–72.1%, recall 86.9–90.2%.
OOF reached 70/70 (best precision at recall >=70% was 83.3%) but no 90/90 point.
ROC AUC was 0.878.

## Secondary target: busy week, >=5 incidents (2023 prevalence 12.2%)

| Evaluation | AP | Precision | Recall |
| --- | ---: | ---: | ---: |
| Rolling OOF, HGB | 0.750 | 42.4% | 90.0% |
| **2023 frozen HGB** | **0.763** | **43.2%** | **90.0%** |
| 2023 persistence | | 23.9% | 93.3% |

2023 intervals: precision 38.2–47.7%, recall 87.1–92.4%. ROC AUC 0.943.

## Interpretation

Aggregation turned a task with 0.28% prevalence and ~0.5% precision at 90%
recall into one with ~47% prevalence and ~70% precision at ~89% recall. The model
adds about 17 recall points over persistence at similar precision and roughly
doubles busy-week precision over persistence at matched recall. It did not
reach 90/90 on either target. Results held up from OOF to the one-time 2023
evaluation, so no evidence of overfitting to development years.

2023 is now consumed for this task. Any variant (other block sizes, horizons, or
features) must be selected on OOF only and evaluated on a newly reserved year.
2023 was a rolling check year in earlier cell-level experiments but was not used
for any block-week choice.

## Reproduction

```text
python -m scripts.build_regional_weekly_cohort
python -m scripts.run_regional_weekly_model
```
