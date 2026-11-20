"""Reproduce and compact the local wildfire-history model evidence."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd
from sklearn.metrics import confusion_matrix, precision_score, recall_score

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "artifacts/local_history_model_v1"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    evaluation = json.loads((ARTIFACTS / "evaluation.json").read_text(encoding="utf-8"))
    selected = evaluation["selected_candidate"]
    oof = pd.read_csv(ARTIFACTS / "temporal_oof_predictions.csv", low_memory=False)
    outer = pd.read_csv(ARTIFACTS / "outer_2023_predictions.csv", low_memory=False)
    selected_oof = oof.loc[oof.candidate.eq(selected)].copy()
    selected_outer = outer.loc[outer.candidate.eq(selected)].copy()
    if not ((selected_oof.score >= selected_oof.threshold) == selected_oof.predicted).all():
        raise ValueError("Selected OOF decisions do not reproduce")
    if not ((selected_outer.score >= selected_outer.threshold) == selected_outer.predicted).all():
        raise ValueError("Selected outer decisions do not reproduce")
    reported = evaluation["selected_outer"]
    tn, fp, fn, tp = confusion_matrix(selected_outer.label, selected_outer.predicted, labels=[0, 1]).ravel()
    if [int(tn), int(fp), int(fn), int(tp)] != [reported["tn"], reported["fp"], reported["fn"], reported["tp"]]:
        raise ValueError("Outer confusion matrix mismatch")
    if abs(precision_score(selected_outer.label, selected_outer.predicted) - reported["precision"]) > 1e-15:
        raise ValueError("Outer precision mismatch")
    if abs(recall_score(selected_outer.label, selected_outer.predicted) - reported["recall"]) > 1e-15:
        raise ValueError("Outer recall mismatch")
    selected_oof.to_csv(ARTIFACTS / "selected_temporal_oof_predictions.csv.gz", index=False, compression="gzip", float_format="%.17g")
    selected_outer.to_csv(ARTIFACTS / "selected_outer_2023_predictions.csv.gz", index=False, compression="gzip", float_format="%.17g")
    comparison = pd.read_csv(ARTIFACTS / "model_comparison.csv")
    comparison[["candidate", "threshold", "tn", "fp", "fn", "tp", "precision", "recall", "f1", "average_precision", "prevalence"]].to_csv(ARTIFACTS / "confusion_matrices.csv", index=False, float_format="%.17g")
    audit = {
        "status": "local_history_metrics_reproduced",
        "selected_candidate": selected,
        "selected_threshold": reported["threshold"],
        "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp),
        "precision": reported["precision"], "recall": reported["recall"],
        "oof_rows": len(selected_oof), "outer_rows": len(selected_outer),
        "models_trained": True, "earth_engine_used": False,
        "acceptance_evaluated": False, "south_africa_reused": False,
    }
    (ARTIFACTS / "reproduction_audit.json").write_text(json.dumps(audit, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    files = [path for path in ARTIFACTS.iterdir() if path.is_file() and path.name != "manifest.json"]
    (ARTIFACTS / "manifest.json").write_text(json.dumps({
        "files": {path.name: sha256(path) for path in sorted(files)},
        "operationally_ready": False, "acceptance_evaluated": False,
    }, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(audit, indent=2))


if __name__ == "__main__":
    main()