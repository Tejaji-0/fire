# Ranked Verified Bottlenecks

1. **Outcome-label identifiability — primary scientific blocker.** The current
   target is a future S-NPP type-0 vegetation-fire cell-date, not verified new
   wildfire onset. FIRMS acquisition time and incident identity are absent,
   lead zero is allowed, and quiet history lacks observation certification. In
   frozen outer data, 13/58 positives had zero-day lead and 33/58 had prior
   radius-2 activity within 90 days. Only 15 complete strict triplets remained,
   below the preregistered 20-event performance gate.

2. **Natural-prevalence false-positive rate — dominant measured deployment blocker.** South Africa
   prevalence was 0.3849%. At 90% recall, 90% precision requires FPR no greater
   than approximately 0.0386%; observed FPR was 92.89% (6,011 FP, 460 TN).
   Threshold tuning cannot close this information gap.

3. **Weak matched-event discrimination.** On reused validation, the positive
   ranked above both controls for 36.7% of events, near the 33.3% random baseline.
   Training OOF AP was 0.384 versus 0.333 matched prevalence, and no candidate
   reached 80/80 or 90/90.

4. **Development/deployment sampling mismatch.** Development had one positive
   per two controls (33.3% prevalence), while independent sampling was 0.3849%.
   The frozen high-recall threshold predicted 92.9% of holdout cells positive.

5. **Geographic and temporal distribution shift.** Training covered Australia
   and India; independent evaluation covered South Africa. Largest standardized
   shifts included temperature (1.62), image age (1.47), meridional wind (1.18),
   and zonal wind (0.97). Holdout imagery was typically much newer than training.

6. **Label/observation uncertainty.** NOAA-20 disagreement explained only one of
   53 development false positives, so omitted S-NPP detections are not the main
   explanation. Neither sensor establishes clear observation opportunity or
   exact wildfire ignition; labels include managed vegetation fires.

7. **Insufficient positive/event support.** The independent holdout had 25
   positive cell-dates across 13 acquisition-date groups and 22 scenes, below the
   predeclared minimum of 100 positives. Independent incident identities remain
   unknown.

8. **Fuel/ignition predictors are incomplete.** Current predictors summarize one
   EMIT acquisition and 30-day weather. They do not establish human ignition
   activity, lightning, fuel continuity, short-term weather extremes, incident
   cause, or issue-time product availability.

## Highest-information next experiment

Construct a new multi-country, observation-aware development cohort at natural
prevalence using multiple years/sensors, explicit clear-overpass opportunity,
incident/ignition-source evidence, short-window weather trends, land cover and
fuel continuity. Reserve another country/year before any model development and
collect substantially more than 100 independent positive events. The sealed
South Africa holdout must never be used for tuning.
