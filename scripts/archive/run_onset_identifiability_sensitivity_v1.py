"""Test strict onset identifiability using frozen chronological predictions."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, precision_recall_curve

from scripts.run_final_optimization_v2 import bootstrap_group_metrics, score_metrics

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config/onset_identifiability_sensitivity_v1.json"
OUTPUT = ROOT / "artifacts/onset_identifiability_sensitivity_v1"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")


def history_count(connection: sqlite3.Connection, row: pd.Series, cutoff: pd.Timestamp,
                  days: int, radius: int) -> tuple[int, str | None, str | None]:
    start = (cutoff - pd.Timedelta(days=days)).date().isoformat()
    end = cutoff.date().isoformat()
    result = connection.execute(
        "SELECT COUNT(*), MIN(event_date), MAX(event_date) FROM events "
        "WHERE grid_x BETWEEN ? AND ? AND grid_y BETWEEN ? AND ? AND event_date>=? AND event_date<?",
        (int(row.grid_x) - radius, int(row.grid_x) + radius, int(row.grid_y) - radius, int(row.grid_y) + radius, start, end),
    ).fetchone()
    return int(result[0]), result[1], result[2]


def direct_curves(frame: pd.DataFrame, population: str) -> list[dict]:
    precision, recall, thresholds = precision_recall_curve(frame.label, frame.score)
    return [
        {"population": population, "threshold": float(threshold), "precision": float(p), "recall": float(r)}
        for p, r, threshold in zip(precision[:-1], recall[:-1], thresholds)
    ]


def delta_bootstrap(full: pd.DataFrame, strict: pd.DataFrame, replicates: int, seed: int) -> dict:
    groups = list(full.split_group.astype(str).unique())
    full_by = {group: full.loc[full.split_group.astype(str).eq(group)] for group in groups}
    strict_by = {group: strict.loc[strict.split_group.astype(str).eq(group)] for group in groups}
    generator = np.random.default_rng(seed)
    values = {name: [] for name in ("precision", "recall", "average_precision")}
    invalid = 0
    for _ in range(replicates):
        sampled_groups = generator.choice(groups, size=len(groups), replace=True)
        sampled_full = pd.concat([full_by[group] for group in sampled_groups], ignore_index=True)
        strict_parts = [strict_by[group] for group in sampled_groups if not strict_by[group].empty]
        if not strict_parts:
            invalid += 1
            continue
        sampled_strict = pd.concat(strict_parts, ignore_index=True)
        if sampled_strict.label.nunique() != 2:
            invalid += 1
            continue
        full_predicted = sampled_full.predicted.astype(bool)
        strict_predicted = sampled_strict.predicted.astype(bool)
        full_precision = (sampled_full.label.eq(1) & full_predicted).sum() / max(1, int(full_predicted.sum()))
        strict_precision = (sampled_strict.label.eq(1) & strict_predicted).sum() / max(1, int(strict_predicted.sum()))
        full_recall = (sampled_full.label.eq(1) & full_predicted).sum() / max(1, int(sampled_full.label.eq(1).sum()))
        strict_recall = (sampled_strict.label.eq(1) & strict_predicted).sum() / max(1, int(sampled_strict.label.eq(1).sum()))
        values["precision"].append(float(strict_precision - full_precision))
        values["recall"].append(float(strict_recall - full_recall))
        values["average_precision"].append(float(
            average_precision_score(sampled_strict.label, sampled_strict.score)
            - average_precision_score(sampled_full.label, sampled_full.score)
        ))
    return {
        name: {
            "mean": float(np.mean(items)),
            "percentile_95": [float(np.percentile(items, 2.5)), float(np.percentile(items, 97.5))],
        }
        for name, items in values.items()
    } | {"valid_replicates": len(values["precision"]), "invalid_replicates": invalid}


def run(output: Path = OUTPUT) -> dict:
    if (output / "evaluation.json").exists():
        raise ValueError("Identifiability sensitivity already exists; preserve it instead of rerunning")
    output.mkdir(parents=True, exist_ok=True)
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    inputs = config["allowed_inputs"]
    prediction_path = ROOT / inputs["predictions"]
    cohort_path = ROOT / inputs["cohort"]
    selection_path = ROOT / inputs["selection"]
    source_manifest_path = ROOT / inputs["source_manifest"]
    firms_path = ROOT / inputs["firms_index"]
    source_manifest = json.loads(source_manifest_path.read_text(encoding="utf-8"))
    for path in (prediction_path, cohort_path, selection_path):
        expected = source_manifest["files"].get(path.name)
        if expected is None or sha256_file(path) != expected:
            raise ValueError(f"Frozen source hash mismatch: {path.name}")
    selection = json.loads(selection_path.read_text(encoding="utf-8"))
    if selection["selected_candidates"][inputs["cohort_name"]] != inputs["candidate"]:
        raise ValueError("Configured candidate is not the pre-outer selected candidate")
    selected_threshold = float(selection["thresholds"][inputs["cohort_name"]][inputs["candidate"]])
    if selected_threshold != float(inputs["frozen_threshold"]):
        raise ValueError("Configured threshold does not match frozen selection")

    predictions = pd.read_csv(prediction_path, low_memory=False)
    predictions = predictions.loc[
        predictions.cohort.eq(inputs["cohort_name"])
        & predictions.candidate.eq(inputs["candidate"])
        & predictions.evaluation.eq(inputs["evaluation"])
    ].copy()
    if predictions.empty or not np.allclose(predictions.threshold.to_numpy(float), selected_threshold, rtol=0, atol=1e-15):
        raise ValueError("Frozen prediction rows/threshold are unavailable")
    if not ((predictions.score >= predictions.threshold) == predictions.predicted).all():
        raise ValueError("Persisted threshold decisions do not reproduce")
    persisted_threshold = float(predictions.threshold.iloc[0])
    cohort = pd.read_csv(cohort_path, low_memory=False)
    columns = ["sample_id", "grid_x", "grid_y", "observed_onset_date", "lead_days", "label", "event_id", "split_group"]
    joined = predictions.merge(cohort[columns], on=["sample_id", "label", "event_id", "split_group"], how="left", validate="one_to_one")
    if joined[["grid_x", "grid_y", "observed_onset_date", "lead_days"]].isna().any().any():
        raise ValueError("Predictions do not join the frozen cohort")

    strict = config["strict_label_eligibility"]
    history_days = int(strict["history_days"])
    radius = int(strict["chebyshev_radius_cells"])
    audit_rows = []
    with sqlite3.connect(f"file:{firms_path.resolve().as_posix()}?mode=ro", uri=True) as connection:
        for _, row in joined.iterrows():
            is_positive = int(row.label) == 1
            cutoff = pd.Timestamp(row.observed_onset_date if is_positive else row.prediction_date)
            count, earliest, latest = history_count(connection, row, cutoff, history_days, radius)
            lead_valid = (
                int(strict["positive_minimum_lead_days"]) <= int(row.lead_days) <= int(strict["positive_maximum_lead_days"])
                if is_positive else True
            )
            history_valid = count == 0
            reason = "eligible" if lead_valid and history_valid else (
                "zero_day_or_invalid_lead" if not lead_valid else "prior_radius2_detection_within_90d"
            )
            audit_rows.append({
                "sample_id": row.sample_id, "event_id": row.event_id, "split_group": row.split_group,
                "label": int(row.label), "prediction_date": row.prediction_date,
                "observed_onset_date": row.observed_onset_date, "lead_days": int(row.lead_days),
                "history_cutoff": str(cutoff.date()), "history_event_count": count,
                "history_earliest_date": earliest, "history_latest_date": latest,
                "lead_valid": bool(lead_valid), "history_valid": bool(history_valid),
                "row_strict_eligible": bool(lead_valid and history_valid), "ineligibility_reason": reason,
            })
    audit = pd.DataFrame(audit_rows)
    joined = joined.merge(
        audit[["sample_id", "history_event_count", "lead_valid", "history_valid", "row_strict_eligible", "ineligibility_reason"]],
        on="sample_id", how="left", validate="one_to_one",
    )
    event_support = joined.groupby("event_id").agg(
        rows=("sample_id", "size"), positives=("label", "sum"), eligible_rows=("row_strict_eligible", "sum")
    )
    retained_events = set(event_support.index[
        event_support.rows.eq(3) & event_support.positives.eq(1) & event_support.eligible_rows.eq(3)
    ])
    joined["strict_event_retained"] = joined.event_id.isin(retained_events)
    strict_rows = joined.loc[joined.strict_event_retained].copy()
    support = config["support_gate"]
    positive_events = int(strict_rows.loc[strict_rows.label.eq(1), "event_id"].nunique())
    dependency_groups = int(strict_rows.split_group.nunique())
    support_passed = bool(
        positive_events >= int(support["minimum_positive_events"])
        and dependency_groups >= int(support["minimum_dependency_groups"])
        and strict_rows.label.nunique() == 2
    )
    audit.to_csv(output / "row_eligibility_audit.csv", index=False)
    joined.to_csv(output / "frozen_prediction_sensitivity.csv", index=False, float_format="%.17g")
    if not support_passed:
        report = {
            "status": "insufficient_support", "strict_positive_events": positive_events,
            "strict_dependency_groups": dependency_groups, "support_gate": support,
            "models_trained": False, "threshold_changed": False,
            "operationally_ready": False, "acceptance_evaluated": False,
        }
        write_json(output / "evaluation.json", report)
    else:
        full_metrics = score_metrics(joined.label.to_numpy(int), joined.score.to_numpy(float), persisted_threshold)
        strict_metrics = score_metrics(strict_rows.label.to_numpy(int), strict_rows.score.to_numpy(float), persisted_threshold)
        strict_metrics.update({
            "positive_events": positive_events, "dependency_groups": dependency_groups,
            "prevalence": float(strict_rows.label.mean()),
            "bootstrap_group_percentile_95": bootstrap_group_metrics(
                strict_rows[["label", "score", "split_group"]], persisted_threshold,
                replicates=int(config["metrics"]["bootstrap_replicates"]), seed=int(config["metrics"]["bootstrap_seed"]),
            ),
        })
        delta = {
            "precision": strict_metrics["precision"] - full_metrics["precision"],
            "recall": strict_metrics["recall"] - full_metrics["recall"],
            "average_precision": strict_metrics["average_precision"] - full_metrics["average_precision"],
        }
        delta_uncertainty = delta_bootstrap(
            joined, strict_rows, int(config["metrics"]["bootstrap_replicates"]), int(config["metrics"]["bootstrap_seed"])
        )
        criterion = config["dominant_bottleneck_criterion"]
        dominant = bool(
            delta["precision"] >= float(criterion["minimum_precision_improvement"])
            and delta["average_precision"] >= float(criterion["minimum_average_precision_improvement"])
            and delta["recall"] >= -float(criterion["maximum_recall_decrease"])
        )
        success = config["success_90_90"]
        joint_90 = bool(
            strict_metrics["precision"] >= float(success["precision_at_least"])
            and strict_metrics["recall"] >= float(success["recall_at_least"])
        )
        curves = direct_curves(joined, "full_frozen_outer") + direct_curves(strict_rows, "strict_identifiable_subset")
        pd.DataFrame(curves).to_csv(output / "precision_recall_curves.csv", index=False, float_format="%.17g")
        confusion = pd.DataFrame([
            {"population": "full_frozen_outer", **{key: full_metrics[key] for key in ("threshold", "tn", "fp", "fn", "tp", "precision", "recall", "f1")}},
            {"population": "strict_identifiable_subset", **{key: strict_metrics[key] for key in ("threshold", "tn", "fp", "fn", "tp", "precision", "recall", "f1")}},
        ])
        confusion.to_csv(output / "confusion_matrices.csv", index=False, float_format="%.17g")
        positive_rows = joined.loc[joined.label.eq(1)]
        control_rows = joined.loc[joined.label.eq(0)]
        report = {
            "status": "complete_frozen_prediction_label_timing_sensitivity",
            "target_identification": {
                "identified_target": "future nominal/high-confidence S-NPP type-0 vegetation-fire detection in a 5 km cell-day",
                "verified_new_wildfire_onset": False,
                "incident_identity_available": False,
                "within_day_order_available": False,
                "observation_opportunity_for_quiet_history_available": False,
            },
            "source_integrity": {
                "config_sha256": sha256_file(CONFIG), "predictions_sha256": sha256_file(prediction_path),
                "cohort_sha256": sha256_file(cohort_path), "selection_sha256": sha256_file(selection_path),
                "frozen_candidate": inputs["candidate"], "selection_json_threshold": selected_threshold,
                "persisted_row_threshold": persisted_threshold,
                "threshold_absolute_difference": abs(persisted_threshold - selected_threshold),
            },
            "support": {
                "full_rows": len(joined), "full_positive_events": int(positive_rows.event_id.nunique()),
                "full_dependency_groups": int(joined.split_group.nunique()),
                "strict_rows": len(strict_rows), "strict_positive_events": positive_events,
                "strict_dependency_groups": dependency_groups,
                "retained_event_fraction": positive_events / int(positive_rows.event_id.nunique()),
                "support_gate_passed": support_passed,
            },
            "label_timing": {
                "positive_zero_lead_events": int(positive_rows.lead_valid.eq(False).sum()),
                "positive_events_with_prior_radius2_detection_90d": int(positive_rows.history_valid.eq(False).sum()),
                "control_rows_with_prior_radius2_detection_90d": int(control_rows.history_valid.eq(False).sum()),
                "strict_complete_events": len(retained_events),
            },
            "full_frozen_outer": full_metrics,
            "strict_identifiable_subset": strict_metrics,
            "strict_minus_full": delta,
            "delta_group_bootstrap": delta_uncertainty,
            "dominant_bottleneck_criterion": {
                "predeclared": criterion, "all_conditions_hold": dominant,
                "interpretation": "Label-timing ambiguity is supported as a dominant bottleneck." if dominant else "Label-timing ambiguity is real but not supported as the dominant performance bottleneck.",
            },
            "joint_90_same_frozen_threshold": joint_90,
            "feature_availability": {
                "emit": "Scene ends before issue and is at most 30 days old.",
                "era5": "Aggregation excludes issue date, but retrospective publication latency is not certified.",
                "modis": "Acquisition-year minus two annual land cover; conservative but not always issue-year minus two.",
                "operational_availability_verified": False,
            },
            "models_trained": False,
            "threshold_changed": False,
            "canonical_labels_modified": False,
            "deployment_representative": False,
            "operationally_ready": False,
            "acceptance_evaluated": False,
            "south_africa_reused": False,
            "dataset_v2_partial_rows_used": False,
        }
        write_json(output / "evaluation.json", report)

    shutil_path = output / "experiment_config.json"
    shutil_path.write_bytes(CONFIG.read_bytes())
    hashes = {
        path.name: sha256_file(path) for path in sorted(output.iterdir())
        if path.is_file() and path.name != "manifest.json"
    }
    write_json(output / "manifest.json", {
        "files": hashes, "models_trained": False, "threshold_changed": False,
        "operationally_ready": False, "acceptance_evaluated": False,
    })
    return report


def main() -> None:
    report = run()
    summary = {
        "status": report["status"], "models_trained": report["models_trained"],
        "threshold_changed": report["threshold_changed"], "operationally_ready": report["operationally_ready"],
        "acceptance_evaluated": report["acceptance_evaluated"],
    }
    if report["status"].startswith("complete"):
        summary.update({
            "strict_positive_events": report["support"]["strict_positive_events"],
            "strict_precision": report["strict_identifiable_subset"]["precision"],
            "strict_recall": report["strict_identifiable_subset"]["recall"],
            "strict_average_precision": report["strict_identifiable_subset"]["average_precision"],
            "dominant_bottleneck_supported": report["dominant_bottleneck_criterion"]["all_conditions_hold"],
            "joint_90": report["joint_90_same_frozen_threshold"],
        })
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()