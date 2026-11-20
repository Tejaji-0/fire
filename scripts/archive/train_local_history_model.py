"""Train and evaluate local-only WFIGS history models with temporal isolation."""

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
from sklearn.metrics import accuracy_score, average_precision_score, brier_score_loss, confusion_matrix, f1_score, precision_recall_curve, precision_score, recall_score, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config/local_history_model_v1.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")


def feature_columns(frame: pd.DataFrame) -> tuple[list[str], list[str]]:
    numeric = [
        "longitude", "latitude", "day_of_year_sin", "day_of_year_cos", "month_sin", "month_cos",
        *sorted(column for column in frame.columns if column.startswith("wfigs_r")),
    ]
    return numeric, ["state"]


def make_model(candidate: dict, numeric: list[str], categorical: list[str]):
    if candidate["estimator"] == "constant":
        return None
    if candidate["estimator"] == "logistic":
        numeric_pipeline = Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler())])
        model = LogisticRegression(**candidate["params"])
    elif candidate["estimator"] == "hgb":
        numeric_pipeline = Pipeline([("impute", SimpleImputer(strategy="median"))])
        model = HistGradientBoostingClassifier(**candidate["params"])
    else:
        raise ValueError(candidate["estimator"])
    preprocess = ColumnTransformer([
        ("numeric", numeric_pipeline, numeric),
        ("state", OneHotEncoder(handle_unknown="ignore", sparse_output=False), categorical),
    ], sparse_threshold=0)
    return Pipeline([("preprocess", preprocess), ("model", model)])


def threshold_feasibility(labels: np.ndarray, scores: np.ndarray) -> tuple[float, dict, list[dict]]:
    precision, recall, thresholds = precision_recall_curve(labels, scores)
    points = [{"threshold": float(t), "precision": float(p), "recall": float(r)} for p, r, t in zip(precision[:-1], recall[:-1], thresholds)]
    recall_valid = [point for point in points if point["recall"] >= 0.90]
    if not recall_valid:
        raise ValueError("No threshold reaches recall 0.90")
    selected = max(recall_valid, key=lambda point: (point["precision"], point["recall"], point["threshold"]))
    precision_valid = [point for point in points if point["precision"] >= 0.90]
    return selected["threshold"], {
        "joint_90": any(point["precision"] >= 0.90 and point["recall"] >= 0.90 for point in points),
        "best_precision_at_recall_90": selected["precision"],
        "selected_recall": selected["recall"],
        "best_recall_at_precision_90": max((point["recall"] for point in precision_valid), default=0.0),
        "average_precision": float(average_precision_score(labels, scores)),
    }, points


def metrics(labels: np.ndarray, scores: np.ndarray, threshold: float) -> dict:
    predicted = scores >= threshold
    tn, fp, fn, tp = confusion_matrix(labels, predicted, labels=[0, 1]).ravel()
    return {
        "rows": len(labels), "positives": int(labels.sum()), "prevalence": float(labels.mean()),
        "threshold": float(threshold), "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp),
        "precision": float(precision_score(labels, predicted, zero_division=0)),
        "recall": float(recall_score(labels, predicted, zero_division=0)),
        "f1": float(f1_score(labels, predicted, zero_division=0)),
        "accuracy": float(accuracy_score(labels, predicted)),
        "average_precision": float(average_precision_score(labels, scores)),
        "roc_auc": float(roc_auc_score(labels, scores)),
        "brier_score": float(brier_score_loss(labels, scores)),
    }


def block_bootstrap(rows: pd.DataFrame, replicates: int, seed: int) -> dict:
    grouped = []
    for _, group in rows.groupby("spatial_block100km"):
        labels = group.label.to_numpy(int)
        predicted = group.predicted.to_numpy(bool)
        grouped.append(np.array([
            ((labels == 0) & ~predicted).sum(), ((labels == 0) & predicted).sum(),
            ((labels == 1) & ~predicted).sum(), ((labels == 1) & predicted).sum(),
        ], dtype=int))
    blocks = np.stack(grouped)
    generator = np.random.default_rng(seed)
    values = {name: [] for name in ("precision", "recall", "f1")}
    for _ in range(replicates):
        tn, fp, fn, tp = blocks[generator.integers(0, len(blocks), len(blocks))].sum(axis=0)
        values["precision"].append(float(tp / (tp + fp)) if tp + fp else 0.0)
        values["recall"].append(float(tp / (tp + fn)) if tp + fn else 0.0)
        values["f1"].append(float(2 * tp / (2 * tp + fp + fn)) if 2 * tp + fp + fn else 0.0)
    return {name: {"percentile_95": [float(np.percentile(items, 2.5)), float(np.percentile(items, 97.5))], "replicates": replicates} for name, items in values.items()}


def main() -> None:
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    output_root = ROOT / config["output_root"]
    artifact_root = ROOT / config["artifact_root"]
    if (artifact_root / "evaluation.json").exists():
        raise ValueError("Local history evaluation already exists; preserve it instead of rerunning")
    artifact_root.mkdir(parents=True, exist_ok=True)
    train_years = config["years"]["train"]
    frames = {year: pd.read_csv(output_root / f"cohort_{year}.csv", low_memory=False) for year in train_years}
    reference = frames[train_years[0]]
    numeric, categorical = feature_columns(reference)
    forbidden = set(config["features"]["forbidden"])
    if forbidden & set(numeric + categorical):
        raise ValueError("Forbidden feature requested")
    oof_tables = []
    curves = []
    reports = {}
    for order, candidate in enumerate(config["candidates"]):
        candidate_rows = []
        for fold, definition in enumerate(config["temporal_oof"]):
            fit = pd.concat([frames[year] for year in definition["fit_years"]], ignore_index=True)
            check = frames[definition["check_year"]].copy()
            if candidate["estimator"] == "constant":
                scores = np.full(len(check), fit.label.mean(), dtype=float)
            else:
                model = make_model(candidate, numeric, categorical)
                model.fit(fit[numeric + categorical], fit.label)
                scores = model.predict_proba(check[numeric + categorical])[:, 1]
            rows = check[["sample_id", "issue_date", "year", "state", "spatial_block100km", "label", "outcome_incident_ids"]].copy()
            rows["score"] = scores
            rows["fold"] = fold
            candidate_rows.append(rows)
            print(f"{candidate['name']} fold {fold}: fit {len(fit):,}, check {len(check):,}", flush=True)
        oof = pd.concat(candidate_rows, ignore_index=True)
        threshold, assessment, points = threshold_feasibility(oof.label.to_numpy(int), oof.score.to_numpy(float))
        oof["threshold"] = threshold
        oof["predicted"] = oof.score >= threshold
        oof["candidate"] = candidate["name"]
        oof_tables.append(oof)
        report = metrics(oof.label.to_numpy(int), oof.score.to_numpy(float), threshold)
        report.update({"assessment": assessment, "candidate_order": order})
        reports[candidate["name"]] = report
        curves.extend({"candidate": candidate["name"], "evaluation": "temporal_oof", **point} for point in points)
    selected = max(reports, key=lambda name: (
        int(reports[name]["assessment"]["joint_90"]),
        reports[name]["assessment"]["best_precision_at_recall_90"],
        reports[name]["average_precision"],
        -reports[name]["candidate_order"],
    ))
    selection = {
        "frozen_before_2023_evaluation": True,
        "selected_candidate": selected,
        "thresholds": {name: report["threshold"] for name, report in reports.items()},
        "temporal_oof": reports,
        "feature_columns": {"numeric": numeric, "categorical": categorical},
        "config_sha256": sha256(CONFIG),
        "cohort_manifest_sha256": sha256(output_root / "manifest.json"),
        "evaluation_2023_labels_used": False,
        "acceptance_evaluated": False,
    }
    write_json(artifact_root / "selection_frozen_before_2023.json", selection)
    pd.concat(oof_tables, ignore_index=True).to_csv(artifact_root / "temporal_oof_predictions.csv", index=False, float_format="%.17g")

    evaluation_year = int(config["outer"]["evaluation_year"])
    evaluation = pd.read_csv(output_root / f"cohort_{evaluation_year}.csv", low_memory=False)
    if evaluation.label.sum() < int(config["outer"]["minimum_positive_incidents"]):
        raise ValueError("2023 positive support gate failed")
    fit = pd.concat([frames[year] for year in config["outer"]["fit_years"]], ignore_index=True)
    outer_reports = {}
    outer_tables = []
    for candidate in config["candidates"]:
        threshold = reports[candidate["name"]]["threshold"]
        if candidate["estimator"] == "constant":
            scores = np.full(len(evaluation), fit.label.mean(), dtype=float)
        else:
            model = make_model(candidate, numeric, categorical)
            model.fit(fit[numeric + categorical], fit.label)
            scores = model.predict_proba(evaluation[numeric + categorical])[:, 1]
            joblib.dump(model, artifact_root / f"{candidate['name']}.joblib")
        rows = evaluation[["sample_id", "issue_date", "year", "state", "spatial_block100km", "label", "outcome_incident_ids"]].copy()
        rows["score"] = scores
        rows["threshold"] = threshold
        rows["predicted"] = scores >= threshold
        rows["candidate"] = candidate["name"]
        outer_tables.append(rows)
        report = metrics(rows.label.to_numpy(int), scores, threshold)
        report.update({
            "unique_positive_incidents": len({value for text in rows.loc[rows.label.eq(1), "outcome_incident_ids"] for value in str(text).split("|") if value}),
            "spatial_blocks": int(rows.spatial_block100km.nunique()),
            "bootstrap_spatial_block": block_bootstrap(rows, int(config["uncertainty"]["bootstrap_replicates"]), int(config["uncertainty"]["seed"])),
            "joint_90": bool(report["precision"] >= 0.90 and report["recall"] >= 0.90),
        })
        outer_reports[candidate["name"]] = report
        precision, recall, thresholds = precision_recall_curve(rows.label, rows.score)
        curves.extend({"candidate": candidate["name"], "evaluation": "outer_2023_descriptive", "threshold": float(t), "precision": float(p), "recall": float(r)} for p, r, t in zip(precision[:-1], recall[:-1], thresholds))
        print(json.dumps({"candidate": candidate["name"], **{key: report[key] for key in ("precision", "recall", "average_precision", "tn", "fp", "fn", "tp")}}, indent=2), flush=True)
    outer_frame = pd.concat(outer_tables, ignore_index=True)
    outer_frame.to_csv(artifact_root / "outer_2023_predictions.csv", index=False, float_format="%.17g")
    pd.DataFrame(curves).to_csv(artifact_root / "precision_recall_curves.csv", index=False, float_format="%.17g")
    pd.DataFrame([{"candidate": name, **report} for name, report in outer_reports.items()]).to_csv(artifact_root / "model_comparison.csv", index=False)

    selected_oof = next(frame for frame in oof_tables if frame.candidate.iloc[0] == selected)
    selected_outer = next(frame for frame in outer_tables if frame.candidate.iloc[0] == selected)
    calibrator = LogisticRegression(C=1.0, random_state=42).fit(selected_oof.score.to_numpy()[:, None], selected_oof.label)
    calibrated_outer = calibrator.predict_proba(selected_outer.score.to_numpy()[:, None])[:, 1]
    calibration = {
        "method": "sigmoid fitted only on pooled 2021/2022 temporal OOF scores; excluded from threshold/model selection",
        "outer_brier_raw": outer_reports[selected]["brier_score"],
        "outer_brier_calibrated": float(brier_score_loss(selected_outer.label, calibrated_outer)),
        "outer_ap_raw": outer_reports[selected]["average_precision"],
        "outer_ap_calibrated": float(average_precision_score(selected_outer.label, calibrated_outer)),
    }
    joblib.dump(calibrator, artifact_root / "selected_sigmoid_calibrator.joblib")
    success = outer_reports[selected]["joint_90"]
    report = {
        "status": "complete_local_natural_prevalence_evaluation",
        "target": config["target"], "interpretation": config["interpretation"],
        "selected_candidate": selected, "selection": selection,
        "outer_2023": outer_reports, "selected_outer": outer_reports[selected],
        "calibration_diagnostic": calibration,
        "qualified_90_90": success,
        "deployment_population": "uniform frozen western-CONUS May-October opportunities conditional on WFIGS 30-day quiet history; no observation/vegetation filtering",
        "deployment_representative": True,
        "limitations": [
            "WFIGS discovery is not ignition time and registry completeness is imperfect.",
            "No weather, fuel, terrain, or observation-opportunity predictors are present.",
            "Spatial-history and coordinates may not transfer beyond the frozen western-CONUS population.",
            "2023 is a development outer evaluation, not the sealed 2024 acceptance set.",
        ],
        "models_trained": True, "threshold_changed_after_outer": False,
        "operationally_ready": False, "acceptance_evaluated": False,
        "south_africa_reused": False, "earth_engine_used": False,
    }
    write_json(artifact_root / "evaluation.json", report)
    (artifact_root / "experiment_config.json").write_bytes(CONFIG.read_bytes())
    files = [path for path in artifact_root.iterdir() if path.is_file() and path.name != "manifest.json"]
    write_json(artifact_root / "manifest.json", {"files": {path.name: sha256(path) for path in sorted(files)}, "operationally_ready": False, "acceptance_evaluated": False})
    print(json.dumps({"selected_candidate": selected, "selected_outer": outer_reports[selected], "qualified_90_90": success, "acceptance_evaluated": False}, indent=2))


if __name__ == "__main__":
    main()