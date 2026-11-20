"""Complete OOF lineage and population reconciliation without retraining."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, confusion_matrix, precision_recall_curve


ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "artifacts/local_opportunity_semantics_v1/row_level_lineage.csv.gz"
PREDICTIONS = ROOT / "artifacts/local_modis_augmentation_v1/selected_rolling_oof_predictions.csv.gz"
EVALUATION = ROOT / "artifacts/local_modis_augmentation_v1/evaluation.json"
CONFIG = ROOT / "config/local_modis_augmentation_v1.json"
PILOT = ROOT / "artifacts/local_ignition_source_pilot_v1/wfigs_firms_2023_linkage.csv"
OUTPUT = ROOT / "artifacts/local_opportunity_lineage_v2"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def incident_set(frame: pd.DataFrame) -> set[str]:
    values = frame.outcome_incident_ids.fillna("").str.split("|").explode()
    return set(values[values.ne("")])


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    lineage = pd.read_csv(INPUT, low_memory=False)
    predictions = pd.read_csv(PREDICTIONS, low_memory=False)
    evaluation = json.loads(EVALUATION.read_text())
    config = json.loads(CONFIG.read_text())
    reports = evaluation["selection"]["candidate_reports"]
    candidates = list(reports)

    if lineage.opportunity_id.duplicated().any() or predictions.sample_id.duplicated().any():
        raise ValueError("Duplicate lineage or OOF prediction")
    prediction_columns = ["sample_id", "year", "fold", "label", *[f"score_{name}" for name in candidates]]
    oof = predictions[prediction_columns].rename(columns={"sample_id": "opportunity_id", "year": "oof_year", "label": "oof_label"})
    complete = lineage.drop(columns=[column for column in ("fold", "selected_oof_score", "selected_threshold", "selected_prediction", "in_pooled_temporal_oof_evaluation") if column in lineage]).merge(oof, on="opportunity_id", how="left", validate="one_to_one")
    complete["in_pooled_temporal_oof_evaluation"] = complete.fold.notna()
    complete["oof_exclusion_reason"] = np.where(
        complete.in_pooled_temporal_oof_evaluation, "included",
        "training_only_year_2018_or_2019_not_designated_as_rolling_check_fold",
    )
    complete["oof_fit_years"] = ""
    fold_map = {index: definition for index, definition in enumerate(config["rolling_oof"])}
    for fold, definition in fold_map.items():
        mask = complete.fold.eq(fold)
        complete.loc[mask, "oof_fit_years"] = "|".join(map(str, definition["fit_years"]))
        if int(complete.loc[mask, "oof_year"].iloc[0]) != definition["check_year"]:
            raise ValueError("Fold check year mismatch")
        if definition["check_year"] in definition["fit_years"]:
            raise ValueError("Check year included in fit years")
    complete["model_trained_on_row"] = False
    complete["source_region"] = "Western_CONUS_11_state_population"
    issue = pd.to_datetime(complete.issue_date)
    complete["weather_source_latest_date"] = (issue - pd.Timedelta(days=2)).dt.strftime("%Y-%m-%d")
    complete["weather_source_available"] = True
    gridmet_flags = []
    for year in range(2018, 2024):
        gridmet = pd.read_csv(ROOT / f"data/processed/local_gridmet_v1/gridmet_features_{year}.csv.gz")
        columns = [column for column in gridmet if column != "sample_id"]
        gridmet_flags.append(pd.DataFrame({"opportunity_id": gridmet.sample_id, "gridmet_source_available": gridmet[columns].notna().any(axis=1)}))
    complete = complete.merge(pd.concat(gridmet_flags, ignore_index=True), on="opportunity_id", validate="one_to_one")
    complete["gridmet_source_latest_date"] = (issue - pd.Timedelta(days=2)).dt.strftime("%Y-%m-%d")
    age = pd.to_numeric(complete.modis_observation_age_days, errors="coerce")
    complete["modis_source_observation_date"] = (issue - pd.Timedelta(days=2) - pd.to_timedelta(age, unit="D")).dt.strftime("%Y-%m-%d")
    complete.loc[~complete.modis_observation_available, "modis_source_observation_date"] = "unknown_no_valid_pre_cutoff_composite"

    metric_rows = []; curve_parts = []
    for candidate in candidates:
        score_column = f"score_{candidate}"; threshold = float(reports[candidate]["threshold"])
        scores = predictions[score_column].to_numpy(float); labels = predictions.label.to_numpy(int)
        boundary = np.isclose(scores, threshold, rtol=0.0, atol=1e-15)
        predicted = (scores >= threshold) | boundary
        if candidate == evaluation["selection"]["selected_candidate"]:
            predicted = predictions.predicted.to_numpy(bool)
        tn, fp, fn, tp = confusion_matrix(labels, predicted, labels=[0, 1]).ravel()
        precision, recall, thresholds = precision_recall_curve(labels, scores)
        curve_parts.append(pd.DataFrame({"candidate": candidate, "threshold": thresholds, "precision": precision[:-1], "recall": recall[:-1]}))
        metric_rows.append({
            "candidate": candidate, "rows": len(labels), "positives": int(labels.sum()), "negatives": int((labels == 0).sum()),
            "prevalence": float(labels.mean()), "threshold": threshold,
            "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp),
            "precision": float(tp / (tp + fp)), "recall": float(tp / (tp + fn)),
            "average_precision": float(average_precision_score(labels, scores)),
            "threshold_selected_with_pooled_oof_labels": True,
            "outer_or_acceptance_labels_used": False,
        })
        complete[f"oof_threshold_{candidate}"] = np.where(complete.in_pooled_temporal_oof_evaluation, threshold, np.nan)
        complete[f"oof_predicted_{candidate}"] = False
        complete.loc[complete.in_pooled_temporal_oof_evaluation, f"oof_predicted_{candidate}"] = predicted
    complete["expected_oof_prediction_count"] = np.where(complete.in_pooled_temporal_oof_evaluation, len(candidates), 0)
    complete["actual_oof_prediction_count"] = complete[[f"score_{name}" for name in candidates]].notna().sum(axis=1)
    if (complete.expected_oof_prediction_count != complete.actual_oof_prediction_count).any():
        raise ValueError("Unexpected OOF prediction multiplicity")

    dependency_checks = []
    for fold, definition in fold_map.items():
        fit = complete.loc[complete.issue_date.str[:4].astype(int).isin(definition["fit_years"])]
        check = complete.loc[complete.fold.eq(fold)]
        overlap = incident_set(fit) & incident_set(check)
        dependency_checks.append({"fold": fold, "fit_years": definition["fit_years"], "check_year": definition["check_year"], "fit_rows": len(fit), "check_rows": len(check), "incident_id_overlap_count": len(overlap)})
        if overlap:
            raise ValueError("Incident identity crosses fit/check boundary")

    pilot = pd.read_csv(PILOT)
    pilot_by_id = pilot.set_index("incident_id").to_dict("index")
    def pilot_value(text, key, default):
        values = [pilot_by_id[value][key] for value in str(text).split("|") if value in pilot_by_id]
        return values[0] if values else default
    complete["firms_pilot_match"] = [pilot_value(text, "firms_match_within_5km_minus2_plus7d", False) for text in complete.outcome_incident_ids]
    complete["firms_minus_wfigs_hours"] = [pilot_value(text, "firms_minus_wfigs_hours", np.nan) for text in complete.outcome_incident_ids]
    complete["evidence_classification"] = "unknown"
    negatives = complete.label.eq(0)
    complete.loc[negatives, "evidence_classification"] = "negative_without_sufficient_active_fire_observation_evidence"
    complete.loc[complete.known_active_incident_present_at_issue, "evidence_classification"] = "continuing_or_previously_active_fire_documented"
    positives = complete.label.eq(1) & ~complete.known_active_incident_present_at_issue
    complete.loc[positives, "evidence_classification"] = "ambiguous_incident_discovery_not_verified_ignition"
    complete.loc[positives & complete.firms_pilot_match & complete.firms_minus_wfigs_hours.ge(0), "evidence_classification"] = "later_satellite_detection_after_registry_discovery"
    complete.loc[positives & complete.firms_pilot_match & complete.firms_minus_wfigs_hours.lt(0), "evidence_classification"] = "satellite_detection_precedes_registry_discovery"
    complete["verified_new_ignition"] = False
    complete["negative_observation_evidence"] = "insufficient_FIRMS_swath_opportunity_not_available"
    complete["active_fire_sensor_observation_opportunity_available"] = False

    selected = evaluation["selection"]["selected_candidate"]
    complete["selected_error_class"] = "not_in_oof"
    evaluated = complete.in_pooled_temporal_oof_evaluation
    predicted = complete[f"oof_predicted_{selected}"]
    complete.loc[evaluated & complete.label.eq(1) & predicted, "selected_error_class"] = "TP"
    complete.loc[evaluated & complete.label.eq(0) & predicted, "selected_error_class"] = "FP"
    complete.loc[evaluated & complete.label.eq(1) & ~predicted, "selected_error_class"] = "FN"
    complete.loc[evaluated & complete.label.eq(0) & ~predicted, "selected_error_class"] = "TN"
    complete.to_csv(OUTPUT / "complete_row_lineage.csv.gz", index=False, compression="gzip", float_format="%.17g")
    pd.concat(curve_parts, ignore_index=True).to_csv(OUTPUT / "recomputed_precision_recall_curves.csv.gz", index=False, compression="gzip", float_format="%.17g")
    pd.DataFrame(metric_rows).to_csv(OUTPUT / "recomputed_metrics.csv", index=False, float_format="%.17g")

    sample = complete.loc[evaluated].sort_values(["selected_error_class", "oof_year", "state", "opportunity_id"]).groupby(["selected_error_class", "oof_year"], group_keys=False).head(2)
    difficult = complete.loc[evaluated & (complete.known_active_incident_present_at_issue | ~complete.modis_observation_available | complete.firms_pilot_match)].sort_values("opportunity_id").groupby("evidence_classification", group_keys=False).head(3)
    sample = pd.concat([sample, difficult]).drop_duplicates("opportunity_id")
    sample.to_csv(OUTPUT / "representative_lineage_sample.csv", index=False, float_format="%.17g")

    full_year = complete.assign(year=issue.dt.year).groupby("year").agg(rows=("label", "size"), positives=("label", "sum")); full_year["prevalence"] = full_year.positives / full_year.rows
    oof_year = complete.loc[evaluated].groupby("oof_year").agg(rows=("label", "size"), positives=("label", "sum")); oof_year["prevalence"] = oof_year.positives / oof_year.rows
    full_state = complete.groupby("state").agg(rows=("label", "size"), positives=("label", "sum")); oof_state = complete.loc[evaluated].groupby("state").agg(rows=("label", "size"), positives=("label", "sum"))
    coverage = {"full_by_year": full_year.reset_index().to_dict("records"), "oof_by_year": oof_year.reset_index().to_dict("records"), "full_by_state": full_state.reset_index().to_dict("records"), "oof_by_state": oof_state.reset_index().to_dict("records")}
    (OUTPUT / "coverage.json").write_text(json.dumps(coverage, indent=2, sort_keys=True) + "\n")
    summary = {
        "status": "complete", "full_fit_rows": len(complete), "full_fit_positives": int(complete.label.sum()), "full_fit_negatives": int(complete.label.eq(0).sum()), "full_fit_prevalence": float(complete.label.mean()),
        "pooled_oof_rows": int(evaluated.sum()), "pooled_oof_positives": int(complete.loc[evaluated, "label"].sum()), "pooled_oof_negatives": int(complete.loc[evaluated, "label"].eq(0).sum()), "pooled_oof_prevalence": float(complete.loc[evaluated, "label"].mean()),
        "population_difference_reason": "Fold design: 2018-2019 are training-only; rolling check folds begin in 2020. No row was excluded for feature or sensor availability.",
        "threshold_selection_semantics": "Model, candidate, and threshold were selected using pooled rolling OOF labels. No separate calibration or untouched outer labels were used; these are development OOF metrics, not independent deployment validation.",
        "dependency_checks": dependency_checks, "candidate_metrics": metric_rows, "representative_sample_rows": len(sample),
        "event_enriched_separate": True, "acceptance_2024_accessed": False, "acceptance_2025_accessed": False, "south_africa_reused": False,
    }
    (OUTPUT / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True, allow_nan=False) + "\n")
    files = [path for path in OUTPUT.iterdir() if path.is_file() and path.name != "manifest.json"]
    (OUTPUT / "manifest.json").write_text(json.dumps({"files": {path.name: sha256(path) for path in files}}, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: summary[key] for key in ("full_fit_rows", "pooled_oof_rows", "population_difference_reason", "representative_sample_rows")}, indent=2))


if __name__ == "__main__":
    main()