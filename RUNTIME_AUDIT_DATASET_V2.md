# Dataset V2 Active Extraction Runtime Audit

## Scope

Read-only audit of the active 2018–2023 feature extractor. The process was not
signaled, paused, restarted, or duplicated. Frozen configuration, 600,000-row
sampling frame, source manifests, checkpoints, and sealed 2024 labels were not
modified or accessed.

## Measured snapshots

| Snapshot UTC | Completed batches | Completed rows | Python CPU seconds | Python RSS |
| --- | ---: | ---: | ---: | ---: |
| 2026-10-10 05:03:56 | 5 | 1,625 | 1.94 cumulative | 19.5 MB |
| 2026-10-10 05:05:14 | 5 | 1,625 | no increase | 19.5 MB |
| 2026-10-10 05:07:47 | 5 | 1,625 | no increase | 19.5 MB |

Across 231.6 seconds there were **zero new rows, zero new batches, zero process
CPU growth, and zero process disk-I/O growth**. System network traffic continued,
but it is not attributable to the extractor. The last completed checkpoint was
at 04:08:06 UTC, nearly one hour before snapshot 1.

## Throughput and ETA

- Healthy initial burst: 1,625 rows from 04:05:25–04:08:06 = **10.10 rows/s**.
- Hypothetical uninterrupted ETA at that rate: **16.46 hours** remaining.
- Observed wall-clock rate through snapshot 3: **0.434 rows/s**.
- ETA including the current stall: **382.82 hours / 15.95 days**.
- Snapshot-window rate: **0 rows/s**, so no finite ETA can be estimated while
  the remote request remains stalled.

Batch completion gaps before the stall: median 28.8 s, 90th percentile 77.1 s,
range 11.0–92.4 s. The current >3,500-second gap is not normal batch variance.

## Bottleneck evidence

The worker has 38 threads but consumed no additional CPU or disk I/O between
snapshots. This rules out local compute, local memory transformation, and local
checkpoint writing as the active bottleneck. The evidence is consistent with an
unbounded Earth Engine `getInfo()` request waiting remotely. System RAM was 93.2%
used, but the extractor RSS was only 19.5 MB; high system memory use is not caused
by this worker. Disk had 134.7 GB free.

Per-feature latency cannot be isolated because all predictor bands are evaluated
inside one server-side image request per batch.

## Resume safety

All five checkpoints and data files were SHA-256 verified against the frozen
config/source/sampling signature:

- 1,625 rows verified in 0.086 s (18,819 rows/s locally).
- Zero duplicate completed IDs.
- Zero IDs outside the frozen 2018 sample.
- No invalid checkpoints.

Checkpoint resume is safe: a restarted `--resume` run will skip verified batches
and will not lose or duplicate completed work.

## Optimization benchmark

A 32-row development-only benchmark compared the current two-stage reduction to
a proposed single combined reduction, both with a 120-second deadline and zero
retries:

- Current: **5.88 s**.
- Combined cold run: **35.60 s**.
- Reported cold-run speedup: **0.165x** (slower).
- Combined repeat: 0.56 s, attributable to server/cache effects and not a safe
  general speedup claim.
- Current vs combined outputs were **not semantically equal**: elevation, slope,
  land cover, and SMAP values changed due to projection/resampling behavior.

The combined optimization is rejected. It must not replace the current extractor.

## Safest next action

Do not launch a duplicate process. The active job is stalled and the projected
wall-clock runtime is impractical. The safest recovery, after explicitly stopping
this stalled PID, is to resume the same checkpoints with an execution-only
transport guard:

1. Keep the frozen config, sample frame, source manifest, feature expression,
   scale, reducer, and batch size unchanged.
2. Initialize Earth Engine with the same project.
3. Set a 120-second request deadline and bounded transient retries.
4. Resume with existing checkpoint hash verification.
5. Preserve failed-request logs and never skip a failed batch.

This transport change does not promise a speedup; its measured benefit is bounded
failure/recovery rather than indefinite hanging. A restart is justified only
because resume integrity is verified and the active process has made no progress
for over an hour. The active process was not terminated by this audit.

Machine-readable evidence: `release/runtime_audit_dataset_v2/runtime_report.json`,
`resume_safety.json`, `benchmark.json`, and timestamped snapshots.

## 2026-10-10 Follow-up Reassessment

At 2026-10-10T08:55:41Z, 90,693 of 600,000 rows (15.12%) were checkpointed
across 328 valid batches. Sustained bounded-resume throughput was 6.95 rows/s;
the latest 50 checkpoints averaged 6.79 rows/s. Remaining ETA was 20.35 hours
at the sustained rate and 20.82 hours at the recent rate.

One PowerShell wrapper (PID 74112) and its Python worker (PID 58172) were active.
No duplicate extractor was launched, interrupted, or modified. The frozen
cohort and feature expression remain unchanged. Machine-readable evidence is in
`release/runtime_audit_dataset_v2/current_progress.json`.

## EECU Quota Exhaustion Stop

Earth Engine EECU quota was reported completely exhausted after the follow-up
snapshot. The exact bounded Python worker (PID 58172) and PowerShell wrapper
(PID 74112) were deliberately stopped. Verification found no remaining Dataset
V2 extractor process.

The final preserved state is 94,008 of 600,000 rows (15.668%) across 340 signed
checkpoints, with latest checkpoint UTC 2026-10-10T09:03:00.980345Z. No cohort,
label, feature expression, or completed checkpoint was changed. Resume only
after quota is restored, using the existing bounded command and hash checks.
