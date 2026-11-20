"""Build final acceptance deliverables from frozen, verified experiment artifacts."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import precision_recall_curve

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "artifacts/final_optimization_v2"
CANONICAL = ROOT / "artifacts/event_first_onset"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def best_at_precision(labels: np.ndarray, scores: np.ndarray, target: float) -> dict | None:
    precision, recall, thresholds = precision_recall_curve(labels, scores)
    indices = np.flatnonzero(precision[:-1] >= target)
    if not len(indices):
        return None
    index = max(indices, key=lambda value: (recall[value], precision[value], thresholds[value]))
    predicted = scores >= thresholds[index]
    return {"threshold": float(thresholds[index]), "precision": float(precision[index]),
            "recall": float(recall[index]), "tp": int((predicted & (labels == 1)).sum()),
            "fp": int((predicted & (labels == 0)).sum()), "fn": int((~predicted & (labels == 1)).sum())}


def atomic_json(path: Path, value: dict) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def main() -> None:
    selection = json.loads((RUN / "selection_frozen_before_validation.json").read_text(encoding="utf-8"))
    validation = json.loads((RUN / "validation_metrics.json").read_text(encoding="utf-8"))
    bootstrap = json.loads((RUN / "validation_bootstrap.json").read_text(encoding="utf-8"))
    calibration = json.loads((RUN / "calibration_diagnostics.json").read_text(encoding="utf-8"))
    baseline = json.loads((RUN / "baseline_reproduction.json").read_text(encoding="utf-8"))
    verification = json.loads((RUN / "verification.json").read_text(encoding="utf-8"))
    predictions = pd.read_csv(RUN / "validation_predictions.csv")
    labels = predictions.label.to_numpy(dtype=int)
    scores = predictions.score.to_numpy(dtype=float)
    p90 = best_at_precision(labels, scores, .90)
    p80 = best_at_precision(labels, scores, .80)
    model_path = RUN / "model.joblib"
    cohort = pd.read_csv(CANONICAL / "model_cohort.csv", usecols=["split", "split_group", "scene_id", "label"])
    split_groups = int(cohort.loc[cohort.split.eq("validation"), "split_group"].nunique())
    scenes = int(cohort.loc[cohort.split.eq("validation"), "scene_id"].nunique())
    candidate_rows = []
    for candidate in selection["candidate_oof_metrics"]:
        candidate_rows.append({"candidate": candidate["name"],
            "average_precision": candidate["metrics"]["average_precision"],
            "roc_auc": candidate["metrics"]["roc_auc"],
            "brier_score": candidate["metrics"]["brier_score"],
            "joint_90_90": candidate["assessment"]["joint90"],
            "joint_80_80": candidate["assessment"]["joint80"],
            "best_recall_at_precision_90": candidate["assessment"]["best_recall_at_precision90"],
            "best_precision_at_recall_90": candidate["assessment"]["best_precision_at_recall90"]})
    metrics = {
        "experiment_id": "final_optimization_v2",
        "acceptance_status": "NOT_ACCEPTED",
        "achieved_90_90": False,
        "achieved_80_80": False,
        "selected_candidate": selection["selected_candidate"],
        "threshold": selection["threshold"],
        "evaluation": {
            "split": "reused_event_matched_validation_2023",
            "independent_test": False,
            "independent_acceptance": False,
            "rows": validation["rows"], "positive_support": validation["positives"],
            "proxy_groups": split_groups, "scenes": scenes,
            "precision": validation["precision"], "recall": validation["recall"],
            "accuracy": validation["accuracy"], "f1": validation["f1"],
            "average_precision": validation["average_precision"], "roc_auc": validation["roc_auc"],
            "brier_score": validation["brier_score"],
            "confusion_matrix": {"tn": validation["tn"], "fp": validation["fp"],
                                 "fn": validation["fn"], "tp": validation["tp"]},
            "bootstrap_group_percentile_95": bootstrap,
            "best_validation_point_at_precision_90": p90,
            "best_validation_point_at_precision_80": p80,
        },
        "test_policy": {"canonical_2024_test_already_inspected": True,
                        "new_candidate_scored_on_test": False,
                        "reason": "No candidate met the development gate; repeated test tuning prohibited."},
        "checkpoint": {"path": "artifacts/final_optimization_v2/model.joblib",
                       "sha256": sha256(model_path), "trusted_local_joblib_only": True},
        "preprocessing_and_provenance": "artifacts/final_optimization_v2/selection_frozen_before_validation.json",
        "verification": verification,
        "calibration_training_oof_only": calibration,
        "baseline_reproduction": baseline,
        "v1_invalidated": "image_age_days missingness encoded case/control role",
        "candidate_training_oof": candidate_rows,
    }
    atomic_json(ROOT / "FINAL_METRICS.json", metrics)
    flat = {"experiment_id": metrics["experiment_id"], "acceptance_status": metrics["acceptance_status"],
            "achieved_90_90": False, "achieved_80_80": False,
            "selected_candidate": metrics["selected_candidate"], "threshold": metrics["threshold"],
            "evaluation_split": metrics["evaluation"]["split"], "independent_test": False,
            "independent_acceptance": False, "rows": validation["rows"],
            "positive_support": validation["positives"], "proxy_groups": split_groups, "scenes": scenes,
            "precision": validation["precision"], "recall": validation["recall"],
            "accuracy": validation["accuracy"], "f1": validation["f1"],
            "average_precision": validation["average_precision"], "roc_auc": validation["roc_auc"],
            "brier_score": validation["brier_score"], "tn": validation["tn"], "fp": validation["fp"],
            "fn": validation["fn"], "tp": validation["tp"], "checkpoint_sha256": sha256(model_path),
            "new_candidate_test_scored": False}
    pd.DataFrame([flat]).to_csv(ROOT / "FINAL_METRICS.csv", index=False)
    table = "\n".join(f"| {row['candidate']} | {row['average_precision']:.4f} | {row['roc_auc']:.4f} | {row['best_precision_at_recall_90']:.4f} | {row['best_recall_at_precision_90']:.4f} |" for row in candidate_rows)
    report = f"""# FINAL RESULTS — Event-First EMIT Onset Optimization

## Acceptance decision

**90/90 achieved: NO. Acceptance status: NOT ACCEPTED.**

The strongest leakage-corrected candidate was `{selection['selected_candidate']}`. At its threshold frozen from grouped training OOF predictions, reused development validation produced precision **{validation['precision']:.4f}**, recall **{validation['recall']:.4f}**, accuracy **{validation['accuracy']:.4f}**, and F1 **{validation['f1']:.4f}**. Confusion matrix: TN {validation['tn']}, FP {validation['fp']}, FN {validation['fn']}, TP {validation['tp']} with {validation['positives']} positives.

This is **development evidence**, not an independent test. The canonical 2024 test was already inspected before this optimization and was not scored for any new candidate.

## Baseline reproduction

The existing sealed test predictions were reproduced without changing thresholds. Weather-only remains the AP champion (AP {baseline['models']['weather_only']['average_precision']:.4f}; precision {baseline['models']['weather_only']['precision']:.4f}; recall {baseline['models']['weather_only']['recall']:.4f}; TN {baseline['models']['weather_only']['tn']}, FP {baseline['models']['weather_only']['fp']}, FN {baseline['models']['weather_only']['fn']}, TP {baseline['models']['weather_only']['tp']}). Combined remains the recall champion (precision {baseline['models']['combined']['precision']:.4f}; recall {baseline['models']['combined']['recall']:.4f}; TN {baseline['models']['combined']['tn']}, FP {baseline['models']['combined']['fp']}, FN {baseline['models']['combined']['fn']}, TP {baseline['models']['combined']['tp']}). The removed historical experiment had no surviving checkpoint after the requested cleanup and was not treated as a reproducible baseline.

## Critical leakage finding

Optimization v1 was invalidated. The source `image_age_days` field was populated for every positive and missing for every control, so an imputation missingness indicator encoded case/control role. V2 recomputed image age uniformly from issue and acquisition timestamps, preserved all candidates/splits/seeds, and produced the non-perfect results reported here.

## Training-only grouped comparison

| Candidate | OOF AP | OOF ROC AUC | Best precision at recall ≥0.90 | Best recall at precision ≥0.90 |
|---|---:|---:|---:|---:|
{table}

No candidate reached joint 90/90 or joint 80/80 in grouped training OOF predictions. On reused validation there was **no threshold at precision ≥0.90 or ≥0.80**. The selected validation operating point had TP {validation['tp']}, FP {validation['fp']}, FN {validation['fn']}, TN {validation['tn']}.

## Error analysis and robustness

The validation sample contains {split_groups} proxy split groups and {scenes} scenes; these are not certified independent incidents. At the frozen high-recall threshold, {validation['fp']} of 60 controls were false positives and {validation['fn']} of 30 positives were missed. Approximate split-group bootstrap 95% intervals were precision {bootstrap['precision']['percentile_95']}, recall {bootstrap['recall']['percentile_95']}, and F1 {bootstrap['f1']['percentile_95']}. The matched-event positive was top-ranked over both controls in only 36.7% of validation events, close to the 33.3% random baseline, indicating weak local discrimination.

## Calibration

Training-OOF cross-fitted sigmoid calibration improved Brier score from {calibration['methods']['raw']['brier_score']:.4f} to {calibration['methods']['sigmoid']['brier_score']:.4f}; isotonic produced {calibration['methods']['isotonic']['brier_score']:.4f}. Calibration did not alter candidate selection, threshold, or acceptance and cannot repair weak discrimination.

## Reproducible commands

```text
python -m scripts.run_final_optimization_v2
python -m scripts.run_final_optimization_v2 --verify-only
python -m scripts.build_final_results
python -m unittest discover -s tests -p test_*.py -v
```

Selected checkpoint: `artifacts/final_optimization_v2/model.joblib`

SHA-256: `{sha256(model_path)}`
Frozen preprocessing/features/provenance: `artifacts/final_optimization_v2/selection_frozen_before_validation.json`

## Remaining scientific limitations

- The evaluation is reused, event-enriched development data, not untouched acceptance.
- Only 30 positive development rows and 15 proxy groups are available.
- The untouched-acceptance requirement cannot be met from the current inspected test artifacts.
- Labels include agricultural/prescribed vegetation fires and are not confirmed ignition incidents.
- Observation opportunity and issue-time product availability remain uncertified.
- Local matched-event ranking is near chance; a new architecture alone is unlikely to reach 90/90.
- The next high-value step is a preregistered, observation-aware cohort with many more independent positive events and a new time/region held out before model development.
"""
    temporary = ROOT / "FINAL_RESULTS.md.tmp"
    temporary.write_text(report, encoding="utf-8")
    temporary.replace(ROOT / "FINAL_RESULTS.md")
    print(json.dumps({"acceptance": False, "precision": validation["precision"],
                      "recall": validation["recall"], "checkpoint_sha256": sha256(model_path)}, indent=2))


if __name__ == "__main__":
    main()
