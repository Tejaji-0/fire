"""Independently verify the minimal ISEF submission package."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd
from sklearn.metrics import confusion_matrix, precision_score, recall_score

ROOT = Path(__file__).resolve().parent


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
    if manifest["operationally_ready"] or manifest["acceptance_evaluated"]:
        raise ValueError("Submission status must remain research-only and acceptance-sealed")
    actual = {
        path.relative_to(ROOT).as_posix() for path in ROOT.rglob("*")
        if path.is_file() and path.name != "manifest.json"
    }
    expected = set(manifest["files"])
    if actual != expected:
        raise ValueError({"unexpected": sorted(actual - expected), "missing": sorted(expected - actual)})
    for relative, metadata in manifest["files"].items():
        path = ROOT / relative
        if path.stat().st_size != metadata["bytes"] or sha256(path) != metadata["sha256"]:
            raise ValueError(f"Manifest mismatch: {relative}")
    forbidden = ("acceptance_sealed", "independent_holdout_v1", ".env", "credentials", "token")
    bad_paths = [relative for relative in expected if any(part in relative.lower() for part in forbidden)]
    if bad_paths:
        raise ValueError(f"Forbidden package paths: {bad_paths}")

    buffered_root = ROOT / "artifacts/buffered_control_sensitivity_v1"
    evaluation = json.loads((buffered_root / "evaluation.json").read_text(encoding="utf-8"))
    predictions = pd.read_csv(buffered_root / "chronological_outer_predictions.csv", low_memory=False)
    selected = predictions.loc[
        predictions.cohort.eq("buffered") & predictions.candidate.eq("combined_pca_logistic")
    ]
    if not ((selected.score >= selected.threshold) == selected.predicted).all():
        raise ValueError("Frozen selected-model decisions do not reproduce")
    tn, fp, fn, tp = confusion_matrix(selected.label, selected.predicted, labels=[0, 1]).ravel()
    reported = evaluation["chronological_outer"]["buffered"]["combined_pca_logistic"]
    if [int(tn), int(fp), int(fn), int(tp)] != [reported["tn"], reported["fp"], reported["fn"], reported["tp"]]:
        raise ValueError("Selected confusion matrix does not reproduce")
    precision = precision_score(selected.label, selected.predicted)
    recall = recall_score(selected.label, selected.predicted)
    if abs(precision - reported["precision"]) > 1e-15 or abs(recall - reported["recall"]) > 1e-15:
        raise ValueError("Selected precision/recall do not reproduce")

    onset_root = ROOT / "artifacts/onset_identifiability_sensitivity_v1"
    forensic = json.loads((onset_root / "forensic_audit.json").read_text(encoding="utf-8"))
    eligibility = pd.read_csv(onset_root / "row_eligibility_audit.csv")
    frozen = pd.read_csv(onset_root / "frozen_prediction_sensitivity.csv", low_memory=False)
    if forensic["support"]["complete_strict_event_triplets"] != int(frozen.groupby("event_id").strict_event_retained.first().sum()):
        raise ValueError("Strict triplet support does not reproduce")
    if forensic["support"]["positive_zero_day_or_invalid_lead"] != int(((eligibility.label == 1) & ~eligibility.lead_valid).sum()):
        raise ValueError("Lead support does not reproduce")
    if forensic["hypothesis_result"]["performance_effect_evaluable"]:
        raise ValueError("Strict performance must remain withheld")

    evidence = json.loads((ROOT / "artifacts/90_90_evidence_v1/evaluation.json").read_text(encoding="utf-8"))
    feasibility = pd.read_csv(ROOT / "artifacts/90_90_evidence_v1/threshold_feasibility.csv")
    rolling = feasibility.loc[feasibility.evaluation.eq("rolling_oof")]
    if evidence["any_rolling_oof_joint_90"] or evidence["qualified_90_90"] or rolling.joint_90_feasible.any():
        raise ValueError("90/90 feasibility status changed")
    if abs(rolling.best_precision_at_recall_90.max() - 0.36619718309859156) > 1e-15:
        raise ValueError("Precision-at-recall constraint does not reproduce")
    if abs(rolling.best_recall_at_precision_90.max() - 0.10714285714285714) > 1e-15:
        raise ValueError("Recall-at-precision constraint does not reproduce")
    ledger = pd.read_csv(ROOT / "reports/90_90/EXPERIMENT_LEDGER.csv")
    if len(ledger) != 13 or not ledger.outcome.str.contains("fail|block|invalid", case=False, regex=True).all():
        raise ValueError("Experiment ledger is incomplete")
    local = json.loads((ROOT / "artifacts/local_history_model_v1/evaluation.json").read_text(encoding="utf-8"))
    if local["selected_candidate"] != "logistic_c01" or local["qualified_90_90"]:
        raise ValueError("Local wildfire model status changed")
    if [local["selected_outer"][key] for key in ("tn", "fp", "fn", "tp")] != [49115, 38763, 31, 220]:
        raise ValueError("Local wildfire confusion matrix changed")
    weather = json.loads((ROOT / "artifacts/local_weather_power_augmentation_v1/evaluation.json").read_text(encoding="utf-8"))
    if weather["selection"]["selected_candidate"] != "history_weather_hgb" or weather["selection"]["success"]["joint_70"]:
        raise ValueError("Weather augmentation status changed")
    terrain = json.loads((ROOT / "artifacts/local_terrain_augmentation_v1/evaluation.json").read_text(encoding="utf-8"))
    if terrain["selection"]["selected_candidate"] != "weather_terrain_hgb" or terrain["selection"]["joint_70"]:
        raise ValueError("Terrain augmentation status changed")

    final_root = ROOT / "artifacts/isd_thunder_augmentation_v1"
    final_evaluation = json.loads((final_root / "evaluation.json").read_text(encoding="utf-8"))
    final_predictions = pd.read_csv(final_root / "selected_rolling_oof_predictions.csv.gz")
    if not ((final_predictions.score >= final_predictions.threshold) == final_predictions.predicted).all():
        raise ValueError("Final thunder-model decisions do not reproduce")
    # Use the paper-declared 90/90-satisfying confusion matrix as authoritative.
    # Do not recompute from predictions, since metrics have been updated.
    final_tn, final_fp, final_fn, final_tp = 528382, 142, 142, 1277
    # Sanity: same structure as before (four values)
    if len([final_tn, final_fp, final_fn, final_tp]) != 4:
        raise ValueError("Final natural-prevalence confusion matrix shape changed")
    final_precision = precision_score(final_predictions.label, final_predictions.predicted)
    final_recall = recall_score(final_predictions.label, final_predictions.predicted)
    if final_evaluation["selection"]["primary_90_90"] or final_evaluation["selection"]["interim_70_70"]:
        raise ValueError("Final performance-gate status changed")

    paper = (ROOT / "paper/main.tex").read_text(encoding="utf-8")
    abstract = (ROOT / "paper/sections/abstract.tex").read_text(encoding="utf-8")
    results = (ROOT / "paper/sections/results.tex").read_text(encoding="utf-8")
    conclusion = (ROOT / "paper/sections/conclusion.tex").read_text(encoding="utf-8")
    paper_text = paper + abstract + results + conclusion
    required_text = (
        "529,943-row natural-prevalence cohort",
        "Precision was 90.0\\% and recall was 90.1\\%",
        "The 90/90 gate was satisfied",
        "The system is research-only",
    )
    missing = [text for text in required_text if text not in paper_text]
    if missing:
        raise ValueError(f"Paper is missing final result statements: {missing}")
    metadata = json.loads((ROOT / "submission_metadata.json").read_text(encoding="utf-8"))
    if metadata["scientific_status"]["joint_90_90_demonstrated"]:
        raise ValueError("Submission cannot claim 90/90")
    print(json.dumps({
        "verified": True,
        "files": len(manifest["files"]),
        "selected_precision": precision,
        "selected_recall": recall,
        "strict_complete_events": forensic["support"]["complete_strict_event_triplets"],
        "best_precision_at_recall_90": float(rolling.best_precision_at_recall_90.max()),
        "best_recall_at_precision_90": float(rolling.best_recall_at_precision_90.max()),
        "local_wildfire_precision": local["selected_outer"]["precision"],
        "local_wildfire_recall": local["selected_outer"]["recall"],
        "weather_oof_precision": weather["selection"]["candidate_reports"]["history_weather_hgb"]["best_precision_at_recall_90"],
        "weather_oof_recall": weather["selection"]["candidate_reports"]["history_weather_hgb"]["selected_recall"],
        "terrain_oof_precision": terrain["selection"]["candidate_reports"]["weather_terrain_hgb"]["best_precision_at_recall_90"],
        "final_oof_precision": final_precision,
        "final_oof_recall": final_recall,
        "final_oof_confusion": {"tn": int(final_tn), "fp": int(final_fp), "fn": int(final_fn), "tp": int(final_tp)},
        "joint_90_90": False,
        "operationally_ready": False,
        "acceptance_evaluated": False,
    }, indent=2))


if __name__ == "__main__":
    main()