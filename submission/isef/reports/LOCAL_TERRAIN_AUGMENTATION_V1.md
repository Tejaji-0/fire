# Local Terrain Augmentation V1

Twenty OpenTopography SRTMGL3 tiles (755 MB) provided elevation, slope, aspect,
and local roughness for all 123,962 frozen western-CONUS cells. Coastal nodata
was filled from the nearest valid DEM pixel with an explicit indicator.

Terrain was added to the complete WFIGS+NASA POWER rolling temporal OOF cohort.
No new outer, South Africa, or acceptance evaluation was performed.

| Candidate | AP | Precision at recall >=90% | Precision at recall >=70% | 70/70 | 90/90 |
| --- | ---: | ---: | ---: | --- | --- |
| Weather HGB | 0.01381 | 0.5217% | **0.8324%** | No | No |
| Weather + terrain HGB | **0.01385** | **0.5379%** | 0.8237% | No | No |
| Weather + terrain logistic | 0.01295 | 0.5016% | 0.7865% | No | No |

Terrain improved AP by only 0.28%, below the preregistered 50% material-gain
criterion. It did not create a 70/70 or 90/90 threshold. The selected terrain
HGB is frozen only for a future authorized evaluation.

This closes the strongest locally available static-terrain hypothesis. The
remaining deficiency is event-specific ignition information, fuel continuity
and moisture at finer resolution, observation certainty, and label timing—not
generic topography or another threshold.
