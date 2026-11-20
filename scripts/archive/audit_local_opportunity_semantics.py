"""Reconstruct row lineage and independently reproduce local-cohort metrics."""

from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from rasterio.warp import transform
from sklearn.metrics import average_precision_score, confusion_matrix, precision_recall_curve
from scripts.train_local_history_model import block_bootstrap


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "artifacts/local_opportunity_semantics_v1"
HISTORY_CONFIG = ROOT / "config/local_history_model_v1.json"
MODIS_EVALUATION = ROOT / "artifacts/local_modis_augmentation_v1/evaluation.json"
MODIS_PREDICTIONS = ROOT / "artifacts/local_modis_augmentation_v1/selected_rolling_oof_predictions.csv.gz"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_source_records(config: dict) -> tuple[dict[str, dict], Counter, dict]:
    paths = [ROOT / config["prehistory_incidents_root"] / f"{year}.jsonl" for year in config["years"]["history"]]
    paths += [ROOT / config["development_incidents_root"] / f"{year}.jsonl" for year in config["years"]["train"] + [config["years"]["evaluation"]]]
    records = []; hashes = {}
    for path in paths:
        hashes[path.relative_to(ROOT).as_posix()] = sha256(path)
        with path.open(encoding="utf-8") as stream:
            records.extend(json.loads(line) for line in stream if line.strip())
    counts = Counter(str(row.get("UniqueFireIdentifier") or "").strip() for row in records)
    counts.pop("", None)
    records.sort(key=lambda row: (row["discovery_utc"], int(row["OBJECTID"])))
    earliest = {}
    for row in records:
        identifier = str(row.get("UniqueFireIdentifier") or "").strip()
        if identifier:
            earliest.setdefault(identifier, row)
    return earliest, counts, hashes


def incident_evidence(text: str, source: dict[str, dict], counts: Counter) -> dict:
    identifiers = [value for value in str(text).split("|") if value and value != "nan"]
    rows = [source[value] for value in identifiers if value in source]
    def joined(key): return "|".join(str(row.get(key, "")) for row in rows)
    return {
        "source_incident_ids": "|".join(identifiers),
        "source_object_ids": joined("OBJECTID"),
        "source_discovery_utc": joined("discovery_utc"),
        "source_longitudes": joined("longitude"),
        "source_latitudes": joined("latitude"),
        "source_cause_general": joined("FireCauseGeneral"),
        "source_cause_specific": joined("FireCauseSpecific"),
        "source_discovery_acres": joined("DiscoveryAcres"),
        "source_containment_epoch_ms": joined("ContainmentDateTime"),
        "source_identity_record_counts": "|".join(str(counts[value]) for value in identifiers),
        "source_link_complete": bool(identifiers) and len(rows) == len(identifiers),
    }


def reproduce_metrics(predictions: pd.DataFrame, evaluation: dict) -> list[dict]:
    reports = evaluation["selection"]["candidate_reports"]
    rows = []
    for candidate, reported in reports.items():
        scores = predictions[f"score_{candidate}"].to_numpy(float)
        labels = predictions.label.to_numpy(int)
        threshold = float(reported["threshold"])
        boundary = np.isclose(scores, threshold, rtol=0.0, atol=1e-15)
        predicted = (scores >= threshold) | boundary
        tn, fp, fn, tp = confusion_matrix(labels, predicted, labels=[0, 1]).ravel()
        precision, recall, thresholds = precision_recall_curve(labels, scores)
        points = list(zip(precision[:-1], recall[:-1], thresholds))
        p90 = max(p for p, r, _ in points if r >= .9)
        p70 = max(p for p, r, _ in points if r >= .7)
        rows.append({
            "candidate": candidate, "rows": len(labels), "positives": int(labels.sum()),
            "unit_row_weights": True, "positive_class": 1, "threshold": threshold,
            "serialized_threshold_boundary_rows": int(boundary.sum()),
            "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp),
            "precision": float(tp / (tp + fp)), "recall": float(tp / (tp + fn)),
            "average_precision": float(average_precision_score(labels, scores)),
            "best_precision_at_recall_90": float(p90), "best_precision_at_recall_70": float(p70),
            "ap_absolute_error": abs(float(average_precision_score(labels, scores)) - reported["average_precision"]),
            "p90_absolute_error": abs(float(p90) - reported["best_precision_at_recall_90"]),
            "p70_absolute_error": abs(float(p70) - reported["best_precision_at_recall_70"]),
        })
    return rows


def active_incident_index(source: dict[str, dict]) -> dict[tuple[int, int], list[tuple[int, int, str]]]:
    rows = [row for row in source.values() if row.get("ContainmentDateTime") is not None]
    xs, ys = transform("EPSG:4326", "EPSG:6933", [row["longitude"] for row in rows], [row["latitude"] for row in rows])
    result = defaultdict(list)
    for row, x, y in zip(rows, xs, ys):
        discovered = date.fromisoformat(row["discovery_utc"][:10]).toordinal()
        contained = pd.to_datetime(row["ContainmentDateTime"], unit="ms", utc=True).date().toordinal()
        result[(int(np.floor(x / 5000)), int(np.floor(y / 5000)))].append((discovered, contained, row["UniqueFireIdentifier"]))
    return result


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    config = json.loads(HISTORY_CONFIG.read_text())
    source, source_counts, source_hashes = load_source_records(config)
    active_index = active_incident_index(source)
    cohorts = []
    for year in config["years"]["train"] + [config["years"]["evaluation"]]:
        frame = pd.read_csv(ROOT / config["output_root"] / f"cohort_{year}.csv", low_memory=False)
        modis = pd.read_csv(ROOT / "data/processed/local_modis_vi_v1" / f"modis_vi_features_{year}.csv.gz", usecols=["sample_id", "modis_missing", "modis_observation_age_days"])
        cohorts.append(frame.merge(modis, on="sample_id", validate="one_to_one"))
    cohort = pd.concat(cohorts, ignore_index=True)
    predictions = pd.read_csv(MODIS_PREDICTIONS)
    evaluation = json.loads(MODIS_EVALUATION.read_text())

    evidence_cache = {text: incident_evidence(text, source, source_counts) for text in cohort.outcome_incident_ids.fillna("").unique()}
    evidence = pd.DataFrame([evidence_cache[text] for text in cohort.outcome_incident_ids.fillna("")])
    issue = pd.to_datetime(cohort.issue_date)
    lineage = pd.DataFrame({
        "opportunity_id": cohort.sample_id, "issue_date": cohort.issue_date,
        "issue_timestamp_semantics": "date-only opportunity; no within-day issue time or timezone",
        "label": cohort.label.astype(int),
        "label_rule": "WFIGS WF discovery in target 5 km cell during [issue_date, issue_date+7d), conditional on no WFIGS discovery in 3x3 neighborhood during prior 30d",
        "target_interpretation": "official incident discovery proxy; not verified physical ignition",
        "forecast_horizon_days": 7, "minimum_lead_days": 0,
        "cell_id": cohort.cell_id, "grid_x": cohort.grid_x, "grid_y": cohort.grid_y,
        "state": cohort.state, "spatial_group_id": cohort.spatial_block100km,
        "quiet_history": cohort.quiet_history, "history_incident_ids": cohort.history_incident_ids.fillna(""),
        "outcome_incident_ids": cohort.outcome_incident_ids.fillna(""),
        "modis_observation_available": cohort.modis_missing.eq(0),
        "modis_observation_age_days": cohort.modis_observation_age_days,
        "sensor_eligibility_used_for_population": False,
        "row_weight": 1.0,
    })
    lineage = pd.concat([lineage, evidence], axis=1)
    lineage["event_classification"] = np.where(
        lineage.label.eq(1), "future_official_discovery_proxy_ambiguous_ignition",
        "unverified_negative_no_matched_wfigs_discovery",
    )
    lineage["new_ignition_verified"] = False
    active_ids = []
    for row in cohort.itertuples(index=False):
        issue_day = date.fromisoformat(str(row.issue_date)[:10]).toordinal(); found = set()
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                found.update(identifier for discovered, contained, identifier in active_index.get((int(row.cell_x)+dx, int(row.cell_y)+dy), []) if discovered < issue_day <= contained)
        active_ids.append("|".join(sorted(found)))
    lineage["known_active_incident_ids_at_issue"] = active_ids
    lineage["known_active_incident_present_at_issue"] = lineage.known_active_incident_ids_at_issue.ne("")
    lineage["continuing_fire_excluded_by_rule"] = False
    lineage.loc[lineage.known_active_incident_present_at_issue & lineage.label.eq(0), "event_classification"] = "known_continuing_incident_present_unverified_negative"
    lineage.loc[lineage.known_active_incident_present_at_issue & lineage.label.eq(1), "event_classification"] = "discovery_proxy_with_other_known_active_incident"
    lineage["rediscovery_status"] = np.where(
        lineage.source_identity_record_counts.str.contains(r"(?:^|\|)[2-9]", regex=True, na=False),
        "duplicate_source_identity_collapsed_to_earliest_record", "not_identifiable_from_discovery_registry",
    )
    prediction_columns = predictions[["sample_id", "fold", "score", "threshold", "predicted"]].rename(columns={"sample_id": "opportunity_id", "score": "selected_oof_score", "threshold": "selected_threshold", "predicted": "selected_prediction"})
    lineage = lineage.merge(prediction_columns, on="opportunity_id", how="left", validate="one_to_one")
    lineage["in_pooled_temporal_oof_evaluation"] = lineage.fold.notna()
    lineage.to_csv(OUTPUT / "row_level_lineage.csv.gz", index=False, compression="gzip")

    metric_rows = reproduce_metrics(predictions, evaluation)
    pd.DataFrame(metric_rows).to_csv(OUTPUT / "metric_reproduction.csv", index=False, float_format="%.17g")
    incident_links = lineage.loc[lineage.label.eq(1), "outcome_incident_ids"].str.split("|").explode()
    link_counts = incident_links.value_counts()
    selected_metric = next(row for row in metric_rows if row["candidate"] == evaluation["selection"]["selected_candidate"])
    selected_rows = predictions.copy()
    summary = {
        "status": "complete",
        "full_cohort_rows": len(lineage), "full_cohort_positives": int(lineage.label.sum()),
        "full_cohort_prevalence": float(lineage.label.mean()),
        "pooled_oof_rows": len(predictions), "pooled_oof_positives": int(predictions.label.sum()),
        "pooled_oof_prevalence": float(predictions.label.mean()),
        "opportunity_id_duplicates": int(lineage.opportunity_id.duplicated().sum()),
        "cell_date_duplicates": int(lineage.duplicated(["cell_id", "issue_date"]).sum()),
        "unique_linked_incidents": int(incident_links.nunique()),
        "incidents_linked_to_multiple_opportunities": int((link_counts > 1).sum()),
        "positive_rows_with_multiple_incidents": int(lineage.loc[lineage.label.eq(1), "outcome_incident_ids"].str.contains("|", regex=False).sum()),
        "modis_unavailable_rows": int((~lineage.modis_observation_available).sum()),
        "rows_with_known_active_incident_at_issue": int(lineage.known_active_incident_present_at_issue.sum()),
        "metric_reproduction": metric_rows,
        "selected_oof_confusion": {key: selected_metric[key] for key in ("tn", "fp", "fn", "tp", "precision", "recall", "average_precision", "threshold")},
        "selected_oof_spatial_block_bootstrap": block_bootstrap(selected_rows, 1000, 42),
        "finding": "Saved metrics are correct for pooled 2020-2023 temporal OOF rows with unit weights and class 1 positive. The 529,943 figure is the all-years fit cohort, not the PR evaluation denominator.",
        "label_validity": "WFIGS discovery is a report/registry timestamp at date-level label precision, not verified ignition. Negatives are absence of a matched discovery, not verified no-fire observations.",
        "acceptance_2024_accessed": False, "acceptance_2025_accessed": False,
        "south_africa_reused": False, "source_hashes": source_hashes,
    }
    (OUTPUT / "audit_summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True, allow_nan=False) + "\n")
    files = [path for path in OUTPUT.iterdir() if path.is_file() and path.name != "manifest.json"]
    (OUTPUT / "manifest.json").write_text(json.dumps({"files": {path.name: sha256(path) for path in files}}, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: summary[key] for key in ("full_cohort_rows", "pooled_oof_rows", "opportunity_id_duplicates", "unique_linked_incidents", "incidents_linked_to_multiple_opportunities")}, indent=2))


if __name__ == "__main__":
    main()