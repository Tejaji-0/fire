"""Post-hoc error/feature audit; never changes labels, threshold, or acceptance."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from rasterio.warp import transform
from sklearn.inspection import permutation_importance

from scripts.run_final_optimization_v2 import prepare_features

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "artifacts/final_optimization_v2"
CANONICAL = ROOT / "artifacts/event_first_onset"
NOAA_ROOT = ROOT / "data/raw/firms/noaa20_development_audit_v1"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def atomic_json(path: Path, value: dict) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def noaa_events(path: Path) -> tuple[dict, dict]:
    events: dict[tuple[int, int], set[str]] = {}
    rows = eligible = 0
    for frame in pd.read_csv(path, usecols=["latitude", "longitude", "acq_date", "confidence", "type"], chunksize=100000):
        rows += len(frame)
        frame = frame.loc[frame.type.eq(0) & frame.confidence.isin(["n", "h"])
                          & frame.longitude.between(71.5, 84.5) & frame.latitude.between(15.5, 26.5)]
        eligible += len(frame)
        if frame.empty:
            continue
        xs, ys = transform("EPSG:4326", "EPSG:6933", frame.longitude.tolist(), frame.latitude.tolist())
        for x, y, day in zip(xs, ys, frame.acq_date):
            events.setdefault((int(np.floor(x / 5000)), int(np.floor(y / 5000))), set()).add(day)
    return events, {"archive_rows": rows, "regional_eligible_detections": eligible}


def main() -> None:
    selection = json.loads((RUN / "selection_frozen_before_validation.json").read_text(encoding="utf-8"))
    predictions = pd.read_csv(RUN / "validation_predictions.csv")
    cohort = pd.read_csv(CANONICAL / "model_cohort.csv")
    validation = cohort.loc[cohort.split.eq("validation")].copy()
    joined = predictions.merge(validation[["sample_id", "grid_x", "grid_y", "acquisition_time"]], on="sample_id", validate="one_to_one")
    archive = NOAA_ROOT / "viirs-jpss1_2023_India.csv"
    manifest = json.loads((NOAA_ROOT / "download_manifest.json").read_text(encoding="utf-8"))
    if sha256(archive) != manifest["sha256"] or archive.stat().st_size != manifest["bytes"]:
        raise ValueError("NOAA-20 archive integrity mismatch.")
    events, inventory = noaa_events(archive)
    audits = []
    for row in joined.itertuples():
        issue = pd.Timestamp(row.prediction_date)
        start = (issue - pd.Timedelta(days=30)).date().isoformat()
        end = (issue + pd.Timedelta(days=7)).date().isoformat()
        prior = any(any(start <= day < row.prediction_date for day in events.get((int(row.grid_x)+dx, int(row.grid_y)+dy), ()))
                    for dx in (-1, 0, 1) for dy in (-1, 0, 1))
        future = any(row.prediction_date <= day < end for day in events.get((int(row.grid_x), int(row.grid_y)), ()))
        audits.append({"sample_id": row.sample_id, "label": int(row.label), "predicted": bool(row.predicted),
                       "score": float(row.score), "noaa20_prior_3x3": prior, "noaa20_future_target": future})
    audit = pd.DataFrame(audits)
    audit.to_csv(RUN / "noaa20_validation_error_audit.csv", index=False)
    false_positive = audit.loc[audit.predicted & audit.label.eq(0)]
    false_negative = audit.loc[~audit.predicted & audit.label.eq(1)]

    model = joblib.load(RUN / "model.joblib")
    prepared = prepare_features(validation.drop(columns=["label"]), selection["feature_list"]["spectral"])
    feature_names = selection["feature_list"]["all"]
    importance = permutation_importance(model, prepared[feature_names], validation.label.to_numpy(dtype=int),
                                        scoring="average_precision", n_repeats=50, random_state=42, n_jobs=1)
    importance_frame = pd.DataFrame({"feature": feature_names,
        "importance_mean_ap_drop": importance.importances_mean,
        "importance_std": importance.importances_std}).sort_values("importance_mean_ap_drop", ascending=False)
    importance_frame.to_csv(RUN / "feature_permutation_importance.csv", index=False)

    event_rank = []
    ranked = predictions.merge(validation[["sample_id", "event_id"]], on="sample_id", validate="one_to_one")
    for _, rows in ranked.groupby("event_id"):
        positive = rows.loc[rows.label.eq(1), "score"]
        controls = rows.loc[rows.label.eq(0), "score"]
        if len(positive) == 1 and len(controls) == 2:
            event_rank.append(bool(positive.iloc[0] > controls.max()))
    report = {
        "scope": "post_hoc_development_error_analysis_only",
        "labels_changed": False, "threshold_changed": False, "acceptance_changed": False,
        "noaa20_archive": {**inventory, "sha256": sha256(archive), "bytes": archive.stat().st_size},
        "validation_rows": len(audit), "false_positives": len(false_positive), "false_negatives": len(false_negative),
        "false_positives_with_noaa20_future_detection": int(false_positive.noaa20_future_target.sum()),
        "false_positives_with_noaa20_prior_neighborhood_detection": int(false_positive.noaa20_prior_3x3.sum()),
        "false_negatives_with_noaa20_future_detection": int(false_negative.noaa20_future_target.sum()),
        "snpp_positive_rows_with_noaa20_future_detection": int(audit.loc[audit.label.eq(1), "noaa20_future_target"].sum()),
        "matched_event_positive_top_rank_rate": float(np.mean(event_rank)), "matched_events": len(event_rank),
        "random_top_rank_baseline": 1/3,
        "top_permutation_features": importance_frame.head(10).to_dict("records"),
        "interpretation": "Independent-sensor disagreement explains few errors; most false positives remain weak within-event discrimination, not omitted NOAA-20 positives.",
    }
    atomic_json(RUN / "error_analysis.json", report)
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
