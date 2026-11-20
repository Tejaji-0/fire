"""Run rolling temporal OOF weather augmentation on the local WFIGS cohort."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, precision_recall_curve
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config/local_weather_power_augmentation_v1.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")


def weather_features(config: dict) -> tuple[pd.DataFrame, list[str]]:
    processed = ROOT / config["inputs"]["weather_processed_root"]
    manifest = json.loads((processed / "weather_manifest.json").read_text(encoding="utf-8"))
    if manifest["earth_engine_used"] or manifest["acceptance_accessed"]:
        raise ValueError("Weather manifest violates firewalls")
    weather = pd.read_csv(processed / "weather_daily.csv.gz", low_memory=False)
    weather["date"] = pd.to_datetime(weather.date)
    weather = weather.sort_values(["spatial_block100km", "date"]).reset_index(drop=True)
    aggregation = {
        "T2M_MAX": ("mean", "max"), "T2M_MIN": ("mean", "min"),
        "PRECTOTCORR": ("sum",), "WS10M": ("mean", "max"), "RH2M": ("mean", "min"),
    }
    generated = []
    for variable, operations in aggregation.items():
        grouped = weather.groupby("spatial_block100km", sort=False)[variable]
        shifted = grouped.shift(int(config["features"]["latest_source_day_before_issue"]))
        block_keys = weather["spatial_block100km"]
        for window in config["features"]["windows_days"]:
            rolling = shifted.groupby(block_keys, sort=False).rolling(int(window), min_periods=int(window))
            for operation in operations:
                name = f"power_{variable.lower()}_{operation}_{window}d"
                if operation == "mean": values = rolling.mean().reset_index(level=0, drop=True)
                elif operation == "max": values = rolling.max().reset_index(level=0, drop=True)
                elif operation == "min": values = rolling.min().reset_index(level=0, drop=True)
                elif operation == "sum": values = rolling.sum().reset_index(level=0, drop=True)
                else: raise ValueError(operation)
                weather[name] = values.to_numpy()
                generated.append(name)
    result = weather[["spatial_block100km", "date", *generated]].copy()
    result.rename(columns={"date": "issue_date"}, inplace=True)
    return result, generated


def make_model(candidate: dict, history_features: list[str], weather: list[str], categorical: list[str]):
    numeric = history_features if candidate["features"] == "history" else history_features + weather
    if candidate["estimator"] == "logistic":
        numeric_pipeline = Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler())])
        estimator = LogisticRegression(C=0.1, max_iter=3000, random_state=42)
    elif candidate["estimator"] == "hgb":
        numeric_pipeline = Pipeline([("impute", SimpleImputer(strategy="median"))])
        estimator = HistGradientBoostingClassifier(max_iter=250, learning_rate=0.04, max_leaf_nodes=15, min_samples_leaf=40, l2_regularization=10.0, early_stopping=True, validation_fraction=0.1, n_iter_no_change=20, random_state=42)
    else:
        raise ValueError(candidate["estimator"])
    preprocess = ColumnTransformer([
        ("numeric", numeric_pipeline, numeric),
        ("state", OneHotEncoder(handle_unknown="ignore", sparse_output=False), categorical),
    ], sparse_threshold=0)
    return Pipeline([("preprocess", preprocess), ("model", estimator)]), numeric


def feasibility(labels: np.ndarray, scores: np.ndarray) -> tuple[float, dict]:
    precision, recall, thresholds = precision_recall_curve(labels, scores)
    points = [{"threshold": float(t), "precision": float(p), "recall": float(r)} for p, r, t in zip(precision[:-1], recall[:-1], thresholds)]
    valid90 = [point for point in points if point["recall"] >= 0.90]
    selected = max(valid90, key=lambda point: (point["precision"], point["recall"], point["threshold"]))
    valid70 = [point for point in points if point["recall"] >= 0.70]
    p70 = [point for point in points if point["precision"] >= 0.70]
    return selected["threshold"], {
        "average_precision": float(average_precision_score(labels, scores)),
        "joint_90": any(point["precision"] >= 0.90 and point["recall"] >= 0.90 for point in points),
        "joint_70": any(point["precision"] >= 0.70 and point["recall"] >= 0.70 for point in points),
        "best_precision_at_recall_90": selected["precision"],
        "selected_recall": selected["recall"],
        "best_precision_at_recall_70": max((point["precision"] for point in valid70), default=0.0),
        "best_recall_at_precision_70": max((point["recall"] for point in p70), default=0.0),
        "points": points,
    }


def main() -> None:
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    inputs = config["inputs"]
    history_config = json.loads((ROOT / inputs["local_history_config"]).read_text(encoding="utf-8"))
    history_root = ROOT / inputs["local_history_cohort_root"]
    processed_root = ROOT / inputs["weather_processed_root"]
    artifact_root = ROOT / inputs["artifact_root"]
    if (artifact_root / "evaluation.json").exists():
        raise ValueError("Weather augmentation already evaluated; preserve it")
    artifact_root.mkdir(parents=True, exist_ok=True)
    weather, weather_columns = weather_features(config)
    years = {}
    for year in range(2018, 2024):
        cache = processed_root / f"cohort_weather_{year}.csv.gz"
        if cache.exists():
            frame = pd.read_csv(cache, low_memory=False)
        else:
            frame = pd.read_csv(history_root / f"cohort_{year}.csv", low_memory=False)
            frame["issue_date"] = pd.to_datetime(frame.issue_date)
            frame = frame.merge(weather, on=["spatial_block100km", "issue_date"], how="left", validate="many_to_one")
            if frame[weather_columns].isna().any().any():
                raise ValueError(f"Missing weather features for {year}")
            frame["issue_date"] = frame.issue_date.dt.strftime("%Y-%m-%d")
            frame.to_csv(cache, index=False, compression="gzip", float_format="%.8g")
        years[year] = frame
    history_numeric = ["longitude", "latitude", "day_of_year_sin", "day_of_year_cos", "month_sin", "month_cos", *sorted(column for column in years[2018].columns if column.startswith("wfigs_r"))]
    categorical = ["state"]
    score_table = None
    reports = {}
    selected_features = {}
    for order, candidate in enumerate(config["candidates"]):
        candidate_rows = []
        for fold, definition in enumerate(config["rolling_oof"]):
            fit = pd.concat([years[year] for year in definition["fit_years"]], ignore_index=True)
            check = years[int(definition["check_year"])].copy()
            model, numeric = make_model(candidate, history_numeric, weather_columns, categorical)
            model.fit(fit[numeric + categorical], fit.label)
            scores = model.predict_proba(check[numeric + categorical])[:, 1]
            rows = check[["sample_id", "issue_date", "year", "state", "spatial_block100km", "label", "outcome_incident_ids"]].copy()
            rows["score"] = scores
            rows["fold"] = fold
            candidate_rows.append(rows)
            print(f"{candidate['name']} fold {fold}: fit {len(fit):,}, check {len(check):,}", flush=True)
        oof = pd.concat(candidate_rows, ignore_index=True)
        threshold, assessment = feasibility(oof.label.to_numpy(int), oof.score.to_numpy(float))
        reports[candidate["name"]] = {**{key: value for key, value in assessment.items() if key != "points"}, "threshold": threshold, "candidate_order": order, "features": numeric}
        selected_features[candidate["name"]] = numeric
        column = f"score_{candidate['name']}"
        if score_table is None:
            score_table = oof.drop(columns=["score"]).copy()
        score_table[column] = oof.score.to_numpy()
        pd.DataFrame({"candidate": candidate["name"], **point} for point in assessment["points"]).to_csv(artifact_root / f"pr_{candidate['name']}.csv", index=False, float_format="%.17g")
    baseline_ap = reports["history_logistic"]["average_precision"]
    selected = max(reports, key=lambda name: (reports[name]["average_precision"], reports[name]["best_precision_at_recall_90"], -reports[name]["candidate_order"]))
    improvement = reports[selected]["average_precision"] / baseline_ap - 1
    success = {
        "relative_ap_improvement": improvement,
        "minimum_required": float(config["success"]["minimum_relative_ap_improvement"]),
        "material_ap_improvement": improvement >= float(config["success"]["minimum_relative_ap_improvement"]),
        "joint_70": reports[selected]["joint_70"],
        "joint_90": reports[selected]["joint_90"],
    }
    all_fit = pd.concat([years[year] for year in range(2018, 2024)], ignore_index=True)
    selected_candidate = next(candidate for candidate in config["candidates"] if candidate["name"] == selected)
    final_model, numeric = make_model(selected_candidate, history_numeric, weather_columns, categorical)
    final_model.fit(all_fit[numeric + categorical], all_fit.label)
    joblib.dump(final_model, artifact_root / "selected_model_for_future_acceptance.joblib")
    score_table["selected_candidate"] = selected
    score_table["score"] = score_table[f"score_{selected}"]
    score_table["threshold"] = reports[selected]["threshold"]
    score_table["predicted"] = score_table.score >= score_table.threshold
    score_table.to_csv(artifact_root / "rolling_oof_scores.csv.gz", index=False, compression="gzip", float_format="%.17g")
    selection = {
        "selected_candidate": selected, "threshold": reports[selected]["threshold"],
        "candidate_reports": reports, "success": success,
        "feature_columns": selected_features, "fit_years": list(range(2018, 2024)),
        "frozen_for_future_acceptance": True, "acceptance_evaluated": False,
    }
    write_json(artifact_root / "selection_frozen_for_future_acceptance.json", selection)
    report = {
        "status": "complete_development_weather_augmentation",
        "hypothesis": config["hypothesis"], "selection": selection,
        "weather_manifest_sha256": sha256(processed_root / "weather_manifest.json"),
        "history_manifest_sha256": sha256(history_root / "manifest.json"),
        "rows": len(all_fit), "positives": int(all_fit.label.sum()),
        "prevalence": float(all_fit.label.mean()),
        "models_trained": True, "outer_evaluation_performed": False,
        "earth_engine_used": False, "acceptance_evaluated": False,
        "south_africa_reused": False, "operationally_ready": False,
    }
    write_json(artifact_root / "evaluation.json", report)
    (artifact_root / "experiment_config.json").write_bytes(CONFIG.read_bytes())
    files = [path for path in artifact_root.iterdir() if path.is_file() and path.name != "manifest.json"]
    write_json(artifact_root / "manifest.json", {"files": {path.name: sha256(path) for path in sorted(files)}, "acceptance_evaluated": False, "operationally_ready": False})
    print(json.dumps({"selected_candidate": selected, "reports": reports, "success": success, "outer_evaluation_performed": False, "acceptance_evaluated": False}, indent=2))


if __name__ == "__main__":
    main()