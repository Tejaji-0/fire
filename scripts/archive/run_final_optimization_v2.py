"""Run the frozen, bounded final optimization without rescoring the inspected test."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import tempfile
import warnings
from pathlib import Path

import joblib
import matplotlib
import numpy as np
import pandas as pd
import sklearn
from matplotlib import pyplot as plt
from sklearn.calibration import calibration_curve
from sklearn.compose import ColumnTransformer
from sklearn.decomposition import PCA
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, average_precision_score,
                             brier_score_loss, confusion_matrix, f1_score,
                             precision_recall_curve, precision_score,
                             recall_score, roc_auc_score)
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

matplotlib.use("Agg")

REPO_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = REPO_ROOT / "config" / "final_optimization_v2.json"
CANONICAL_ROOT = REPO_ROOT / "artifacts" / "event_first_onset"
DEFAULT_OUTPUT = REPO_ROOT / "artifacts" / "final_optimization_v2"
BASELINE_MODELS = ("weather_only", "hyperspectral_only", "combined")
EXPECTED_BASELINE = {
    "weather_only": {"threshold": .31276610493659973, "precision": .018518518518518517, "recall": .6666666666666666, "accuracy": .6037037037037037, "f1": .036036036036036036, "tn": 483, "fp": 318, "fn": 3, "tp": 6, "average_precision": .027853279780691298},
    "hyperspectral_only": {"threshold": .3326714336872101, "precision": .013736263736263736, "recall": .5555555555555556, "accuracy": .5518518518518518, "f1": .026809651474530835, "tn": 442, "fp": 359, "fn": 4, "tp": 5, "average_precision": .021163868627746198},
    "combined": {"threshold": .29363229870796204, "precision": .020179372197309416, "recall": 1.0, "accuracy": .4604938271604938, "f1": .03956043956043956, "tn": 364, "fp": 437, "fn": 0, "tp": 9, "average_precision": .025033092316884553},
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def atomic_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n"
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(payload, encoding="utf-8")
    os.replace(temporary, path)


def atomic_csv(path: Path, frame: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    frame.to_csv(temporary, index=False)
    os.replace(temporary, path)


def load_config(path: Path = CONFIG_PATH) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def load_spectral_columns(path: Path = CANONICAL_ROOT / "combined" / "preprocessing.joblib") -> list[str]:
    preprocessor = joblib.load(path)
    matches = [list(columns) for name, _, columns in preprocessor.transformers_ if name == "spectra"]
    if len(matches) != 1:
        raise ValueError("Canonical preprocessing must contain exactly one spectra transformer.")
    return matches[0]


def assert_feature_policy(feature_names: list[str], config: dict) -> None:
    lowered = [name.lower() for name in feature_names]
    exact = set(config["features"]["forbidden_exact"])
    patterns = config["features"]["forbidden_patterns"]
    forbidden = [name for name in lowered if name in exact or any(pattern in name for pattern in patterns)]
    forbidden += [name for name in lowered if name in {"latitude", "longitude", "grid_x", "grid_y", "scene_id"}]
    if forbidden:
        raise ValueError(f"Forbidden predictors requested: {sorted(set(forbidden))}")


def prepare_features(frame: pd.DataFrame, spectral_columns: list[str]) -> pd.DataFrame:
    result = frame.copy()
    issue = pd.to_datetime(result["prediction_date"], errors="coerce")
    issue_utc = pd.to_datetime(result["prediction_date"], errors="coerce", utc=True)
    acquisition = pd.to_datetime(result["acquisition_time"], errors="coerce", utc=True)
    derived_image_age = (issue_utc - acquisition).dt.total_seconds() / 86400
    if derived_image_age.isna().any() or not derived_image_age.gt(0).all() or not derived_image_age.le(30).all():
        raise ValueError("Every row requires pre-forecast imagery no more than 30 days old.")
    # The original column was missing for every control and present for every
    # positive. Recompute it identically from timestamps for both classes.
    result["image_age_days"] = derived_image_age.to_numpy(dtype=float)
    for prefix, values in (("issue_date", issue), ("acquisition_date", acquisition)):
        angle = 2 * np.pi * (values.dt.dayofyear.to_numpy(dtype=float) - 1) / 365.2425
        result[prefix + "_sin"] = np.sin(angle)
        result[prefix + "_cos"] = np.cos(angle)
    spectra = result[spectral_columns].to_numpy(dtype=float)
    all_missing = np.isnan(spectra).all(axis=1)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)
        summaries = {
            "spectral_mean": np.nanmean(spectra, axis=1),
            "spectral_std": np.nanstd(spectra, axis=1),
            "spectral_min": np.nanmin(spectra, axis=1),
            "spectral_max": np.nanmax(spectra, axis=1),
        }
        for quantile, name in ((.10, "q10"), (.25, "q25"), (.50, "q50"), (.75, "q75"), (.90, "q90")):
            summaries["spectral_" + name] = np.nanquantile(spectra, quantile, axis=1)
    summaries["spectral_slope"] = (spectra[:, -1] - spectra[:, 0]) / len(spectral_columns)
    for name, values in summaries.items():
        values[all_missing] = np.nan
        result[name] = values
    return result


def candidate_feature_names(candidate: dict, config: dict, spectral_columns: list[str]) -> list[str]:
    base = config["features"]["weather"] + config["features"]["numeric_context"] + config["features"]["categorical_context"]
    if candidate["feature_set"] == "combined_pca":
        return base + spectral_columns
    if candidate["feature_set"] == "summary":
        return base + config["features"]["spectral_summary"]
    return base


def make_pipeline(candidate: dict, config: dict, spectral_columns: list[str]) -> Pipeline:
    numeric = config["features"]["weather"] + config["features"]["numeric_context"]
    if candidate["feature_set"] == "summary":
        numeric += config["features"]["spectral_summary"]
    numeric_pipe = Pipeline([("impute", SimpleImputer(strategy="median", add_indicator=True)), ("scale", StandardScaler())])
    transformers: list[tuple] = [("numeric", numeric_pipe, numeric)]
    if candidate["feature_set"] == "combined_pca":
        spectral_pipe = Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler()), ("pca", PCA(**candidate["pca"]))])
        transformers.append(("spectral", spectral_pipe, spectral_columns))
    transformers.append(("region", OneHotEncoder(handle_unknown="ignore", sparse_output=False), ["region"]))
    preprocessor = ColumnTransformer(transformers, sparse_threshold=0)
    if candidate["estimator"] == "logistic":
        estimator = LogisticRegression(**candidate["params"])
    elif candidate["estimator"] == "hgb":
        estimator = HistGradientBoostingClassifier(**candidate["params"])
    elif candidate["estimator"] == "extra_trees":
        estimator = ExtraTreesClassifier(**candidate["params"])
    else:
        raise ValueError(f"Unknown estimator {candidate['estimator']}")
    features = candidate_feature_names(candidate, config, spectral_columns)
    assert_feature_policy(features, config)
    return Pipeline([("preprocess", preprocessor), ("model", estimator)])


def grouped_folds(frame: pd.DataFrame, config: dict) -> list[tuple[np.ndarray, np.ndarray]]:
    cv = config["cross_validation"]
    splitter = StratifiedGroupKFold(n_splits=cv["n_splits"], shuffle=cv["shuffle"], random_state=cv["random_state"])
    labels = frame["label"].to_numpy(dtype=int)
    groups = frame[cv["group_column"]].astype(str).to_numpy()
    scenes = frame["scene_id"].astype(str).to_numpy()
    folds = []
    for fit, check in splitter.split(np.zeros(len(frame)), labels, groups):
        if set(groups[fit]) & set(groups[check]) or set(scenes[fit]) & set(scenes[check]):
            raise ValueError("Group or scene overlap crosses a CV fold.")
        if np.unique(labels[fit]).size != 2 or np.unique(labels[check]).size != 2:
            raise ValueError("Each CV partition must contain both classes.")
        if labels[check].sum() < cv["minimum_positive_checks"]:
            raise ValueError("A CV check fold has too few positives.")
        folds.append((fit, check))
    return folds


def threshold_assessment(labels: np.ndarray, scores: np.ndarray) -> dict:
    precision, recall, thresholds = precision_recall_curve(labels, scores)
    precision, recall = precision[:-1], recall[:-1]
    joint90 = (precision >= .90) & (recall >= .90)
    joint80 = (precision >= .80) & (recall >= .80)
    p90 = precision >= .90
    r90 = recall >= .90
    return {
        "joint90": bool(joint90.any()),
        "joint80": bool(joint80.any()),
        "best_recall_at_precision90": float(recall[p90].max()) if p90.any() else 0.0,
        "best_precision_at_recall90": float(precision[r90].max()) if r90.any() else 0.0,
        "points": [{"threshold": float(t), "precision": float(p), "recall": float(r)} for p, r, t in zip(precision, recall, thresholds)],
    }


def choose_threshold(assessment: dict) -> float:
    points = assessment["points"]
    joint = [point for point in points if point["precision"] >= .90 and point["recall"] >= .90]
    if joint:
        return max(joint, key=lambda point: (point["recall"], point["precision"], point["threshold"]))["threshold"]
    fallback = [point for point in points if point["recall"] >= .90]
    if not fallback:
        raise ValueError("No training OOF threshold achieves recall >= 0.90.")
    return max(fallback, key=lambda point: (point["precision"], point["recall"], point["threshold"]))["threshold"]


def score_metrics(labels: np.ndarray, scores: np.ndarray, threshold: float | None = None) -> dict:
    has_positive = bool((labels == 1).any())
    has_both_classes = bool(np.unique(labels).size == 2)
    result = {
        "rows": int(len(labels)), "positives": int(labels.sum()),
        "average_precision": float(average_precision_score(labels, scores)) if has_positive else np.nan,
        "roc_auc": float(roc_auc_score(labels, scores)) if has_both_classes else np.nan,
        "brier_score": float(brier_score_loss(labels, scores)),
    }
    if threshold is not None:
        predicted = scores >= threshold
        tn, fp, fn, tp = confusion_matrix(labels, predicted, labels=[0, 1]).ravel()
        result.update({"threshold": float(threshold), "precision": float(precision_score(labels, predicted, zero_division=0)), "recall": float(recall_score(labels, predicted, zero_division=0)), "accuracy": float(accuracy_score(labels, predicted)), "f1": float(f1_score(labels, predicted, zero_division=0)), "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp), "support": int(len(labels))})
    return result


def select_candidate(candidate_reports: list[dict]) -> dict:
    return max(candidate_reports, key=lambda report: (int(report["assessment"]["joint90"]), report["assessment"]["best_recall_at_precision90"], report["assessment"]["best_precision_at_recall90"], report["metrics"]["average_precision"], -report["order"]))


def reproduce_baseline(canonical_root: Path = CANONICAL_ROOT) -> tuple[dict, pd.DataFrame]:
    evaluation = json.loads((canonical_root / "evaluation.json").read_text(encoding="utf-8"))
    predictions = pd.read_csv(canonical_root / "test_predictions.csv")
    labels = predictions["label"].to_numpy(dtype=int)
    report = {"source": "existing_saved_canonical_test_predictions_only", "selection_use": False, "test_inspected": True, "historical_experiment": "unavailable_after_cleanup_not_reproducible_not_eligible_baseline", "strongest_baselines": {"average_precision": "weather_only", "recall": "combined"}, "models": {}}
    breakdowns = []
    for name in BASELINE_MODELS:
        threshold = evaluation["models"][name]["test"]["threshold"]
        metrics = score_metrics(labels, predictions[name].to_numpy(dtype=float), threshold)
        metrics["average_precision"] = float(evaluation["models"][name]["test"]["average_precision"])
        for field, expected in EXPECTED_BASELINE[name].items():
            if abs(float(metrics[field]) - float(expected)) > 1e-12:
                raise ValueError(f"Canonical baseline changed for {name}.{field}.")
        report["models"][name] = metrics
        predicted = predictions[name].to_numpy() >= threshold
        annotated = predictions.assign(_predicted=predicted, _month=pd.to_datetime(predictions["prediction_date"]).dt.to_period("M").astype(str))
        for dimension, column in (("region", "region"), ("issue_month", "_month")):
            for value, rows in annotated.groupby(column, dropna=False):
                group_metrics = score_metrics(rows.label.to_numpy(dtype=int), rows[name].to_numpy(dtype=float), threshold)
                breakdowns.append({"model": name, "dimension": dimension, "value": str(value), **group_metrics})
    return report, pd.DataFrame(breakdowns)


def expected_calibration_error(labels: np.ndarray, scores: np.ndarray, bins: int = 10) -> float:
    total = len(labels)
    error = 0.0
    edges = np.linspace(0, 1, bins + 1)
    for index, (lower, upper) in enumerate(zip(edges[:-1], edges[1:])):
        mask = (scores >= lower) & ((scores < upper) if index < bins - 1 else (scores <= upper))
        if mask.any():
            error += mask.mean() * abs(scores[mask].mean() - labels[mask].mean())
    return float(error)


def crossfit_calibration_scores(labels: np.ndarray, raw_scores: np.ndarray, fold_ids: np.ndarray) -> dict[str, np.ndarray]:
    outputs = {"sigmoid": np.full(len(labels), np.nan), "isotonic": np.full(len(labels), np.nan)}
    for fold in sorted(np.unique(fold_ids)):
        fit, check = fold_ids != fold, fold_ids == fold
        sigmoid = LogisticRegression(C=1.0, random_state=42).fit(raw_scores[fit, None], labels[fit])
        isotonic = IsotonicRegression(out_of_bounds="clip").fit(raw_scores[fit], labels[fit])
        outputs["sigmoid"][check] = sigmoid.predict_proba(raw_scores[check, None])[:, 1]
        outputs["isotonic"][check] = isotonic.predict(raw_scores[check])
    return outputs


def crossfit_calibration(labels: np.ndarray, raw_scores: np.ndarray, fold_ids: np.ndarray) -> tuple[dict, dict]:
    outputs = crossfit_calibration_scores(labels, raw_scores, fold_ids)
    diagnostics = {}
    for name, scores in {"raw": raw_scores, **outputs}.items():
        diagnostics[name] = {"brier_score": float(brier_score_loss(labels, scores)), "ece_10_bin": expected_calibration_error(labels, scores), "average_precision": float(average_precision_score(labels, scores))}
    full = {
        "sigmoid": LogisticRegression(C=1.0, random_state=42).fit(raw_scores[:, None], labels),
        "isotonic": IsotonicRegression(out_of_bounds="clip").fit(raw_scores, labels),
        "purpose": "research_calibration_only_not_used_for_selection_threshold_or_acceptance",
    }
    return diagnostics, full


def bootstrap_group_metrics(frame: pd.DataFrame, threshold: float, replicates: int = 2000, seed: int = 42) -> dict:
    groups = list(frame["split_group"].astype(str).unique())
    by_group = {group: frame.loc[frame.split_group.astype(str).eq(group)] for group in groups}
    rng = np.random.default_rng(seed)
    values = {name: [] for name in ("precision", "recall", "f1")}
    invalid = {name: 0 for name in values}
    for _ in range(replicates):
        sampled = pd.concat([by_group[group] for group in rng.choice(groups, size=len(groups), replace=True)], ignore_index=True)
        labels = sampled.label.to_numpy(dtype=int)
        predicted = sampled.score.to_numpy() >= threshold
        denominators = {"precision": int(predicted.sum()), "recall": int(labels.sum()), "f1": int(predicted.sum() + labels.sum())}
        computed = {"precision": precision_score(labels, predicted, zero_division=0), "recall": recall_score(labels, predicted, zero_division=0), "f1": f1_score(labels, predicted, zero_division=0)}
        for name in values:
            if denominators[name] == 0:
                invalid[name] += 1
            else:
                values[name].append(float(computed[name]))
    return {name: {"percentile_95": [float(np.percentile(items, 2.5)), float(np.percentile(items, 97.5))] if items else None, "valid_replicates": len(items), "invalid_denominator_replicates": invalid[name]} for name, items in values.items()}


def robustness_tables(frame: pd.DataFrame, threshold: float) -> pd.DataFrame:
    data = frame.copy()
    data["issue_month"] = pd.to_datetime(data["prediction_date"]).dt.to_period("M").astype(str)
    tables = []
    for dimension in ("region", "issue_month", "scene_id"):
        for value, rows in data.groupby(dimension, dropna=False):
            labels = rows.label.to_numpy(dtype=int)
            predicted = rows.score.to_numpy() >= threshold
            row = {"dimension": dimension, "value": str(value), "rows": len(rows), "positives": int(labels.sum()), "predicted_positives": int(predicted.sum())}
            row["precision"] = float(precision_score(labels, predicted)) if predicted.any() else np.nan
            row["recall"] = float(recall_score(labels, predicted)) if labels.any() else np.nan
            row["f1"] = float(f1_score(labels, predicted)) if predicted.any() and labels.any() else np.nan
            tables.append(row)
    return pd.DataFrame(tables)


def verify_saved_artifacts(root: Path = DEFAULT_OUTPUT, cohort_path: Path = CANONICAL_ROOT / "model_cohort.csv") -> dict:
    root = Path(root).resolve()
    selection_path = root / "selection_frozen_before_validation.json"
    selection = json.loads(selection_path.read_text(encoding="utf-8"))
    for relative, expected in selection["artifact_hashes"].items():
        path = (REPO_ROOT / relative).resolve() if relative.startswith(("config/", "scripts/", "artifacts/event_first_onset/")) else (root / relative).resolve()
        if not path.is_relative_to(REPO_ROOT.resolve()) or sha256_file(path) != expected:
            raise ValueError(f"Artifact hash mismatch: {relative}")
    config = json.loads((root / "experiment_config.json").read_text(encoding="utf-8"))
    spectral = selection["feature_list"]["spectral"]
    cohort = pd.read_csv(cohort_path)
    validation = cohort.loc[cohort.split.eq("validation")].copy()
    prepared = prepare_features(validation.drop(columns=["label"]), spectral)
    model = joblib.load(root / "model.joblib")
    scores = model.predict_proba(prepared)[:, 1]
    saved = pd.read_csv(root / "validation_predictions.csv")
    if list(saved.sample_id) != list(validation.sample_id) or not np.allclose(scores, saved.score.to_numpy(), rtol=0, atol=1e-10):
        raise ValueError("Saved validation scores do not reproduce.")
    metrics = score_metrics(validation.label.to_numpy(dtype=int), scores, selection["threshold"])
    expected = json.loads((root / "validation_metrics.json").read_text(encoding="utf-8"))
    for key, value in metrics.items():
        if isinstance(value, (int, float)) and abs(float(value) - float(expected[key])) > 1e-12:
            raise ValueError(f"Validation metric does not reproduce: {key}")
    return {"verified": True, "score_tolerance": 1e-10, "metric_tolerance": 1e-12, "joblib_trust": "trusted-local artifacts only; joblib loading is unsafe for untrusted files"}


def save_figures(output: Path, labels: np.ndarray, scores: np.ndarray, threshold: float, validation_metrics: dict) -> None:
    figure_dir = REPO_ROOT / "release" / "figures"
    figure_dir.mkdir(parents=True, exist_ok=True)
    precision, recall, thresholds = precision_recall_curve(labels, scores)
    index = int(np.argmin(np.abs(thresholds - threshold)))
    fig, axis = plt.subplots(figsize=(7, 5))
    axis.plot(recall, precision, color="#176b5b", linewidth=2)
    axis.scatter(recall[index], precision[index], color="#b83b2e", zorder=3, label="Frozen threshold")
    axis.set(xlabel="Recall", ylabel="Precision", title="Training OOF precision-recall (not independent test)", xlim=(0, 1), ylim=(0, 1))
    axis.legend()
    fig.tight_layout(); fig.savefig(figure_dir / "final_precision_recall.png", dpi=180); plt.close(fig)
    matrix = np.array([[validation_metrics["tn"], validation_metrics["fp"]], [validation_metrics["fn"], validation_metrics["tp"]]])
    fig, axis = plt.subplots(figsize=(5, 4)); image = axis.imshow(matrix, cmap="YlGn")
    for row in range(2):
        for column in range(2): axis.text(column, row, str(matrix[row, column]), ha="center", va="center")
    axis.set(xticks=[0, 1], yticks=[0, 1], xticklabels=["Predicted 0", "Predicted 1"], yticklabels=["Actual 0", "Actual 1"], title="Reused validation confusion matrix")
    fig.colorbar(image, ax=axis); fig.tight_layout(); fig.savefig(figure_dir / "final_confusion_matrix.png", dpi=180); plt.close(fig)


def write_final_reports(selection: dict, validation: dict, baseline: dict, bootstrap: dict) -> None:
    metrics = {"experiment_id": "final_optimization_v2", "selected_candidate": selection["selected_candidate"], "threshold": selection["threshold"], "evaluation_split": "reused_event_matched_validation_2023", "evaluation_split_rows": validation["rows"], "evaluation_split_positives": validation["positives"], "independent_test": False, "independent_acceptance": False, "acceptance": False, "development_joint90": selection["selected_oof_assessment"]["joint90"], "development_joint80": selection["selected_oof_assessment"]["joint80"], "validation": validation, "bootstrap_group_percentile_95": bootstrap, "canonical_test_new_candidate_evaluated": False, "v1_invalidated_for_image_age_missingness_leakage": True}
    atomic_json(REPO_ROOT / "FINAL_METRICS.json", metrics)
    atomic_csv(REPO_ROOT / "FINAL_METRICS.csv", pd.DataFrame([{**{key: value for key, value in metrics.items() if not isinstance(value, dict)}, **{f"validation_{key}": value for key, value in validation.items()}}]))
    rows = []
    for report in selection["candidate_oof_metrics"]:
        rows.append(f"| {report['name']} | {report['metrics']['average_precision']:.6f} | {report['metrics']['roc_auc']:.6f} | {report['metrics']['brier_score']:.6f} | {report['assessment']['joint90']} | {report['assessment']['joint80']} |")
    document = f"""# Final bounded optimization results

**Acceptance status: NOT ACCEPTED.** This reused event-matched validation is not an independent acceptance test. The canonical 2024 test was already inspected and no new candidate was scored on it.

## Commands

```text
python -m scripts.run_final_optimization_v2
python -m scripts.run_final_optimization_v2 --verify-only
```

## Training OOF selection

| Candidate | AP | ROC AUC | Brier | Joint 90/90 | Joint 80/80 |
|---|---:|---:|---:|:---:|:---:|
{chr(10).join(rows)}

Selected `{selection['selected_candidate']}` at the frozen raw-score threshold `{selection['threshold']:.12g}`. Development joint 90/90: **{selection['selected_oof_assessment']['joint90']}**. Development joint 80/80: **{selection['selected_oof_assessment']['joint80']}**.

## Reused validation

Precision `{validation['precision']:.6f}`, recall `{validation['recall']:.6f}`, F1 `{validation['f1']:.6f}`, accuracy `{validation['accuracy']:.6f}`, AP `{validation['average_precision']:.6f}`; TP `{validation['tp']}`, FP `{validation['fp']}`, FN `{validation['fn']}`, TN `{validation['tn']}`.

## Canonical baseline

The strongest saved canonical baseline by AP is weather-only (`{baseline['models']['weather_only']['average_precision']:.6f}`); the recall champion is combined (`{baseline['models']['combined']['recall']:.6f}`). These values were reproduced only from existing saved test predictions. The historical experiment is absent after cleanup, cannot be reproduced, and is not an eligible baseline.

## Limits

- Version 1 was invalidated because image-age missingness encoded case/control role; version 2 derives age for every row.
- The validation split was reused and is event-enriched.
- The 2024 test has only 9 positives and was not used for new-model scoring.
- Calibration is research-only and did not alter selection, threshold, or acceptance.
- No prospective, geographically representative, or operational acceptance test was performed.
- Joblib artifacts are trusted-local only and must not be loaded from untrusted sources.
"""
    temporary = REPO_ROOT / "FINAL_RESULTS.md.tmp"; temporary.write_text(document, encoding="utf-8"); os.replace(temporary, REPO_ROOT / "FINAL_RESULTS.md")


def run_experiment(output: Path = DEFAULT_OUTPUT) -> None:
    if output.exists():
        raise ValueError(f"Refusing existing run directory: {output}")
    output.mkdir(parents=True)
    config = load_config()
    atomic_json(output / "experiment_config.json", config)
    baseline, baseline_errors = reproduce_baseline()
    atomic_json(output / "baseline_reproduction.json", baseline)
    atomic_csv(output / "baseline_test_error_analysis.csv", baseline_errors)
    atomic_json(output / "environment.json", {"python": platform.python_version(), "platform": platform.platform(), "numpy": np.__version__, "pandas": pd.__version__, "scikit_learn": sklearn.__version__, "joblib": joblib.__version__})
    cohort_path = CANONICAL_ROOT / "model_cohort.csv"
    cohort = pd.read_csv(cohort_path)
    expected_rows = {"train": 450, "validation": 90, "test": 810}
    observed_rows = cohort["split"].value_counts().to_dict()
    if any(int(observed_rows.get(split, 0)) != rows for split, rows in expected_rows.items()):
        raise ValueError("Canonical split row support changed.")
    train = cohort.loc[cohort.split.eq("train")].copy()
    if int(train["label"].sum()) != 150:
        raise ValueError("Canonical training positive support changed.")
    validation = cohort.loc[cohort.split.eq("validation")].drop(columns=["label"]).copy()
    spectral = load_spectral_columns()
    if len(spectral) != config["features"]["spectral_expected_count"]:
        raise ValueError("Canonical spectral feature count changed.")
    prepared_train = prepare_features(train, spectral)
    folds = grouped_folds(prepared_train, config)
    labels = prepared_train.label.to_numpy(dtype=int)
    fold_ids = np.full(len(train), -1, dtype=int)
    oof = pd.DataFrame({"sample_id": train.sample_id, "label": labels, "group": train.split_group})
    reports = []
    for order, candidate in enumerate(config["candidates"]):
        scores = np.full(len(train), np.nan)
        for fold, (fit, check) in enumerate(folds):
            pipeline = make_pipeline(candidate, config, spectral)
            pipeline.fit(prepared_train.iloc[fit], labels[fit])
            scores[check] = pipeline.predict_proba(prepared_train.iloc[check])[:, 1]
            fold_ids[check] = fold
        assessment = threshold_assessment(labels, scores)
        metrics = score_metrics(labels, scores)
        reports.append({"name": candidate["name"], "order": order, "metrics": metrics, "assessment": {key: value for key, value in assessment.items() if key != "points"}, "pr_curve": assessment["points"]})
        oof[candidate["name"]] = scores
    oof["fold"] = fold_ids
    selected = select_candidate(reports)
    selected_scores = oof[selected["name"]].to_numpy(dtype=float)
    selected_assessment = threshold_assessment(labels, selected_scores)
    threshold = choose_threshold(selected_assessment)
    candidate = next(item for item in config["candidates"] if item["name"] == selected["name"])
    model = make_pipeline(candidate, config, spectral).fit(prepared_train, labels)
    joblib.dump(model, output / "model.joblib")
    calibration_diagnostics, calibrators = crossfit_calibration(labels, selected_scores, fold_ids)
    atomic_json(output / "calibration_diagnostics.json", {"training_oof_only": True, "selection_or_threshold_changed": False, "methods": calibration_diagnostics, "note": "AP is discrimination; isotonic ties may change empirical AP despite unchanged experimental selection."})
    joblib.dump(calibrators, output / "calibrators.joblib")
    atomic_csv(output / "oof_predictions.csv", oof[["sample_id", "label", "group", "fold"] + [item["name"] for item in config["candidates"]]])
    hashes = {
        "config/final_optimization_v2.json": sha256_file(CONFIG_PATH),
        "scripts/run_final_optimization_v2.py": sha256_file(Path(__file__)),
        "artifacts/event_first_onset/model_cohort.csv": sha256_file(cohort_path),
        "artifacts/event_first_onset/feasibility.json": sha256_file(CANONICAL_ROOT / "feasibility.json"),
        "artifacts/event_first_onset/combined/preprocessing.joblib": sha256_file(CANONICAL_ROOT / "combined" / "preprocessing.joblib"),
        "artifacts/event_first_onset/evaluation.json": sha256_file(CANONICAL_ROOT / "evaluation.json"),
        "artifacts/event_first_onset/test_predictions.csv": sha256_file(CANONICAL_ROOT / "test_predictions.csv"),
        "experiment_config.json": sha256_file(output / "experiment_config.json"), "model.joblib": sha256_file(output / "model.joblib"), "calibrators.joblib": sha256_file(output / "calibrators.joblib"), "oof_predictions.csv": sha256_file(output / "oof_predictions.csv")}
    selection = {"frozen_before_validation_labels_or_performance_read": True, "selected_candidate": selected["name"], "threshold": threshold, "candidate_oof_metrics": reports, "selected_oof_assessment": {key: value for key, value in selected_assessment.items() if key != "points"}, "feature_list": {"all": candidate_feature_names(candidate, config, spectral), "spectral": spectral}, "artifact_hashes": hashes, "source_and_cohort_hashes": {key: value for key, value in hashes.items() if key.startswith(("config/", "scripts/", "artifacts/event_first_onset/"))}}
    atomic_json(output / "selection_frozen_before_validation.json", selection)
    validation_labels = cohort.loc[cohort.split.eq("validation"), "label"].to_numpy(dtype=int)
    if int(validation_labels.sum()) != 30:
        raise ValueError("Canonical validation positive support changed after the selection freeze.")
    prepared_validation = prepare_features(validation, spectral)
    validation_scores = model.predict_proba(prepared_validation)[:, 1]
    validation_predictions = validation[["sample_id", "split_group", "scene_id", "region", "prediction_date"]].copy()
    validation_predictions["label"] = validation_labels; validation_predictions["score"] = validation_scores; validation_predictions["predicted"] = validation_scores >= threshold
    atomic_csv(output / "validation_predictions.csv", validation_predictions)
    validation_metrics = score_metrics(validation_labels, validation_scores, threshold)
    validation_metrics.update({"development_joint90": selected_assessment["joint90"], "development_joint80": selected_assessment["joint80"], "independent_acceptance": False, "acceptance": False, "evaluation_split": "reused_validation"})
    atomic_json(output / "validation_metrics.json", validation_metrics)
    bootstrap = bootstrap_group_metrics(validation_predictions, threshold, config["validation"]["bootstrap_replicates"], config["validation"]["bootstrap_seed"])
    atomic_json(output / "validation_bootstrap.json", bootstrap)
    atomic_csv(output / "validation_robustness.csv", robustness_tables(validation_predictions, threshold))
    allowed = ["sample_id", "split_group", "scene_id", "region", "prediction_date", "label", "score", "predicted"]
    atomic_csv(output / "validation_false_positives.csv", validation_predictions.loc[validation_predictions.predicted & validation_predictions.label.eq(0), allowed])
    atomic_csv(output / "validation_false_negatives.csv", validation_predictions.loc[~validation_predictions.predicted & validation_predictions.label.eq(1), allowed])
    save_figures(output, labels, selected_scores, threshold, validation_metrics)
    write_final_reports(selection, validation_metrics, baseline, bootstrap)
    verification = verify_saved_artifacts(output, cohort_path)
    atomic_json(output / "verification.json", verification)
    command = [sys.executable, "-B", "-c", "from pathlib import Path; from scripts.run_final_optimization_v2 import verify_saved_artifacts; verify_saved_artifacts(Path(r'artifacts/final_optimization_v2'))"]
    subprocess.run(command, cwd=REPO_ROOT, check=True)
    print(json.dumps({"complete": True, "selected": selected["name"], "acceptance": False, "new_candidate_test_scoring": False}, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true", help="Verify the immutable saved run without refitting.")
    arguments = parser.parse_args()
    if arguments.verify_only:
        verification = verify_saved_artifacts()
        print(json.dumps(verification, indent=2))
    else:
        run_experiment()


if __name__ == "__main__":
    main()