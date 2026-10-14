# Data Provenance

## Canonical event-first study

- [NASA FIRMS VIIRS S-NPP country archives](https://firms.modaps.eosdis.nasa.gov/):
  nominal/high-confidence type-0 vegetation-fire detections.
- [NASA EMIT L2A Reflectance v001](https://developers.google.com/earth-engine/datasets/catalog/NASA_EMIT_L2A_RFL):
  measured hyperspectral imagery and metadata.
- [Copernicus ERA5-Land Daily Aggregates](https://developers.google.com/earth-engine/datasets/catalog/ECMWF_ERA5_LAND_DAILY_AGGR):
  retrospective weather/reanalysis.
- [MODIS MCD12Q1 v061](https://developers.google.com/earth-engine/datasets/catalog/MODIS_061_MCD12Q1):
  lagged vegetation/land-cover screening.

The minimal package includes derived development predictions and small cohort
tables needed to verify reported results. It does not redistribute source
archives. Full acquisition and preparation are documented in repository scripts.

## Dataset V2

- WFIGS Fire Incident Locations Historic, National Interagency Fire Center.
  ArcGIS item `11518e416b6d43cba432ab6aa022b2e4`.
- NASA VIIRS VNP09GA observation audit.
- ERA5-Land, SMAP L4, SRTM, and lag-2 MCD12Q1 predictors.

Dataset V2 is incomplete at 94,008/600,000 development rows and is excluded from
model training and this package's result reproduction. Its 2024 labels remain
sealed. Resume requires restored Earth Engine quota and the existing signed
checkpoints; never restart from scratch.

## Local WFIGS history model

WFIGS wildfire records for 2015–2017 were downloaded directly from the same NIFC
ArcGIS service into `data/raw/local_history_v1`, separately from signed Dataset
V2 files. Verified 2018–2023 WFIGS development records and all frozen uniform
opportunities produced a complete local temporal cohort. No Earth Engine,
acceptance labels, or South Africa data were used. Compact selected predictions
and source/cohort manifests are included; the 158 MiB generated feature cache is
excluded.

## OpenTopography terrain

Twenty SRTMGL3 tiles from the OpenTopography Global DEM API cover the frozen
western-CONUS grid. Elevation, slope, aspect, roughness, and nearest-valid nodata
indicators were derived locally for all 123,962 cells. Raw tiles are excluded
from submission; the terrain manifest and compact model evidence are included.

## NASA POWER weather

The weather augmentation uses NASA POWER MERRA-2/POWER daily data. Six
western-US tiles, five parameters, and annual 2017–2023 chunks were cached and
hashed locally. Compact selected OOF predictions, the frozen future model, and
the source manifest are included; raw responses and yearly weather cohorts are
excluded.

## Interpretation limits

FIRMS cell-dates are not physical wildfire incident identities or exact ignition
times. No detection is not proof of non-fire or adequate observation. Reanalysis
retrieval does not establish operational publication availability. These limits
are part of the reported result, not hidden assumptions.
