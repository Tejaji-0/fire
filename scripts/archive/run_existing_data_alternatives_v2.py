"""Test two pre-specified alternatives on development data only."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from scripts.run_existing_data_reuse_evaluation import (
    REPO_ROOT,
    development_cohort,
    evaluated_predictions,
    oof_scores,
)
from scripts.run_final_optimization_v2 import (
    bootstrap_group_metrics,
    choose_threshold,
    make_pipeline,
    prepare_features,
    score_metrics,
    threshold_assessment,
)

OUTPUT = REPO_ROOT / "artifacts" / "existing_data_alternatives_v2"
SCENE_COHORT = REPO_ROOT / "data/processed/emit_onset/onset_cohort.csv"
BASELINE = REPO_ROOT / "artifacts/existing_data_reuse_v1"
ALTERNATIVES = ("weather_context_hgb", "combined_pca_logistic")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def atomic_json(path: Path, value: object) -> None:
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def pr_tradeoffs(assessment: dict) -> dict:
    points = assessment["points"]
    result = {}
    for target in (0.99, 0.95, 0.90, 0.75, 0.50):
        eligible = [point for point in points if point["recall"] >= target]
        if eligible:
            result[f"best_precision_at_recall_at_least_{target:.2f}"] = max(
                eligible, key=lambda point: (point["precision"], point["recall"], point["threshold"])
            )
    high_precision = [point for point in points if point["precision"] >= 0.90]
    result["best_recall_at_precision_at_least_0.90"] = (
        max(high_precision, key=lambda point: (point["recall"], point["precision"], point["threshold"]))
        if high_precision else None
    )
    return result


def scene_first_2023(development: pd.DataFrame, spectral: list[str]) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    scene = pd.read_csv(SCENE_COHORT, low_memory=False)
    scene = scene.loc[pd.to_datetime(scene["prediction_date"]).dt.year.eq(2023)].copy().reset_index(drop=True)
    overlap = {
        "sample_id": len(set(scene.sample_id.astype(str)) & set(development.sample_id.astype(str))),
        "scene_id": len(set(scene.scene_id.astype(str)) & set(development.scene_id.astype(str))),
        "cell_date": len(
            set(zip(scene.grid_x, scene.grid_y, scene.prediction_date.astype(str)))
            & set(zip(development.grid_x, development.grid_y, development.prediction_date.astype(str)))
        ),
        "scene_date": len(
            set(zip(scene.scene_id.astype(str), scene.prediction_date.astype(str)))
            & set(zip(development.scene_id.astype(str), development.prediction_date.astype(str)))
        ),
    }
    if any(overlap.values()):
        raise ValueError(f"Scene-first stress cohort overlaps development: {overlap}")
    prepared = prepare_features(scene.drop(columns=["label"]), spectral)
    metadata = {
        "path": SCENE_COHORT.relative_to(REPO_ROOT).as_posix(),
        "sha256": sha256_file(SCENE_COHORT),
        "rows": len(scene),
        "positives": int(scene.label.sum()),
        "negatives": int(scene.label.eq(0).sum()),
        "prevalence": float(scene.label.mean()),
        "scenes": int(scene.scene_id.nunique()),
        "overlap_with_event_first_development": overlap,
        "selection_use": False,
        "threshold_tuning_use": False,
    }
    return scene, prepared, metadata


def stress_predictions(frame: pd.DataFrame, scores: np.ndarray, threshold: float,
                       model_name: str) -> tuple[pd.DataFrame, dict]:
    result = frame[["sample_id", "scene_id", "region", "prediction_date", "label"]].copy()
    result["split_group"] = result["scene_id"].astype(str)
    result["score"] = scores
    result["threshold"] = threshold
    result["predicted"] = scores >= threshold
    result["model"] = model_name
    result["evaluation"] = "scene_first_2023_stress"
    metrics = score_metrics(frame.label.to_numpy(dtype=int), scores, threshold)
    metrics.update({
        "prevalence": float(frame.label.mean()),
        "scenes": int(frame.scene_id.nunique()),
        "predicted_positive_rate": float(result.predicted.mean()),
        "threshold_source": "event_first_development_grouped_oof",
        "threshold_changed_after_stress_labels": False,
        "selection_use": False,
        "joint_90_met_at_same_threshold": bool(metrics["precision"] >= 0.90 and metrics["recall"] >= 0.90),
        "scene_bootstrap_percentile_95": bootstrap_group_metrics(result, threshold, replicates=1000, seed=42),
        "support_warning": "Only three positives; precision has strong negative support but recall is highly uncertain.",
    })
    return result, metrics


def run(output: Path = OUTPUT) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    frame, prepared, spectral, config = development_cohort()
    scene, scene_prepared, scene_metadata = scene_first_2023(frame, spectral)
    candidates = {candidate["name"]: candidate for candidate in config["candidates"]}
    baseline_report = json.loads((BASELINE / "evaluation.json").read_text(encoding="utf-8"))
    report = {
        "status": "complete_development_diagnostics",
        "scope": "development_only_no_acceptance_or_south_africa_access",
        "alternatives_pre_specified_before_run": list(ALTERNATIVES),
        "justification": {
            "weather_context_hgb": "Tests nonlinear weather/context signal without spectral summaries.",
            "combined_pca_logistic": "Tests low-capacity spectral shape retained in 12 PCA components.",
        },
        "event_first_development": baseline_report["cohort"],
        "scene_first_stress": scene_metadata,
        "models": {},
        "baseline_reference": {},
        "acceptance_evaluated": False,
        "south_africa_reused": False,
    }
    all_predictions = []

    for name in ("logistic", "summary_hgb"):
        threshold = baseline_report["evaluations"]["incident_grouped_oof"][name]["threshold"]
        model = joblib.load(BASELINE / f"{name}.joblib")
        scores = model.predict_proba(scene_prepared)[:, 1]
        table, stress = stress_predictions(scene, scores, threshold, name)
        all_predictions.append(table)
        report["baseline_reference"][name] = {
            "incident_grouped_oof": baseline_report["evaluations"]["incident_grouped_oof"][name],
            "scene_first_2023_stress": stress,
        }

    for name in ALTERNATIVES:
        candidate = candidates[name]
        scores = oof_scores(frame, prepared, candidate, config, spectral, folds=5)
        assessment = threshold_assessment(frame.label.to_numpy(dtype=int), scores)
        threshold = choose_threshold(assessment)
        table, grouped = evaluated_predictions(frame, scores, threshold, name, "incident_grouped_oof")
        table["threshold"] = threshold
        all_predictions.append(table)
        model = make_pipeline(candidate, config, spectral).fit(prepared, frame.label)
        scene_scores = model.predict_proba(scene_prepared)[:, 1]
        stress_table, stress = stress_predictions(scene, scene_scores, threshold, name)
        all_predictions.append(stress_table)
        joblib.dump(model, output / f"{name}.joblib")
        report["models"][name] = {
            "incident_grouped_oof": {
                **grouped,
                "assessment": {key: value for key, value in assessment.items() if key != "points"},
                "pr_tradeoffs": pr_tradeoffs(assessment),
                "threshold_source": "event_first_development_grouped_oof",
            },
            "scene_first_2023_stress": stress,
        }

    predictions = pd.concat(all_predictions, ignore_index=True)
    predictions.to_csv(output / "predictions.csv", index=False, float_format="%.17g")
    atomic_json(output / "evaluation.json", report)
    hashes = {
        path.name: sha256_file(path) for path in sorted(output.iterdir())
        if path.is_file() and path.name != "manifest.json"
    }
    atomic_json(output / "manifest.json", {"files": hashes, "acceptance_evaluated": False})
    return report


def main() -> None:
    report = run()
    summary = {}
    for name, model in report["models"].items():
        grouped = model["incident_grouped_oof"]
        stress = model["scene_first_2023_stress"]
        summary[name] = {
            "oof_precision": grouped["precision"],
            "oof_recall": grouped["recall"],
            "stress_precision": stress["precision"],
            "stress_recall": stress["recall"],
            "joint_90": grouped["joint_90_met_at_same_threshold"] or stress["joint_90_met_at_same_threshold"],
        }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()