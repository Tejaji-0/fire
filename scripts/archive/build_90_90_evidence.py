"""Build the frozen 90/90 feasibility evidence and experiment ledger without training."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, confusion_matrix, f1_score, precision_recall_curve, precision_score, recall_score

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config/90_90_evidence_v1.json"
ARTIFACTS = ROOT / "artifacts/90_90_evidence_v1"
REPORTS = ROOT / "reports/90_90"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")


def metrics(rows: pd.DataFrame) -> dict:
    predicted = rows.predicted.astype(bool)
    tn, fp, fn, tp = confusion_matrix(rows.label, predicted, labels=[0, 1]).ravel()
    return {
        "rows": len(rows), "positives": int(rows.label.sum()), "prevalence": float(rows.label.mean()),
        "threshold": float(rows.threshold.iloc[0]), "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp),
        "precision": float(precision_score(rows.label, predicted, zero_division=0)),
        "recall": float(recall_score(rows.label, predicted, zero_division=0)),
        "f1": float(f1_score(rows.label, predicted, zero_division=0)),
        "average_precision": float(average_precision_score(rows.label, rows.score)),
        "positive_events": int(rows.loc[rows.label.eq(1), "event_id"].nunique()),
        "dependency_groups": int(rows.split_group.nunique()),
    }


def feasibility(rows: pd.DataFrame, precision_constraint: float, recall_constraint: float) -> tuple[dict, list[dict]]:
    precision, recall, thresholds = precision_recall_curve(rows.label, rows.score)
    points = [
        {"threshold": float(threshold), "precision": float(p), "recall": float(r)}
        for p, r, threshold in zip(precision[:-1], recall[:-1], thresholds)
    ]
    recall_valid = [point for point in points if point["recall"] >= recall_constraint]
    precision_valid = [point for point in points if point["precision"] >= precision_constraint]
    joint = [point for point in points if point["precision"] >= precision_constraint and point["recall"] >= recall_constraint]
    best_precision = max(recall_valid, key=lambda point: (point["precision"], point["recall"], point["threshold"])) if recall_valid else None
    best_recall = max(precision_valid, key=lambda point: (point["recall"], point["precision"], point["threshold"])) if precision_valid else None
    return {
        "joint_90_feasible": bool(joint),
        "joint_threshold_interval": [min(point["threshold"] for point in joint), max(point["threshold"] for point in joint)] if joint else None,
        "best_precision_at_recall_at_least_90": best_precision,
        "best_recall_at_precision_at_least_90": best_recall,
        "average_precision": float(average_precision_score(rows.label, rows.score)),
        "points": len(points),
    }, points


def ledger_rows(recorded_utc: str) -> list[dict]:
    common = {"recorded_utc": recorded_utc, "seed": 42}
    return [
        {**common, "experiment_id": "canonical_event_first", "hypothesis": "Combined EMIT and weather exceeds weather-only", "cohort": "2024 inspected scene-first test; 810 rows/9 positives", "features": "weather, EMIT PCA, combined", "split_protocol": "2023 grouped train/validation; separate 2024 scenes", "threshold_selection": "2023 validation", "threshold": 0.29363229870796204, "tn": 364, "fp": 437, "fn": 0, "tp": 9, "precision": 0.020179372197309416, "recall": 1.0, "average_precision": 0.025033092316884553, "outcome": "failed; inspected test sealed from reuse"},
        {**common, "experiment_id": "final_optimization_v1", "hypothesis": "Fixed bounded candidates improve matched development", "cohort": "event-enriched development", "features": "weather/context/spectral", "split_protocol": "grouped OOF", "threshold_selection": "training OOF", "threshold": "", "tn": "", "fp": "", "fn": "", "tp": "", "precision": "", "recall": "", "average_precision": "", "outcome": "invalidated: image_age_days missingness encoded role"},
        {**common, "experiment_id": "final_optimization_v2", "hypothesis": "Uniform image age removes leakage", "cohort": "reused 2023 validation; 90 rows/30 positives", "features": "summary HGB", "split_protocol": "five-fold scene/group OOF then reused validation", "threshold_selection": "training OOF", "threshold": 0.15419298718664945, "tn": 7, "fp": 53, "fn": 2, "tp": 28, "precision": 0.345679012345679, "recall": 0.9333333333333333, "average_precision": 0.3855601888002623, "outcome": "failed 90/90; development-only"},
        {**common, "experiment_id": "independent_south_africa_v1", "hypothesis": "Frozen model transfers to natural-prevalence region", "cohort": "2024 South Africa; 6496 rows/25 positives", "features": "frozen summary HGB", "split_protocol": "outcome-independent sampling; scores frozen before labels", "threshold_selection": "frozen development threshold", "threshold": 0.15419298718664945, "tn": 460, "fp": 6011, "fn": 2, "tp": 23, "precision": 0.0038117335101093804, "recall": 0.92, "average_precision": 0.002967111135881507, "outcome": "failed precision/support; holdout permanently consumed"},
        {**common, "experiment_id": "existing_data_reuse_v1", "hypothesis": "Corrected logistic/summary models separate complete development", "cohort": "event-enriched grouped OOF; 540 rows/180 positives", "features": "weather logistic and summary HGB", "split_protocol": "dependency-group OOF", "threshold_selection": "same OOF; optimistic development evidence", "threshold": 0.08387804607880824, "tn": 5, "fp": 355, "fn": 1, "tp": 179, "precision": 0.3352059925093633, "recall": 0.9944444444444445, "average_precision": 0.3670473722141599, "outcome": "failed precision"},
        {**common, "experiment_id": "existing_data_alternatives_v2", "hypothesis": "Nonlinear weather model improves separation", "cohort": "event-enriched grouped OOF; 540 rows/180 positives", "features": "weather/context HGB", "split_protocol": "dependency-group OOF", "threshold_selection": "same OOF; development evidence", "threshold": 0.17938375271573986, "tn": 37, "fp": 323, "fn": 8, "tp": 172, "precision": 0.3474747474747475, "recall": 0.9555555555555556, "average_precision": 0.37899701081367987, "outcome": "failed precision; negative-rich stress collapsed"},
        {**common, "experiment_id": "buffered_control_sensitivity_v1", "hypothesis": "Future-neighborhood control contamination is dominant", "cohort": "buffered chronological outer; 174 rows/58 positives/39 groups", "features": "preselected combined PCA logistic", "split_protocol": "rolling chronological OOF; October outer; group/scene disjoint", "threshold_selection": "rolling OOF frozen before outer", "threshold": 0.27465383749812033, "tn": 29, "fp": 87, "fn": 10, "tp": 48, "precision": 0.35555555555555557, "recall": 0.8275862068965517, "average_precision": 0.41107078683445597, "outcome": "failed 90/90; contamination not dominant"},
        {**common, "experiment_id": "onset_identifiability_sensitivity_v1", "hypothesis": "Strict positive lead and 90-day radius-2 quiet history yield identifiable onset", "cohort": "frozen buffered chronological outer", "features": "frozen predictions; no training", "split_protocol": "complete strict event triplets", "threshold_selection": "unchanged frozen threshold", "threshold": 0.27465383749812033, "tn": "", "fp": "", "fn": "", "tp": "", "precision": "", "recall": "", "average_precision": "", "outcome": "support gate failed: 15 complete events <20; metrics withheld"},
        {**common, "experiment_id": "dataset_v2_partial_audit", "hypothesis": "Natural-prevalence WFIGS cohort enables valid deployment evaluation", "cohort": "94008/600000 sequential 2018 partial rows", "features": "ERA5/SMAP/terrain/lagged land cover", "split_protocol": "planned temporal 2018-2023", "threshold_selection": "not run", "threshold": "", "tn": "", "fp": "", "fn": "", "tp": "", "precision": "", "recall": "", "average_precision": "", "outcome": "blocked by EECU quota; partial rows forbidden for training"},
        {**common, "experiment_id": "local_history_model_v1", "hypothesis": "Prior WFIGS recurrence and calendar/location context predict actual wildfire discoveries locally", "cohort": "western-CONUS natural opportunities; 2023 outer 88129 rows/251 positives", "features": "causal WFIGS history, calendar, coordinates, state", "split_protocol": "temporal OOF 2021/2022; frozen 2023 outer", "threshold_selection": "pooled temporal OOF", "threshold": 0.001637182383424512, "tn": 49115, "fp": 38763, "fn": 31, "tp": 220, "precision": 0.005643485621937768, "recall": 0.8764940239043825, "average_precision": 0.012333620895871564, "outcome": "failed 90/90; actual wildfire-discovery model trained without Earth Engine"},
        {**common, "experiment_id": "local_weather_power_augmentation_v1", "hypothesis": "NASA POWER pre-issue weather materially improves incident-history ranking", "cohort": "rolling temporal OOF 2020-2023; 351055 rows/984 positives", "features": "WFIGS history plus issue-2 weather windows", "split_protocol": "four rolling temporal OOF checks; no outer evaluation", "threshold_selection": "pooled temporal OOF", "threshold": 0.0012262357426723173, "tn": 181947, "fp": 168124, "fn": 98, "tp": 886, "precision": 0.005242293355422756, "recall": 0.9004065040650406, "average_precision": 0.015164350118061297, "outcome": "failed 70/70 and 90/90; AP improved 21.1%, below preregistered 50% criterion"},
        {**common, "experiment_id": "local_terrain_augmentation_v1", "hypothesis": "SRTM elevation/slope/aspect/roughness materially improve weather ranking", "cohort": "rolling temporal OOF 2020-2023; 351055 rows/984 positives", "features": "WFIGS history, NASA POWER weather, SRTM terrain", "split_protocol": "four rolling temporal OOF checks; no outer evaluation", "threshold_selection": "pooled temporal OOF", "threshold": 0.0013080679638275735, "tn": "", "fp": "", "fn": "", "tp": "", "precision": 0.005378955292746302, "recall": 0.9004065040650406, "average_precision": 0.013848045985829383, "outcome": "failed 70/70 and 90/90; AP improved 0.28% over paired weather HGB"},
        {**common, "experiment_id": "90_90_evidence_v1", "hypothesis": "A simultaneous 90/90 threshold exists in authorized chronological scores", "cohort": "frozen rolling OOF and chronological outer predictions", "features": "saved candidate scores", "split_protocol": "no training; OOF feasibility and descriptive outer curves", "threshold_selection": "no threshold change", "threshold": 0.27465383749812033, "tn": 29, "fp": 87, "fn": 10, "tp": 48, "precision": 0.35555555555555557, "recall": 0.8275862068965517, "average_precision": 0.41107078683445597, "outcome": "feasibility gate result recorded in evaluation.json"},
    ]


def main() -> None:
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    inputs = config["allowed_inputs"]
    rolling_path = ROOT / inputs["rolling_oof_predictions"]
    outer_path = ROOT / inputs["chronological_outer_predictions"]
    selection_path = ROOT / inputs["selection"]
    evaluation_path = ROOT / inputs["evaluation"]
    forensic_path = ROOT / inputs["label_forensic"]
    progress_path = ROOT / inputs["dataset_v2_progress"]
    selection = json.loads(selection_path.read_text(encoding="utf-8"))
    evaluation = json.loads(evaluation_path.read_text(encoding="utf-8"))
    forensic = json.loads(forensic_path.read_text(encoding="utf-8"))
    progress = json.loads(progress_path.read_text(encoding="utf-8"))
    local_evaluation = json.loads((ROOT / inputs["local_history_evaluation"]).read_text(encoding="utf-8"))
    local_weather_evaluation = json.loads((ROOT / inputs["local_weather_evaluation"]).read_text(encoding="utf-8"))
    local_terrain_evaluation = json.loads((ROOT / inputs["local_terrain_evaluation"]).read_text(encoding="utf-8"))
    rolling = pd.read_csv(rolling_path, low_memory=False)
    outer = pd.read_csv(outer_path, low_memory=False)
    local_oof = pd.read_csv(ROOT / inputs["local_history_oof_predictions"], low_memory=False)
    local_outer = pd.read_csv(ROOT / inputs["local_history_outer_predictions"], low_memory=False)
    local_oof["cohort"] = "western_conus_natural"
    local_outer["cohort"] = "western_conus_natural"
    baseline_config = config["frozen_baseline"]
    selected = outer.loc[
        outer.cohort.eq(baseline_config["cohort"])
        & outer.candidate.eq(baseline_config["candidate"])
        & outer.evaluation.eq(baseline_config["evaluation"])
    ].copy()
    if selected.empty or selection["selected_candidates"]["buffered"] != baseline_config["candidate"]:
        raise ValueError("Frozen selected baseline is unavailable")
    if not selected.threshold.sub(float(baseline_config["threshold"])).abs().le(1e-15).all():
        raise ValueError("Frozen threshold changed")
    if not ((selected.score >= selected.threshold) == selected.predicted).all():
        raise ValueError("Frozen selected decisions do not reproduce")
    baseline = metrics(selected)
    expected = evaluation["chronological_outer"]["buffered"]["combined_pca_logistic"]
    for key in ("tn", "fp", "fn", "tp", "precision", "recall", "average_precision"):
        if abs(float(baseline[key]) - float(expected[key])) > 1e-15:
            raise ValueError(f"Baseline mismatch: {key}")

    feasibility_rows = []
    curve_rows = []
    analyses = {}
    for evaluation_name, frame in (("rolling_oof", rolling), ("chronological_outer", outer), ("local_temporal_oof", local_oof), ("local_outer_2023", local_outer)):
        analyses[evaluation_name] = {}
        for (cohort, candidate), rows in frame.groupby(["cohort", "candidate"], sort=True):
            result, points = feasibility(
                rows, float(config["curve_analysis"]["precision_constraint"]),
                float(config["curve_analysis"]["recall_constraint"]),
            )
            analyses[evaluation_name].setdefault(cohort, {})[candidate] = result
            best_p = result["best_precision_at_recall_at_least_90"] or {}
            best_r = result["best_recall_at_precision_at_least_90"] or {}
            feasibility_rows.append({
                "evaluation": evaluation_name, "cohort": cohort, "candidate": candidate,
                "rows": len(rows), "positives": int(rows.label.sum()), "prevalence": float(rows.label.mean()),
                "average_precision": result["average_precision"], "joint_90_feasible": result["joint_90_feasible"],
                "best_precision_at_recall_90": best_p.get("precision", 0.0),
                "recall_at_best_precision": best_p.get("recall", 0.0),
                "threshold_at_best_precision": best_p.get("threshold"),
                "best_recall_at_precision_90": best_r.get("recall", 0.0),
                "precision_at_best_recall": best_r.get("precision", 0.0),
                "threshold_at_best_recall": best_r.get("threshold"),
            })
            curve_rows.extend({"evaluation": evaluation_name, "cohort": cohort, "candidate": candidate, **point} for point in points)

    feasibility_frame = pd.DataFrame(feasibility_rows)
    curves = pd.DataFrame(curve_rows)
    feasibility_frame.to_csv(ARTIFACTS / "threshold_feasibility.csv", index=False, float_format="%.17g")
    curves.to_csv(ARTIFACTS / "precision_recall_curves.csv", index=False, float_format="%.17g")
    selected.to_csv(ARTIFACTS / "selected_outer_predictions.csv", index=False, float_format="%.17g")
    selected_oof = rolling.loc[rolling.cohort.eq("buffered") & rolling.candidate.eq("combined_pca_logistic")].copy()
    selected_oof.to_csv(ARTIFACTS / "selected_rolling_oof_predictions.csv", index=False, float_format="%.17g")
    confusion = pd.DataFrame([{"candidate": "combined_pca_logistic", **baseline}])
    confusion.to_csv(ARTIFACTS / "frozen_confusion_matrix.csv", index=False, float_format="%.17g")

    buffered_oof = curves.loc[(curves.evaluation == "rolling_oof") & (curves.cohort == "buffered")]
    fig, axis = plt.subplots(figsize=(7.2, 5.2))
    for candidate, rows in buffered_oof.groupby("candidate"):
        rows = rows.sort_values("recall")
        axis.plot(rows.recall, rows.precision, linewidth=1.5, label=candidate.replace("_", " "))
    axis.axhline(0.90, color="#a33b2b", linestyle="--", linewidth=1, label="90% gate")
    axis.axvline(0.90, color="#a33b2b", linestyle="--", linewidth=1)
    axis.set(xlabel="Recall", ylabel="Precision", title="Buffered rolling-OOF precision-recall feasibility", xlim=(0, 1), ylim=(0, 1))
    axis.legend(fontsize=7, loc="lower left")
    fig.tight_layout()
    fig.savefig(ARTIFACTS / "precision_recall_feasibility.png", dpi=180)
    plt.close(fig)

    selected_outer_feasibility = analyses["chronological_outer"]["buffered"]["combined_pca_logistic"]
    selected_oof_feasibility = analyses["rolling_oof"]["buffered"]["combined_pca_logistic"]
    any_oof_joint = any(
        candidate["joint_90_feasible"]
        for cohorts in analyses["rolling_oof"].values() for candidate in cohorts.values()
    )
    gate = config["success_gate"]
    qualified = bool(
        baseline["precision"] >= float(gate["minimum_precision"])
        and baseline["recall"] >= float(gate["minimum_recall"])
        and any_oof_joint
        and False
    )
    recorded_utc = datetime.now(timezone.utc).isoformat()
    ledger = pd.DataFrame(ledger_rows(recorded_utc))
    ledger.loc[ledger.experiment_id.eq("90_90_evidence_v1"), "outcome"] = (
        "joint threshold exists" if any_oof_joint else "failed: no rolling-OOF candidate has a simultaneous 90/90 threshold"
    )
    ledger.to_csv(REPORTS / "EXPERIMENT_LEDGER.csv", index=False)

    evaluation_payload = {
        "status": "complete_90_90_feasibility_gate",
        "generated_utc": recorded_utc,
        "baseline": baseline,
        "baseline_group_uncertainty": expected["bootstrap_group_percentile_95"],
        "rolling_oof_feasibility": analyses["rolling_oof"],
        "outer_feasibility_descriptive_only": analyses["chronological_outer"],
        "selected_rolling_oof": selected_oof_feasibility,
        "selected_outer_descriptive": selected_outer_feasibility,
        "local_history_model": local_evaluation,
        "local_weather_augmentation": local_weather_evaluation,
        "local_terrain_augmentation": local_terrain_evaluation,
        "any_rolling_oof_joint_90": any_oof_joint,
        "qualified_90_90": qualified,
        "deployment_representative": False,
        "label_identifiability_support": forensic["support"],
        "dataset_v2_progress": progress,
        "blocker": "No authorized complete natural-prevalence cohort with identifiable onset labels and adequate independent positive support is available.",
        "next_experiment": "After EECU quota restoration, resume Dataset V2 at 2018_20181021_000000, complete 2018-2023 features, build observation-eligible WFIGS discovery cohorts, freeze temporal OOF model/threshold, then authorize one untouched evaluation.",
        "models_trained": False,
        "threshold_changed": False,
        "operationally_ready": False,
        "acceptance_evaluated": False,
        "south_africa_reused": False,
    }
    write_json(ARTIFACTS / "evaluation.json", evaluation_payload)
    (ARTIFACTS / "experiment_config.json").write_bytes(CONFIG.read_bytes())

    best_oof_precision = max(
        (row for row in feasibility_rows if row["evaluation"] == "rolling_oof"),
        key=lambda row: row["best_precision_at_recall_90"],
    )
    best_oof_recall = max(
        (row for row in feasibility_rows if row["evaluation"] == "rolling_oof"),
        key=lambda row: row["best_recall_at_precision_90"],
    )
    local_feasibility_rows = [row for row in feasibility_rows if row["evaluation"] == "local_temporal_oof"]
    best_local_precision = max(local_feasibility_rows, key=lambda row: row["best_precision_at_recall_90"])
    best_local_recall = max(local_feasibility_rows, key=lambda row: row["best_recall_at_precision_90"])
    baseline_markdown = f"""# Verified Baseline

Source: frozen buffered chronological outer predictions selected before outer scoring.

| Field | Value |
| --- | ---: |
| Model | combined PCA logistic |
| Threshold | {baseline['threshold']:.17g} |
| Rows / positives | {baseline['rows']} / {baseline['positives']} |
| Prevalence | {baseline['prevalence']:.4%} |
| Positive events / dependency groups | {baseline['positive_events']} / {baseline['dependency_groups']} |
| TN / FP / FN / TP | {baseline['tn']} / {baseline['fp']} / {baseline['fn']} / {baseline['tp']} |
| Precision | {baseline['precision']:.4%} |
| Recall | {baseline['recall']:.4%} |
| F1 | {baseline['f1']:.4%} |
| Average precision | {baseline['average_precision']:.6f} |

The threshold and row-level decisions reproduce exactly. The cohort is event-enriched and not deployment prevalence. `operationally_ready` and `acceptance_evaluated` remain false.
"""
    (REPORTS / "BASELINE.md").write_text(baseline_markdown, encoding="utf-8")
    threshold_markdown = f"""# Threshold Feasibility

No buffered rolling-OOF candidate contains a threshold with precision >=90% and recall >=90% simultaneously: **{any_oof_joint}**.

The strongest rolling-OOF precision subject to recall >=90% is {best_oof_precision['best_precision_at_recall_90']:.4%} at recall {best_oof_precision['recall_at_best_precision']:.4%} for `{best_oof_precision['candidate']}` ({best_oof_precision['cohort']} cohort).

The strongest rolling-OOF recall subject to precision >=90% is {best_oof_recall['best_recall_at_precision_90']:.4%} at precision {best_oof_recall['precision_at_best_recall']:.4%} for `{best_oof_recall['candidate']}` ({best_oof_recall['cohort']} cohort).

For the preselected combined model, rolling-OOF best precision at recall >=90% is {(selected_oof_feasibility['best_precision_at_recall_at_least_90'] or {}).get('precision',0):.4%}; best recall at precision >=90% is {(selected_oof_feasibility['best_recall_at_precision_at_least_90'] or {}).get('recall',0):.4%}. Its outer curve is descriptive only and cannot change the frozen candidate or threshold.

Calibration or rethresholding cannot repair this ranking failure. Full values are in `artifacts/90_90_evidence_v1/threshold_feasibility.csv`, with curves and the 90% gate in `precision_recall_feasibility.png`.

For the natural-prevalence local WFIGS model, best temporal-OOF precision at recall >=90% is {best_local_precision['best_precision_at_recall_90']:.4%}; best recall at precision >=90% is {best_local_recall['best_recall_at_precision_90']:.4%}. No local candidate has a joint interval.
"""
    (REPORTS / "THRESHOLD_FEASIBILITY.md").write_text(threshold_markdown, encoding="utf-8")
    label_markdown = f"""# Label Validity

The target is **future qualifying FIRMS vegetation-fire detection**, not verified wildfire ignition.

- Exact acquisition time and physical incident identity are unavailable in the local label index.
- Issue dates are derived backward from the future detection and allow zero-day lead.
- {forensic['support']['positive_zero_day_or_invalid_lead']} / {forensic['support']['outer_positive_events']} frozen outer positives have zero-day/invalid lead.
- {forensic['support']['positive_prior_radius2_activity_90d']} / {forensic['support']['outer_positive_events']} have prior radius-2 activity within 90 days.
- Only {forensic['support']['complete_strict_event_triplets']} complete strict triplets remain, below the preregistered {forensic['support']['minimum_required_positive_events']}-event gate.
- Detection-free controls are not confirmed non-fire opportunities because observation history is unknown.

Minimum additional evidence: incident-linked wildfire identifiers and discovery/ignition timestamps, historical observation opportunity, prospective feature availability, natural-prevalence multi-year opportunities, and adequate independent strict positives.
"""
    (REPORTS / "LABEL_VALIDITY.md").write_text(label_markdown, encoding="utf-8")
    final_markdown = f"""# Final 90/90 Results

## Status

**90/90 demonstrated: NO.** No authorized rolling-OOF candidate has a simultaneous 90% precision / 90% recall threshold, and no deployment-representative untouched evaluation cohort is currently available.

## Best valid frozen candidate

- Model: combined PCA logistic.
- Threshold: {baseline['threshold']:.17g}.
- Cohort: buffered chronological outer development; event-enriched prevalence {baseline['prevalence']:.2%}.
- Support: {baseline['positive_events']} positive cell-date events, {baseline['dependency_groups']} dependency groups.
- Confusion: TN {baseline['tn']}, FP {baseline['fp']}, FN {baseline['fn']}, TP {baseline['tp']}.
- Precision {baseline['precision']:.2%}, recall {baseline['recall']:.2%}, F1 {baseline['f1']:.2%}, AP {baseline['average_precision']:.4f}.

This event-enriched result is not deployment precision. The strongest actual-wildfire discovery model on the natural 2023 western-CONUS opportunity population is regularized logistic regression at threshold 0.001637182383424512: TN 49,115, FP 38,763, FN 31, TP 220; precision 0.5643%, recall 87.6494%, AP 0.01233 at prevalence 0.2848%. It was selected on 2021/2022 temporal OOF before 2023 scoring.

NASA POWER weather augmentation improved rolling temporal OOF AP by 21.1% over history logistic, selecting weather HGB. At its development threshold it produced precision 0.5242% and recall 90.0407% (181,947 TN, 168,124 FP, 98 FN, 886 TP). Best precision at recall >=70% was 0.8346%. No outer or acceptance evaluation was performed.

SRTM terrain improved paired weather-HGB AP by only 0.28%. Weather+terrain HGB reached 0.5379% precision at 90.04% recall and 0.8237% precision at recall >=70%; no 70/70 interval existed. No outer or acceptance evaluation was performed.

## Required constrained trade-offs

- Best rolling-OOF precision at recall >=90%: {best_oof_precision['best_precision_at_recall_90']:.2%} (recall {best_oof_precision['recall_at_best_precision']:.2%}).
- Best rolling-OOF recall at precision >=90%: {best_oof_recall['best_recall_at_precision_90']:.2%} (precision {best_oof_recall['precision_at_best_recall']:.2%}).
- Natural-prevalence local model best OOF precision at recall >=90%: {best_local_precision['best_precision_at_recall_90']:.3%}.
- Natural-prevalence local model best OOF recall at precision >=90%: {best_local_recall['best_recall_at_precision_90']:.3%}.

## Empirical blocker

The event-enriched and natural-prevalence score rankings do not contain a 90/90 operating interval. Strict onset eligibility leaves only {forensic['support']['complete_strict_event_triplets']} complete events. The local wildfire model lacks weather, fuel, terrain, lightning/human ignition, and observation-opportunity features; at high recall it produces tens of thousands of false alerts. Dataset V2 is only {progress['completed_rows']:,}/{progress['total_rows']:,} rows and extraction is stopped because EECU quota is exhausted.

## Single next experiment

Restore legitimate Earth Engine quota, verify all 340 checkpoints, resume at `2018_20181021_000000`, complete 2018-2023 Dataset V2 feature coverage unchanged, construct observation-eligible natural-prevalence WFIGS development cohorts, freeze temporal OOF model/calibration/threshold, and only then authorize one untouched deployment-relevant evaluation. The sealed 2024 labels remain untouched.

What is proven: baseline metrics and threshold infeasibility on authorized scores. What is provisional: event-enriched model comparisons. What remains blocked: identifiable incident onset, complete natural-prevalence features, and adequate independent positives.
"""
    (REPORTS / "FINAL_RESULTS.md").write_text(final_markdown, encoding="utf-8")

    report_files = [path for path in REPORTS.iterdir() if path.is_file() and path.name != "MANIFEST.json"]
    write_json(REPORTS / "MANIFEST.json", {
        "files": {path.name: {"sha256": sha256(path), "bytes": path.stat().st_size} for path in sorted(report_files)},
        "qualified_90_90": False, "operationally_ready": False, "acceptance_evaluated": False,
    })
    artifact_files = [path for path in ARTIFACTS.iterdir() if path.is_file() and path.name != "manifest.json"]
    write_json(ARTIFACTS / "manifest.json", {
        "files": {path.name: sha256(path) for path in sorted(artifact_files)},
        "models_trained": False, "threshold_changed": False,
        "operationally_ready": False, "acceptance_evaluated": False,
    })
    print(json.dumps({
        "baseline_precision": baseline["precision"], "baseline_recall": baseline["recall"],
        "any_rolling_oof_joint_90": any_oof_joint,
        "best_precision_at_recall_90": best_oof_precision["best_precision_at_recall_90"],
        "best_recall_at_precision_90": best_oof_recall["best_recall_at_precision_90"],
        "qualified_90_90": qualified, "models_trained": False,
        "acceptance_evaluated": False,
    }, indent=2))


if __name__ == "__main__":
    main()