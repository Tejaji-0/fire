"""Train Dataset V2 candidates after a complete, verified development build."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import sys
from pathlib import Path
from typing import Mapping, Sequence

import joblib
import matplotlib
import numpy as np
import pandas as pd
import sklearn
from matplotlib import pyplot as plt
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, average_precision_score, brier_score_loss,
                             confusion_matrix, f1_score, precision_recall_curve,
                             precision_score, recall_score, roc_auc_score)
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

try:
    from scripts.build_dataset_v2 import (CONFIG_PATH, REPO_ROOT, assert_isolated_path,
                                          atomic_csv, atomic_json, atomic_text,
                                          load_config, sha256_file, utc_now)
except ModuleNotFoundError:
    from build_dataset_v2 import (CONFIG_PATH, REPO_ROOT, assert_isolated_path,
                                  atomic_csv, atomic_json, atomic_text,
                                  load_config, sha256_file, utc_now)

matplotlib.use("Agg")

METADATA_COLUMNS = {
    "sample_id", "cell_id", "grid_x", "grid_y", "longitude", "latitude", "state",
    "issue_date", "year", "sampling_seed", "candidate_cells", "inclusion_probability",
    "quiet_history", "label", "outcome_incident_ids", "history_incident_ids", "observed",
    "vegetated", "eligible", "split", "spatial_block100km", "dependency_group",
    "observation_opportunity", "num_observations_1km", "m5_valid", "m7_valid",
    "viirs_m5_audit", "viirs_m7_audit", "viirs_ndvi_audit",
}


def verify_development_inputs(config: dict) -> tuple[pd.DataFrame, dict]:
    root = REPO_ROOT / config["paths"]["processed_root"]
    manifest_path = root / "development_manifest.json"
    cohort_path = root / "development_cohort.csv"
    for path in (manifest_path, cohort_path):
        assert_isolated_path(path)
        if not path.exists():
            raise RuntimeError("Dataset V2 extraction/build is incomplete; training is blocked.")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("status") != "complete" or manifest.get("acceptance_evaluated") is not False:
        raise RuntimeError("Development manifest is incomplete or acceptance state is invalid.")
    if manifest.get("config_sha256") != sha256_file(CONFIG_PATH):
        raise ValueError("Dataset V2 config changed after cohort publication.")
    if manifest.get("cohort_sha256") != sha256_file(cohort_path):
        raise ValueError("Dataset V2 cohort hash mismatch.")
    expected_years = config["splits"]["train"] + config["splits"]["development"]
    if sorted(manifest.get("years", [])) != sorted(expected_years):
        raise ValueError("Development manifest year set is not exactly 2018-2023.")
    frame = pd.read_csv(cohort_path)
    if set(frame.year.unique()) - set(expected_years) or "acceptance" in set(frame.split.astype(str)):
        raise ValueError("Acceptance rows are forbidden in Dataset V2 training.")
    if frame.sample_id.duplicated().any() or not frame.eligible.astype(bool).all():
        raise ValueError("Training cohort contains duplicate or ineligible rows.")
    return frame, manifest


def predictor_columns(frame: pd.DataFrame, config: dict) -> tuple[list[str], list[str]]:
    forbidden_patterns = [pattern.lower() for pattern in config["features"]["forbidden_patterns"]]
    candidates = []
    for column in frame.columns:
        lowered = column.lower()
        if column in METADATA_COLUMNS or any(pattern in lowered for pattern in forbidden_patterns):
            continue
        if pd.api.types.is_numeric_dtype(frame[column]):
            candidates.append(column)
    categorical = [column for column in config["features"]["categorical"] if column in candidates]
    numeric = [column for column in candidates if column not in categorical]
    if not numeric:
        raise ValueError("No numeric predictors found in the completed cohort.")
    for column in candidates:
        if "viirs" in column.lower() and "audit" in column.lower():
            raise ValueError("Issue-day VIIRS audit values cannot be predictors.")
    return sorted(numeric), sorted(categorical)


def make_estimator(candidate: Mapping, seed: int):
    params = {**candidate["params"], "random_state": seed}
    kind = candidate["estimator"]
    if kind == "logistic":
        return LogisticRegression(**params)
    if kind == "hgb":
        return HistGradientBoostingClassifier(**params)
    if kind == "extra_trees":
        return ExtraTreesClassifier(**params)
    if kind == "random_forest":
        return RandomForestClassifier(**params)
    if kind == "catboost":
        from catboost import CatBoostClassifier
        return CatBoostClassifier(**params, verbose=False)
    raise ValueError(f"Unknown estimator: {kind}")


def make_pipeline(candidate: Mapping, numeric: list[str], categorical: list[str], seed: int) -> Pipeline:
    numeric_pipeline = Pipeline([
        ("impute", SimpleImputer(strategy="median", add_indicator=True)),
        ("scale", StandardScaler()),
    ])
    transformers: list[tuple] = [("numeric", numeric_pipeline, numeric)]
    if categorical:
        transformers.append(("categorical", OneHotEncoder(handle_unknown="ignore", sparse_output=False), categorical))
    preprocessor = ColumnTransformer(transformers, sparse_threshold=0)
    return Pipeline([("preprocess", preprocessor), ("model", make_estimator(candidate, seed))])


def temporal_folds(frame: pd.DataFrame, config: dict) -> list[tuple[np.ndarray, np.ndarray]]:
    folds = []
    years = frame.year.to_numpy(dtype=int)
    for specification in config["cross_validation"]["outer_time_folds"]:
        fit = np.flatnonzero(np.isin(years, specification["fit"]))
        check = np.flatnonzero(years == specification["check"])
        if not len(fit) or not len(check) or years[fit].max() >= years[check].min():
            raise ValueError("Temporal OOF fold is empty or not strictly forward in time.")
        if np.unique(frame.label.to_numpy()[fit]).size != 2 or np.unique(frame.label.to_numpy()[check]).size != 2:
            raise ValueError("Every temporal fit/check partition requires both classes.")
        folds.append((fit, check))
    return folds


def threshold_points(labels: np.ndarray, scores: np.ndarray) -> list[dict]:
    precision, recall, thresholds = precision_recall_curve(labels, scores)
    return [{"threshold": float(threshold), "precision": float(p), "recall": float(r)}
            for p, r, threshold in zip(precision[:-1], recall[:-1], thresholds)]


def choose_threshold(labels: np.ndarray, scores: np.ndarray) -> tuple[float, dict]:
    points = threshold_points(labels, scores)
    precision_feasible = [point for point in points if point["precision"] >= 0.90]
    if precision_feasible:
        selected = max(precision_feasible, key=lambda point: (point["recall"], point["precision"], point["threshold"]))
        return selected["threshold"], {"rule": "maximize_recall_at_precision_ge_0.90", **selected}
    recall_feasible = [point for point in points if point["recall"] >= 0.90]
    if recall_feasible:
        selected = max(recall_feasible, key=lambda point: (point["precision"], point["recall"], point["threshold"]))
        return selected["threshold"], {"rule": "maximize_precision_at_recall_ge_0.90", **selected}
    best = max(points, key=lambda point: (2 * point["precision"] * point["recall"] / max(point["precision"] + point["recall"], 1e-15), point["threshold"]))
    raise RuntimeError("No OOF threshold satisfies precision >= 0.90 or recall >= 0.90; " + json.dumps({"best_tradeoff": best}))


def metrics(labels: np.ndarray, scores: np.ndarray, threshold: float) -> dict:
    predicted = scores >= threshold
    tn, fp, fn, tp = confusion_matrix(labels, predicted, labels=[0, 1]).ravel()
    return {
        "rows": int(len(labels)), "positives": int(labels.sum()), "threshold": float(threshold),
        "precision": float(precision_score(labels, predicted, zero_division=0)),
        "recall": float(recall_score(labels, predicted, zero_division=0)),
        "accuracy": float(accuracy_score(labels, predicted)),
        "f1": float(f1_score(labels, predicted, zero_division=0)),
        "average_precision": float(average_precision_score(labels, scores)),
        "roc_auc": float(roc_auc_score(labels, scores)),
        "brier_score": float(brier_score_loss(labels, scores)),
        "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp),
    }


def candidate_oof(
    frame: pd.DataFrame,
    candidate: Mapping,
    numeric: list[str],
    categorical: list[str],
    config: dict,
) -> tuple[np.ndarray, np.ndarray]:
    labels = frame.label.to_numpy(dtype=int)
    scores = np.full(len(frame), np.nan)
    checked = np.zeros(len(frame), dtype=bool)
    for fit, check in temporal_folds(frame, config):
        pipeline = make_pipeline(candidate, numeric, categorical, config["seed"])
        pipeline.fit(frame.iloc[fit], labels[fit])
        scores[check] = pipeline.predict_proba(frame.iloc[check])[:, 1]
        checked[check] = True
    if checked.sum() != sum(frame.year.isin([2021, 2022])) or np.isnan(scores[checked]).any():
        raise AssertionError("Temporal OOF scores are incomplete or cover undeclared years.")
    return np.flatnonzero(checked), scores[checked]


def crossfit_calibration(labels: np.ndarray, scores: np.ndarray, groups: np.ndarray, seed: int) -> tuple[dict, dict]:
    splitter = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=seed)
    calibrated = {"sigmoid": np.full(len(labels), np.nan), "isotonic": np.full(len(labels), np.nan)}
    for fit, check in splitter.split(scores.reshape(-1, 1), labels, groups):
        sigmoid = LogisticRegression(C=1.0, random_state=seed).fit(scores[fit].reshape(-1, 1), labels[fit])
        isotonic = IsotonicRegression(out_of_bounds="clip").fit(scores[fit], labels[fit])
        calibrated["sigmoid"][check] = sigmoid.predict_proba(scores[check].reshape(-1, 1))[:, 1]
        calibrated["isotonic"][check] = isotonic.predict(scores[check])
    report = {
        "raw_brier": float(brier_score_loss(labels, scores)),
        "sigmoid_brier": float(brier_score_loss(labels, calibrated["sigmoid"])),
        "isotonic_brier": float(brier_score_loss(labels, calibrated["isotonic"])),
        "selection_or_threshold_changed": False,
    }
    final = {
        "sigmoid": LogisticRegression(C=1.0, random_state=seed).fit(scores.reshape(-1, 1), labels),
        "isotonic": IsotonicRegression(out_of_bounds="clip").fit(scores, labels),
    }
    return report, final


def select_candidate(reports: list[dict]) -> dict:
    return max(reports, key=lambda report: (
        report["threshold_selection"]["recall"], report["threshold_selection"]["precision"],
        report["oof_metrics"]["average_precision"], -report["order"],
    ))


def _candidate_specs(config: dict) -> list[dict]:
    candidates = list(config["training"]["candidates"])
    if config["training"].get("optional_catboost"):
        try:
            import catboost  # noqa: F401
        except ImportError:
            pass
        else:
            candidates.append({
                "name": "catboost_optional", "estimator": "catboost",
                "params": {"iterations": 500, "depth": 6, "learning_rate": 0.04, "loss_function": "Logloss"},
            })
    return candidates


def _plot_pr(labels: np.ndarray, scores: np.ndarray, output: Path) -> None:
    precision, recall, _ = precision_recall_curve(labels, scores)
    figure, axis = plt.subplots(figsize=(6.4, 4.8))
    axis.plot(recall, precision, color="#b23a2b", linewidth=2)
    axis.axhline(labels.mean(), color="#52616b", linestyle="--", label="prevalence")
    axis.set(xlabel="Recall", ylabel="Precision", title="Dataset V2 development precision-recall")
    axis.set_xlim(0, 1); axis.set_ylim(0, 1); axis.legend()
    figure.tight_layout(); output.parent.mkdir(parents=True, exist_ok=True); figure.savefig(output, dpi=180); plt.close(figure)


def spatial_block_diagnostics(frame: pd.DataFrame, scores: np.ndarray, threshold: float, split: str) -> pd.DataFrame:
    annotated = frame[["spatial_block100km", "label"]].copy()
    annotated["score"] = scores
    records = []
    for block, rows in annotated.groupby("spatial_block100km", sort=True):
        labels = rows.label.to_numpy(dtype=int)
        predicted = rows.score.to_numpy() >= threshold
        records.append({
            "split": split, "spatial_block100km": block, "rows": len(rows),
            "positives": int(labels.sum()), "predicted_positives": int(predicted.sum()),
            "precision": float(precision_score(labels, predicted, zero_division=0)),
            "recall": float(recall_score(labels, predicted, zero_division=0)),
        })
    return pd.DataFrame(records)


def _write_results(config: dict, selection: dict, development: dict, support: dict) -> None:
    target_met = development["precision"] >= .90 and development["recall"] >= .90
    text = f"""# Dataset V2 Development Results

Status: **development complete; acceptance not evaluated**

The frozen train-OOF selection chose `{selection['candidate']}` at threshold `{selection['threshold']:.12g}`. The threshold was applied unchanged to the 2023 development split exactly once.

| Split | Rows | Positives | Precision | Recall | AP | ROC AUC |
|---|---:|---:|---:|---:|---:|---:|
| 2023 development | {development['rows']} | {development['positives']} | {development['precision']:.6f} | {development['recall']:.6f} | {development['average_precision']:.6f} | {development['roc_auc']:.6f} |

The 90% precision / 90% recall development target was **{'met' if target_met else 'not met'}**. This is not an acceptance result and does not establish operational readiness. WFIGS discovery is not exact ignition, and VIIRS validity is only an observation-opportunity proxy.

Independent positive-incident support: `{support['unique_positive_incidents']}`. Acceptance 2024 evaluated: `false`.
"""
    atomic_text(REPO_ROOT / config["paths"]["results"], text)


def train(config: dict) -> dict:
    frame, manifest = verify_development_inputs(config)
    numeric, categorical = predictor_columns(frame, config)
    train_frame = frame.loc[frame.split.eq("train")].reset_index(drop=True)
    development = frame.loc[frame.split.eq("development")].reset_index(drop=True)
    if set(train_frame.year.unique()) != set(config["splits"]["train"]) or set(development.year.unique()) != set(config["splits"]["development"]):
        raise ValueError("Cohort split years do not match the frozen protocol.")
    reports = []
    oof_cache: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    for order, candidate in enumerate(_candidate_specs(config)):
        indices, scores = candidate_oof(train_frame, candidate, numeric, categorical, config)
        labels = train_frame.label.to_numpy(dtype=int)[indices]
        threshold, threshold_report = choose_threshold(labels, scores)
        report = {
            "order": order, "candidate": candidate["name"], "specification": candidate,
            "threshold_selection": threshold_report, "oof_metrics": metrics(labels, scores, threshold),
            "oof_years": sorted(train_frame.iloc[indices].year.unique().tolist()),
        }
        reports.append(report); oof_cache[candidate["name"]] = (indices, scores)
    winner = select_candidate(reports)
    specification = winner["specification"]
    threshold = winner["threshold_selection"]["threshold"]
    indices, winner_scores = oof_cache[winner["candidate"]]
    oof_rows = train_frame.iloc[indices]
    oof_labels = oof_rows.label.to_numpy(dtype=int)
    calibration_report, calibrators = crossfit_calibration(
        oof_labels, winner_scores, oof_rows.spatial_block100km.astype(str).to_numpy(), config["seed"])
    pipeline = make_pipeline(specification, numeric, categorical, config["seed"])
    pipeline.fit(train_frame, train_frame.label.to_numpy(dtype=int))
    development_scores = pipeline.predict_proba(development)[:, 1]
    development_metrics = metrics(development.label.to_numpy(dtype=int), development_scores, threshold)
    output = REPO_ROOT / config["paths"]["artifact_root"]
    output.mkdir(parents=True, exist_ok=True)
    model_path = output / "model.joblib"
    joblib.dump({"pipeline": pipeline, "calibrators": calibrators, "threshold": threshold,
                 "numeric_features": numeric, "categorical_features": categorical}, model_path)
    predictions = development[["sample_id", "issue_date", "cell_id", "state", "label", "outcome_incident_ids"]].copy()
    predictions["score"] = development_scores
    predictions["predicted"] = (development_scores >= threshold).astype(int)
    atomic_csv(output / "development_predictions.csv", predictions)
    block_diagnostics = pd.concat([
        spatial_block_diagnostics(oof_rows, winner_scores, threshold, "train_temporal_oof"),
        spatial_block_diagnostics(development, development_scores, threshold, "development_2023"),
    ], ignore_index=True)
    atomic_csv(output / "spatial_block_metrics.csv", block_diagnostics)
    selection = {
        "candidate": winner["candidate"], "threshold": threshold,
        "threshold_selection": winner["threshold_selection"], "candidate_reports": reports,
        "selection_data": "train temporal OOF only", "development_used_for_selection": False,
        "acceptance_used": False,
    }
    atomic_json(output / "selection.json", selection)
    train_incidents = {identifier for value in train_frame.loc[train_frame.label.eq(1), "outcome_incident_ids"]
                       for identifier in str(value).split("|") if identifier}
    development_incidents = {identifier for value in development.loc[development.label.eq(1), "outcome_incident_ids"]
                             for identifier in str(value).split("|") if identifier}
    support = {
        "train_rows": len(train_frame), "train_positives": int(train_frame.label.sum()),
        "development_rows": len(development), "development_positives": int(development.label.sum()),
        "train_unique_positive_incidents": len(train_incidents),
        "development_unique_positive_incidents": len(development_incidents),
        "unique_positive_incidents": len(train_incidents | development_incidents),
    }
    result = {
        "version": config["version"], "created_utc": utc_now(), "development_only": True,
        "acceptance_evaluated": False, "selection": selection, "calibration": calibration_report,
        "development": development_metrics, "support": support,
        "provenance": {
            "config_sha256": sha256_file(CONFIG_PATH), "cohort_sha256": manifest["cohort_sha256"],
            "model_sha256": sha256_file(model_path), "python": platform.python_version(),
            "numpy": np.__version__, "pandas": pd.__version__, "scikit_learn": sklearn.__version__,
        },
    }
    atomic_json(output / "metrics.json", result)
    atomic_json(REPO_ROOT / config["paths"]["metrics_json"], result)
    flat = {"split": "development_2023", "candidate": winner["candidate"], "acceptance_evaluated": False, **development_metrics}
    atomic_csv(REPO_ROOT / config["paths"]["metrics_csv"], pd.DataFrame([flat]))
    figure_path = REPO_ROOT / "release" / "figures" / "dataset_v2_development_pr.png"
    _plot_pr(development.label.to_numpy(dtype=int), development_scores, figure_path)
    _write_results(config, selection, development_metrics, support)
    atomic_json(output / "provenance.json", {
        **result["provenance"], "selection_sha256": sha256_file(output / "selection.json"),
        "predictions_sha256": sha256_file(output / "development_predictions.csv"),
        "spatial_block_metrics_sha256": sha256_file(output / "spatial_block_metrics.csv"),
        "metrics_sha256": sha256_file(output / "metrics.json"), "figure_sha256": sha256_file(figure_path),
    })
    return result


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evaluate-acceptance", action="store_true")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    if args.evaluate_acceptance:
        raise SystemExit("Acceptance evaluation is intentionally unavailable in the development trainer.")
    result = train(load_config())
    print(json.dumps({"candidate": result["selection"]["candidate"], "development": result["development"], "acceptance_evaluated": False}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())