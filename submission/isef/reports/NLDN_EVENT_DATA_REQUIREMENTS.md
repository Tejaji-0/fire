# Event-Level Lightning Data Requirements

The remaining experiment requires an authorized historical event-level
lightning source such as NLDN. A usable delivery must include:

- Western CONUS coverage for May-October 2018-2023.
- UTC event timestamp with documented precision.
- Latitude and longitude with location-error or quality information.
- Flash/event identifier and cloud-to-ground classification when licensed.
- Explicit temporal/spatial coverage or outage metadata so no-event can be
  distinguished from no-observation.
- Permission for noncommercial research, derived features, audit artifacts, and
  science-fair publication.

Required bounds are approximately 30-50 degrees north and 125-100 degrees west.
The intended predictors are counts, nearest-flash distance, and time since flash
over 6-hour, 1-day, 3-day, and 7-day pre-issue windows. Only data strictly before
the frozen issue cutoff may be used.

Data from 2024 and 2025 must remain excluded until one model, horizon, and
threshold are frozen. South Africa must not be supplied or reused. Aggregated
daily grids are acceptable only if event timing, coverage, and no-observation
semantics remain auditable.

Without these fields and rights, no event-lightning model or production claim
is scientifically defensible. The primary 90/90 gate remains unchanged.
