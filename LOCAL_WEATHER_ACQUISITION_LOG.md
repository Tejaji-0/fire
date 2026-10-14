# Local Weather Acquisition Log

Open-Meteo ERA5 was preregistered first, but bulk requests were rate-limited
after six locations. Its partial cache was retained and never used for modeling.

A separate NASA POWER protocol downloaded MERRA-2/POWER daily data for six
western-US tiles, five parameters, and seven annual chunks: 210 resumable hashed
responses. The processed table contains 907,380 block-days for 355 existing
100-km blocks from 2017-01-01 through 2023-12-31. Variables are maximum/minimum
temperature, corrected precipitation, wind speed, and relative humidity.

No Earth Engine, 2024 acceptance, or South Africa data were accessed. Raw API
responses and generated yearly weather cohorts remain local and are excluded
from the minimal package; hashes are retained in the weather manifest.
