"""Build the versioned Dataset V2 development cohort.

External operations are explicit. There is no default all-in-one mode and no
development command reads acceptance labels.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import random
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable, Iterator, Mapping, Sequence

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = REPO_ROOT / "config" / "dataset_v2.json"
SEALED_RELATIVE = Path("data/raw/dataset_v2/acceptance_sealed/2024.jsonl")
FORBIDDEN_LEGACY_PARTS = {
    ("artifacts", "independent_holdout_v1"),
    ("data", "processed", "independent_holdout_v1"),
}
REQUIRED_INCIDENT_FIELDS = (
    "OBJECTID", "UniqueFireIdentifier", "FireDiscoveryDateTime",
    "IncidentTypeCategory", "IncidentTypeKind", "InitialLatitude",
    "InitialLongitude", "FireCauseGeneral", "FireCauseSpecific",
    "DiscoveryAcres", "ContainmentDateTime",
)


def load_config(path: Path = CONFIG_PATH) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def sha256_json(value: object) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def atomic_text(path: Path, value: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(value, encoding="utf-8")
    os.replace(temporary, path)


def atomic_json(path: Path, value: object) -> None:
    atomic_text(path, json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")


def atomic_csv(path: Path, frame: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    frame.to_csv(temporary, index=False)
    os.replace(temporary, path)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def assert_isolated_path(path: Path) -> None:
    normalized = tuple(part.lower() for part in path.resolve().parts)
    for forbidden in FORBIDDEN_LEGACY_PARTS:
        lowered = tuple(part.lower() for part in forbidden)
        if any(normalized[index:index + len(lowered)] == lowered
               for index in range(len(normalized) - len(lowered) + 1)):
            raise ValueError(f"Dataset V2 cannot access legacy sealed path: {path}")


def issue_dates(year: int) -> list[date]:
    start = date(year, 5, 1)
    end = date(year, 10, 31)
    return [start + timedelta(days=offset) for offset in range((end - start).days + 1)]


def inclusion_probability(sample_count: int, candidate_cells: int, dates_per_year: int = 184) -> float:
    population = candidate_cells * dates_per_year
    if sample_count <= 0 or candidate_cells <= 0 or sample_count > population:
        raise ValueError("Sample size must be positive and no larger than the cell/date population.")
    return sample_count / population


def freeze_uniform_opportunities(
    cells: pd.DataFrame,
    year: int,
    sample_count: int,
    seed: int = 42,
) -> pd.DataFrame:
    """Uniformly sample integer cell/date positions before any label access."""
    required = {"cell_id", "grid_x", "grid_y", "longitude", "latitude", "state"}
    if not required.issubset(cells.columns) or cells.cell_id.duplicated().any():
        raise ValueError("Candidate cells must have unique IDs and complete grid metadata.")
    dates = issue_dates(year)
    population = len(cells) * len(dates)
    if sample_count > population:
        raise ValueError("Requested sample exceeds available opportunities.")
    positions = random.Random(seed + year).sample(range(population), sample_count)
    cell_positions = np.asarray(positions, dtype=np.int64) // len(dates)
    date_positions = np.asarray(positions, dtype=np.int64) % len(dates)
    selected = cells.iloc[cell_positions].reset_index(drop=True).copy()
    selected["issue_date"] = [dates[index].isoformat() for index in date_positions]
    selected["sample_id"] = [f"{year}:{cell}:{day}" for cell, day in zip(selected.cell_id, selected.issue_date)]
    selected["year"] = year
    selected["sampling_seed"] = seed + year
    selected["candidate_cells"] = len(cells)
    selected["inclusion_probability"] = inclusion_probability(sample_count, len(cells), len(dates))
    if selected.sample_id.duplicated().any():
        raise AssertionError("Uniform sampling produced duplicate opportunities.")
    return selected.sort_values("sample_id").reset_index(drop=True)


def geometry_snapshot_from_ee(config: dict) -> dict:
    """Initialize EE only inside the explicit preparation runner."""
    import ee

    ee.Initialize(project=config["earth_engine_project"])
    states = config["population"]["states"]
    collection = (ee.FeatureCollection(config["sources"]["states"]["dataset"])
                  .filter(ee.Filter.inList("STUSPS", states)))
    payload = collection.select(["STUSPS", "NAME"]).getInfo()
    found = sorted(feature["properties"]["STUSPS"] for feature in payload["features"])
    if found != sorted(states):
        raise ValueError(f"State snapshot mismatch: expected {states}, found {found}")
    return {
        "dataset": config["sources"]["states"]["dataset"],
        "retrieved_utc": utc_now(),
        "features": payload["features"],
    }


def candidate_cells_from_snapshot(snapshot: Mapping, cell_size_m: int = 5000) -> pd.DataFrame:
    """Create EPSG:6933 cell centers contained by the frozen state polygons."""
    from rasterio.warp import transform, transform_geom
    from shapely.geometry import Point, shape

    records: list[dict] = []
    seen: set[tuple[int, int]] = set()
    for feature in snapshot["features"]:
        state = feature["properties"]["STUSPS"]
        projected = shape(transform_geom("EPSG:4326", "EPSG:6933", feature["geometry"]))
        minimum_x, minimum_y, maximum_x, maximum_y = projected.bounds
        first_x = math.floor(minimum_x / cell_size_m) * cell_size_m + cell_size_m / 2
        first_y = math.floor(minimum_y / cell_size_m) * cell_size_m + cell_size_m / 2
        xs = np.arange(first_x, maximum_x, cell_size_m)
        ys = np.arange(first_y, maximum_y, cell_size_m)
        for grid_x in xs:
            for grid_y in ys:
                key = (int(grid_x), int(grid_y))
                if key in seen or not projected.covers(Point(grid_x, grid_y)):
                    continue
                longitude, latitude = transform("EPSG:6933", "EPSG:4326", [grid_x], [grid_y])
                seen.add(key)
                records.append({
                    "cell_id": f"6933:{key[0]}:{key[1]}", "grid_x": key[0], "grid_y": key[1],
                    "longitude": longitude[0], "latitude": latitude[0], "state": state,
                })
    if not records:
        raise ValueError("Frozen geometry produced no candidate cells.")
    return pd.DataFrame(records).sort_values("cell_id").reset_index(drop=True)


def prepare_only(config: dict, resume: bool = False) -> None:
    root = REPO_ROOT / config["paths"]["processed_root"]
    geometry_path = root / "frozen" / "western_states_2018.geojson"
    cells_path = root / "frozen" / "candidate_cells.csv"
    if resume and geometry_path.exists() and cells_path.exists():
        snapshot = json.loads(geometry_path.read_text(encoding="utf-8"))
        cells = pd.read_csv(cells_path)
    else:
        snapshot = geometry_snapshot_from_ee(config)
        cells = candidate_cells_from_snapshot(snapshot, config["population"]["grid"]["cell_size_m"])
        atomic_json(geometry_path, snapshot)
        atomic_csv(cells_path, cells)
    years = sum(config["population"]["years"].values(), [])
    sample_hashes: dict[str, str] = {}
    for year in years:
        sample_path = root / "frozen" / "samples" / f"{year}.csv"
        if not (resume and sample_path.exists()):
            samples = freeze_uniform_opportunities(cells, year, config["population"]["samples_per_year"], config["seed"])
            atomic_csv(sample_path, samples)
        sample_hashes[str(year)] = sha256_file(sample_path)
    manifest = {
        "version": config["version"], "created_utc": utc_now(), "labels_accessed": False,
        "config_sha256": sha256_file(CONFIG_PATH), "geometry_sha256": sha256_file(geometry_path),
        "candidate_cells_sha256": sha256_file(cells_path), "candidate_cells": len(cells),
        "sample_sha256": sample_hashes,
    }
    atomic_json(root / "frozen" / "sampling_manifest.json", manifest)
    atomic_json(REPO_ROOT / config["paths"]["raw_root"] / "source_manifest.json", {
        "version": config["version"], "created_utc": utc_now(),
        "config_sha256": sha256_file(CONFIG_PATH), "geometry_sha256": sha256_file(geometry_path),
        "sources": config["sources"], "incident_labels_accessed": False,
    })


def arcgis_params(config: dict, year: int, *, count_only: bool, offset: int = 0) -> dict:
    source = config["sources"]["wfigs"]
    parameters: dict[str, object] = {
        "f": "json", "where": source["where"].format(year=year, next_year=year + 1),
    }
    if count_only:
        parameters["returnCountOnly"] = "true"
    else:
        parameters.update({
            "outFields": ",".join(source["out_fields"]), "returnGeometry": "true",
            "outSR": source["request_out_sr"], "orderByFields": config["incidents"]["query"]["order_by"],
            "resultOffset": offset, "resultRecordCount": source["page_size"],
        })
    return parameters


def _response_json(session, url: str, parameters: dict) -> dict:
    response = session.get(url + "/query", params=parameters, timeout=120)
    response.raise_for_status()
    payload = response.json()
    if "error" in payload:
        raise ValueError(f"ArcGIS response error: {payload['error']}")
    return payload


def iter_arcgis_incidents(session, config: dict, year: int) -> Iterator[dict]:
    source = config["sources"]["wfigs"]
    url = source["service_url"]
    count_payload = _response_json(session, url, arcgis_params(config, year, count_only=True))
    expected = count_payload.get("count")
    if not isinstance(expected, int) or expected < 0:
        raise ValueError("ArcGIS count prequery did not return an integer count.")
    seen_object_ids: set[int] = set()
    received = 0
    while received < expected:
        payload = _response_json(session, url, arcgis_params(config, year, count_only=False, offset=received))
        features = payload.get("features")
        if not isinstance(features, list) or not features:
            raise ValueError("ArcGIS pagination ended before the exact prequery count.")
        for feature in features:
            attributes = feature.get("attributes", {})
            missing = set(REQUIRED_INCIDENT_FIELDS) - set(attributes)
            if missing:
                raise ValueError(f"ArcGIS schema missing fields: {sorted(missing)}")
            object_id = attributes["OBJECTID"]
            if object_id in seen_object_ids:
                raise ValueError(f"Duplicate ArcGIS OBJECTID: {object_id}")
            seen_object_ids.add(object_id)
            yield feature
        received += len(features)
        if received < expected and not payload.get("exceededTransferLimit", False):
            raise ValueError("ArcGIS page stopped without exceededTransferLimit before expected count.")
        if received >= expected and payload.get("exceededTransferLimit", False):
            raise ValueError("ArcGIS exceededTransferLimit remained true at the expected count.")
    if received != expected:
        raise ValueError(f"ArcGIS count mismatch: expected {expected}, received {received}")


def _parse_arcgis_datetime(value: object) -> datetime:
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(float(value) / 1000, timezone.utc)
    parsed = pd.to_datetime(value, utc=True, errors="raise")
    return parsed.to_pydatetime()


def normalize_incident(feature: Mapping, year: int) -> dict:
    attributes = dict(feature["attributes"])
    discovered = _parse_arcgis_datetime(attributes["FireDiscoveryDateTime"])
    geometry = feature.get("geometry") or {}
    longitude = geometry.get("x", attributes.get("InitialLongitude"))
    latitude = geometry.get("y", attributes.get("InitialLatitude"))
    if discovered.year != year or not (-180 <= float(longitude) <= 180) or not (-90 <= float(latitude) <= 90):
        raise ValueError("Incident has invalid coordinates or a discovery date outside the query year.")
    attributes.update({
        "discovery_utc": discovered.isoformat(), "longitude": float(longitude), "latitude": float(latitude),
    })
    return attributes


def deduplicate_incidents(records: Iterable[Mapping]) -> list[dict]:
    valid = [dict(record) for record in records if str(record.get("UniqueFireIdentifier") or "").strip()]
    valid.sort(key=lambda record: (record["discovery_utc"], int(record["OBJECTID"])))
    earliest: dict[str, dict] = {}
    for record in valid:
        earliest.setdefault(str(record["UniqueFireIdentifier"]), record)
    return sorted(earliest.values(), key=lambda record: (record["discovery_utc"], int(record["OBJECTID"])))


def download_incident_year(config: dict, year: int, session=None) -> dict:
    import requests

    session = session or requests.Session()
    raw_root = REPO_ROOT / config["paths"]["raw_root"]
    acceptance_years = set(config["population"]["years"]["acceptance"])
    output = (REPO_ROOT / config["paths"]["acceptance_sealed"] if year in acceptance_years
              else raw_root / "development" / f"{year}.jsonl")
    records = [normalize_incident(feature, year) for feature in iter_arcgis_incidents(session, config, year)]
    deduplicated = deduplicate_incidents(records)
    atomic_text(output, "".join(json.dumps(record, sort_keys=True, allow_nan=False) + "\n" for record in deduplicated))
    metadata = {
        "year": year, "retrieved_utc": utc_now(), "records_downloaded": len(records),
        "records_after_incident_deduplication": len(deduplicated), "sha256": sha256_file(output),
        "service": config["sources"]["wfigs"], "sealed_acceptance": year in acceptance_years,
    }
    atomic_json(output.with_suffix(".metadata.json"), metadata)
    return metadata


def download_incidents(config: dict, years: Sequence[int]) -> None:
    manifest: dict[str, object] = {"created_utc": utc_now(), "years": {}}
    for year in years:
        manifest["years"][str(year)] = download_incident_year(config, year)
    atomic_json(REPO_ROOT / config["paths"]["raw_root"] / "incident_download_manifest.json", manifest)


def predictor_end_date(issue: date, cutoff_days: int = 2) -> date:
    return issue - timedelta(days=cutoff_days)


def assert_predictor_dates(issue: date, source_dates: Iterable[date], cutoff_days: int = 2) -> None:
    cutoff = predictor_end_date(issue, cutoff_days)
    if any(source_date > cutoff for source_date in source_dates):
        raise ValueError(f"Predictor source date exceeds the issue-{cutoff_days}-day cutoff.")


def observation_eligible(num_observations: object, m5_valid: object, m7_valid: object) -> bool:
    if num_observations is None or m5_valid is None or m7_valid is None:
        raise ValueError("Observation-opportunity fields cannot be null.")
    return bool(float(num_observations) > 0 and bool(m5_valid) and bool(m7_valid))


def checkpoint_signature(config_path: Path, source_manifest: Path, sampling_manifest: Path) -> dict:
    for path in (config_path, source_manifest, sampling_manifest):
        assert_isolated_path(path)
        if not path.exists():
            raise FileNotFoundError(path)
    return {
        "config_sha256": sha256_file(config_path),
        "source_manifest_sha256": sha256_file(source_manifest),
        "sampling_manifest_sha256": sha256_file(sampling_manifest),
    }


def verify_checkpoint(path: Path, expected_signature: Mapping) -> dict:
    checkpoint = json.loads(path.read_text(encoding="utf-8"))
    if checkpoint.get("signature") != dict(expected_signature):
        raise ValueError(f"Feature checkpoint signature mismatch: {path}")
    data_path = path.parent / checkpoint["data_file"]
    if sha256_file(data_path) != checkpoint.get("data_sha256"):
        raise ValueError(f"Feature checkpoint data hash mismatch: {data_path}")
    return checkpoint


def _ee_feature_image(ee, issue: date, config: dict):
    """Construct only pre-cutoff predictor imagery; issue-day VIIRS stays separate."""
    cutoff = predictor_end_date(issue, config["features"]["predictor_cutoff_days"])
    end = ee.Date(cutoff.isoformat()).advance(1, "day")
    era = ee.ImageCollection(config["sources"]["era5"]["dataset"])
    smap = ee.ImageCollection(config["sources"]["smap"]["dataset"])
    images = []
    for window in config["features"]["era5_windows_days"]:
        collection = era.filterDate(end.advance(-window, "day"), end)
        images.append(collection.select(config["features"]["era5_variables"]).mean().rename(
            [f"era5_{name}_mean_{window}d" for name in config["features"]["era5_variables"]]))
        images.append(collection.select("total_precipitation_sum").sum().rename(f"era5_rain_sum_{window}d"))
        temperature = collection.select("temperature_2m_max").max().rename(f"era5_temperature_max_{window}d")
        wind = collection.map(lambda image: image.expression(
            "sqrt(u*u + v*v)", {"u": image.select("u_component_of_wind_10m"), "v": image.select("v_component_of_wind_10m")}
        ).rename("wind_speed")).max().rename(f"era5_wind_speed_max_{window}d")
        vpd = collection.map(lambda image: image.expression(
            "max(0, 0.6108*exp(17.27*(t-273.15)/((t-273.15)+237.3))-0.6108*exp(17.27*(d-273.15)/((d-273.15)+237.3)))",
            {"t": image.select("temperature_2m"), "d": image.select("dewpoint_temperature_2m")},
        ).rename("vpd")).max().rename(f"era5_vpd_max_{window}d")
        images.extend([temperature, wind, vpd])
    for window in config["features"]["smap_windows_days"]:
        images.append(smap.filterDate(end.advance(-window, "day"), end).select(
            config["features"]["smap_variables"]).mean().rename(
                [f"smap_{name}_mean_{window}d" for name in config["features"]["smap_variables"]]))
    elevation = ee.Image(config["sources"]["srtm"]["dataset"]).select("elevation")
    slope = ee.Terrain.slope(elevation).rename("slope")
    modis_year = issue.year - config["sources"]["modis"]["lag_years"]
    modis = ee.ImageCollection(config["sources"]["modis"]["dataset"]).filter(
        ee.Filter.calendarRange(modis_year, modis_year, "year")).first().select("LC_Type1").rename("modis_landcover_lag2")
    vegetation = modis.remap([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 14], [1] * 12, 0).rename("modis_vegetation_lag2")
    return ee.Image.cat(images + [elevation, slope, modis, vegetation])


def _ee_observation_image(ee, issue: date, config: dict):
    viirs = (ee.ImageCollection(config["sources"]["viirs"]["dataset"])
             .filterDate(issue.isoformat(), (issue + timedelta(days=1)).isoformat())
             .sort("system:time_start").first())
    m5 = viirs.select("M5").rename("viirs_m5_audit")
    m7 = viirs.select("M7").rename("viirs_m7_audit")
    ndvi = m7.subtract(m5).divide(m7.add(m5)).rename("viirs_ndvi_audit")
    observed = (viirs.select("num_observations_1km").gt(0)
                .And(m5.mask().gt(0)).And(m7.mask().gt(0)).rename("observation_opportunity"))
    return ee.Image.cat([observed, m5, m7, ndvi])


def extract_features(config: dict, years: Sequence[int], resume: bool = False) -> None:
    import ee

    ee.Initialize(project=config["earth_engine_project"])
    processed = REPO_ROOT / config["paths"]["processed_root"]
    raw_manifest = REPO_ROOT / config["paths"]["raw_root"] / "source_manifest.json"
    sampling_manifest = processed / "frozen" / "sampling_manifest.json"
    signature = checkpoint_signature(CONFIG_PATH, raw_manifest, sampling_manifest)
    for year in years:
        samples_path = processed / "frozen" / "samples" / f"{year}.csv"
        samples = pd.read_csv(samples_path)
        for issue_text, date_rows in samples.groupby("issue_date", sort=True):
            issue = date.fromisoformat(issue_text)
            for start in range(0, len(date_rows), config["extraction"]["batch_size"]):
                rows = date_rows.iloc[start:start + config["extraction"]["batch_size"]]
                batch_id = f"{year}_{issue:%Y%m%d}_{start:06d}"
                checkpoint_path = processed / "checkpoints" / f"{batch_id}.json"
                if resume and checkpoint_path.exists():
                    verify_checkpoint(checkpoint_path, signature)
                    continue
                features = [ee.Feature(ee.Geometry.Point([row.longitude, row.latitude]), {"sample_id": row.sample_id})
                            for row in rows.itertuples()]
                collection = ee.FeatureCollection(features)
                observation = _ee_observation_image(ee, issue, config).reduceRegions(
                    collection=collection, reducer=ee.Reducer.first(), scale=1000)
                predictors = _ee_feature_image(ee, issue, config).reduceRegions(
                    collection=observation, reducer=ee.Reducer.first(), scale=1000)
                payload = predictors.getInfo()["features"]
                extracted = pd.DataFrame([feature["properties"] for feature in payload])
                if len(extracted) != len(rows) or set(extracted.sample_id) != set(rows.sample_id):
                    raise ValueError(f"Earth Engine omitted or duplicated IDs in batch {batch_id}.")
                if extracted.observation_opportunity.isna().any():
                    raise ValueError(f"Observation opportunity is null in batch {batch_id}.")
                output = processed / "feature_batches" / f"{batch_id}.csv"
                atomic_csv(output, extracted.sort_values("sample_id"))
                atomic_json(checkpoint_path, {
                    "batch_id": batch_id, "signature": signature, "rows": len(extracted),
                    "data_file": os.path.relpath(output, checkpoint_path.parent),
                    "data_sha256": sha256_file(output), "completed_utc": utc_now(),
                })


def incident_cell(longitude: float, latitude: float, cell_size_m: int = 5000) -> tuple[int, int]:
    from rasterio.warp import transform

    xs, ys = transform("EPSG:4326", "EPSG:6933", [longitude], [latitude])
    return math.floor(xs[0] / cell_size_m), math.floor(ys[0] / cell_size_m)


def load_development_incidents(config: dict) -> list[dict]:
    records: list[dict] = []
    root = REPO_ROOT / config["paths"]["raw_root"] / "development"
    for year in config["population"]["years"]["train"] + config["population"]["years"]["development"]:
        path = root / f"{year}.jsonl"
        assert_isolated_path(path)
        if path.resolve() == (REPO_ROOT / config["paths"]["acceptance_sealed"]).resolve():
            raise AssertionError("Development attempted to read acceptance labels.")
        with path.open("r", encoding="utf-8") as stream:
            records.extend(json.loads(line) for line in stream if line.strip())
    return deduplicate_incidents(records)


def label_opportunity(
    cell_x: int,
    cell_y: int,
    issue: date,
    incidents: Sequence[Mapping],
) -> dict:
    outcome_end = issue + timedelta(days=7)
    history_start = issue - timedelta(days=30)
    outcome_ids: set[str] = set()
    history_ids: set[str] = set()
    for incident in incidents:
        discovered = pd.to_datetime(incident["discovery_utc"], utc=True).date()
        incident_x, incident_y = incident["cell_x"], incident["cell_y"]
        identifier = str(incident["UniqueFireIdentifier"])
        if incident_x == cell_x and incident_y == cell_y and issue <= discovered < outcome_end:
            outcome_ids.add(identifier)
        if abs(incident_x - cell_x) <= 1 and abs(incident_y - cell_y) <= 1 and history_start <= discovered < issue:
            history_ids.add(identifier)
    return {
        "quiet_history": not history_ids, "label": int(bool(outcome_ids)),
        "outcome_incident_ids": "|".join(sorted(outcome_ids)),
        "history_incident_ids": "|".join(sorted(history_ids)),
    }


def feature_batch_files_complete(config: dict, year: int, samples: pd.DataFrame) -> list[Path]:
    processed = REPO_ROOT / config["paths"]["processed_root"]
    files = sorted((processed / "feature_batches").glob(f"{year}_*.csv"))
    if not files:
        raise RuntimeError(f"Feature extraction incomplete for {year}: no batches.")
    features = pd.concat([pd.read_csv(path, usecols=["sample_id"]) for path in files], ignore_index=True)
    if features.sample_id.duplicated().any() or set(features.sample_id) != set(samples.sample_id):
        raise RuntimeError(f"Feature extraction incomplete or duplicated for {year}.")
    return files


def write_audit(config: dict, status: str, details: Mapping) -> None:
    lines = [
        "# Dataset V2 Audit", "", f"Status: **{status}**", "",
        "This audit is generated by `scripts/build_dataset_v2.py`. It is development-only; acceptance 2024 remains sealed.", "",
        "## Integrity", "",
    ]
    for key, value in details.items():
        lines.append(f"- **{key}:** `{json.dumps(value, sort_keys=True)}`")
    lines.extend(["", "## Interpretation", "", "WFIGS discovery is a reported incident timestamp, not exact ignition. VIIRS issue-day validity is an observation-opportunity proxy, not proof that an active-fire algorithm had a clear view.", ""])
    atomic_text(REPO_ROOT / config["paths"]["audit"], "\n".join(lines))


def build_development(config: dict) -> None:
    processed = REPO_ROOT / config["paths"]["processed_root"]
    years = config["population"]["years"]["train"] + config["population"]["years"]["development"]
    incidents = load_development_incidents(config)
    indexed = []
    for incident in incidents:
        cell_x, cell_y = incident_cell(incident["longitude"], incident["latitude"], config["population"]["grid"]["cell_size_m"])
        indexed.append({**incident, "cell_x": cell_x, "cell_y": cell_y})
    by_year: dict[int, list[dict]] = defaultdict(list)
    for incident in indexed:
        by_year[pd.to_datetime(incident["discovery_utc"], utc=True).year].append(incident)
    cohort_parts = []
    audit_parts = []
    source_hashes: dict[str, str] = {}
    exclusion_counts: defaultdict[str, int] = defaultdict(int)
    for year in years:
        sample_path = processed / "frozen" / "samples" / f"{year}.csv"
        samples = pd.read_csv(sample_path)
        files = feature_batch_files_complete(config, year, samples)
        features = pd.concat([pd.read_csv(path) for path in files], ignore_index=True)
        source_hashes[str(year)] = sha256_file(REPO_ROOT / config["paths"]["raw_root"] / "development" / f"{year}.jsonl")
        frame = samples.merge(features, on="sample_id", how="left", validate="one_to_one")
        labels = []
        relevant = by_year.get(year - 1, []) + by_year.get(year, []) + by_year.get(year + 1, [])
        for row in frame.itertuples():
            cell_x = math.floor(row.grid_x / config["population"]["grid"]["cell_size_m"])
            cell_y = math.floor(row.grid_y / config["population"]["grid"]["cell_size_m"])
            labels.append(label_opportunity(cell_x, cell_y, date.fromisoformat(row.issue_date), relevant))
        frame = pd.concat([frame.reset_index(drop=True), pd.DataFrame(labels)], axis=1)
        frame["observed"] = frame.apply(lambda row: observation_eligible(
            row["num_observations_1km"] if "num_observations_1km" in frame else row["observation_opportunity"],
            row.get("m5_valid", row["observation_opportunity"]), row.get("m7_valid", row["observation_opportunity"])), axis=1)
        frame["vegetated"] = frame["modis_vegetation_lag2"].eq(1)
        frame["eligible"] = frame.observed & frame.vegetated & frame.quiet_history
        frame["split"] = "train" if year in config["splits"]["train"] else "development"
        frame["spatial_block100km"] = ((frame.grid_x // 100000).astype(str) + ":" + (frame.grid_y // 100000).astype(str))
        frame["dependency_group"] = frame["spatial_block100km"] + ":" + pd.to_datetime(frame.issue_date).dt.to_period("M").astype(str)
        audit_parts.append(frame)
        cohort_parts.append(frame.loc[frame.eligible].copy())
        exclusion_counts["not_observed"] += int((~frame.observed).sum())
        exclusion_counts["not_vegetated"] += int((~frame.vegetated).sum())
        exclusion_counts["not_quiet"] += int((~frame.quiet_history).sum())
    audit = pd.concat(audit_parts, ignore_index=True)
    cohort = pd.concat(cohort_parts, ignore_index=True)
    atomic_csv(processed / "audit_sampled_rows.csv", audit)
    atomic_csv(processed / "development_cohort.csv", cohort)
    unique_positive_incidents = sorted({identifier for value in cohort.loc[cohort.label.eq(1), "outcome_incident_ids"] for identifier in str(value).split("|") if identifier})
    manifest = {
        "version": config["version"], "status": "complete", "created_utc": utc_now(),
        "config_sha256": sha256_file(CONFIG_PATH), "source_sha256": source_hashes,
        "sampling_manifest_sha256": sha256_file(processed / "frozen" / "sampling_manifest.json"),
        "cohort_file": "development_cohort.csv", "cohort_sha256": sha256_file(processed / "development_cohort.csv"),
        "audit_rows_sha256": sha256_file(processed / "audit_sampled_rows.csv"),
        "years": years, "acceptance_evaluated": False, "acceptance_label_file_read": False,
        "rows": len(cohort), "positives": int(cohort.label.sum()),
        "unique_positive_incidents": len(unique_positive_incidents), "exclusions": dict(exclusion_counts),
    }
    atomic_json(processed / "development_manifest.json", manifest)
    missingness = cohort.isna().mean().sort_values(ascending=False).head(20).round(6).to_dict()
    write_audit(config, "complete", {
        "sampled_rows": len(audit), "eligible_rows": len(cohort), "positives": int(cohort.label.sum()),
        "observed_prevalence": float(cohort.label.mean()), "unique_positive_incidents": len(unique_positive_incidents),
        "exclusions": dict(exclusion_counts), "top_missingness": missingness, "source_sha256": source_hashes,
        "acceptance_evaluated": False,
    })


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--prepare-only", action="store_true")
    actions.add_argument("--download-incidents", action="store_true")
    actions.add_argument("--extract-features", action="store_true")
    actions.add_argument("--build-development", action="store_true")
    parser.add_argument("--years", nargs="+", type=int)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--evaluate-acceptance", action="store_true", help="Reserved; acceptance runner is intentionally not implemented.")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    if args.evaluate_acceptance:
        raise SystemExit("Acceptance evaluation is fail-closed and requires a future separate frozen runner.")
    config = load_config()
    development_years = config["population"]["years"]["train"] + config["population"]["years"]["development"]
    if args.prepare_only:
        prepare_only(config, args.resume)
    elif args.download_incidents:
        download_incidents(config, args.years or development_years + config["population"]["years"]["acceptance"])
    elif args.extract_features:
        extract_features(config, args.years or development_years + config["population"]["years"]["acceptance"], args.resume)
    elif args.build_development:
        if args.years and sorted(args.years) != sorted(development_years):
            raise SystemExit("Development build uses exactly 2018-2023; acceptance is not permitted.")
        build_development(config)
    return 0


if __name__ == "__main__":
    sys.exit(main())