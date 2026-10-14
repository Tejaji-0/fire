# Ignition Source Assessment V1

## Evaluation reconciliation

The complete cohort contains 529,943 unique cell-date opportunities and 1,419
positive rows. The published MODIS PR metrics use 351,055 rolling temporal OOF
rows from 2020–2023, including 984 positives; 2018–2019 are training-only in
those folds. All five candidates reproduce exactly with class 1 positive and
unit row weights. For the selected model the confusion matrix is TN 188,947,
FP 161,124, FN 98, TP 886: 0.5469% precision and 90.0407% recall.

One positive row lies exactly on the selected threshold. The prediction CSV was
written without an explicit round-trip float format: its score and threshold
were rounded down by `7.07e-17` relative to the JSON threshold. Applying the JSON
threshold naively to the rounded CSV score changes that row to FN (885 TP/99 FN),
while the persisted in-memory decision and PR point classify it positive. The
audit treats serialized boundary values as equal. This changes one decision but
not the conclusion: precision remains about 0.55%, far below 90%.

No opportunity IDs or cell-dates are duplicated. Fourteen incidents link to two
opportunities, and 79 positive rows contain more than one incident. This limited
dependency does not explain the false-positive count. The score mean is higher
for positives than negatives, so positive-class orientation is correct; ranking
is simply weak at 0.2803% OOF prevalence.

## Label meaning

The target is a WFIGS wildfire **discovery** in the target 5 km cell during the
date-level interval `[issue, issue + 7 days)`, after no WFIGS discovery in the
3×3 neighborhood during the previous 30 days. Minimum nominal lead is zero days.
There is no within-day issue time. Discovery is not verified ignition, and a
negative is absence of a matched WFIGS record, not verified absence of fire.
Sensor visibility was not an eligibility requirement.

Source containment intervals identify 1,631 opportunities with a known active
incident at issue: 1,625 negatives and six positives. The quiet-history rule
therefore does not exclude every continuing fire. All 1,419 positives link to
their original WFIGS records, but none can be certified as physical ignition
from WFIGS alone.

## Authoritative source assessment

| Source | Coverage and access | Time/identity evidence | Suitability |
| --- | --- | --- | --- |
| NIFC WFIGS/IRWIN | Official US interagency point records; local 2015–2023 development archive | Precise discovery timestamps, identifiers, causes, containment when reported; discovery may differ from ignition | Best current discovery target; insufficient to verify ignition or negatives |
| NASA FIRMS VIIRS | Global open active-fire archive; local annual files | Satellite acquisition time and hotspot location; observes heat, not incident identity or ignition | Separate future-detection target or corroboration only |
| FPA-FOD | USFS occurrence archive, nationwide historical discovery date/time, location and cause | Independent occurrence identity; reported discovery fields are not verified ignition | Strong corroboration candidate, but official archive returned HTTP 403 in this environment; no pilot download claimed |
| MTBS | USGS/USFS, 1984–present, public; western fires ≥1,000 acres | Post-fire perimeter/severity for large fires | Useful large-fire confirmation, but selected by final size and unsuitable for representative negatives or ignition time |
| ICS-209 | Government significant-incident status reports | Operational report/status timing for selected incidents | Strong selection bias; not a complete ignition population |
| GOES GLM | NOAA open archive from 2018, continuous high-cadence lightning | Direct lightning timing, not proof a flash ignited a fire | Scientifically relevant but continuous 20-second archive exceeds the frozen 50 GB budget for six seasons |
| NLDN | National lightning detection network | High-quality flash timing/location | Historical bulk data are not presently available under an authorized open source in this project |

## Bounded compatibility pilot

For the 275 WFIGS incidents linked to positive 2023 opportunities, a development-
only pilot searched nominal/high-confidence S-NPP FIRMS vegetation detections
within 5 km and from two days before through seven days after discovery. Only 29
(10.55%) matched. Seven FIRMS detections preceded WFIGS discovery; among matches,
the median FIRMS-minus-WFIGS offset was +2.76 hours. Thus neither timestamp can
be treated as physical ignition, and FIRMS absence cannot verify a negative.

## Decision

No implementation defect explains sub-1% precision. The old target remains
intact and must be called wildfire-discovery prediction. A versioned verified-
ignition target is not justified by currently linked evidence. No lightning
model is run because reliable historical inference-time lightning data have not
been acquired within budget. The strongest next action is to obtain an
authorized event-level lightning archive or a successfully accessible FPA-FOD
pilot, establish timing/coverage first, and only then preregister a new target
or predictor experiment. The 90/90 objective remains unmet.

## GOES-18 GLM follow-up

A frozen 24-date source pilot subsequently streamed 1,080 LCFA objects and
66,525 quality-filtered Western-US flashes. Fifteen-minute pre-issue lightning
was nonzero within 20 km for 5.00% of positives and 5.02% of negatives; only 20
positives were available. This establishes access and parsing but provides no
evidence for expansion or a performance claim. A multi-day gridded or licensed
event archive is required before a valid holdover-lightning experiment.
