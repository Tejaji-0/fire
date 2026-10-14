# Multi-day Ignition Source Audit V1

## Requirement

The next predictor must provide temporally valid ignition-opportunity evidence
before each issue time, cover development years 2018-2023, preserve observation
opportunity, and fit the remaining local acquisition budget. Neither 2024 nor
2025 may be accessed.

## Lightning sources

| Source | Coverage | Practical volume | Decision |
| --- | --- | ---: | --- |
| NOAA GOES LCFA | Continuous GLM flashes; GOES-16/17/18 cover development years | About 300 KB every 20 seconds, approximately 1.3 GB/day and 1.4 TB for six May-October seasons | Authoritative and valid, but full multi-day history exceeds budget |
| NASA `glmgoesL3` | One-minute full-disk gridded GLM from 2023-04-14 onward | About 1 MB/minute/satellite; larger than LCFA and absent for 2018-2022 | Cannot train the frozen temporal design |
| NASA ISS LIS V3 | Event data from 2017-03 through 2023-11 | Roughly 3 MB per NetCDF orbit segment; intermittent orbital sampling | Requires explicit overpass opportunity and does not provide continuous negatives |
| LIS/OTD climatologies | Long-term monthly/seasonal lightning frequency | Small | Static climatology, not event-level ignition timing |
| NLDN | High-quality ground-network flash timing/location | Licensed historical access not available in this project | Preferred if authorized access is obtained |

The completed GOES-18 pilot verified access and timing but found no useful
15-minute discrimination. Extending LCFA to multi-day holdover windows without
a gridded archive would violate the bounded resource protocol.

## Independent incident source

FPA-FOD sixth edition is a USDA/USFS occurrence database with 2.3 million
deduplicated, georeferenced US wildfire records from 1992-2020. Inclusion
requires discovery date, final size, and a point at least as precise as a
one-square-mile PLSS section. It includes discovery time, cause, and identifiers
for perimeter and operational-report linkage. The original DOI is
`10.2737/RDS-2013-0009.6`.

The Forest Service host returns HTTP 403 in this environment. DataLumos V2
mirrors the exact package under CC BY 4.0 and exposes a 214 MB SQLite ZIP, but
the download redirects to ICPSR authentication. Metadata is public; bytes are
not anonymously accessible. FPA-FOD can corroborate 2018-2020 WFIGS records but
cannot supply 2021-2023 labels or a lightning predictor, and discovery time must
not be called ignition time.

## Decision

Do not train another model from the currently available lightning pilot. The
next bounded action is:

1. Authenticate directly with ICPSR/DataLumos and download the exact FPA-FOD
   SQLite ZIP for a 2018-2020 source-linkage pilot; or
2. Obtain authorized NLDN/event-level lightning data with documented historical
   coverage and inference availability.

No acceptance cohort has been accessed. The 90/90 target remains unchanged and
unmet.

## Completed follow-up

The authenticated FPA-FOD package passed ZIP and SQLite integrity checks. An
independent 2018-2020 sensitivity found 669 FPA-FOD occurrences among WFIGS-
negative rows, but only 129 of 37,973 frozen 2020 false positives were explained.
Union-label precision remained 0.973%, so registry mismatch is not the primary
failure.

Pre-period 2018 Census TIGER road access improved rolling OOF AP by 17.54%, but
precision at 90% recall remained 0.581%. Human access adds modest ranking signal
without supplying event timing.
The primary 90/90 gate remains unmet.
