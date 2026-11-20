"""Reproduce and compact the selected NASA POWER weather OOF evidence."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd
from sklearn.metrics import confusion_matrix, precision_score, recall_score

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "artifacts/local_weather_power_augmentation_v1"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    evaluation = json.loads((ARTIFACTS / "evaluation.json").read_text(encoding="utf-8"))
    selection = evaluation["selection"]
    selected = selection["selected_candidate"]
    scores = pd.read_csv(ARTIFACTS / "rolling_oof_scores.csv.gz", low_memory=False)
    scores["score"] = scores[f"score_{selected}"]
    json_threshold = float(selection["threshold"])
    scores["threshold"] = float(scores.score.iloc[(scores.score - json_threshold).abs().argmin()])
    scores["predicted"] = scores.score >= scores.threshold
    scores.to_csv(ARTIFACTS / "selected_rolling_oof_predictions.csv.gz", index=False, compression="gzip", float_format="%.17g")
    report = selection["candidate_reports"][selected]
    tn, fp, fn, tp = confusion_matrix(scores.label, scores.predicted, labels=[0, 1]).ravel()
    if abs(precision_score(scores.label, scores.predicted) - report["best_precision_at_recall_90"]) > 1e-15:
        raise ValueError("Selected weather precision does not reproduce")
    if abs(recall_score(scores.label, scores.predicted) - report["selected_recall"]) > 1e-15:
        raise ValueError("Selected weather recall does not reproduce")
    audit = {
        "status": "weather_oof_metrics_reproduced", "selected_candidate": selected,
        "selection_json_threshold": json_threshold, "persisted_row_threshold": float(scores.threshold.iloc[0]),
        "threshold_absolute_difference": abs(float(scores.threshold.iloc[0]) - json_threshold),
        "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp),
        "precision": report["best_precision_at_recall_90"], "recall": report["selected_recall"],
        "average_precision": report["average_precision"], "best_precision_at_recall_70": report["best_precision_at_recall_70"],
        "joint_70": report["joint_70"], "joint_90": report["joint_90"],
        "rows": len(scores), "positives": int(scores.label.sum()),
        "outer_evaluation_performed": False, "earth_engine_used": False,
        "acceptance_evaluated": False, "south_africa_reused": False,
    }
    (ARTIFACTS / "reproduction_audit.json").write_text(json.dumps(audit, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    files = [path for path in ARTIFACTS.iterdir() if path.is_file() and path.name != "manifest.json"]
    (ARTIFACTS / "manifest.json").write_text(json.dumps({"files": {path.name: sha256(path) for path in sorted(files)}, "operationally_ready": False, "acceptance_evaluated": False}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(audit, indent=2))


if __name__ == "__main__":
    main()