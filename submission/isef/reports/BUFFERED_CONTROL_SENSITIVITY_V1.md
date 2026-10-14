# Buffered-Control Sensitivity V1

## Question and freeze

The predeclared hypothesis was that future-neighborhood fire contamination among
same-scene controls materially suppresses class separation. The canonical cohort
was preserved. A separate sensitivity required controls to be at least two 5 km
grid cells from their anchor and have no qualifying FIRMS detection anywhere in
their 3×3 neighborhood during `[issue, issue+7 days)`.

The experiment used only 2023 event-first development data. It accessed neither
the canonical test, South Africa holdout, incomplete Dataset V2 features, nor
sealed 2024 acceptance labels.

## Forensic hypotheses

| Hypothesis | Supporting evidence | Falsifiable test | Result |
| --- | --- | --- | --- |
| Label quality | 95/340 canonical controls in the common-anchor subset have a target-window 3×3 FIRMS detection; 11 are adjacent to their positive anchor. FIRMS cell-date IDs are not physical incident IDs. | Compare identical anchors using canonical and buffered future-clean controls. | Contamination is real, but buffered AP and precision did not meet predeclared improvement criteria. |
| Sampling bias | Both cohorts contain one positive and two matched controls (33.3% prevalence), unlike deployment. | Keep prevalence and anchors identical; do not infer operational precision. | Paired sensitivity is valid, operational precision remains unresolved. |
| Information availability | EMIT/weather windows computationally precede issue time. Product publication latency is retrospective and uncertified. | Prospectively snapshot provider availability. | Operational issue-time availability remains unverified. |
| Feature quality | Labels are 5 km; EMIT is reduced from 60 m; weather/SMAP are approximately 11 km. | Compare weather-only, spectral-only, and combined models on identical rows/splits. | Spectral candidates rank better than weather candidates, but discrimination remains weak. |
| Generalization | Prior grouped OOF was nonchronological and late-year diagnostics failed. | Freeze October-onward group/scene-disjoint evaluation with seven-day temporal gap. | All candidates remain far below 90% precision. |
| Evaluation validity | Historical headline thresholds reused OOF selection scores. | Select candidate/threshold from rolling chronological OOF, freeze, then score October onward once. | Selection artifact predates outer scoring; metrics reproduce from saved predictions. |

## Cohorts and chronology

Preserved candidates provide two buffered controls for 170/180 positive anchors.
Both canonical and sensitivity cohorts therefore contain 510 rows with identical
170 positives and equal sampled prevalence.

Union dependency grouping uses positive proximity/onset timing, shared scenes,
and every canonical or buffered control cell. The outer split contains:

- Fit: 88 positive events, 55 groups, target windows ending by 2023-09-30.
- Evaluation: 58 positive events, 39 groups, issues from 2023-10-01 onward.
- Excluded: 24 positive events in six groups crossing the cutoff.
- Group overlap: zero; scene overlap: zero.

Three rolling OOF windows contain 15, 8, and 5 check positive events. Thresholds
maximize precision subject to recall at least 0.90. Candidate and thresholds are
stored in `selection_frozen_before_outer.json` before outer scoring.

## Model portfolio

Exactly five predeclared candidates were run: climatology, weather/context
logistic regression, conservatively regularized early-stopping weather HGB,
spectral-only PCA logistic regression, and combined weather/context plus spectral
PCA logistic regression. Sigmoid calibration was diagnostic only and excluded
from selection; it changed Brier score but not AP ranking.

### Buffered chronological outer evaluation

| Candidate | Precision | Recall | F1 | AP | TN / FP / FN / TP | Precision 95% / Recall 95% |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| Climatology | 0.3333 | 1.0000 | 0.5000 | 0.3333 | 0 / 116 / 0 / 58 | [0.3333,0.3333] / [1.0000,1.0000] |
| Weather logistic | 0.3333 | 0.9483 | 0.4933 | 0.3545 | 6 / 110 / 3 / 55 | [0.3216,0.3469] / [0.8909,1.0000] |
| Weather HGB | 0.3217 | 0.7931 | 0.4577 | 0.3353 | 19 / 97 / 12 / 46 | [0.2927,0.3471] / [0.6607,0.8986] |
| Spectral PCA logistic | **0.3630** | **0.9138** | **0.5196** | 0.4055 | 23 / 93 / 5 / 53 | [0.3407,0.3929] / [0.8070,1.0000] |
| Combined PCA logistic | 0.3556 | 0.8276 | 0.4974 | **0.4111** | 29 / 87 / 10 / 48 | [0.3390,0.3782] / [0.6825,0.9649] |

The OOF-selected model was combined PCA logistic. Its frozen outer result is
35.56% precision and 82.76% recall at threshold 0.274654. Spectral PCA logistic
has the best observed outer precision/recall combination, but it was not the
OOF-selected candidate and cannot be promoted post hoc using outer labels.

## Hypothesis result

For the OOF-selected combined model:

- Canonical outer: AP 0.4185, precision 0.3456, recall 0.8103.
- Buffered outer: AP 0.4111, precision 0.3556, recall 0.8276.
- AP change: −0.0074; paired group-bootstrap 95% interval [−0.0695,0.0665].
- Precision change: +0.0100; buffered recall: 0.8276.

The predeclared requirements were AP improvement at least 0.05, precision
improvement at least 0.10, and buffered recall at least 0.90. None were jointly
met. Future-neighborhood control contamination is scientifically important but
is not supported as the dominant explanation for model failure.

## Conclusion

No candidate achieved 90% precision and 90% recall at one frozen threshold.
The experiment improves evaluation validity and removes a justified source of
negative ambiguity, but the remaining limitation is information and population:
pre-onset EMIT/weather features weakly separate event-matched cells, while the
cohort remains artificially enriched and outcome-anchored.

The next scientifically valid experiment is the completed natural-prevalence
Dataset V2 temporal protocol after EECU quota restoration. Dataset V2 must not
be trained while its features contain only the sequential 2018 partial slice.

Artifacts under `artifacts/buffered_control_sensitivity_v1/` include the config,
separate cohorts, row-level rolling OOF and outer predictions, frozen thresholds,
full PR curves, confusion matrices, label/split audits, models, uncertainty,
metric reproduction, and hashes.

```text
python -m scripts.run_buffered_control_sensitivity_v1
python -m scripts.audit_buffered_control_sensitivity_v1
python -m unittest tests.test_buffered_control_sensitivity_v1 -v
```
