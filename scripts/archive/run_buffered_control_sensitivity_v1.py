"""Run a chronological buffered-control label sensitivity without held-out data."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sqlite3
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.decomposition import PCA
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, precision_recall_curve
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from scripts.run_final_optimization_v2 import (
    bootstrap_group_metrics,
    load_config as load_feature_config,
    load_spectral_columns,
    make_pipeline,
    prepare_features,
    score_metrics,
)
from train_event_first_onset import grouped_partition

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config/buffered_control_sensitivity_v1.json"
OUTPUT = ROOT / "artifacts/buffered_control_sensitivity_v1"
CANONICAL = ROOT / "artifacts/event_first_onset/model_cohort.csv"
CONTROL_ROOT = ROOT / "data/processed/event_first_onset/control_candidates"
FIRMS = ROOT / "data/processed/emit_onset/firms_5km.sqlite"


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


def future_neighborhood_events(connection: sqlite3.Connection, row: pd.Series) -> int:
    issue = str(row.prediction_date)
    end = (pd.Timestamp(issue) + pd.Timedelta(days=7)).date().isoformat()
    return int(connection.execute(
        "SELECT COUNT(*) FROM events WHERE grid_x BETWEEN ? AND ? AND grid_y BETWEEN ? AND ? AND event_date>=? AND event_date<?",
        (int(row.grid_x) - 1, int(row.grid_x) + 1, int(row.grid_y) - 1, int(row.grid_y) + 1, issue, end),
    ).fetchone()[0])


def build_common_cohorts(config: dict) -> tuple[dict[str, pd.DataFrame], dict]:
    source = pd.read_csv(CANONICAL, low_memory=False)
    development = source.loc[source.split.isin(["train", "validation"])].copy()
    positives = development.loc[development.label.eq(1)].set_index("event_id", drop=False)
    buffered_groups = []
    eligible_ids = []
    candidate_counts = {}
    with sqlite3.connect(f"file:{FIRMS.resolve().as_posix()}?mode=ro", uri=True) as connection:
        canonical_controls = development.loc[development.label.eq(0)].copy()
        anchors = positives[["grid_x", "grid_y"]].rename(columns={"grid_x": "anchor_x", "grid_y": "anchor_y"})
        canonical_controls = canonical_controls.join(anchors, on="event_id")
        canonical_controls["chebyshev_cells"] = np.maximum(
            (canonical_controls.grid_x - canonical_controls.anchor_x).abs(),
            (canonical_controls.grid_y - canonical_controls.anchor_y).abs(),
        )
        canonical_controls["future_3x3_events"] = canonical_controls.apply(
            lambda row: future_neighborhood_events(connection, row), axis=1
        )
        for event_id, positive in positives.iterrows():
            path = CONTROL_ROOT / f"{event_id}.csv"
            candidates = pd.read_csv(path, low_memory=False)
            candidates = candidates.loc[
                candidates.spectral_quality_pass.eq(True)
                & candidates.no_firms_in_outcome_window.eq(True)
                & candidates.quiet_30d_neighborhood.eq(True)
            ].copy()
            candidates["chebyshev_cells"] = np.maximum(
                (candidates.grid_x - int(positive.grid_x)).abs(),
                (candidates.grid_y - int(positive.grid_y)).abs(),
            )
            candidates = candidates.loc[candidates.chebyshev_cells.ge(2)].copy()
            candidates["future_3x3_events"] = candidates.apply(
                lambda row: future_neighborhood_events(connection, row), axis=1
            )
            candidates = (
                candidates.loc[candidates.future_3x3_events.eq(0)]
                .sort_values("sample_id")
                .drop_duplicates(["grid_x", "grid_y", "prediction_date"])
            )
            candidate_counts[event_id] = len(candidates)
            selected = candidates.head(int(config["label_sensitivity"]["controls_per_positive"])).copy()
            if len(selected) != int(config["label_sensitivity"]["controls_per_positive"]):
                continue
            selected["label"] = 0
            selected["observed_onset_date"] = positive.observed_onset_date
            selected["lead_days"] = positive.lead_days
            selected["sampling_role"] = "buffered_future_neighborhood_clean_sensitivity_control"
            buffered_groups.append(pd.concat([pd.DataFrame([positive]), selected], ignore_index=True))
            eligible_ids.append(event_id)

    canonical = development.loc[development.event_id.isin(eligible_ids)].copy()
    buffered = pd.concat(buffered_groups, ignore_index=True)
    for name, frame in (("canonical", canonical), ("buffered", buffered)):
        support = frame.groupby("event_id").label.agg(["size", "sum"])
        if not support.eq(pd.DataFrame({"size": 3, "sum": 1}, index=support.index)).all().all():
            raise ValueError(f"{name} cohort does not have one positive and two controls per event")
        if frame.sample_id.duplicated().any():
            raise ValueError(f"{name} cohort contains duplicate sample IDs")

    union_rows = []
    for event_id in eligible_ids:
        positive = canonical.loc[canonical.event_id.eq(event_id) & canonical.label.eq(1)].iloc[[0]]
        controls = pd.concat([
            canonical.loc[canonical.event_id.eq(event_id) & canonical.label.eq(0)],
            buffered.loc[buffered.event_id.eq(event_id) & buffered.label.eq(0)],
        ], ignore_index=True).drop_duplicates("sample_id")
        union_rows.append(pd.concat([positive, controls], ignore_index=True))
    union = pd.concat(union_rows, ignore_index=True)
    grouping = grouped_partition(union)
    event_groups = pd.DataFrame({"event_id": union.event_id, "split_group": grouping.split_group}).drop_duplicates()
    if event_groups.event_id.duplicated().any():
        raise ValueError("An event maps to multiple union dependency groups")
    group_map = dict(zip(event_groups.event_id, event_groups.split_group))
    canonical["split_group"] = canonical.event_id.map(group_map)
    buffered["split_group"] = buffered.event_id.map(group_map)

    canonical_controls = canonical.loc[canonical.label.eq(0)].copy()
    canonical_controls = canonical_controls.join(positives[["grid_x", "grid_y"]].rename(columns={"grid_x": "anchor_x", "grid_y": "anchor_y"}), on="event_id")
    canonical_controls["chebyshev_cells"] = np.maximum(
        (canonical_controls.grid_x - canonical_controls.anchor_x).abs(),
        (canonical_controls.grid_y - canonical_controls.anchor_y).abs(),
    )
    with sqlite3.connect(f"file:{FIRMS.resolve().as_posix()}?mode=ro", uri=True) as connection:
        canonical_controls["future_3x3_events"] = canonical_controls.apply(
            lambda row: future_neighborhood_events(connection, row), axis=1
        )
    buffered_controls = buffered.loc[buffered.label.eq(0)]
    positives_common = canonical.loc[canonical.label.eq(1)].copy()
    issue = pd.to_datetime(positives_common.prediction_date)
    onset = pd.to_datetime(positives_common.observed_onset_date)
    horizon_valid = (onset >= issue) & (onset < issue + pd.Timedelta(days=7))
    label_audit = {
        "source_positive_events": int(len(positives)),
        "common_positive_events": len(eligible_ids),
        "excluded_without_two_buffered_controls": sorted(set(positives.index) - set(eligible_ids)),
        "canonical_controls": len(canonical_controls),
        "canonical_adjacent_controls": int(canonical_controls.chebyshev_cells.eq(1).sum()),
        "canonical_controls_with_future_3x3_detection": int(canonical_controls.future_3x3_events.gt(0).sum()),
        "buffered_controls": len(buffered_controls),
        "buffered_minimum_chebyshev_cells": int(buffered_controls.assign(
            anchor_x=buffered_controls.event_id.map(positives.grid_x),
            anchor_y=buffered_controls.event_id.map(positives.grid_y),
        ).apply(lambda row: max(abs(int(row.grid_x) - int(row.anchor_x)), abs(int(row.grid_y) - int(row.anchor_y))), axis=1).min()),
        "buffered_controls_with_future_3x3_detection": 0,
        "positive_horizon_valid_rows": int(horizon_valid.sum()),
        "positive_horizon_invalid_rows": int((~horizon_valid).sum()),
        "lead_days_distribution": {str(key): int(value) for key, value in positives_common.lead_days.value_counts().sort_index().items()},
        "duplicate_positive_cell_dates": int(positives_common.duplicated(["grid_x", "grid_y", "observed_onset_date"]).sum()),
        "event_identity_limitation": "event_id identifies a FIRMS cell-date, not a verified physical wildfire incident",
        "reporting_delay_limitation": "FIRMS detection date is observed activity, not ignition or incident discovery time",
        "candidate_support": {
            "events_with_at_least_two": int(sum(value >= 2 for value in candidate_counts.values())),
            "median_future_clean_buffered_candidates": float(pd.Series(candidate_counts).median()),
        },
    }
    return {"canonical": canonical.reset_index(drop=True), "buffered": buffered.reset_index(drop=True)}, label_audit


def dependency_dates(frame: pd.DataFrame) -> pd.DataFrame:
    anchors = frame.loc[frame.label.eq(1), ["split_group", "prediction_date"]].copy()
    anchors["date"] = pd.to_datetime(anchors.prediction_date)
    return anchors.groupby("split_group").date.agg(["min", "max"])


def partition_plan(frame: pd.DataFrame, config: dict) -> tuple[dict, list[dict]]:
    dates = dependency_dates(frame)
    horizon = pd.Timedelta(days=int(config["chronology"]["target_horizon_days"]))
    outer_cutoff = pd.Timestamp(config["chronology"]["outer_cutoff"])
    train_groups = set(dates.index[(dates["max"] + horizon) < outer_cutoff])
    evaluation_groups = set(dates.index[dates["min"] >= outer_cutoff])
    crossing_groups = set(dates.index) - train_groups - evaluation_groups
    folds = []
    for index, definition in enumerate(config["chronology"]["rolling_oof"]):
        cutoff = pd.Timestamp(definition["fit_before"])
        check_start = pd.Timestamp(definition["check_start"])
        check_end = pd.Timestamp(definition["check_end"])
        fit_groups = train_groups & set(dates.index[(dates["max"] + horizon) < cutoff])
        check_groups = train_groups & set(dates.index[(dates["min"] >= check_start) & (dates["max"] < check_end)])
        folds.append({"fold": index, "fit_groups": fit_groups, "check_groups": check_groups, **definition})
    plan = {
        "train_groups": train_groups, "evaluation_groups": evaluation_groups,
        "crossing_groups": crossing_groups, "outer_cutoff": str(outer_cutoff.date()),
    }
    return plan, folds


def make_candidate(candidate: dict, feature_config: dict, spectral: list[str]):
    if candidate["name"] == "climatology":
        return None
    if candidate["feature_set"] == "spectral_pca":
        spectral_pipeline = Pipeline([
            ("impute", SimpleImputer(strategy="median")),
            ("scale", StandardScaler()),
            ("pca", PCA(**candidate["pca"])),
        ])
        preprocess = ColumnTransformer([("spectral", spectral_pipeline, spectral)], sparse_threshold=0)
        return Pipeline([("preprocess", preprocess), ("model", LogisticRegression(**candidate["params"]))])
    return make_pipeline(candidate, feature_config, spectral)


def threshold_and_tradeoff(labels: np.ndarray, scores: np.ndarray) -> tuple[float, dict, list[dict]]:
    precision, recall, thresholds = precision_recall_curve(labels, scores)
    points = [
        {"threshold": float(threshold), "precision": float(p), "recall": float(r)}
        for p, r, threshold in zip(precision[:-1], recall[:-1], thresholds)
    ]
    eligible = [point for point in points if point["recall"] >= 0.90]
    if not eligible:
        raise ValueError("No threshold reaches recall 0.90")
    selected = max(eligible, key=lambda point: (point["precision"], point["recall"], point["threshold"]))
    assessment = {
        "joint_90": any(point["precision"] >= 0.90 and point["recall"] >= 0.90 for point in points),
        "best_precision_at_recall_90": selected["precision"],
        "selected_recall": selected["recall"],
        "average_precision": float(average_precision_score(labels, scores)),
    }
    return selected["threshold"], assessment, points


def rolling_oof(frame: pd.DataFrame, prepared: pd.DataFrame, folds: list[dict], candidate: dict,
                feature_config: dict, spectral: list[str]) -> tuple[pd.DataFrame, dict, list[dict]]:
    outputs = []
    for fold in folds:
        fit = np.flatnonzero(frame.split_group.isin(fold["fit_groups"]))
        check = np.flatnonzero(frame.split_group.isin(fold["check_groups"]))
        fit_events = frame.iloc[fit].loc[lambda rows: rows.label.eq(1), "event_id"].nunique()
        check_events = frame.iloc[check].loc[lambda rows: rows.label.eq(1), "event_id"].nunique()
        if fit_events < 20 or check_events < 5:
            raise ValueError(f"Insufficient chronological fold support: {fold['fold']}")
        if set(frame.iloc[fit].split_group) & set(frame.iloc[check].split_group):
            raise ValueError("Dependency group overlap in rolling OOF")
        if candidate["name"] == "climatology":
            scores = np.full(len(check), frame.iloc[fit].label.mean(), dtype=float)
        else:
            model = make_candidate(candidate, feature_config, spectral)
            model.fit(prepared.iloc[fit], frame.iloc[fit].label)
            scores = model.predict_proba(prepared.iloc[check])[:, 1]
        rows = frame.iloc[check][["sample_id", "event_id", "split_group", "scene_id", "prediction_date", "label"]].copy()
        rows["score"] = scores
        rows["fold"] = fold["fold"]
        outputs.append(rows)
    oof = pd.concat(outputs, ignore_index=True)
    if oof.sample_id.duplicated().any():
        raise ValueError("Rolling OOF predicts a row more than once")
    threshold, assessment, points = threshold_and_tradeoff(oof.label.to_numpy(int), oof.score.to_numpy(float))
    oof["threshold"] = threshold
    oof["predicted"] = oof.score >= threshold
    metrics = score_metrics(oof.label.to_numpy(int), oof.score.to_numpy(float), threshold)
    metrics.update({"assessment": assessment, "positive_events": int(oof.loc[oof.label.eq(1), "event_id"].nunique()), "dependency_groups": int(oof.split_group.nunique())})
    return oof, metrics, points


def fit_and_score_outer(frame: pd.DataFrame, prepared: pd.DataFrame, plan: dict, candidate: dict,
                        threshold: float, feature_config: dict, spectral: list[str], model_path: Path) -> tuple[pd.DataFrame, dict, object | None]:
    fit = np.flatnonzero(frame.split_group.isin(plan["train_groups"]))
    check = np.flatnonzero(frame.split_group.isin(plan["evaluation_groups"]))
    if candidate["name"] == "climatology":
        model = None
        scores = np.full(len(check), frame.iloc[fit].label.mean(), dtype=float)
    else:
        model = make_candidate(candidate, feature_config, spectral)
        model.fit(prepared.iloc[fit], frame.iloc[fit].label)
        scores = model.predict_proba(prepared.iloc[check])[:, 1]
        joblib.dump(model, model_path)
    rows = frame.iloc[check][["sample_id", "event_id", "split_group", "scene_id", "region", "prediction_date", "label"]].copy()
    rows["score"] = scores
    rows["threshold"] = threshold
    rows["predicted"] = scores >= threshold
    metrics = score_metrics(rows.label.to_numpy(int), scores, threshold)
    metrics.update({
        "positive_events": int(rows.loc[rows.label.eq(1), "event_id"].nunique()),
        "dependency_groups": int(rows.split_group.nunique()),
        "prevalence": float(rows.label.mean()),
        "bootstrap_group_percentile_95": bootstrap_group_metrics(rows, threshold, replicates=1000, seed=42),
        "joint_90": bool(metrics["precision"] >= 0.90 and metrics["recall"] >= 0.90),
    })
    return rows, metrics, model


def calibration_diagnostic(oof: pd.DataFrame, outer: pd.DataFrame) -> dict:
    calibrator = LogisticRegression(C=1.0, random_state=42).fit(oof.score.to_numpy()[:, None], oof.label)
    oof_calibrated = calibrator.predict_proba(oof.score.to_numpy()[:, None])[:, 1]
    outer_calibrated = calibrator.predict_proba(outer.score.to_numpy()[:, None])[:, 1]
    raw_oof = score_metrics(oof.label.to_numpy(int), oof.score.to_numpy(float))
    calibrated_oof = score_metrics(oof.label.to_numpy(int), oof_calibrated)
    raw_outer = score_metrics(outer.label.to_numpy(int), outer.score.to_numpy(float))
    calibrated_outer = score_metrics(outer.label.to_numpy(int), outer_calibrated)
    return {
        "method": "sigmoid fit on pooled rolling OOF scores; diagnostic only and excluded from model selection",
        "oof_brier_raw": raw_oof["brier_score"], "oof_brier_calibrated": calibrated_oof["brier_score"],
        "outer_brier_raw": raw_outer["brier_score"], "outer_brier_calibrated": calibrated_outer["brier_score"],
        "outer_average_precision_raw": raw_outer["average_precision"],
        "outer_average_precision_calibrated": calibrated_outer["average_precision"],
    }


def paired_ap_bootstrap(canonical: pd.DataFrame, buffered: pd.DataFrame, replicates: int = 1000) -> dict:
    groups = sorted(set(canonical.split_group) & set(buffered.split_group))
    canonical_by = {group: canonical.loc[canonical.split_group.eq(group)] for group in groups}
    buffered_by = {group: buffered.loc[buffered.split_group.eq(group)] for group in groups}
    generator = np.random.default_rng(42)
    differences = []
    for _ in range(replicates):
        sampled = generator.choice(groups, size=len(groups), replace=True)
        left = pd.concat([canonical_by[group] for group in sampled], ignore_index=True)
        right = pd.concat([buffered_by[group] for group in sampled], ignore_index=True)
        differences.append(average_precision_score(right.label, right.score) - average_precision_score(left.label, left.score))
    return {
        "mean": float(np.mean(differences)),
        "percentile_95": [float(np.percentile(differences, 2.5)), float(np.percentile(differences, 97.5))],
        "replicates": replicates,
    }


def run(output: Path = OUTPUT) -> dict:
    if (output / "evaluation.json").exists():
        raise ValueError("Sensitivity evaluation already exists; preserve it instead of rerunning")
    output.mkdir(parents=True, exist_ok=True)
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    feature_config = load_feature_config()
    spectral = load_spectral_columns()
    cohorts, label_audit = build_common_cohorts(config)
    plan, folds = partition_plan(cohorts["buffered"], config)
    anchors = cohorts["buffered"].loc[cohorts["buffered"].label.eq(1)]
    outer_support = int(anchors.split_group.isin(plan["evaluation_groups"]).sum())
    if outer_support < int(config["chronology"]["minimum_outer_positive_events"]):
        raise ValueError("Insufficient chronological outer positive support")

    dates = dependency_dates(cohorts["buffered"])
    train_anchor_dates = pd.to_datetime(anchors.loc[anchors.split_group.isin(plan["train_groups"]), "prediction_date"])
    eval_anchor_dates = pd.to_datetime(anchors.loc[anchors.split_group.isin(plan["evaluation_groups"]), "prediction_date"])
    split_audit = {
        "outer_cutoff": plan["outer_cutoff"],
        "train_positive_events": int(anchors.split_group.isin(plan["train_groups"]).sum()),
        "evaluation_positive_events": outer_support,
        "crossing_positive_events_excluded": int(anchors.split_group.isin(plan["crossing_groups"]).sum()),
        "train_dependency_groups": len(plan["train_groups"]),
        "evaluation_dependency_groups": len(plan["evaluation_groups"]),
        "crossing_dependency_groups": len(plan["crossing_groups"]),
        "latest_train_target_end": str((train_anchor_dates.max() + pd.Timedelta(days=7)).date()),
        "earliest_evaluation_issue": str(eval_anchor_dates.min().date()),
        "chronological_gap_valid": bool(train_anchor_dates.max() + pd.Timedelta(days=7) < eval_anchor_dates.min()),
        "dependency_group_overlap": len(plan["train_groups"] & plan["evaluation_groups"]),
        "scene_overlap": len(
            set(cohorts["buffered"].loc[cohorts["buffered"].split_group.isin(plan["train_groups"]), "scene_id"])
            & set(cohorts["buffered"].loc[cohorts["buffered"].split_group.isin(plan["evaluation_groups"]), "scene_id"])
        ),
        "rolling_folds": [],
    }
    for fold in folds:
        check_events = anchors.loc[anchors.split_group.isin(fold["check_groups"]), "event_id"].nunique()
        split_audit["rolling_folds"].append({
            "fold": fold["fold"], "fit_before": fold["fit_before"], "check_start": fold["check_start"], "check_end": fold["check_end"],
            "fit_groups": len(fold["fit_groups"]), "check_groups": len(fold["check_groups"]),
            "fit_positive_events": int(anchors.loc[anchors.split_group.isin(fold["fit_groups"]), "event_id"].nunique()),
            "check_positive_events": int(check_events), "group_overlap": len(fold["fit_groups"] & fold["check_groups"]),
        })
    if not split_audit["chronological_gap_valid"] or split_audit["dependency_group_overlap"] or split_audit["scene_overlap"]:
        raise ValueError(f"Outer split isolation failed: {split_audit}")

    shutil.copy2(CONFIG, output / "experiment_config.json")
    for name, frame in cohorts.items():
        frame.to_csv(output / f"{name}_cohort.csv", index=False)
    atomic_json(output / "label_audit.json", label_audit)
    atomic_json(output / "split_audit.json", split_audit)

    prepared = {name: prepare_features(frame.drop(columns=["label"]), spectral) for name, frame in cohorts.items()}
    oof_tables = []
    curves = []
    oof_reports = {}
    for cohort_name, frame in cohorts.items():
        oof_reports[cohort_name] = {}
        for order, candidate in enumerate(config["candidates"]):
            oof, metrics, points = rolling_oof(frame, prepared[cohort_name], folds, candidate, feature_config, spectral)
            oof["cohort"] = cohort_name
            oof["candidate"] = candidate["name"]
            oof_tables.append(oof)
            curves.extend({"cohort": cohort_name, "candidate": candidate["name"], "evaluation": "rolling_oof", **point} for point in points)
            oof_reports[cohort_name][candidate["name"]] = {**metrics, "candidate_order": order}

    selections = {}
    for cohort_name, reports in oof_reports.items():
        selected = max(reports, key=lambda name: (
            int(reports[name]["assessment"]["joint_90"]),
            reports[name]["assessment"]["best_precision_at_recall_90"],
            reports[name]["average_precision"],
            -reports[name]["candidate_order"],
        ))
        selections[cohort_name] = selected
    selection_payload = {
        "frozen_before_outer_scoring": True,
        "selected_candidates": selections,
        "thresholds": {cohort: {name: report["threshold"] for name, report in reports.items()} for cohort, reports in oof_reports.items()},
        "config_sha256": sha256_file(CONFIG),
        "canonical_cohort_sha256": sha256_file(output / "canonical_cohort.csv"),
        "buffered_cohort_sha256": sha256_file(output / "buffered_cohort.csv"),
        "selection_rule": config["selection"],
        "outer_labels_used": False,
        "acceptance_evaluated": False,
    }
    atomic_json(output / "selection_frozen_before_outer.json", selection_payload)

    outer_tables = []
    outer_reports = {}
    calibration = {}
    candidate_lookup = {candidate["name"]: candidate for candidate in config["candidates"]}
    for cohort_name, frame in cohorts.items():
        outer_reports[cohort_name] = {}
        for candidate_name, candidate in candidate_lookup.items():
            threshold = oof_reports[cohort_name][candidate_name]["threshold"]
            rows, metrics, _ = fit_and_score_outer(
                frame, prepared[cohort_name], plan, candidate, threshold, feature_config, spectral,
                output / f"{cohort_name}_{candidate_name}.joblib",
            )
            rows["cohort"] = cohort_name
            rows["candidate"] = candidate_name
            rows["evaluation"] = "chronological_outer"
            outer_tables.append(rows)
            outer_reports[cohort_name][candidate_name] = metrics
            precision, recall, thresholds = precision_recall_curve(rows.label, rows.score)
            curves.extend(
                {"cohort": cohort_name, "candidate": candidate_name, "evaluation": "chronological_outer", "threshold": float(threshold_value), "precision": float(p), "recall": float(r)}
                for p, r, threshold_value in zip(precision[:-1], recall[:-1], thresholds)
            )
        combined_oof = next(table for table in oof_tables if table.cohort.iloc[0] == cohort_name and table.candidate.iloc[0] == "combined_pca_logistic")
        combined_outer = next(table for table in outer_tables if table.cohort.iloc[0] == cohort_name and table.candidate.iloc[0] == "combined_pca_logistic")
        calibration[cohort_name] = calibration_diagnostic(combined_oof, combined_outer)

    oof_frame = pd.concat(oof_tables, ignore_index=True)
    outer_frame = pd.concat(outer_tables, ignore_index=True)
    oof_frame.to_csv(output / "rolling_oof_predictions.csv", index=False, float_format="%.17g")
    outer_frame.to_csv(output / "chronological_outer_predictions.csv", index=False, float_format="%.17g")
    pd.DataFrame(curves).to_csv(output / "precision_recall_curves.csv", index=False, float_format="%.17g")

    primary_model = selections["buffered"]
    canonical_primary = outer_frame.loc[(outer_frame.cohort == "canonical") & (outer_frame.candidate == primary_model)]
    buffered_primary = outer_frame.loc[(outer_frame.cohort == "buffered") & (outer_frame.candidate == primary_model)]
    ap_bootstrap = paired_ap_bootstrap(canonical_primary, buffered_primary)
    canonical_metrics = outer_reports["canonical"][primary_model]
    buffered_metrics = outer_reports["buffered"][primary_model]
    criteria = config["falsification"]
    falsification = {
        "primary_model": primary_model,
        "outer_average_precision_improvement": buffered_metrics["average_precision"] - canonical_metrics["average_precision"],
        "outer_precision_improvement": buffered_metrics["precision"] - canonical_metrics["precision"],
        "buffered_outer_recall": buffered_metrics["recall"],
        "paired_group_bootstrap_ap_difference": ap_bootstrap,
    }
    falsification["all_predeclared_conditions_hold"] = bool(
        falsification["outer_average_precision_improvement"] >= criteria["minimum_outer_average_precision_improvement"]
        and falsification["outer_precision_improvement"] >= criteria["minimum_outer_precision_improvement"]
        and falsification["buffered_outer_recall"] >= criteria["minimum_buffered_outer_recall"]
    )
    falsification["interpretation"] = (
        "Buffered-control contamination is supported as a material failure mechanism."
        if falsification["all_predeclared_conditions_hold"]
        else "Buffered-control contamination is real but not supported as the dominant failure mechanism."
    )

    comparison_rows = []
    for candidate_name in candidate_lookup:
        for cohort_name in ("canonical", "buffered"):
            comparison_rows.append({"cohort": cohort_name, "candidate": candidate_name, **outer_reports[cohort_name][candidate_name]})
    pd.DataFrame(comparison_rows).to_csv(output / "model_comparison.csv", index=False)

    phase1 = {
        "label_quality": {
            "evidence": f"{label_audit['canonical_controls_with_future_3x3_detection']} canonical controls have target-window 3x3 detections; event IDs are FIRMS cell-dates, not physical incidents.",
            "falsifiable_test": "Compare identical anchors using canonical versus buffered future-neighborhood-clean controls.",
            "result": falsification["interpretation"],
        },
        "sampling_bias": {
            "evidence": "Both sensitivity cohorts remain event-enriched at one positive to two controls and are not deployment prevalence.",
            "falsifiable_test": "Use only as paired label sensitivity; do not infer operational precision.",
            "result": "Natural-prevalence performance remains unresolved until Dataset V2 completion.",
        },
        "information_availability": {
            "evidence": "Feature windows and imagery precede issue time computationally; retrospective product publication latency is not certified.",
            "falsifiable_test": "Prospectively snapshot provider availability timestamps before operational use.",
            "result": "Issue-time operational availability remains unverified.",
        },
        "feature_quality": {
            "evidence": "5 km labels, 60 m EMIT reductions, and ~11 km weather/SMAP have spatial support mismatch.",
            "falsifiable_test": "Weather-only, spectral-only, and combined candidates use identical rows and chronology.",
            "result": "Recorded in model comparison; no post-outcome features are added.",
        },
        "generalization": {
            "evidence": "Prior shuffled grouped OOF was nonchronological and late-year checks failed.",
            "falsifiable_test": "October-onward group/scene-disjoint outer evaluation with a seven-day temporal gap.",
            "result": "Recorded in chronological outer metrics.",
        },
        "evaluation_validity": {
            "evidence": "Historical thresholded OOF metrics reused threshold-selection scores.",
            "falsifiable_test": "Freeze candidate and thresholds from rolling OOF before outer scoring.",
            "result": "Selection artifact was written before outer model scoring; acceptance and prior holdouts were not accessed.",
        },
    }
    evaluation = {
        "status": "complete_development_label_sensitivity",
        "scope": config["scientific_scope"],
        "label_audit": label_audit,
        "split_audit": split_audit,
        "rolling_oof": oof_reports,
        "selected_candidates": selections,
        "chronological_outer": outer_reports,
        "calibration_diagnostic": calibration,
        "falsification": falsification,
        "phase1_hypotheses": phase1,
        "any_joint_90_event_enriched": any(metrics["joint_90"] for reports in outer_reports.values() for metrics in reports.values()),
        "deployment_representative": False,
        "operationally_ready": False,
        "acceptance_evaluated": False,
        "south_africa_reused": False,
        "dataset_v2_partial_rows_used": False,
    }
    atomic_json(output / "evaluation.json", evaluation)
    hashes = {
        path.name: sha256_file(path) for path in sorted(output.iterdir())
        if path.is_file() and path.name != "manifest.json"
    }
    atomic_json(output / "manifest.json", {"files": hashes, "operationally_ready": False, "acceptance_evaluated": False})
    return evaluation


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    arguments = parser.parse_args()
    report = run(arguments.output)
    primary = report["falsification"]["primary_model"]
    print(json.dumps({
        "status": report["status"],
        "primary_model": primary,
        "canonical_outer": {key: report["chronological_outer"]["canonical"][primary][key] for key in ("precision", "recall", "average_precision", "tn", "fp", "fn", "tp")},
        "buffered_outer": {key: report["chronological_outer"]["buffered"][primary][key] for key in ("precision", "recall", "average_precision", "tn", "fp", "fn", "tp")},
        "hypothesis_supported": report["falsification"]["all_predeclared_conditions_hold"],
        "any_joint_90": report["any_joint_90_event_enriched"],
        "operationally_ready": False,
    }, indent=2))


if __name__ == "__main__":
    main()