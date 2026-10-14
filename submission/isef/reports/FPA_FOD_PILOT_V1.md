# FPA-FOD Independent Source Pilot V1

## Source

The authenticated ICPSR/DataLumos V2 package is an exact mirror of USDA/USFS
FPA-FOD sixth edition (`10.2737/RDS-2013-0009.6`), distributed under CC BY 4.0.
The ZIP is 224,353,394 bytes with SHA-256
`479596de101bd52a2cca6e73ab8cf0259b70e6a736ad9c0c746f96cc9efa5128`.
Its extracted 958,480,384-byte SQLite database passes `PRAGMA integrity_check`
and has SHA-256
`04f5ab8bff6880a8ee76b4a825a66b5f4db0b800dc5971a919cb743251a965a8`.

FPA-FOD contains 2,303,566 US records from 1992-2020. The bounded Western-US
pilot uses 93,995 records from 2018-2020. Discovery time is available for
81,085 records and cause for all records, but discovery time is local reporting
time without a uniform timezone field and is not treated as ignition time.

## Incident linkage

Among 755 WFIGS incidents linked to positive cohort rows:

| Link class | Incidents |
| --- | ---: |
| Exact identifier | 5 |
| Unique same-day point within one mile | 438 |
| Ambiguous candidate within 5 km and +/-1 day | 177 |
| No candidate | 135 |

Overall, 620/755 (82.12%) had at least one candidate. Median matched distance
was 1.75 m, 485 matches were same-day, and 503 had an FPA discovery time. All 85
matched WFIGS Lightning records map to FPA-FOD's normalized Natural category.
No match is classified as verified physical ignition.

## Label sensitivity

The independent source was applied to all 265,831 authorized opportunities from
2018-2020 using the unchanged same-cell seven-day outcome window.

| Comparison | Rows |
| --- | ---: |
| WFIGS positive | 724 |
| FPA-FOD exact-cell positive | 1,233 |
| Positive in either source | 1,393 |
| WFIGS negative / FPA-FOD positive | 669 |
| WFIGS positive / FPA-FOD negative | 160 |

For the already-saved 2020 OOF predictions at the unchanged threshold:

| Label sensitivity | Precision | Recall | AP |
| --- | ---: | ---: | ---: |
| WFIGS | 0.636% | 84.08% | 0.01565 |
| FPA-FOD exact | 0.850% | 78.88% | 0.01459 |
| WFIGS or FPA-FOD exact | 0.973% | 79.66% | 0.01839 |

Only 129 of 37,973 WFIGS false positives are explained by exact-cell FPA-FOD
occurrences. A 3x3 buffered diagnostic reaches 5.997% precision, but changes the
spatial target and cannot replace the frozen result.

## Decision

Independent registry incompleteness exists but does not explain sub-1% exact-
target precision. No labels were rewritten, no model or threshold changed, and
no acceptance data were accessed. FPA-FOD is corroborating evidence, not a
pre-issue predictor. The remaining information gap is event-level ignition
opportunity, especially multi-day lightning or temporally valid human ignition
activity. The 90/90 target remains unmet.
