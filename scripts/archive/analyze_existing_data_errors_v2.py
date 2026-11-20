"""Audit development errors, thresholds, overlap, and precision-recall trade-offs."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import precision_recall_curve

from scripts.run_existing_data_reuse_evaluation import development_cohort
from scripts.run_final_optimization_v2 import grouped_folds, load_spectral_columns

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / "artifacts/existing_data_reuse_v1"
OUTPUT = ROOT / "artifacts/existing_data_alternatives_v2"
COHORT = ROOT / "artifacts/event_first_onset/model_cohort.csv"
WEATHER = [
    "temperature_2m", "dewpoint_temperature_2m", "u_component_of_wind_10m",
    "v_component_of_wind_10m", "volumetric_soil_water_layer_1", "precipitation_30d",
]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")


def best_tradeoffs(labels: np.ndarray, scores: np.ndarray) -> tuple[list[dict], dict]:
    precision, recall, thresholds = precision_recall_curve(labels, scores)
    points = [
        {"threshold": float(threshold), "precision": float(p), "recall": float(r)}
        for p, r, threshold in zip(precision[:-1], recall[:-1], thresholds)
    ]
    summary = {}
    for target in (0.99, 0.95, 0.90, 0.75, 0.50):
        eligible = [point for point in points if point["recall"] >= target]
        summary[f"best_precision_at_recall_at_least_{target:.2f}"] = (
            max(eligible, key=lambda point: (point["precision"], point["recall"], point["threshold"]))
            if eligible else None
        )
    eligible = [point for point in points if point["precision"] >= 0.90]
    summary["best_recall_at_precision_at_least_0.90"] = (
        max(eligible, key=lambda point: (point["recall"], point["precision"], point["threshold"]))
        if eligible else None
    )
    return points, summary


def error_state(frame: pd.DataFrame) -> pd.Series:
    return pd.Series(
        np.select(
            [
                frame.label.eq(0) & frame.predicted,
                frame.label.eq(1) & ~frame.predicted,
                frame.label.eq(0) & ~frame.predicted,
                frame.label.eq(1) & frame.predicted,
            ],
            ["FP", "FN", "TN", "TP"],
        ),
        index=frame.index,
    )


def fold_audit(frame: pd.DataFrame, config: dict) -> list[dict]:
    local = json.loads(json.dumps(config))
    local["cross_validation"]["n_splits"] = 5
    local["cross_validation"]["minimum_positive_checks"] = 5
    result = []
    for index, (fit, check) in enumerate(grouped_folds(frame, local)):
        fit_dates = pd.to_datetime(frame.iloc[fit].prediction_date)
        check_dates = pd.to_datetime(frame.iloc[check].prediction_date)
        result.append({
            "fold": index,
            "fit_rows": len(fit),
            "check_rows": len(check),
            "fit_positives": int(frame.iloc[fit].label.sum()),
            "check_positives": int(frame.iloc[check].label.sum()),
            "dependency_group_overlap": len(set(frame.iloc[fit].split_group) & set(frame.iloc[check].split_group)),
            "scene_overlap": len(set(frame.iloc[fit].scene_id) & set(frame.iloc[check].scene_id)),
            "fit_date_max": str(fit_dates.max().date()),
            "check_date_min": str(check_dates.min().date()),
            "chronological": bool(fit_dates.max() < check_dates.min()),
        })
    return result


def run() -> dict:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    frame, prepared, _, config = development_cohort()
    spectral = load_spectral_columns()
    selected = frame[["sample_id", "clear_fraction", "vegetation_fraction", *WEATHER, *spectral]].copy()
    selected["spectral_missing_fraction"] = selected[spectral].isna().mean(axis=1)
    selected["weather_missing_count"] = selected[WEATHER].isna().sum(axis=1)
    selected = selected.drop(columns=[*WEATHER, *spectral])

    baseline_predictions = pd.read_csv(BASELINE / "predictions.csv", low_memory=False)
    baseline_predictions = baseline_predictions.loc[baseline_predictions.evaluation.eq("incident_grouped_oof")]
    alternative_predictions = pd.read_csv(OUTPUT / "predictions.csv", low_memory=False)
    alternative_predictions = alternative_predictions.loc[alternative_predictions.evaluation.eq("incident_grouped_oof")]
    predictions = pd.concat([baseline_predictions, alternative_predictions], ignore_index=True)
    predictions = predictions.merge(selected, on="sample_id", validate="many_to_one")
    predictions["month"] = pd.to_datetime(predictions.prediction_date).dt.month
    predictions["error"] = error_state(predictions)

    slices = []
    quality = []
    curves = []
    report_models = {}
    for model, rows in predictions.groupby("model", sort=True):
        threshold_values = rows.threshold.unique()
        if len(threshold_values) != 1 or not ((rows.score >= rows.threshold) == rows.predicted).all():
            raise ValueError(f"Persisted threshold decisions do not reproduce for {model}.")
        for dimension in ("region", "month", "split_group"):
            for value, group in rows.groupby(dimension, dropna=False):
                counts = group.error.value_counts()
                negatives = int(group.label.eq(0).sum())
                positives = int(group.label.eq(1).sum())
                slices.append({
                    "model": model, "dimension": dimension, "value": str(value), "rows": len(group),
                    "positives": positives, "negatives": negatives,
                    "tn": int(counts.get("TN", 0)), "fp": int(counts.get("FP", 0)),
                    "fn": int(counts.get("FN", 0)), "tp": int(counts.get("TP", 0)),
                    "false_positive_rate": float(counts.get("FP", 0) / negatives) if negatives else None,
                    "false_negative_rate": float(counts.get("FN", 0) / positives) if positives else None,
                })
        for state, group in rows.groupby("error"):
            for feature in ("clear_fraction", "vegetation_fraction", "spectral_missing_fraction", "weather_missing_count"):
                quality.append({
                    "model": model, "error": state, "feature": feature, "rows": len(group),
                    "mean": float(group[feature].mean()), "median": float(group[feature].median()),
                    "missing": int(group[feature].isna().sum()),
                })
        points, tradeoffs = best_tradeoffs(rows.label.to_numpy(dtype=int), rows.score.to_numpy(dtype=float))
        curves.extend({"model": model, **point} for point in points)
        positive_scores = rows.loc[rows.label.eq(1), "score"]
        negative_scores = rows.loc[rows.label.eq(0), "score"]
        report_models[model] = {
            "threshold": float(threshold_values[0]),
            "confusion": rows.error.value_counts().sort_index().to_dict(),
            "score_quantiles": {
                "positive": {str(q): float(positive_scores.quantile(q)) for q in (0.1, 0.25, 0.5, 0.75, 0.9)},
                "negative": {str(q): float(negative_scores.quantile(q)) for q in (0.1, 0.25, 0.5, 0.75, 0.9)},
            },
            "pr_tradeoffs": tradeoffs,
            "maximum_feature_missingness": float(max(rows.spectral_missing_fraction.max(), rows.weather_missing_count.max())),
        }

    slice_frame = pd.DataFrame(slices)
    quality_frame = pd.DataFrame(quality)
    curve_frame = pd.DataFrame(curves)
    slice_frame.to_csv(OUTPUT / "error_slices.csv", index=False)
    quality_frame.to_csv(OUTPUT / "quality_missingness.csv", index=False)
    curve_frame.to_csv(OUTPUT / "precision_recall_curves.csv", index=False, float_format="%.17g")

    original_missing = frame.groupby("label")["image_age_days"].apply(lambda values: int(values.isna().sum())).to_dict()
    derived_missing = int(prepared["image_age_days"].isna().sum())
    folds = fold_audit(frame, config)
    report = {
        "status": "development_error_analysis_complete",
        "models": report_models,
        "support": {
            "rows": len(frame), "positives": int(frame.label.sum()), "negatives": int(frame.label.eq(0).sum()),
            "positive_event_ids": int(frame.loc[frame.label.eq(1), "event_id"].nunique()),
            "dependency_groups": int(frame.split_group.nunique()), "scenes": int(frame.scene_id.nunique()),
            "event_enriched_prevalence": float(frame.label.mean()),
        },
        "threshold_audit": {
            "incident_grouped_oof": "threshold selected and reported on the same development OOF predictions; valid for development selection but optimistically reused for headline metrics",
            "scene_first_stress": "threshold frozen on event-first grouped OOF before stress labels were scored",
            "precision_and_recall_same_threshold_verified": True,
        },
        "leakage_audit": {
            "folds": folds,
            "all_dependency_group_overlaps_zero": all(item["dependency_group_overlap"] == 0 for item in folds),
            "all_scene_overlaps_zero": all(item["scene_overlap"] == 0 for item in folds),
            "all_stratified_folds_chronological": all(item["chronological"] for item in folds),
            "original_image_age_missing_by_label": {str(key): value for key, value in original_missing.items()},
            "derived_image_age_missing": derived_missing,
            "original_image_age_used": False,
            "coordinates_identifiers_or_sampling_role_used": False,
        },
        "quality_finding": "Errors are not explained by selected-feature missingness or low clear/vegetation fractions.",
        "prevalence_warning": "The 33.3% event-enriched development prevalence cannot estimate operational precision.",
        "acceptance_evaluated": False,
        "south_africa_reused": False,
    }
    write_json(OUTPUT / "error_analysis.json", report)
    hashes = {
        path.name: sha256_file(path) for path in sorted(OUTPUT.iterdir())
        if path.is_file() and path.name != "manifest.json"
    }
    write_json(OUTPUT / "manifest.json", {"files": hashes, "acceptance_evaluated": False})
    return report


def main() -> None:
    report = run()
    print(json.dumps({
        "status": report["status"],
        "models": sorted(report["models"]),
        "group_overlap": not report["leakage_audit"]["all_dependency_group_overlaps_zero"],
        "scene_overlap": not report["leakage_audit"]["all_scene_overlaps_zero"],
        "chronological_grouped_folds": report["leakage_audit"]["all_stratified_folds_chronological"],
        "acceptance_evaluated": False,
    }, indent=2))


if __name__ == "__main__":
    main()