"""Prepare, score, label, evaluate, or verify the frozen South Africa holdout."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import random
from collections import defaultdict
from pathlib import Path
from typing import Callable, Iterable

import joblib
import matplotlib
import numpy as np
import pandas as pd
from matplotlib import pyplot as plt
from rasterio.warp import transform as transform_coordinates
from shapely.geometry import Point, box, shape
from shapely.ops import transform as transform_geometry
from sklearn.metrics import precision_recall_curve

from scripts.run_final_optimization_v2 import (
    atomic_csv,
    atomic_json,
    prepare_features,
    robustness_tables,
    score_metrics,
    sha256_file,
    verify_saved_artifacts,
)

matplotlib.use("Agg")

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = REPO_ROOT / "config" / "independent_holdout_v1.json"
SAMPLING_COLUMNS = [
    "sample_id", "scene_id", "region", "grid_x", "grid_y", "longitude",
    "latitude", "acquisition_time", "prediction_date", "sampling_probability",
]
FORBIDDEN_SAMPLING_TOKENS = ("label", "outcome", "quiet", "fire", "confidence", "score", "predicted")
SPECTRAL_COLUMNS = [f"reflectance_{index}" for index in range(285)]


def load_config(path: Path = DEFAULT_CONFIG) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def canonical_json_hash(value: object) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def validate_sampling_schema(frame: pd.DataFrame) -> None:
    if list(frame.columns) != SAMPLING_COLUMNS:
        raise ValueError(f"Sampling frame requires exact columns: {SAMPLING_COLUMNS}")
    forbidden = [column for column in frame.columns if any(token in column.lower() for token in FORBIDDEN_SAMPLING_TOKENS)]
    if forbidden:
        raise ValueError(f"Sampling frame contains outcome-derived columns: {forbidden}")
    if frame["sample_id"].duplicated().any():
        raise ValueError("Sampling frame has duplicate sample IDs.")


def scene_seed(scene_id: str, seed: int = 42) -> int:
    digest = hashlib.sha256(f"{seed}:{scene_id}".encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big", signed=False)


def transform_shapely(source: str, destination: str, geometry):
    def project(x, y, z=None):
        scalar = np.isscalar(x)
        longitudes = [x] if scalar else list(x)
        latitudes = [y] if scalar else list(y)
        transformed_x, transformed_y = transform_coordinates(source, destination, longitudes, latitudes)
        return (transformed_x[0], transformed_y[0]) if scalar else (transformed_x, transformed_y)

    return transform_geometry(project, geometry)


def candidate_grid_centers(geometry: dict, bounds_wgs84: list[float], grid_meters: int = 5000) -> list[dict]:
    footprint = shape(geometry)
    if footprint.geom_type not in {"Polygon", "MultiPolygon"}:
        raise ValueError(f"Unsupported EMIT footprint geometry: {footprint.geom_type}")
    clipped = footprint.intersection(box(*bounds_wgs84))
    if clipped.is_empty:
        return []
    projected = transform_shapely("EPSG:4326", "EPSG:6933", clipped)
    minimum_x, minimum_y, maximum_x, maximum_y = projected.bounds
    records = []
    for grid_x in range(math.floor(minimum_x / grid_meters), math.ceil(maximum_x / grid_meters)):
        for grid_y in range(math.floor(minimum_y / grid_meters), math.ceil(maximum_y / grid_meters)):
            center_x = (grid_x + 0.5) * grid_meters
            center_y = (grid_y + 0.5) * grid_meters
            if projected.covers(Point(center_x, center_y)):
                longitude, latitude = transform_coordinates("EPSG:6933", "EPSG:4326", [center_x], [center_y])
                records.append({"grid_x": grid_x, "grid_y": grid_y, "longitude": longitude[0], "latitude": latitude[0]})
    return sorted(records, key=lambda row: (row["grid_x"], row["grid_y"]))


def sample_scene_records(scene: dict, candidates: list[dict], config: dict) -> list[dict]:
    maximum = config["sampling"]["cells_per_scene"]
    count = min(maximum, len(candidates))
    if count == 0:
        return []
    indices = sorted(random.Random(scene_seed(scene["scene_id"], config["sampling"]["seed"])).sample(range(len(candidates)), count))
    acquisition = pd.Timestamp(scene["acquisition_time"])
    if acquisition.tzinfo is None:
        acquisition = acquisition.tz_localize("UTC")
    else:
        acquisition = acquisition.tz_convert("UTC")
    prediction_date = (acquisition.normalize() + pd.Timedelta(days=1)).date().isoformat()
    probability = count / len(candidates)
    return [{
        "sample_id": f"{config['sampling']['sample_id_prefix']}:{scene['scene_id']}:{candidate['grid_x']}:{candidate['grid_y']}",
        "scene_id": scene["scene_id"],
        "region": config["region"]["country"],
        **candidate,
        "acquisition_time": acquisition.isoformat(),
        "prediction_date": prediction_date,
        "sampling_probability": probability,
    } for candidate in (candidates[index] for index in indices)]


def exclude_canonical_overlap(records: list[dict], cohort: pd.DataFrame) -> tuple[list[dict], dict]:
    scene_column = "scene_id" if "scene_id" in cohort else "granule_id" if "granule_id" in cohort else None
    canonical_scenes = set(cohort[scene_column].dropna().astype(str)) if scene_column else set()
    required = {"grid_x", "grid_y", "prediction_date"}
    canonical_pairs = set()
    if required.issubset(cohort.columns):
        canonical_pairs = set(zip(cohort.grid_x.astype(int), cohort.grid_y.astype(int), cohort.prediction_date.astype(str)))
    kept = []
    scene_exclusions = pair_exclusions = 0
    for record in records:
        if str(record["scene_id"]) in canonical_scenes:
            scene_exclusions += 1
        elif (int(record["grid_x"]), int(record["grid_y"]), str(record["prediction_date"])) in canonical_pairs:
            pair_exclusions += 1
        else:
            kept.append(record)
    return kept, {"scene_record_exclusions": scene_exclusions, "cell_date_exclusions": pair_exclusions}


def deduplicate_physical_records(records: list[dict]) -> tuple[list[dict], int]:
    ordered = sorted(records, key=lambda row: (
        int(row["grid_x"]), int(row["grid_y"]), str(row["prediction_date"]),
        -pd.Timestamp(row["acquisition_time"]).value, str(row["scene_id"]),
    ))
    selected = {}
    for record in ordered:
        key = (int(record["grid_x"]), int(record["grid_y"]), str(record["prediction_date"]))
        selected.setdefault(key, record)
    result = sorted(selected.values(), key=lambda row: (row["prediction_date"], row["scene_id"], row["grid_x"], row["grid_y"]))
    return result, len(records) - len(result)


def query_earth_engine_scenes(config: dict) -> list[dict]:
    import ee
    from labels.build_matched_no_fire_controls import initialize_earth_engine

    initialize_earth_engine("pre-ignition-prediction")
    bounds = config["region"]["bounds_wgs84"]
    collection = (ee.ImageCollection(config["earth_engine"]["asset"])
                  .filterDate(config["earth_engine"]["start_inclusive"], config["earth_engine"]["end_exclusive"])
                  .filterBounds(ee.Geometry.Rectangle(bounds))
                  .sort(config["earth_engine"]["sort_property"]))
    identifiers = collection.aggregate_array("system:index").getInfo()
    times = collection.aggregate_array("system:time_start").getInfo()
    scenes = []
    for scene_id, milliseconds in zip(identifiers, times):
        image = ee.Image(f"{config['earth_engine']['asset']}/{scene_id}")
        scenes.append({
            "scene_id": str(scene_id),
            "acquisition_time": pd.Timestamp(milliseconds, unit="ms", tz="UTC").isoformat(),
            "geometry": image.geometry().getInfo(),
        })
    return sorted(scenes, key=lambda row: row["scene_id"])


def frozen_source_hashes(config_path: Path, config: dict) -> dict:
    paths = {
        config_path.relative_to(REPO_ROOT).as_posix(): config_path,
        "scripts/run_independent_holdout.py": Path(__file__),
        "scripts/run_final_optimization_v2.py": REPO_ROOT / "scripts" / "run_final_optimization_v2.py",
        "data/pipeline/extract_emit_onset.py": REPO_ROOT / "data" / "pipeline" / "extract_emit_onset.py",
        config["frozen_model"]["model"]: REPO_ROOT / config["frozen_model"]["model"],
        config["frozen_model"]["selection"]: REPO_ROOT / config["frozen_model"]["selection"],
        config["frozen_model"]["canonical_cohort"]: REPO_ROOT / config["frozen_model"]["canonical_cohort"],
    }
    return {relative: sha256_file(path) for relative, path in paths.items()}


def freeze_sampling_protocol(config_path: Path, config: dict, scenes: list[dict], processed_root: Path) -> tuple[pd.DataFrame, dict]:
    protocol_path = processed_root / "protocol.json"
    sampling_path = processed_root / "sampling_frame_before_features_and_labels.csv"
    if protocol_path.exists() or sampling_path.exists():
        raise FileExistsError("Protocol or sampling frame already exists; use --resume.")
    scene_months = {pd.Timestamp(scene["acquisition_time"]).month for scene in scenes}
    if len(scenes) != config["earth_engine"]["expected_metadata_only_scene_count"] or len(scene_months) != config["earth_engine"]["expected_metadata_only_month_count"]:
        raise ValueError("Earth Engine metadata inventory differs from the predeclared scene/month frame.")
    cohort = pd.read_csv(REPO_ROOT / config["frozen_model"]["canonical_cohort"])
    latest_issue = pd.Timestamp(config["earth_engine"]["latest_prediction_date"]).date()
    all_records = []
    excluded_late_scenes = 0
    empty_footprint_scenes = 0
    candidate_counts = {}
    for scene in scenes:
        issue = (pd.Timestamp(scene["acquisition_time"]).tz_convert("UTC").normalize() + pd.Timedelta(days=1)).date()
        if issue > latest_issue:
            excluded_late_scenes += 1
            continue
        candidates = candidate_grid_centers(scene["geometry"], config["region"]["bounds_wgs84"], config["sampling"]["grid_meters"])
        candidate_counts[scene["scene_id"]] = len(candidates)
        if not candidates:
            empty_footprint_scenes += 1
        all_records.extend(sample_scene_records(scene, candidates, config))
    without_overlap, overlap_audit = exclude_canonical_overlap(all_records, cohort)
    records, physical_duplicates = deduplicate_physical_records(without_overlap)
    frame = pd.DataFrame(records, columns=SAMPLING_COLUMNS)
    validate_sampling_schema(frame)
    processed_root.mkdir(parents=True, exist_ok=True)
    atomic_csv(sampling_path, frame)
    source_hashes = frozen_source_hashes(config_path, config)
    if source_hashes[config["frozen_model"]["model"]] != config["frozen_model"]["expected_model_sha256"]:
        raise ValueError("Frozen model hash differs from the configured trusted model.")
    protocol = {
        "experiment_id": config["experiment_id"],
        "status": "sampling_frame_frozen_before_features_and_labels",
        "scientific_config_sha256": sha256_file(config_path),
        "source_config_model_selection_cohort_hashes": source_hashes,
        "earth_engine_asset": config["earth_engine"]["asset"],
        "collection_scene_count": len(scenes),
        "collection_month_count": len(scene_months),
        "eligible_scene_count": len(candidate_counts),
        "excluded_late_scene_count": excluded_late_scenes,
        "empty_intersection_scene_count": empty_footprint_scenes,
        "candidate_cell_counts_sha256": canonical_json_hash(candidate_counts),
        "sampled_records_before_overlap_and_dedup": len(all_records),
        "canonical_overlap_audit": overlap_audit,
        "physical_duplicate_exclusions": physical_duplicates,
        "sampling_rows": len(frame),
        "sampling_frame_sha256": sha256_file(sampling_path),
        "sampling_frame_contains_outcomes": False,
        "raw_firms_files_read": False,
    }
    atomic_json(protocol_path, protocol)
    return frame, protocol


def validate_frozen_protocol(config_path: Path, config: dict, processed_root: Path) -> tuple[pd.DataFrame, dict]:
    protocol_path = processed_root / "protocol.json"
    sampling_path = processed_root / "sampling_frame_before_features_and_labels.csv"
    protocol = json.loads(protocol_path.read_text(encoding="utf-8"))
    frame = pd.read_csv(sampling_path)
    validate_sampling_schema(frame)
    if sha256_file(config_path) != protocol["scientific_config_sha256"] or sha256_file(sampling_path) != protocol["sampling_frame_sha256"]:
        raise ValueError("Frozen config or sampling frame was modified.")
    current = frozen_source_hashes(config_path, config)
    if current != protocol["source_config_model_selection_cohort_hashes"]:
        raise ValueError("A frozen source, model, selection, or cohort hash changed.")
    return frame, protocol


def extract_features(frame: pd.DataFrame, config: dict, processed_root: Path) -> pd.DataFrame:
    from data.pipeline.extract_emit_onset import extract_scene

    checkpoint_root = REPO_ROOT / config["extraction"]["features_by_scene_directory"]
    checkpoint_root.mkdir(parents=True, exist_ok=True)
    expected_ids = set(frame.sample_id.astype(str))
    checkpoint_frames = []
    for scene_id, rows in frame.groupby("scene_id", sort=True):
        path = checkpoint_root / f"{scene_id}.csv"
        expected_scene_ids = list(rows.sample_id.astype(str))
        if path.exists():
            extracted = pd.read_csv(path)
        else:
            extracted = extract_scene(str(scene_id), config["region"]["country"], len(rows), config["extraction"]["batch_size"], rows.to_dict("records"))
            if list(extracted.sample_id.astype(str)) != expected_scene_ids:
                extracted = extracted.set_index("sample_id").loc[expected_scene_ids].reset_index()
            atomic_csv(path, extracted)
        if list(extracted.sample_id.astype(str)) != expected_scene_ids:
            raise ValueError(f"Feature checkpoint IDs or order differ for scene {scene_id}.")
        checkpoint_frames.append(extracted)
    combined = pd.concat(checkpoint_frames, ignore_index=True) if checkpoint_frames else pd.DataFrame()
    if set(combined.sample_id.astype(str)) != expected_ids or len(combined) != len(frame) or combined.sample_id.duplicated().any():
        raise ValueError("Extracted features do not exactly cover the frozen sampling frame.")
    combined = combined.set_index("sample_id").loc[frame.sample_id.astype(str)].reset_index()
    acquisition = pd.to_datetime(combined.acquisition_time, utc=True)
    issue = pd.to_datetime(combined.prediction_date, utc=True)
    age = (issue - acquisition).dt.total_seconds() / 86400
    if not (age.gt(0) & age.le(config["quality"]["maximum_image_age_days"])).all():
        raise ValueError("Extracted features violate the frozen acquisition-age policy.")
    atomic_csv(processed_root / "features_all_sampled.csv", combined)
    side_effect = REPO_ROOT / config["extraction"]["canonical_scene_metadata_side_effect_directory"]
    atomic_json(processed_root / "extraction_side_effect_audit.json", {
        "expected_side_effect": "extract_scene writes legitimate prepared EMIT scene metadata",
        "directory": side_effect.relative_to(REPO_ROOT).as_posix(),
        "scene_ids": sorted(frame.scene_id.astype(str).unique()),
    })
    return combined


def quality_eligible(features: pd.DataFrame, config: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    missing_spectra = [column for column in SPECTRAL_COLUMNS if column not in features]
    if missing_spectra:
        raise ValueError("Extraction is missing calibrated spectral columns.")
    audit = features.copy()
    audit["nonmissing_spectral_bands"] = audit[SPECTRAL_COLUMNS].notna().sum(axis=1)
    audit["quality_eligible"] = (
        audit.inside_country.astype(str).str.lower().isin({"true", "1"})
        & audit.clear_fraction.ge(config["quality"]["minimum_clear_fraction"])
        & audit.vegetation_fraction.ge(config["quality"]["minimum_vegetation_fraction"])
        & audit.nonmissing_spectral_bands.ge(config["quality"]["minimum_nonmissing_spectral_bands"])
    )
    return audit.loc[audit.quality_eligible].copy(), audit


def assert_score_precedes_labels(artifact_root: Path) -> None:
    score_manifest = artifact_root / "score_manifest.json"
    label_outputs = [artifact_root / "labels_joined_predictions.csv", artifact_root / "label_audit.csv"]
    if any(path.exists() for path in label_outputs) and not score_manifest.exists():
        raise RuntimeError("Label artifacts exist without a frozen score manifest; refusing to continue.")


def freeze_scores(quality: pd.DataFrame, config: dict, processed_root: Path, artifact_root: Path) -> pd.DataFrame:
    assert_score_precedes_labels(artifact_root)
    score_path = artifact_root / "scores_frozen_before_labels.csv"
    manifest_path = artifact_root / "score_manifest.json"
    if score_path.exists() or manifest_path.exists():
        raise FileExistsError("Frozen scores already exist; use resume validation instead of rescoring.")
    model_root = REPO_ROOT / config["frozen_model"]["artifact_directory"]
    verification = verify_saved_artifacts(model_root)
    selection_path = REPO_ROOT / config["frozen_model"]["selection"]
    selection = json.loads(selection_path.read_text(encoding="utf-8"))
    threshold = float(config["frozen_model"]["threshold"])
    if abs(float(selection["threshold"]) - threshold) > 5e-10:
        raise ValueError("Configured threshold is not the frozen v2 threshold.")
    spectral = list(selection["feature_list"]["spectral"])
    selected_features = list(selection["feature_list"]["all"])
    prepared = prepare_features(quality, spectral)
    missing = sorted(set(selected_features) - set(prepared.columns))
    if missing:
        raise ValueError(f"Holdout extraction lacks selected model features: {missing}")
    model = joblib.load(REPO_ROOT / config["frozen_model"]["model"])
    scores = model.predict_proba(prepared[selected_features])[:, 1]
    frozen = quality[SAMPLING_COLUMNS].copy()
    frozen["score"] = scores
    frozen["predicted"] = frozen.score.ge(threshold)
    artifact_root.mkdir(parents=True, exist_ok=True)
    atomic_csv(score_path, frozen)
    input_path = processed_root / "quality_eligible_features.csv"
    atomic_csv(input_path, quality)
    manifest = {
        "status": "scores_frozen_before_any_firms_read_or_label_access",
        "threshold": threshold,
        "model_sha256": sha256_file(REPO_ROOT / config["frozen_model"]["model"]),
        "selection_sha256": sha256_file(selection_path),
        "input_features_sha256": sha256_file(input_path),
        "scores_sha256": sha256_file(score_path),
        "rows": len(frozen),
        "feature_list_sha256": canonical_json_hash(selected_features),
        "model_verification": verification,
        "joblib_trust": "trusted local frozen artifact only",
    }
    atomic_json(manifest_path, manifest)
    return frozen


def validate_frozen_scores(config: dict, processed_root: Path, artifact_root: Path) -> tuple[pd.DataFrame, dict]:
    score_path = artifact_root / "scores_frozen_before_labels.csv"
    manifest_path = artifact_root / "score_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    expected = {
        "model_sha256": sha256_file(REPO_ROOT / config["frozen_model"]["model"]),
        "selection_sha256": sha256_file(REPO_ROOT / config["frozen_model"]["selection"]),
        "input_features_sha256": sha256_file(processed_root / "quality_eligible_features.csv"),
        "scores_sha256": sha256_file(score_path),
    }
    for key, value in expected.items():
        if manifest.get(key) != value:
            raise ValueError(f"Frozen score integrity failure: {key}")
    if float(manifest["threshold"]) != float(config["frozen_model"]["threshold"]):
        raise ValueError("Frozen score threshold changed.")
    scores = pd.read_csv(score_path)
    if len(scores) != int(manifest["rows"]):
        raise ValueError("Frozen score row count changed.")
    model_root = REPO_ROOT / config["frozen_model"]["artifact_directory"]
    verify_saved_artifacts(model_root)
    selection = json.loads((REPO_ROOT / config["frozen_model"]["selection"]).read_text(encoding="utf-8"))
    features = pd.read_csv(processed_root / "quality_eligible_features.csv")
    prepared = prepare_features(features, list(selection["feature_list"]["spectral"]))
    model = joblib.load(REPO_ROOT / config["frozen_model"]["model"])
    reproduced = model.predict_proba(prepared[list(selection["feature_list"]["all"])])[:, 1]
    if list(features.sample_id.astype(str)) != list(scores.sample_id.astype(str)) or not np.allclose(reproduced, scores.score.to_numpy(dtype=float), rtol=0, atol=1e-10):
        raise ValueError("Frozen independent holdout scores do not reproduce from the trusted v2 model.")
    return scores, manifest


def load_firms_events(config: dict) -> tuple[set[tuple[int, int, pd.Timestamp]], dict]:
    bounds = config["region"]["bounds_wgs84"]
    buffer = config["firms"]["region_buffer_degrees"]
    events: set[tuple[int, int, pd.Timestamp]] = set()
    audits = []
    for specification in config["firms"]["files"]:
        path = REPO_ROOT / specification["path"]
        if path.stat().st_size != specification["expected_size_bytes"]:
            raise ValueError(f"Unexpected FIRMS file size: {path}")
        before = sha256_file(path)
        rows_read = retained = 0
        minimum_date = maximum_date = None
        for chunk in pd.read_csv(path, chunksize=200_000):
            required = {"latitude", "longitude", "acq_date", "confidence", "type"}
            if not required.issubset(chunk.columns):
                raise ValueError(f"FIRMS schema missing columns: {sorted(required - set(chunk.columns))}")
            rows_read += len(chunk)
            dates = pd.to_datetime(chunk.acq_date, errors="raise").dt.normalize()
            if not dates.dt.year.eq(specification["year"]).all():
                raise ValueError("A FIRMS file contains dates outside its declared year.")
            minimum_date = dates.min() if minimum_date is None else min(minimum_date, dates.min())
            maximum_date = dates.max() if maximum_date is None else max(maximum_date, dates.max())
            confidence = chunk.confidence.astype(str).str.lower().str.strip()
            mask = (chunk.type.eq(config["target"]["type"]) & confidence.isin(config["target"]["confidence_codes"])
                    & chunk.longitude.between(bounds[0] - buffer, bounds[2] + buffer)
                    & chunk.latitude.between(bounds[1] - buffer, bounds[3] + buffer))
            selected = chunk.loc[mask, ["longitude", "latitude"]]
            selected_dates = dates.loc[mask]
            eastings, northings = transform_coordinates(
                "EPSG:4326", "EPSG:6933", selected.longitude.tolist(), selected.latitude.tolist()
            )
            for east, north, day in zip(eastings, northings, selected_dates):
                events.add((math.floor(east / config["sampling"]["grid_meters"]), math.floor(north / config["sampling"]["grid_meters"]), day))
            retained += int(mask.sum())
        after = sha256_file(path)
        if before != after:
            raise ValueError("A FIRMS source changed while it was being read.")
        audits.append({"path": specification["path"], "size_bytes": path.stat().st_size, "sha256_before": before, "sha256_after": after,
                       "rows_read": rows_read, "retained_rows_before_cell_day_dedup": retained,
                       "minimum_date": minimum_date.date().isoformat(), "maximum_date": maximum_date.date().isoformat()})
    return events, {"files": audits, "unique_type0_nominal_high_cell_days": len(events)}


def label_from_events(grid_x: int, grid_y: int, issue: object, events: set[tuple[int, int, pd.Timestamp]], lookback_days: int = 30, outcome_days: int = 7) -> tuple[bool, int]:
    issue_day = pd.Timestamp(issue).normalize()
    quiet_start = issue_day - pd.Timedelta(days=lookback_days)
    quiet = not any((grid_x + dx, grid_y + dy, day) in events
                    for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                    for day in pd.date_range(quiet_start, issue_day - pd.Timedelta(days=1)))
    label = int(any((grid_x, grid_y, day) in events for day in pd.date_range(issue_day, issue_day + pd.Timedelta(days=outcome_days - 1))))
    return quiet, label


def join_labels(scores: pd.DataFrame, events: set[tuple[int, int, pd.Timestamp]], config: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    verified_start = pd.Timestamp(config["firms"]["verified_date_start_inclusive"])
    verified_end = pd.Timestamp(config["firms"]["verified_date_end_exclusive"])
    rows = []
    for record in scores.to_dict("records"):
        issue = pd.Timestamp(record["prediction_date"])
        if issue - pd.Timedelta(days=config["target"]["quiet_lookback_days"]) < verified_start or issue + pd.Timedelta(days=config["target"]["outcome_days"]) > verified_end:
            raise ValueError("A label interval falls outside the verified FIRMS date coverage.")
        quiet, label = label_from_events(int(record["grid_x"]), int(record["grid_y"]), issue, events,
                                         config["target"]["quiet_lookback_days"], config["target"]["outcome_days"])
        rows.append({**record, "quiet": quiet, "label": label})
    audit = pd.DataFrame(rows)
    evaluation = audit.loc[audit.quiet].copy()
    return audit, evaluation


def acceptance_decision(metrics: dict, frame: pd.DataFrame, config: dict) -> dict:
    positives = int(frame.label.sum())
    negatives = int(len(frame) - positives)
    acquisition_groups = int(pd.to_datetime(frame.acquisition_time, utc=True).dt.date.nunique())
    both_classes = bool(frame.label.nunique() == 2)
    checks = {
        "precision_at_least_minimum": bool(metrics["precision"] >= config["acceptance"]["minimum_precision"]),
        "recall_at_least_minimum": bool(metrics["recall"] >= config["acceptance"]["minimum_recall"]),
        "minimum_positive_support": bool(positives >= config["acceptance"]["minimum_positives"]),
        "minimum_negative_support": bool(negatives >= config["acceptance"]["minimum_negatives"]),
        "minimum_acquisition_date_groups": bool(acquisition_groups >= config["acceptance"]["minimum_acquisition_date_groups"]),
        "both_classes_present": both_classes,
    }
    return {"accepted": bool(all(checks.values())), "checks": checks, "positives": positives, "negatives": negatives,
            "acquisition_date_groups": acquisition_groups, "group_definition": "UTC acquisition date; same-day overpasses treated as dependent"}


def group_bootstrap(frame: pd.DataFrame, threshold: float, replicates: int, seed: int) -> dict:
    data = frame.copy()
    data["_group"] = pd.to_datetime(data.acquisition_time, utc=True).dt.date.astype(str)
    groups = sorted(data._group.unique())
    grouped = {group: data.loc[data._group.eq(group)] for group in groups}
    rng = np.random.default_rng(seed)
    values = defaultdict(list)
    invalid = defaultdict(int)
    for _ in range(replicates):
        sampled = pd.concat([grouped[group] for group in rng.choice(groups, len(groups), replace=True)], ignore_index=True)
        labels = sampled.label.to_numpy(dtype=int)
        scores = sampled.score.to_numpy(dtype=float)
        metrics = score_metrics(labels, scores, threshold)
        denominators = {"precision": metrics["tp"] + metrics["fp"], "recall": metrics["tp"] + metrics["fn"],
                        "f1": 2 * metrics["tp"] + metrics["fp"] + metrics["fn"]}
        for name in ("precision", "recall", "f1"):
            if denominators[name] == 0:
                invalid[name] += 1
            else:
                values[name].append(float(metrics[name]))
    return {name: {"percentile_95": [float(np.percentile(values[name], 2.5)), float(np.percentile(values[name], 97.5))] if values[name] else None,
                   "valid_replicates": len(values[name]), "invalid_denominator_replicates": invalid[name]}
            for name in ("precision", "recall", "f1")}


def save_holdout_figures(frame: pd.DataFrame, metrics: dict, threshold: float, figure_root: Path) -> None:
    figure_root.mkdir(parents=True, exist_ok=True)
    labels = frame.label.to_numpy(dtype=int)
    scores = frame.score.to_numpy(dtype=float)
    precision, recall, _ = precision_recall_curve(labels, scores)
    figure, axis = plt.subplots(figsize=(7, 5))
    axis.plot(recall, precision, color="#176b5b", linewidth=2)
    axis.scatter([metrics["recall"]], [metrics["precision"]], color="#b83b2e", zorder=3, label="Frozen v2 threshold")
    axis.set(xlabel="Recall", ylabel="Precision", title="Independent holdout precision-recall (descriptive only)", xlim=(0, 1), ylim=(0, 1))
    axis.legend(); figure.tight_layout()
    figure.savefig(figure_root / "independent_holdout_precision_recall.png", dpi=180); plt.close(figure)
    matrix = np.array([[metrics["tn"], metrics["fp"]], [metrics["fn"], metrics["tp"]]])
    figure, axis = plt.subplots(figsize=(5, 4)); image = axis.imshow(matrix, cmap="YlGn")
    for row in range(2):
        for column in range(2):
            axis.text(column, row, str(matrix[row, column]), ha="center", va="center")
    axis.set(xticks=[0, 1], yticks=[0, 1], xticklabels=["Predicted 0", "Predicted 1"], yticklabels=["Actual 0", "Actual 1"], title="Independent holdout confusion matrix")
    figure.colorbar(image, ax=axis); figure.tight_layout()
    figure.savefig(figure_root / "independent_holdout_confusion_matrix.png", dpi=180); plt.close(figure)


def evaluate_once(evaluation: pd.DataFrame, config: dict, artifact_root: Path, figure_root: Path) -> dict:
    started = artifact_root / "evaluation_started.json"
    complete = artifact_root / "evaluation_complete.json"
    if started.exists() and not complete.exists():
        raise RuntimeError("Evaluation was started but not completed; automatic rescore is forbidden.")
    if complete.exists():
        raise FileExistsError("Independent holdout evaluation is already complete.")
    atomic_json(started, {"status": "started_once", "labels_joined_predictions_sha256": sha256_file(artifact_root / "labels_joined_predictions.csv")})
    threshold = float(config["frozen_model"]["threshold"])
    labels = evaluation.label.to_numpy(dtype=int)
    scores = evaluation.score.to_numpy(dtype=float)
    metrics = score_metrics(labels, scores, threshold)
    metrics["prevalence"] = float(labels.mean())
    acceptance = acceptance_decision(metrics, evaluation, config)
    bootstrap = group_bootstrap(evaluation, threshold, config["bootstrap"]["replicates"], config["bootstrap"]["seed"])
    acquisition_dates = pd.to_datetime(evaluation.acquisition_time, utc=True).dt.date.astype(str)
    report = {
        **metrics,
        "acceptance": acceptance,
        "threshold_source": config["frozen_model"]["selection"],
        "threshold_changed": False,
        "evaluation_once": True,
        "independent_incident_count": None,
        "independent_incident_count_known": False,
        "unique_positive_cell_dates": int(evaluation.loc[evaluation.label.eq(1), ["grid_x", "grid_y", "prediction_date"]].drop_duplicates().shape[0]),
        "positive_acquisition_date_groups": int(acquisition_dates[evaluation.label.eq(1)].nunique()),
        "positive_scenes": int(evaluation.loc[evaluation.label.eq(1), "scene_id"].nunique()),
        "support_note": "Cell-dates, acquisition-date groups, and scenes are not independent wildfire incident counts.",
        "pr_curve_use": "descriptive_only_not_threshold_selection",
    }
    atomic_json(artifact_root / "evaluation.json", report)
    atomic_csv(artifact_root / "predictions.csv", evaluation)
    atomic_json(artifact_root / "bootstrap.json", bootstrap)
    atomic_csv(artifact_root / "robustness.csv", robustness_tables(evaluation.assign(split_group=acquisition_dates), threshold))
    save_holdout_figures(evaluation, metrics, threshold, figure_root)
    atomic_json(complete, {"status": "complete", "evaluation_sha256": sha256_file(artifact_root / "evaluation.json"),
                           "predictions_sha256": sha256_file(artifact_root / "predictions.csv"),
                           "bootstrap_sha256": sha256_file(artifact_root / "bootstrap.json")})
    return report


def verify_outputs(config_path: Path, config: dict, processed_root: Path, artifact_root: Path) -> dict:
    frame, _ = validate_frozen_protocol(config_path, config, processed_root)
    scores, manifest = validate_frozen_scores(config, processed_root, artifact_root)
    labels_path = artifact_root / "labels_joined_predictions.csv"
    evaluation_path = artifact_root / "evaluation.json"
    complete_path = artifact_root / "evaluation_complete.json"
    labels = pd.read_csv(labels_path)
    evaluation = json.loads(evaluation_path.read_text(encoding="utf-8"))
    complete = json.loads(complete_path.read_text(encoding="utf-8"))
    if complete["evaluation_sha256"] != sha256_file(evaluation_path) or complete["predictions_sha256"] != sha256_file(artifact_root / "predictions.csv") or complete["bootstrap_sha256"] != sha256_file(artifact_root / "bootstrap.json"):
        raise ValueError("Completed evaluation artifact hash mismatch.")
    if list(scores.sample_id.astype(str)) != list(labels.sample_id.astype(str)):
        raise ValueError("Labels no longer join exactly to frozen scores.")
    eligible = labels.loc[labels.quiet.astype(str).str.lower().isin({"true", "1"})]
    reproduced = score_metrics(eligible.label.to_numpy(dtype=int), eligible.score.to_numpy(dtype=float), manifest["threshold"])
    for key, value in reproduced.items():
        if isinstance(value, (int, float)) and not np.isclose(float(value), float(evaluation[key]), rtol=0, atol=1e-12, equal_nan=True):
            raise ValueError(f"Evaluation does not reproduce: {key}")
    return {"verified": True, "sampling_rows": len(frame), "scored_rows": len(scores), "evaluation_rows": len(eligible), "no_earth_engine_or_firms_access": True}


def run(config_path: Path = DEFAULT_CONFIG, prepare_only: bool = False, resume: bool = False,
        verify_only: bool = False, scene_provider: Callable[[dict], list[dict]] = query_earth_engine_scenes,
        event_loader: Callable[[dict], tuple[set, dict]] = load_firms_events) -> dict:
    config_path = config_path.resolve()
    config = load_config(config_path)
    processed_root = REPO_ROOT / config["outputs"]["prepared"]
    artifact_root = REPO_ROOT / config["outputs"]["artifacts"]
    figure_root = REPO_ROOT / config["outputs"]["figures"]
    if verify_only:
        return verify_outputs(config_path, config, processed_root, artifact_root)
    protocol_path = processed_root / "protocol.json"
    if protocol_path.exists():
        frame, protocol = validate_frozen_protocol(config_path, config, processed_root)
    else:
        if resume:
            raise FileNotFoundError("Cannot resume before protocol freeze.")
        scenes = scene_provider(config)
        frame, protocol = freeze_sampling_protocol(config_path, config, scenes, processed_root)
    if prepare_only:
        return {"prepared": True, "rows": len(frame), "protocol": protocol}
    assert_score_precedes_labels(artifact_root)
    score_manifest = artifact_root / "score_manifest.json"
    if score_manifest.exists():
        scores, _ = validate_frozen_scores(config, processed_root, artifact_root)
    else:
        features = extract_features(frame, config, processed_root)
        quality, audit = quality_eligible(features, config)
        atomic_csv(processed_root / "quality_audit_before_labels.csv", audit)
        scores = freeze_scores(quality, config, processed_root, artifact_root)
    labels_path = artifact_root / "labels_joined_predictions.csv"
    if labels_path.exists():
        joined = pd.read_csv(labels_path)
        labels = joined.loc[joined.quiet.astype(str).str.lower().isin({"true", "1"})].copy()
    else:
        events, firms_audit = event_loader(config)
        joined, labels = join_labels(scores, events, config)
        atomic_json(artifact_root / "firms_source_audit.json", firms_audit)
        atomic_csv(artifact_root / "label_audit.csv", joined)
        atomic_csv(labels_path, joined)
    if (artifact_root / "evaluation_complete.json").exists():
        return verify_outputs(config_path, config, processed_root, artifact_root)
    evaluation = evaluate_once(labels, config, artifact_root, figure_root)
    return {"completed": True, "evaluation": evaluation}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--prepare-only", action="store_true", help="Freeze metadata-only sampling without feature or label access.")
    modes.add_argument("--verify-only", action="store_true", help="Reproduce saved scores and metrics without Earth Engine or FIRMS.")
    parser.add_argument("--resume", action="store_true", help="Require and validate an existing frozen protocol before continuing.")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    arguments = parser.parse_args()
    result = run(arguments.config, arguments.prepare_only, arguments.resume, arguments.verify_only)
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()