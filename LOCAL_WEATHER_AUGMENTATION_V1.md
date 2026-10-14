# Local Weather Augmentation V1

## Hypothesis

Pre-issue temperature, precipitation, wind, humidity, and drying windows improve
temporal wildfire-discovery ranking beyond local incident history alone.

## Acquisition

Open-Meteo ERA5 bulk requests were preregistered first but rate-limited after six
locations. The partial cache was retained and not used. A separately versioned
NASA POWER acquisition downloaded MERRA-2/POWER daily data for 2017–2023 across
six western-US tiles, five variables, and annual chunks. The final local table
contains 907,380 block-days for 355 existing 100-km spatial blocks.

Features are 1/3/7/30-day aggregates ending at issue−2 days: maximum/minimum
temperature, precipitation, wind speed, and relative humidity. No Earth Engine,
2024 acceptance, or South Africa data were used.

## Protocol

All evaluation is rolling temporal OOF development evidence:

- fit 2018–2019, check 2020;
- fit 2018–2020, check 2021;
- fit 2018–2021, check 2022;
- fit 2018–2022, check 2023.

No new outer test was claimed because 2023 had already been inspected. Candidates
were history logistic, history+weather logistic, and history+weather HGB. A model
was frozen only for a future authorized acceptance set.

## Results

| Candidate | AP | Best precision at recall >=90% | Best precision at recall >=70% | Joint 70/70 | Joint 90/90 |
| --- | ---: | ---: | ---: | --- | --- |
| History logistic | 0.01252 | 0.4790% | 0.7553% | No | No |
| History + weather logistic | 0.01294 | 0.5007% | 0.7762% | No | No |
| History + weather HGB | **0.01516** | **0.5242%** | **0.8346%** | No | No |

Weather HGB improved AP by 21.1% relative to the history logistic baseline,
below the preregistered 50% material-improvement criterion. It did not create a
70/70 or 90/90 threshold. The model was frozen for future evaluation at threshold
0.0012262357426723173, but no acceptance evaluation was performed.

## Interpretation

Weather adds genuine ranking information, but the gain is far too small to solve
the false-positive problem. Missing fuel continuity, terrain, lightning/human
ignition, finer spatial weather, and verified ignition timing remain important.
The result is development-only and not production readiness.
