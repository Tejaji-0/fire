# GOES GLM Ignition-Opportunity Pilot V1

## Source and scope

NOAA GOES-18 GLM Level-2 LCFA is authoritative, open NODD data with continuous
total-lightning detection over the Americas at approximately 10 km nominal
resolution. Files arrive every 20 seconds and contain flash event time,
latitude, longitude, area, energy, and quality flags.

The compatibility pilot froze 24 development-only dates before reading GLM
values: two positive-containing and two zero-positive sampled dates per month
from May through October 2023. It streamed the 15 minutes strictly before
00:00 UTC on each issue date. The midnight convention is explicit because the
existing opportunity cohort has dates, not within-day issue timestamps.

This outcome-stratified pilot is not a natural-prevalence evaluation and cannot
support deployment precision, threshold selection, or a model claim.

## Acquisition

- 1,080 NOAA objects with complete 20-second cadence.
- 346,635,111 bytes streamed and individually SHA-256 hashed.
- 66,525 quality-flag-zero flashes within the Western-US bounding region.
- 11,289 unique opportunity rows, including 20 positives.
- No 2024, 2025, or South Africa data accessed.

## Diagnostic result

| Radius | Positive nonzero | Negative nonzero | Diagnostic AP |
| --- | ---: | ---: | ---: |
| 5 km | 0.00% | 0.896% | 0.001772 |
| 20 km | 5.00% | 5.023% | 0.001771 |
| 50 km | 15.00% | 13.861% | 0.002060 |

The pilot prevalence was 0.1772%. Recent lightning incidence is effectively the
same for positives and negatives at 20 km and only slightly different at 50 km.
No model was fitted because support is only 20 positives and date selection was
outcome-stratified.

## Decision

GLM is technically obtainable and temporally valid, but a 15-minute lookback is
not discriminative for the seven-day WFIGS-discovery target. Continuous LCFA is
about 1.3 GB per day, so a multi-day, six-season event archive would exceed the
frozen download budget and require hundreds of thousands of small-object reads.

Do not expand this exact feature blindly. The next defensible lightning path is
an authoritative daily/gridded or event-level archive that supports multi-day
holdover-lightning windows within budget, such as licensed NLDN data or a NOAA
gridded GLM derivative. Until that source is secured, no bounded ignition model
or acceptance evaluation is justified. The 90/90 target remains unchanged and
unmet.
