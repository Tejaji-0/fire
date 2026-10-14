# Local Fuel-Wetness Augmentation V1

NASA POWER root-zone (`GWETROOT`) and surface (`GWETTOP`) wetness were acquired
for 907,380 block-days and converted to issue−2-day 1/3/7/30-day mean/minimum
features. The experiment used the same complete WFIGS+weather rows and four
rolling temporal OOF checks; no outer or acceptance evaluation was performed.

| Candidate | AP | Precision at recall >=90% | Precision at recall >=70% | 70/70 | 90/90 |
| --- | ---: | ---: | ---: | --- | --- |
| Weather HGB | 0.01381 | **0.5217%** | **0.8324%** | No | No |
| Weather + fuel HGB | **0.01403** | 0.5025% | 0.8316% | No | No |
| Weather + fuel logistic | 0.01320 | 0.5060% | 0.7815% | No | No |

Fuel wetness improved AP by only 1.58%, below the preregistered 50% criterion,
and slightly reduced constrained precision. No 70/70 or 90/90 threshold exists.

This completes the locally available history, weather, terrain, and moisture
ablations. Remaining progress requires incident-specific ignition drivers,
finer fuel continuity, observation certainty, better onset labels, and a new
untouched evaluation—not class balancing or another generic model family.
