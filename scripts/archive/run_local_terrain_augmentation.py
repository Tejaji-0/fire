"""Run rolling temporal terrain ablation on local WFIGS+weather cohorts."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, precision_recall_curve
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config/local_terrain_augmentation_v1.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")


def make_model(candidate: dict, numeric: list[str]):
    if candidate["estimator"] == "logistic":
        numeric_pipeline = Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler())])
        estimator = LogisticRegression(C=0.1, max_iter=3000, random_state=42)
    else:
        numeric_pipeline = Pipeline([("impute", SimpleImputer(strategy="median"))])
        estimator = HistGradientBoostingClassifier(max_iter=250, learning_rate=0.04, max_leaf_nodes=15, min_samples_leaf=40, l2_regularization=10.0, early_stopping=True, validation_fraction=0.1, n_iter_no_change=20, random_state=42)
    preprocess = ColumnTransformer([
        ("numeric", numeric_pipeline, numeric),
        ("state", OneHotEncoder(handle_unknown="ignore", sparse_output=False), ["state"]),
    ], sparse_threshold=0)
    return Pipeline([("preprocess", preprocess), ("model", estimator)])


def assess(labels, scores):
    precision, recall, thresholds = precision_recall_curve(labels, scores)
    points = [{"threshold": float(t), "precision": float(p), "recall": float(r)} for p, r, t in zip(precision[:-1], recall[:-1], thresholds)]
    r90 = [point for point in points if point["recall"] >= .9]
    selected = max(r90, key=lambda point: (point["precision"], point["recall"], point["threshold"]))
    r70 = [point for point in points if point["recall"] >= .7]
    p70 = [point for point in points if point["precision"] >= .7]
    return {"average_precision": float(average_precision_score(labels, scores)), "threshold": selected["threshold"], "best_precision_at_recall_90": selected["precision"], "selected_recall": selected["recall"], "best_precision_at_recall_70": max(point["precision"] for point in r70), "best_recall_at_precision_70": max((point["recall"] for point in p70), default=0.0), "joint_70": any(point["precision"] >= .7 and point["recall"] >= .7 for point in points), "joint_90": any(point["precision"] >= .9 and point["recall"] >= .9 for point in points)}


def main() -> None:
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    inputs = config["inputs"]
    artifact_root = ROOT / inputs["artifact_root"]
    if (artifact_root / "evaluation.json").exists(): raise ValueError("Terrain augmentation already exists")
    artifact_root.mkdir(parents=True, exist_ok=True)
    weather_evaluation = json.loads((ROOT / inputs["weather_evaluation"]).read_text(encoding="utf-8"))
    base_features = weather_evaluation["selection"]["candidate_reports"]["history_weather_hgb"]["features"]
    terrain = pd.read_csv(ROOT / inputs["terrain"], low_memory=False)
    terrain_columns = json.loads((ROOT / inputs["terrain_manifest"]).read_text(encoding="utf-8"))["features"]
    years = {}
    for year in range(2018, 2024):
        frame = pd.read_csv(ROOT / inputs["weather_cohort_root"] / f"cohort_weather_{year}.csv.gz", low_memory=False)
        frame = frame.merge(terrain[["cell_id", *terrain_columns]], on="cell_id", how="left", validate="many_to_one")
        if frame[terrain_columns].isna().any().any(): raise ValueError("Terrain merge incomplete")
        years[year] = frame
    scores_table = None; reports = {}
    for order, candidate in enumerate(config["candidates"]):
        numeric = base_features + terrain_columns if candidate["terrain"] else base_features
        parts = []
        for fold, definition in enumerate(config["rolling_oof"]):
            fit = pd.concat([years[year] for year in definition["fit_years"]], ignore_index=True)
            check = years[definition["check_year"]]
            model = make_model(candidate, numeric); model.fit(fit[numeric + ["state"]], fit.label)
            rows = check[["sample_id", "year", "spatial_block100km", "label"]].copy(); rows["score"] = model.predict_proba(check[numeric + ["state"]])[:, 1]; rows["fold"] = fold; parts.append(rows)
            print(f"{candidate['name']} fold {fold}: {len(fit):,}/{len(check):,}", flush=True)
        oof = pd.concat(parts, ignore_index=True); report = assess(oof.label, oof.score); report.update({"candidate_order": order, "features": numeric}); reports[candidate["name"]] = report
        if scores_table is None: scores_table = oof.drop(columns="score").copy()
        scores_table[f"score_{candidate['name']}"] = oof.score.to_numpy()
    selected = max(reports, key=lambda name: (reports[name]["average_precision"], reports[name]["best_precision_at_recall_90"], -reports[name]["candidate_order"]))
    improvement = reports[selected]["average_precision"] / reports["weather_hgb"]["average_precision"] - 1
    all_fit = pd.concat(list(years.values()), ignore_index=True); selected_candidate = next(item for item in config["candidates"] if item["name"] == selected); numeric = reports[selected]["features"]
    final_model = make_model(selected_candidate, numeric); final_model.fit(all_fit[numeric + ["state"]], all_fit.label); joblib.dump(final_model, artifact_root / "selected_model_for_future_acceptance.joblib")
    scores_table["score"] = scores_table[f"score_{selected}"]; scores_table["threshold"] = reports[selected]["threshold"]; scores_table["predicted"] = scores_table.score >= scores_table.threshold
    scores_table.to_csv(artifact_root / "selected_rolling_oof_predictions.csv.gz", index=False, compression="gzip", float_format="%.17g")
    selection = {"selected_candidate": selected, "candidate_reports": reports, "relative_ap_improvement": improvement, "material_improvement": improvement >= config["minimum_relative_ap_improvement"], "joint_70": reports[selected]["joint_70"], "joint_90": reports[selected]["joint_90"], "frozen_for_future_acceptance": True, "acceptance_evaluated": False}
    write_json(artifact_root / "selection_frozen_for_future_acceptance.json", selection)
    evaluation = {"status": "complete_development_terrain_augmentation", "selection": selection, "rows": len(all_fit), "positives": int(all_fit.label.sum()), "outer_evaluation_performed": False, "earth_engine_used": False, "acceptance_evaluated": False, "south_africa_reused": False, "operationally_ready": False, "terrain_manifest_sha256": sha256(ROOT / inputs["terrain_manifest"])}
    write_json(artifact_root / "evaluation.json", evaluation); (artifact_root / "experiment_config.json").write_bytes(CONFIG.read_bytes())
    files = [path for path in artifact_root.iterdir() if path.is_file() and path.name != "manifest.json"]; write_json(artifact_root / "manifest.json", {"files": {path.name: sha256(path) for path in sorted(files)}, "operationally_ready": False, "acceptance_evaluated": False})
    print(json.dumps({"selected": selected, "reports": reports, "relative_ap_improvement": improvement, "joint_70": reports[selected]["joint_70"], "joint_90": reports[selected]["joint_90"], "outer_evaluation_performed": False}, indent=2))


if __name__ == "__main__": main()