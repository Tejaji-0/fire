"""Reproduce the frozen buffered-control sensitivity metrics without training."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd
from sklearn.metrics import accuracy_score, average_precision_score, brier_score_loss, confusion_matrix, f1_score, precision_score, recall_score, roc_auc_score

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "artifacts/buffered_control_sensitivity_v1"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    report = json.loads((OUTPUT / "evaluation.json").read_text(encoding="utf-8"))
    predictions = pd.read_csv(OUTPUT / "chronological_outer_predictions.csv", low_memory=False)
    rows = []
    maximum_difference = 0.0
    for (cohort, candidate), group in predictions.groupby(["cohort", "candidate"], sort=True):
        expected = report["chronological_outer"][cohort][candidate]
        predicted = group.predicted.astype(bool)
        tn, fp, fn, tp = confusion_matrix(group.label, predicted, labels=[0, 1]).ravel()
        reproduced = {
            "precision": precision_score(group.label, predicted, zero_division=0),
            "recall": recall_score(group.label, predicted, zero_division=0),
            "f1": f1_score(group.label, predicted, zero_division=0),
            "accuracy": accuracy_score(group.label, predicted),
            "average_precision": average_precision_score(group.label, group.score),
            "roc_auc": roc_auc_score(group.label, group.score),
            "brier_score": brier_score_loss(group.label, group.score),
        }
        maximum_difference = max(maximum_difference, *(abs(float(reproduced[name]) - float(expected[name])) for name in reproduced))
        if [int(tn), int(fp), int(fn), int(tp)] != [expected["tn"], expected["fp"], expected["fn"], expected["tp"]]:
            raise ValueError(f"Confusion matrix mismatch for {cohort}/{candidate}")
        if not ((group.score >= group.threshold) == predicted).all():
            raise ValueError(f"Threshold decisions do not reproduce for {cohort}/{candidate}")
        rows.append({
            "cohort": cohort, "candidate": candidate, "threshold": group.threshold.iloc[0],
            "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp), **reproduced,
        })
    pd.DataFrame(rows).to_csv(OUTPUT / "confusion_matrices.csv", index=False, float_format="%.17g")
    audit = {
        "status": "frozen_outer_metrics_reproduced",
        "cases": len(rows),
        "maximum_metric_absolute_difference": maximum_difference,
        "all_threshold_decisions_reproduce": True,
        "any_joint_90": any(row["precision"] >= 0.90 and row["recall"] >= 0.90 for row in rows),
        "models_trained": False,
        "acceptance_evaluated": False,
    }
    (OUTPUT / "reproduction_audit.json").write_text(json.dumps(audit, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    hashes = {
        path.name: sha256_file(path) for path in sorted(OUTPUT.iterdir())
        if path.is_file() and path.name != "manifest.json"
    }
    (OUTPUT / "manifest.json").write_text(json.dumps({"files": hashes, "operationally_ready": False, "acceptance_evaluated": False}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(audit, indent=2))


if __name__ == "__main__":
    main()