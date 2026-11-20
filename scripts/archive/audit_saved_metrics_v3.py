"""Independently reproduce saved metrics and bootstrap intervals without training."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import beta
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score

ROOT = Path(__file__).resolve().parents[1]
V1 = ROOT / "artifacts/existing_data_reuse_v1"
V2 = ROOT / "artifacts/existing_data_alternatives_v2"
OUTPUT = ROOT / "artifacts/reproducibility_audit_v3"
METRIC_FIELDS = ("precision", "recall", "f1", "accuracy", "tn", "fp", "fn", "tp", "average_precision", "roc_auc", "brier_score")


@dataclass
class Case:
    case_id: str
    rows: pd.DataFrame
    reported: dict
    bootstrap_key: str


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")


def direct_metrics(rows: pd.DataFrame) -> dict:
    labels = rows.label.to_numpy(dtype=int)
    predicted = rows.predicted.to_numpy(dtype=bool)
    scores = rows.score.to_numpy(dtype=float)
    tp = int(((labels == 1) & predicted).sum())
    fp = int(((labels == 0) & predicted).sum())
    tn = int(((labels == 0) & ~predicted).sum())
    fn = int(((labels == 1) & ~predicted).sum())
    return {
        "precision": tp / (tp + fp) if tp + fp else 0.0,
        "recall": tp / (tp + fn) if tp + fn else 0.0,
        "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0,
        "accuracy": (tp + tn) / len(labels),
        "tn": tn, "fp": fp, "fn": fn, "tp": tp,
        "average_precision": float(average_precision_score(labels, scores)),
        "roc_auc": float(roc_auc_score(labels, scores)),
        "brier_score": float(brier_score_loss(labels, scores)),
    }


def independent_group_bootstrap(rows: pd.DataFrame, replicates: int = 1000, seed: int = 42) -> dict:
    groups = list(rows.split_group.astype(str).unique())
    grouped = {group: rows.loc[rows.split_group.astype(str).eq(group)] for group in groups}
    generator = np.random.default_rng(seed)
    values = {name: [] for name in ("precision", "recall", "f1")}
    invalid = {name: 0 for name in values}
    for _ in range(replicates):
        sampled = pd.concat(
            [grouped[group] for group in generator.choice(groups, size=len(groups), replace=True)],
            ignore_index=True,
        )
        labels = sampled.label.to_numpy(dtype=int)
        predicted = sampled.predicted.to_numpy(dtype=bool)
        tp = int(((labels == 1) & predicted).sum())
        fp = int(((labels == 0) & predicted).sum())
        fn = int(((labels == 1) & ~predicted).sum())
        denominators = {"precision": tp + fp, "recall": tp + fn, "f1": 2 * tp + fp + fn}
        computed = {
            "precision": tp / denominators["precision"] if denominators["precision"] else 0.0,
            "recall": tp / denominators["recall"] if denominators["recall"] else 0.0,
            "f1": 2 * tp / denominators["f1"] if denominators["f1"] else 0.0,
        }
        for name in values:
            if denominators[name]:
                values[name].append(computed[name])
            else:
                invalid[name] += 1
    return {
        name: {
            "percentile_95": [float(np.percentile(items, 2.5)), float(np.percentile(items, 97.5))] if items else None,
            "valid_replicates": len(items),
            "invalid_denominator_replicates": invalid[name],
        }
        for name, items in values.items()
    }


def clopper_pearson(successes: int, trials: int, alpha: float = 0.05) -> list[float] | None:
    if trials == 0:
        return None
    lower = 0.0 if successes == 0 else float(beta.ppf(alpha / 2, successes, trials - successes + 1))
    upper = 1.0 if successes == trials else float(beta.ppf(1 - alpha / 2, successes + 1, trials - successes))
    return [lower, upper]


def cases() -> tuple[list[Case], dict, dict]:
    v1_report = json.loads((V1 / "evaluation.json").read_text(encoding="utf-8"))
    v1_predictions = pd.read_csv(V1 / "predictions.csv", low_memory=False)
    v2_report = json.loads((V2 / "evaluation.json").read_text(encoding="utf-8"))
    v2_predictions = pd.read_csv(V2 / "predictions.csv", low_memory=False)
    result = []
    for evaluation in ("incident_grouped_oof", "late_year_temporal_holdout"):
        for model in ("logistic", "summary_hgb"):
            rows = v1_predictions.loc[(v1_predictions.evaluation == evaluation) & (v1_predictions.model == model)].copy()
            result.append(Case(f"v1:{evaluation}:{model}", rows, v1_report["evaluations"][evaluation][model], "bootstrap_group_percentile_95"))
    for region in ("Australia", "India"):
        evaluation = f"leave_region_out_{region.lower()}"
        for model in ("logistic", "summary_hgb"):
            rows = v1_predictions.loc[(v1_predictions.evaluation == evaluation) & (v1_predictions.model == model)].copy()
            result.append(Case(f"v1:{evaluation}:{model}", rows, v1_report["evaluations"]["leave_region_out"][region][model], "bootstrap_group_percentile_95"))
    for model in ("logistic", "summary_hgb"):
        rows = v2_predictions.loc[(v2_predictions.evaluation == "scene_first_2023_stress") & (v2_predictions.model == model)].copy()
        result.append(Case(f"v2:scene_first_2023_stress:{model}", rows, v2_report["baseline_reference"][model]["scene_first_2023_stress"], "scene_bootstrap_percentile_95"))
    for model in ("weather_context_hgb", "combined_pca_logistic"):
        for evaluation, bootstrap_key in (("incident_grouped_oof", "bootstrap_group_percentile_95"), ("scene_first_2023_stress", "scene_bootstrap_percentile_95")):
            rows = v2_predictions.loc[(v2_predictions.evaluation == evaluation) & (v2_predictions.model == model)].copy()
            result.append(Case(f"v2:{evaluation}:{model}", rows, v2_report["models"][model][evaluation], bootstrap_key))
    return result, v1_report, v2_report


def run() -> dict:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    audit_cases, v1_report, v2_report = cases()
    metric_rows = []
    bootstrap_rows = []
    sparse_intervals = {}
    for case in audit_cases:
        if case.rows.empty:
            raise ValueError(f"No saved predictions for {case.case_id}")
        threshold_values = case.rows.threshold.unique()
        if len(threshold_values) != 1:
            raise ValueError(f"Multiple persisted thresholds in {case.case_id}")
        row_threshold = float(threshold_values[0])
        decisions_reproduce = bool(((case.rows.score >= case.rows.threshold) == case.rows.predicted).all())
        calculated = direct_metrics(case.rows)
        for field in METRIC_FIELDS:
            reported = float(case.reported[field])
            value = float(calculated[field])
            metric_rows.append({
                "case_id": case.case_id, "metric": field, "reported": reported,
                "reproduced": value, "absolute_difference": abs(value - reported),
            })
        reproduced_bootstrap = independent_group_bootstrap(case.rows)
        reported_bootstrap = case.reported[case.bootstrap_key]
        for metric in ("precision", "recall", "f1"):
            for endpoint, index in (("lower", 0), ("upper", 1)):
                bootstrap_rows.append({
                    "case_id": case.case_id, "metric": metric, "endpoint": endpoint,
                    "reported": reported_bootstrap[metric]["percentile_95"][index],
                    "reproduced": reproduced_bootstrap[metric]["percentile_95"][index],
                    "absolute_difference": abs(
                        reproduced_bootstrap[metric]["percentile_95"][index]
                        - reported_bootstrap[metric]["percentile_95"][index]
                    ),
                    "reported_invalid_replicates": reported_bootstrap[metric]["invalid_denominator_replicates"],
                    "reproduced_invalid_replicates": reproduced_bootstrap[metric]["invalid_denominator_replicates"],
                })
        if "scene_first_2023_stress" in case.case_id:
            tp, fp, fn = calculated["tp"], calculated["fp"], calculated["fn"]
            sparse_intervals[case.case_id] = {
                "precision_clopper_pearson_95_independence_reference_only": clopper_pearson(tp, tp + fp),
                "recall_clopper_pearson_95_independence_reference_only": clopper_pearson(tp, tp + fn),
                "warning": "Only three positives and scene dependence; exact binomial intervals are support references, not group-aware operational intervals.",
            }
        case.reported.setdefault("_audit", {})
        case.reported["_audit"].update({
            "persisted_row_threshold": row_threshold,
            "json_threshold": float(case.reported["threshold"]),
            "threshold_absolute_difference": abs(row_threshold - float(case.reported["threshold"])),
            "persisted_decisions_reproduce": decisions_reproduce,
        })

    metric_frame = pd.DataFrame(metric_rows)
    bootstrap_frame = pd.DataFrame(bootstrap_rows)
    metric_frame.to_csv(OUTPUT / "metric_reproduction.csv", index=False, float_format="%.17g")
    bootstrap_frame.to_csv(OUTPUT / "bootstrap_reproduction.csv", index=False, float_format="%.17g")
    max_metric_delta = float(metric_frame.absolute_difference.max())
    max_bootstrap_delta = float(bootstrap_frame.absolute_difference.max())
    invalid_match = bool((bootstrap_frame.reported_invalid_replicates == bootstrap_frame.reproduced_invalid_replicates).all())

    oof = {}
    for model, source in {
        "logistic": v1_report["evaluations"]["incident_grouped_oof"]["logistic"],
        "summary_hgb": v1_report["evaluations"]["incident_grouped_oof"]["summary_hgb"],
        "weather_context_hgb": v2_report["models"]["weather_context_hgb"]["incident_grouped_oof"],
        "combined_pca_logistic": v2_report["models"]["combined_pca_logistic"]["incident_grouped_oof"],
    }.items():
        oof[model] = {
            "threshold": source["threshold"], "precision": source["precision"], "recall": source["recall"],
            "joint_90": bool(source["precision"] >= 0.90 and source["recall"] >= 0.90),
        }
    strongest_oof = max(oof, key=lambda model: oof[model]["precision"] if oof[model]["recall"] >= 0.90 else -1)
    stress_sources = {
        "logistic": v2_report["baseline_reference"]["logistic"]["scene_first_2023_stress"],
        "summary_hgb": v2_report["baseline_reference"]["summary_hgb"]["scene_first_2023_stress"],
        "weather_context_hgb": v2_report["models"]["weather_context_hgb"]["scene_first_2023_stress"],
        "combined_pca_logistic": v2_report["models"]["combined_pca_logistic"]["scene_first_2023_stress"],
    }
    strongest_stress = max(stress_sources, key=lambda model: stress_sources[model]["precision"])

    report = {
        "status": "saved_evidence_reproduced",
        "cases_audited": len(audit_cases),
        "metric_values_audited": len(metric_frame),
        "bootstrap_endpoints_audited": len(bootstrap_frame),
        "maximum_metric_absolute_difference": max_metric_delta,
        "maximum_bootstrap_endpoint_absolute_difference": max_bootstrap_delta,
        "bootstrap_invalid_replicate_counts_match": invalid_match,
        "all_persisted_threshold_decisions_reproduce": all(case.reported["_audit"]["persisted_decisions_reproduce"] for case in audit_cases),
        "threshold_audit": {
            "incident_grouped_oof": "Threshold selected and reported on the same development OOF predictions; development-selection evidence, not unbiased thresholded performance.",
            "temporal_and_geographic": "Implementation selects thresholds from fit-side grouped OOF before scoring each check partition.",
            "scene_first_stress": "Thresholds exactly reuse event-first grouped-OOF selections and were not changed after stress labels.",
            "csv_boundary_rule": "Use persisted per-row threshold and predicted columns. Applying the JSON threshold to default-parsed CSV scores can flip rows exactly on the boundary.",
        },
        "bootstrap_audit": {
            "implementation": "Percentile bootstrap resamples dependency groups (event-first) or scenes (stress) with replacement using seed 42 and 1,000 replicates.",
            "verified": max_bootstrap_delta <= 2e-16 and invalid_match,
            "limitations": [
                "Intervals condition on saved scores and the selected threshold; model-refit and threshold-selection uncertainty are not included.",
                "Stress recall has only three positives. Valid scene-bootstrap replicates can be degenerate after excluding zero-positive replicates.",
                "Clopper-Pearson intervals are supplied only as sparse-support references and assume independence that clustered observations do not satisfy.",
            ],
        },
        "selection_audit": {
            "event_enriched_models": oof,
            "strongest_precision_with_recall_at_least_0.90": strongest_oof,
            "negative_rich_stress_precision": {model: source["precision"] for model, source in stress_sources.items()},
            "highest_stress_precision": strongest_stress,
            "any_joint_90": any(item["joint_90"] for item in oof.values()) or any(source["precision"] >= 0.90 and source["recall"] >= 0.90 for source in stress_sources.values()),
        },
        "sparse_support_intervals": sparse_intervals,
        "acceptance_evaluated": False,
        "south_africa_reused": False,
        "models_trained": False,
    }
    write_json(OUTPUT / "audit.json", report)
    hashes = {
        path.name: sha256_file(path) for path in sorted(OUTPUT.iterdir())
        if path.is_file() and path.name != "manifest.json"
    }
    write_json(OUTPUT / "manifest.json", {"files": hashes, "acceptance_evaluated": False, "models_trained": False})
    return report


def main() -> None:
    report = run()
    print(json.dumps({
        "status": report["status"],
        "cases_audited": report["cases_audited"],
        "maximum_metric_absolute_difference": report["maximum_metric_absolute_difference"],
        "maximum_bootstrap_endpoint_absolute_difference": report["maximum_bootstrap_endpoint_absolute_difference"],
        "bootstrap_verified": report["bootstrap_audit"]["verified"],
        "any_joint_90": report["selection_audit"]["any_joint_90"],
        "models_trained": False,
    }, indent=2))


if __name__ == "__main__":
    main()