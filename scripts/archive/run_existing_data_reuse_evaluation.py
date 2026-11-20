"""Evaluate complete existing development data without touching held-out labels."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from scripts.run_final_optimization_v2 import (
    CANONICAL_ROOT,
    REPO_ROOT,
    bootstrap_group_metrics,
    choose_threshold,
    grouped_folds,
    load_config,
    load_spectral_columns,
    make_pipeline,
    prepare_features,
    score_metrics,
    threshold_assessment,
)

OUTPUT = REPO_ROOT / "artifacts" / "existing_data_reuse_v1"
COHORT = CANONICAL_ROOT / "model_cohort.csv"
TEMPORAL_CUTOFF = pd.Timestamp("2023-09-01")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")


def development_cohort() -> tuple[pd.DataFrame, pd.DataFrame, list[str], dict]:
    source = pd.read_csv(COHORT, low_memory=False)
    frame = source.loc[source["split"].isin(["train", "validation"])].copy()
    if len(frame) != 540 or int(frame["label"].sum()) != 180:
        raise ValueError("Complete event-first development cohort changed.")
    if not frame.loc[frame.label.eq(0), "image_age_days"].isna().all():
        raise ValueError("Expected historical control-only image-age missingness was not found.")
    spectral = load_spectral_columns()
    prepared = prepare_features(frame.drop(columns=["label"]), spectral)
    if prepared["image_age_days"].isna().any():
        raise ValueError("Uniform image-age derivation failed.")
    config = load_config()
    candidates = {item["name"]: item for item in config["candidates"]}
    selected = {
        "logistic": candidates["weather_context_logistic"],
        "summary_hgb": candidates["summary_hgb"],
    }
    return frame.reset_index(drop=True), prepared.reset_index(drop=True), spectral, {**config, "selected": selected}


def assert_disjoint(frame: pd.DataFrame, fit: np.ndarray, check: np.ndarray) -> None:
    for column in ("split_group", "scene_id", "sample_id"):
        if set(frame.iloc[fit][column].astype(str)) & set(frame.iloc[check][column].astype(str)):
            raise ValueError(f"{column} overlaps fit and check partitions.")


def oof_scores(frame: pd.DataFrame, prepared: pd.DataFrame, candidate: dict,
               config: dict, spectral: list[str], folds: int = 5) -> np.ndarray:
    local = json.loads(json.dumps(config))
    local["cross_validation"]["n_splits"] = folds
    local["cross_validation"]["minimum_positive_checks"] = 5
    scores = np.full(len(frame), np.nan)
    for fit, check in grouped_folds(frame, local):
        model = make_pipeline(candidate, local, spectral)
        model.fit(prepared.iloc[fit], frame.iloc[fit]["label"])
        scores[check] = model.predict_proba(prepared.iloc[check])[:, 1]
    if np.isnan(scores).any():
        raise ValueError("OOF scoring did not cover every row.")
    return scores


def evaluated_predictions(frame: pd.DataFrame, scores: np.ndarray, threshold: float,
                          model_name: str, evaluation: str) -> tuple[pd.DataFrame, dict]:
    columns = ["sample_id", "split_group", "scene_id", "event_id", "region", "prediction_date", "label"]
    result = frame[columns].copy()
    result["score"] = scores
    result["threshold"] = threshold
    result["predicted"] = scores >= threshold
    result["model"] = model_name
    result["evaluation"] = evaluation
    metrics = score_metrics(frame["label"].to_numpy(dtype=int), scores, threshold)
    metrics.update({
        "prevalence": float(frame["label"].mean()),
        "dependency_groups": int(frame["split_group"].nunique()),
        "scenes": int(frame["scene_id"].nunique()),
        "positive_events": int(frame.loc[frame.label.eq(1), "event_id"].nunique()),
        "precision_target_90_met": bool(metrics["precision"] >= 0.90),
        "recall_target_90_met": bool(metrics["recall"] >= 0.90),
        "joint_90_met_at_same_threshold": bool(metrics["precision"] >= 0.90 and metrics["recall"] >= 0.90),
        "bootstrap_group_percentile_95": bootstrap_group_metrics(result, threshold, replicates=1000, seed=42),
    })
    return result, metrics


def fit_side_threshold(frame: pd.DataFrame, prepared: pd.DataFrame, candidate: dict,
                       config: dict, spectral: list[str], folds: int = 3) -> tuple[float, dict]:
    scores = oof_scores(frame, prepared, candidate, config, spectral, folds=folds)
    assessment = threshold_assessment(frame["label"].to_numpy(dtype=int), scores)
    return choose_threshold(assessment), assessment


def temporal_partition(frame: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, dict]:
    dates = pd.to_datetime(frame["prediction_date"])
    grouped = pd.DataFrame({"group": frame["split_group"].astype(str), "date": dates}).groupby("group").date.agg(["min", "max"])
    fit_groups = set(grouped.index[grouped["max"] < TEMPORAL_CUTOFF])
    check_groups = set(grouped.index[grouped["min"] >= TEMPORAL_CUTOFF])
    crossing = set(grouped.index) - fit_groups - check_groups
    fit = np.flatnonzero(frame["split_group"].astype(str).isin(fit_groups))
    check = np.flatnonzero(frame["split_group"].astype(str).isin(check_groups))
    assert_disjoint(frame, fit, check)
    return fit, check, {"cutoff": str(TEMPORAL_CUTOFF.date()), "crossing_groups_excluded": len(crossing)}


def run(output: Path = OUTPUT) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    frame, prepared, spectral, config = development_cohort()
    predictions: list[pd.DataFrame] = []
    report: dict = {
        "status": "complete_existing_development_reuse",
        "scope": "post_hoc_development_only_event_enriched_not_independent_acceptance",
        "cohort": {
            "path": COHORT.relative_to(REPO_ROOT).as_posix(),
            "sha256": sha256_file(COHORT),
            "rows": len(frame),
            "positives": int(frame.label.sum()),
            "negatives": int(frame.label.eq(0).sum()),
            "prevalence": float(frame.label.mean()),
            "date_range": [str(pd.to_datetime(frame.prediction_date).min().date()), str(pd.to_datetime(frame.prediction_date).max().date())],
            "regions": sorted(frame.region.unique().tolist()),
            "dependency_groups": int(frame.split_group.nunique()),
            "positive_events": int(frame.loc[frame.label.eq(1), "event_id"].nunique()),
            "sampling": "event_enriched_two_matched_controls_per_positive",
        },
        "leakage_control": {
            "historical_image_age_missingness_used": False,
            "image_age_derivation": "prediction_date minus acquisition_time for every row",
            "identifier_coordinate_predictors_used": False,
        },
        "evaluations": {},
        "excluded_evidence": ["inspected 2024 canonical test", "South Africa independent holdout", "Dataset V2 sealed acceptance", "partial Dataset V2 features"],
    }

    fit_time, check_time, temporal_meta = temporal_partition(frame)
    if frame.iloc[fit_time].label.sum() < 30 or frame.iloc[check_time].label.sum() < 30:
        raise ValueError("Temporal support is too small.")

    for model_name, candidate in config["selected"].items():
        grouped_scores = oof_scores(frame, prepared, candidate, config, spectral)
        grouped_assessment = threshold_assessment(frame.label.to_numpy(dtype=int), grouped_scores)
        grouped_threshold = choose_threshold(grouped_assessment)
        table, metrics = evaluated_predictions(frame, grouped_scores, grouped_threshold, model_name, "incident_grouped_oof")
        predictions.append(table)
        report["evaluations"].setdefault("incident_grouped_oof", {})[model_name] = {
            "threshold_source": "same evaluation OOF scores",
            "assessment": {key: value for key, value in grouped_assessment.items() if key != "points"},
            **metrics,
        }

        temporal_threshold, temporal_assessment = fit_side_threshold(
            frame.iloc[fit_time].reset_index(drop=True), prepared.iloc[fit_time].reset_index(drop=True),
            candidate, config, spectral,
        )
        temporal_model = make_pipeline(candidate, config, spectral)
        temporal_model.fit(prepared.iloc[fit_time], frame.iloc[fit_time].label)
        temporal_scores = temporal_model.predict_proba(prepared.iloc[check_time])[:, 1]
        table, metrics = evaluated_predictions(frame.iloc[check_time], temporal_scores, temporal_threshold, model_name, "late_year_temporal_holdout")
        predictions.append(table)
        report["evaluations"].setdefault("late_year_temporal_holdout", {})[model_name] = {
            "threshold_source": "fit-period grouped OOF only",
            "fit_rows": len(fit_time),
            "fit_positives": int(frame.iloc[fit_time].label.sum()),
            "check_rows": len(check_time),
            "check_positives": int(frame.iloc[check_time].label.sum()),
            "temporal_partition": temporal_meta,
            "fit_oof_assessment": {key: value for key, value in temporal_assessment.items() if key != "points"},
            **metrics,
        }

        for check_region in sorted(frame.region.unique()):
            fit_geo = np.flatnonzero(frame.region.ne(check_region))
            check_geo = np.flatnonzero(frame.region.eq(check_region))
            assert_disjoint(frame, fit_geo, check_geo)
            geo_threshold, geo_assessment = fit_side_threshold(
                frame.iloc[fit_geo].reset_index(drop=True), prepared.iloc[fit_geo].reset_index(drop=True),
                candidate, config, spectral,
            )
            geo_model = make_pipeline(candidate, config, spectral)
            geo_model.fit(prepared.iloc[fit_geo], frame.iloc[fit_geo].label)
            geo_scores = geo_model.predict_proba(prepared.iloc[check_geo])[:, 1]
            evaluation = f"leave_region_out_{check_region.lower().replace(' ', '_')}"
            table, metrics = evaluated_predictions(frame.iloc[check_geo], geo_scores, geo_threshold, model_name, evaluation)
            predictions.append(table)
            report["evaluations"].setdefault("leave_region_out", {}).setdefault(check_region, {})[model_name] = {
                "threshold_source": "other-region grouped OOF only",
                "fit_region": sorted(frame.iloc[fit_geo].region.unique().tolist()),
                "fit_oof_assessment": {key: value for key, value in geo_assessment.items() if key != "points"},
                **metrics,
            }

        full_model = make_pipeline(candidate, config, spectral).fit(prepared, frame.label)
        joblib.dump(full_model, output / f"{model_name}.joblib")

    prediction_table = pd.concat(predictions, ignore_index=True)
    prediction_table.to_csv(output / "predictions.csv", index=False, float_format="%.17g")
    write_json(output / "evaluation.json", report)
    hashes = {path.name: sha256_file(path) for path in sorted(output.iterdir())
              if path.is_file() and path.name != "manifest.json"}
    write_json(output / "manifest.json", {"files": hashes, "acceptance_evaluated": False})
    return report


def main() -> None:
    report = run()
    print(json.dumps({
        "status": report["status"],
        "cohort_rows": report["cohort"]["rows"],
        "models": ["logistic", "summary_hgb"],
        "evaluations": sorted(report["evaluations"]),
        "acceptance_evaluated": False,
    }, indent=2))


if __name__ == "__main__":
    main()