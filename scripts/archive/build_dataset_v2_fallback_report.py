"""Publish Dataset V2 incomplete-extraction fallback evidence without training."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data/processed/dataset_v2"
RUNTIME = ROOT / "release/runtime_audit_dataset_v2"
REUSE = ROOT / "artifacts/existing_data_reuse_v1/evaluation.json"
DIAGNOSTICS = ROOT / "artifacts/existing_data_alternatives_v2/evaluation.json"
REPRODUCIBILITY = ROOT / "artifacts/reproducibility_audit_v3/audit.json"
PARTIAL_AUDIT = ROOT / "artifacts/dataset_v2_partial_audit_v1/audit.json"
BUFFERED_SENSITIVITY = ROOT / "artifacts/buffered_control_sensitivity_v1/evaluation.json"
IDENTIFIABILITY = ROOT / "artifacts/onset_identifiability_sensitivity_v1/forensic_audit.json"
EVIDENCE_90_90 = ROOT / "artifacts/90_90_evidence_v1/evaluation.json"
LOCAL_HISTORY_MODEL = ROOT / "artifacts/local_history_model_v1/evaluation.json"
LOCAL_WEATHER = ROOT / "artifacts/local_weather_power_augmentation_v1/evaluation.json"
LOCAL_TERRAIN = ROOT / "artifacts/local_terrain_augmentation_v1/evaluation.json"


def atomic_json(path: Path, value: dict) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def checkpoint_progress() -> dict:
    checkpoints = []
    for path in (PROCESSED / "checkpoints").glob("*.json"):
        document = json.loads(path.read_text(encoding="utf-8")); checkpoints.append(document)
    return {"completed_batches": len(checkpoints), "completed_rows": sum(int(row["rows"]) for row in checkpoints),
            "total_rows": 600000, "completion_fraction": sum(int(row["rows"]) for row in checkpoints)/600000,
            "latest_checkpoint_utc": max((row["completed_utc"] for row in checkpoints), default=None)}


def main() -> None:
    label_audit = json.loads((PROCESSED / "label_only_audit.json").read_text(encoding="utf-8"))
    benchmark = json.loads((RUNTIME / "bounded_resume_benchmark.json").read_text(encoding="utf-8"))
    runtime = json.loads((RUNTIME / "runtime_report.json").read_text(encoding="utf-8"))
    progress = checkpoint_progress()
    if not REUSE.exists():
        raise FileNotFoundError("Run scripts.run_existing_data_reuse_evaluation before publishing the fallback report.")
    reuse = json.loads(REUSE.read_text(encoding="utf-8"))
    if not DIAGNOSTICS.exists():
        raise FileNotFoundError("Run scripts.run_existing_data_alternatives_v2 before publishing the fallback report.")
    diagnostics = json.loads(DIAGNOSTICS.read_text(encoding="utf-8"))
    if not REPRODUCIBILITY.exists():
        raise FileNotFoundError("Run scripts.audit_saved_metrics_v3 before publishing the fallback report.")
    reproducibility = json.loads(REPRODUCIBILITY.read_text(encoding="utf-8"))
    if not PARTIAL_AUDIT.exists():
        raise FileNotFoundError("Run scripts.audit_dataset_v2_partial_features before publishing the fallback report.")
    partial_audit = json.loads(PARTIAL_AUDIT.read_text(encoding="utf-8"))
    if not BUFFERED_SENSITIVITY.exists():
        raise FileNotFoundError("Run scripts.run_buffered_control_sensitivity_v1 before publishing the fallback report.")
    buffered_sensitivity = json.loads(BUFFERED_SENSITIVITY.read_text(encoding="utf-8"))
    if not IDENTIFIABILITY.exists():
        raise FileNotFoundError("Run scripts.audit_onset_identifiability_sensitivity_v1 before publishing the fallback report.")
    identifiability = json.loads(IDENTIFIABILITY.read_text(encoding="utf-8"))
    if not EVIDENCE_90_90.exists():
        raise FileNotFoundError("Run scripts.build_90_90_evidence before publishing the fallback report.")
    evidence_90_90 = json.loads(EVIDENCE_90_90.read_text(encoding="utf-8"))
    if not LOCAL_HISTORY_MODEL.exists():
        raise FileNotFoundError("Run scripts.train_local_history_model before publishing the fallback report.")
    local_history_model = json.loads(LOCAL_HISTORY_MODEL.read_text(encoding="utf-8"))
    if not LOCAL_WEATHER.exists():
        raise FileNotFoundError("Run scripts.run_local_weather_augmentation before publishing the fallback report.")
    local_weather = json.loads(LOCAL_WEATHER.read_text(encoding="utf-8"))
    if not LOCAL_TERRAIN.exists():
        raise FileNotFoundError("Run scripts.run_local_terrain_augmentation before publishing the fallback report.")
    local_terrain = json.loads(LOCAL_TERRAIN.read_text(encoding="utf-8"))
    acceptance_metadata = json.loads((ROOT / "data/raw/dataset_v2/acceptance_sealed/2024.metadata.json").read_text(encoding="utf-8"))
    metrics = {"version": "dataset_v2_v1", "status": "feature_extraction_incomplete",
        "generated_utc": datetime.now(timezone.utc).isoformat(), "development_only": True,
        "model_trained": False, "development_evaluated": False, "acceptance_evaluated": False,
        "achieved_90_90": False, "confusion_matrix_available": False,
        "extraction": progress, "label_only_audit": label_audit,
        "runtime_audit": {"stalled_original": runtime, "bounded_benchmark": benchmark},
        "existing_complete_data_reuse": {
            "available": True,
            "scope": reuse["scope"],
            "cohort": reuse["cohort"],
            "incident_grouped_oof": reuse["evaluations"]["incident_grouped_oof"],
            "dataset_v2_model": False,
            "acceptance_evaluated": False,
        },
        "existing_data_diagnostics_v2": {
            "scope": diagnostics["scope"],
            "best_event_enriched_tradeoff": diagnostics["models"]["weather_context_hgb"]["incident_grouped_oof"],
            "best_scene_first_stress_precision": diagnostics["models"]["combined_pca_logistic"]["scene_first_2023_stress"],
            "joint_90_achieved": False,
            "dataset_v2_model": False,
            "acceptance_evaluated": False,
        },
        "reproducibility_audit_v3": {
            "status": reproducibility["status"],
            "cases_audited": reproducibility["cases_audited"],
            "maximum_metric_absolute_difference": reproducibility["maximum_metric_absolute_difference"],
            "maximum_bootstrap_endpoint_absolute_difference": reproducibility["maximum_bootstrap_endpoint_absolute_difference"],
            "any_joint_90": reproducibility["selection_audit"]["any_joint_90"],
            "models_trained": False,
            "acceptance_evaluated": False,
        },
        "partial_extraction_quality_audit": {
            "status": partial_audit["status"],
            "integrity": partial_audit["integrity"],
            "coverage": partial_audit["coverage"],
            "quality": partial_audit["quality"],
            "safe_for_training_or_model_selection": False,
            "acceptance_evaluated": False,
        },
        "buffered_control_sensitivity_v1": {
            "status": buffered_sensitivity["status"],
            "selected_candidates": buffered_sensitivity["selected_candidates"],
            "falsification": buffered_sensitivity["falsification"],
            "buffered_chronological_outer": buffered_sensitivity["chronological_outer"]["buffered"],
            "any_joint_90": buffered_sensitivity["any_joint_90_event_enriched"],
            "deployment_representative": False,
            "acceptance_evaluated": False,
        },
        "onset_identifiability_sensitivity_v1": {
            "status": identifiability["status"],
            "target_definition_finding": identifiability["target_definition_finding"],
            "support": identifiability["support"],
            "hypothesis_result": identifiability["hypothesis_result"],
            "models_trained": False,
            "acceptance_evaluated": False,
        },
        "evidence_90_90_v1": {
            "status": evidence_90_90["status"],
            "baseline": evidence_90_90["baseline"],
            "selected_rolling_oof": evidence_90_90["selected_rolling_oof"],
            "any_rolling_oof_joint_90": evidence_90_90["any_rolling_oof_joint_90"],
            "qualified_90_90": evidence_90_90["qualified_90_90"],
            "models_trained": False,
            "acceptance_evaluated": False,
        },
        "local_history_model_v1": {
            "status": local_history_model["status"],
            "target": local_history_model["target"],
            "selected_candidate": local_history_model["selected_candidate"],
            "selected_outer": local_history_model["selected_outer"],
            "qualified_90_90": local_history_model["qualified_90_90"],
            "earth_engine_used": False,
            "acceptance_evaluated": False,
        },
        "local_weather_power_augmentation_v1": {
            "status": local_weather["status"],
            "selection": local_weather["selection"],
            "outer_evaluation_performed": False,
            "qualified_70_70": local_weather["selection"]["success"]["joint_70"],
            "qualified_90_90": local_weather["selection"]["success"]["joint_90"],
            "acceptance_evaluated": False,
        },
        "local_terrain_augmentation_v1": {
            "status": local_terrain["status"],
            "selection": local_terrain["selection"],
            "qualified_70_70": local_terrain["selection"]["joint_70"],
            "qualified_90_90": local_terrain["selection"]["joint_90"],
            "outer_evaluation_performed": False,
            "acceptance_evaluated": False,
        },
        "acceptance_seal": {"records_after_deduplication": acceptance_metadata["records_after_incident_deduplication"],
            "sha256": acceptance_metadata["sha256"], "bytes": (ROOT / "data/raw/dataset_v2/acceptance_sealed/2024.jsonl").stat().st_size,
            "records_opened_by_development": False},
        "blocker": "Complete observation-valid, vegetated feature cohort is unavailable; partial checkpoints cannot substitute for the frozen 600,000-row population.",
        "next_action": "Continue bounded checkpointed extraction; train only after exact 2018-2023 feature coverage and development manifest completion."
    }
    atomic_json(ROOT / "FINAL_METRICS_V2.json", metrics)
    pd.DataFrame([{ "version": metrics["version"], "status": metrics["status"],
        "completed_rows": progress["completed_rows"], "total_rows": progress["total_rows"],
        "completion_fraction": progress["completion_fraction"], "sampled_positive_rows": label_audit["total"]["positive_rows_before_observation_filter"],
        "unique_positive_incidents": label_audit["total"]["unique_positive_incidents"],
        "sampled_prevalence": label_audit["total"]["sampled_positive_prevalence"],
        "model_trained": False, "acceptance_evaluated": False, "achieved_90_90": False}]).to_csv(ROOT / "FINAL_METRICS_V2.csv", index=False)
    figure_dir = ROOT / "release/figures"; figure_dir.mkdir(parents=True, exist_ok=True)
    years = list(label_audit["years"]); prevalence = [100*label_audit["years"][year]["sampled_positive_prevalence"] for year in years]
    figure, axis = plt.subplots(figsize=(7, 4)); axis.bar(years, prevalence, color="#3c7a6e"); axis.set(ylabel="Positive sampled opportunities (%)", xlabel="Year", title="Dataset V2 label-only prevalence before observation filtering"); figure.tight_layout(); figure.savefig(figure_dir / "dataset_v2_label_prevalence.png", dpi=180); plt.close(figure)
    figure, axis = plt.subplots(figsize=(7, 2.8)); axis.barh(["Frozen development extraction"], [100*progress["completion_fraction"]], color="#d2833d"); axis.set(xlim=(0,100), xlabel="Completed rows (%)", title=f"{progress['completed_rows']:,} / 600,000 rows checkpointed"); figure.tight_layout(); figure.savefig(figure_dir / "dataset_v2_extraction_progress.png", dpi=180); plt.close(figure)
    report = f"""# Dataset V2 Results — Incomplete Extraction Fallback

## Status

**90/90 achieved: NO. No Dataset V2 model was trained. Acceptance was not evaluated.**

The full cohort definition remains frozen at 600,000 development opportunities. At report time, {progress['completed_rows']:,} rows ({progress['completion_fraction']:.3%}) had valid feature checkpoints. Partial rows were not used as a smaller replacement cohort.

## Label-only development audit

Across all frozen 2018–2023 opportunities, WFIGS matching found {label_audit['total']['positive_rows_before_observation_filter']:,} positive rows and {label_audit['total']['unique_positive_incidents']:,} unique positive incidents before VIIRS observation and lagged-vegetation filtering. Sampled prevalence was {label_audit['total']['sampled_positive_prevalence']:.4%}; quiet-eligible prevalence was {label_audit['total']['quiet_positive_prevalence']:.4%}.

These are not final modeling counts. WFIGS discovery is not exact ignition, coordinates and reporting can be uncertain, and locations with no incident record are not proven non-fires.

## Runtime evidence

The original extractor completed 1,625 rows, then showed zero progress/CPU/disk I/O over three snapshots. Initial healthy throughput implied 16.46 hours; wall-clock throughput including the stall implied 15.95 days. Checkpoint resume was hash-verified safe.

A rejected combined-reduction benchmark changed feature semantics and was slower cold. A bounded unchanged-expression benchmark reproduced all 25,000 compared values on 500 rows within 5.7e-14, with zero timeouts, in {benchmark['seconds']:.2f} seconds ({benchmark['rows_per_second']:.2f} rows/s). This benchmark did not guarantee sustained throughput; ongoing checkpoints remain authoritative.

## Acceptance firewall

The sealed 2024 file contains {acceptance_metadata['records_after_incident_deduplication']:,} deduplicated incidents and SHA-256 `{acceptance_metadata['sha256']}`. Development code did not open its records. No acceptance metrics exist.

## Existing complete data reuse

Repository inventory identified the event-first EMIT cohort as the best complete development source while Dataset V2 extraction continues. A corrected 540-row development-only run compared logistic regression and `summary_hgb` with incident-grouped OOF, late-year temporal, and leave-region-out checks.

Grouped OOF `summary_hgb` produced precision {reuse['evaluations']['incident_grouped_oof']['summary_hgb']['precision']:.4f} and recall {reuse['evaluations']['incident_grouped_oof']['summary_hgb']['recall']:.4f} at one frozen threshold; logistic produced precision {reuse['evaluations']['incident_grouped_oof']['logistic']['precision']:.4f} and recall {reuse['evaluations']['incident_grouped_oof']['logistic']['recall']:.4f}. Neither achieved joint 90/90. Late-year checks predicted every row positive, confirming that the older event-enriched cohort is diagnostic rather than operational.

This is not a Dataset V2 result and did not use partial V2 rows or held-out labels. See `EXISTING_DATA_INVENTORY.md` and `EXISTING_DATA_REUSE_RESULTS.md`.

## Precision-failure diagnostics

False positives were broad across regions, months, and dependency groups and were not explained by observation quality or feature missingness. Two pre-specified alternatives were tested. Weather/context HGB gave the strongest enriched-development trade-off at precision {diagnostics['models']['weather_context_hgb']['incident_grouped_oof']['precision']:.4f} and recall {diagnostics['models']['weather_context_hgb']['incident_grouped_oof']['recall']:.4f} (TN {diagnostics['models']['weather_context_hgb']['incident_grouped_oof']['tn']}, FP {diagnostics['models']['weather_context_hgb']['incident_grouped_oof']['fp']}, FN {diagnostics['models']['weather_context_hgb']['incident_grouped_oof']['fn']}, TP {diagnostics['models']['weather_context_hgb']['incident_grouped_oof']['tp']}).

On a separate, compatible, non-overlapping 2023 scene-first cohort with three positives and 1,120 negatives, PCA logistic had the highest precision at {diagnostics['models']['combined_pca_logistic']['scene_first_2023_stress']['precision']:.4%} with recall {diagnostics['models']['combined_pca_logistic']['scene_first_2023_stress']['recall']:.4f}. Thresholds were frozen from event-first grouped OOF before stress scoring. No evaluation reached joint 90/90. See `EXISTING_DATA_DIAGNOSTICS_V2.md`.

## Reproducibility audit

An independent no-training audit reproduced {reproducibility['metric_values_audited']} saved metric/confusion values and {reproducibility['bootstrap_endpoints_audited']} bootstrap endpoints across {reproducibility['cases_audited']} evaluation/model cases. Maximum absolute differences were {reproducibility['maximum_metric_absolute_difference']:.2e} for metrics and {reproducibility['maximum_bootstrap_endpoint_absolute_difference']:.2e} for bootstrap endpoints. Bootstrap intervals condition on saved scores and selected thresholds; they do not include model-refit or threshold-selection uncertainty. Three-positive stress recall remains highly uncertain. See `REPRODUCIBILITY_AUDIT_V3.md`.

## Partial extraction quality

All {partial_audit['integrity']['checkpoint_files']} checkpoint/data pairs reproduce their frozen signatures, hashes, schemas, row counts, and sample IDs. Coverage is sequential: {partial_audit['integrity']['checkpoint_rows']:,} rows from {partial_audit['coverage']['first_extracted_issue_date']} through {partial_audit['coverage']['last_extracted_issue_date']}, all in 2018, with no 2019–2023 rows. The partial set is forbidden for training or evaluation.

Observation opportunity equals one for every extracted row and therefore provides no filtering variation in this slice. {partial_audit['quality']['rows_with_any_dynamic_missing']:,} rows have dynamic source gaps; {partial_audit['quality']['rows_with_all_era5_missing']:,} lack all ERA5 fields and {partial_audit['quality']['rows_with_all_smap_missing']:,} lack all SMAP fields. The next frozen resume batch is `{partial_audit['resume']['next_batch']}`. See `DATASET_V2_PARTIAL_AUDIT.md`.

## Buffered-control chronological sensitivity

Forensic analysis found {buffered_sensitivity['label_audit']['canonical_controls_with_future_3x3_detection']} of {buffered_sensitivity['label_audit']['canonical_controls']} canonical controls in the common-anchor subset had a target-window FIRMS detection in their 3×3 neighborhood. A separate buffered sensitivity removed this ambiguity while preserving two controls per positive and identical anchors.

The OOF-selected combined PCA model produced buffered chronological precision {buffered_sensitivity['chronological_outer']['buffered']['combined_pca_logistic']['precision']:.4f} and recall {buffered_sensitivity['chronological_outer']['buffered']['combined_pca_logistic']['recall']:.4f}. AP changed by {buffered_sensitivity['falsification']['outer_average_precision_improvement']:+.4f} versus the paired canonical definition, so predeclared material-improvement criteria failed. No candidate achieved joint 90/90. The cohort remains event-enriched and non-operational. See `BUFFERED_CONTROL_SENSITIVITY_V1.md`.

## Onset identifiability

The event-first target is a future qualifying S-NPP type-0 vegetation-fire cell-date, not verified new wildfire onset. Exact FIRMS acquisition time and incident identity are unavailable, and lead zero is permitted. A preregistered no-training sensitivity required positive lead, 90-day radius-2 quiet history, and complete eligible triplets at the unchanged frozen threshold.

Only {identifiability['support']['positive_rows_passing_both']} of {identifiability['support']['outer_positive_events']} positive rows passed the strict positive rules, and only {identifiability['support']['complete_strict_event_triplets']} complete triplets across {identifiability['support']['strict_dependency_groups']} groups remained. This failed the predeclared {identifiability['support']['minimum_required_positive_events']}-event gate, so strict PR/confusion metrics were withheld. Outcome-label identifiability is the primary scientific bottleneck; its performance effect is not estimable from current support. See `ONSET_IDENTIFIABILITY_AUDIT_V1.md`.

## Frozen 90/90 feasibility

Complete rolling-OOF PR curves show no candidate threshold with precision and recall both at least 90%. The best OOF precision at recall >=90% is 36.62%; the best OOF recall at precision >=90% is 10.71%. The selected chronological outer confusion remains TN 29, FP 87, FN 10, TP 48 at its unchanged threshold. See `reports/90_90/THRESHOLD_FEASIBILITY.md` and `reports/90_90/FINAL_RESULTS.md`.

## Local actual-wildfire discovery model

A separate no-Earth-Engine experiment used the complete frozen opportunity frame and causal 2015–2023 WFIGS history. Temporal OOF selected `{local_history_model['selected_candidate']}` before one-time 2023 scoring. At natural prevalence {local_history_model['selected_outer']['prevalence']:.4%}, the frozen result was precision {local_history_model['selected_outer']['precision']:.4%}, recall {local_history_model['selected_outer']['recall']:.4%}, AP {local_history_model['selected_outer']['average_precision']:.5f}, with TN {local_history_model['selected_outer']['tn']:,}, FP {local_history_model['selected_outer']['fp']:,}, FN {local_history_model['selected_outer']['fn']}, and TP {local_history_model['selected_outer']['tp']}. This predicts WFIGS wildfire discovery, not ignition, and does not reach 90/90. See `LOCAL_HISTORY_MODEL_V1.md`.

## Local weather augmentation

NASA POWER pre-issue weather improved rolling temporal OOF AP by {local_weather['selection']['success']['relative_ap_improvement']:.1%} over history logistic. Selected weather HGB precision at recall >=90% was {local_weather['selection']['candidate_reports']['history_weather_hgb']['best_precision_at_recall_90']:.4%}; best precision at recall >=70% was {local_weather['selection']['candidate_reports']['history_weather_hgb']['best_precision_at_recall_70']:.4%}. No 70/70 or 90/90 threshold existed, and no new outer or acceptance evaluation was performed. See `LOCAL_WEATHER_AUGMENTATION_V1.md`.

## Local terrain augmentation

SRTM elevation, slope, aspect, and roughness improved paired weather-HGB AP by only {local_terrain['selection']['relative_ap_improvement']:.2%}. Terrain HGB precision at recall >=90% was {local_terrain['selection']['candidate_reports']['weather_terrain_hgb']['best_precision_at_recall_90']:.4%}; best precision at recall >=70% was {local_terrain['selection']['candidate_reports']['weather_terrain_hgb']['best_precision_at_recall_70']:.4%}. No 70/70 or 90/90 threshold existed. See `LOCAL_TERRAIN_AUGMENTATION_V1.md`.

## Reproduction

```text
python -m scripts.build_dataset_v2 --prepare-only --resume
python -m scripts.resume_dataset_v2_bounded --deadline-ms 120000 --retries 2
python -m scripts.audit_dataset_v2_labels
python -m scripts.build_dataset_v2_fallback_report
python -m scripts.run_existing_data_reuse_evaluation
python -m scripts.run_existing_data_alternatives_v2
python -m scripts.analyze_existing_data_errors_v2
python -m scripts.audit_saved_metrics_v3
python -m scripts.audit_dataset_v2_partial_features
python -m scripts.audit_buffered_control_sensitivity_v1
python -m scripts.audit_onset_identifiability_sensitivity_v1
python -m scripts.build_90_90_evidence
python -m scripts.audit_local_history_model
python -m unittest discover -s tests -v
```

## Blocker and next action

Feature extraction must finish for every frozen 2018–2023 opportunity before label/feature eligibility, cohort construction, temporal OOF training, PR analysis, or confusion metrics are valid. Continue only from verified checkpoints. Do not tune on or open the sealed 2024 labels.
"""
    temporary = ROOT / "FINAL_RESULTS_V2.md.tmp"; temporary.write_text(report, encoding="utf-8"); temporary.replace(ROOT / "FINAL_RESULTS_V2.md")
    print(json.dumps({"status": metrics["status"], "completed_rows": progress["completed_rows"],
                      "unique_positive_incidents": label_audit["total"]["unique_positive_incidents"],
                      "acceptance_evaluated": False}, indent=2))


if __name__ == "__main__":
    main()
