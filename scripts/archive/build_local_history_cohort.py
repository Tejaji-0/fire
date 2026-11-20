"""Build a complete local-only WFIGS history cohort over frozen opportunities."""

from __future__ import annotations

import bisect
import hashlib
import json
from collections import defaultdict
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from rasterio.warp import transform
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config/local_history_model_v1.json"
PROTECTED = [
    ROOT / "config/dataset_v2.json",
    ROOT / "data/raw/dataset_v2/source_manifest.json",
    ROOT / "data/processed/dataset_v2/frozen/sampling_manifest.json",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def atomic_csv(path: Path, frame: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    frame.to_csv(temporary, index=False)
    temporary.replace(path)


def load_jsonl(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def load_incidents(config: dict) -> tuple[pd.DataFrame, dict]:
    paths = []
    for year in config["years"]["history"]:
        paths.append(ROOT / config["prehistory_incidents_root"] / f"{year}.jsonl")
    for year in config["years"]["train"] + [config["years"]["evaluation"]]:
        paths.append(ROOT / config["development_incidents_root"] / f"{year}.jsonl")
    records = []
    hashes = {}
    for path in paths:
        if "acceptance_sealed" in path.as_posix():
            raise ValueError("Acceptance path is forbidden")
        records.extend(load_jsonl(path))
        hashes[path.relative_to(ROOT).as_posix()] = sha256(path)
    records.sort(key=lambda row: (row["discovery_utc"], int(row["OBJECTID"])))
    earliest = {}
    for record in records:
        identifier = str(record.get("UniqueFireIdentifier") or "").strip()
        if identifier:
            earliest.setdefault(identifier, record)
    rows = list(earliest.values())
    longitude = [float(row["longitude"]) for row in rows]
    latitude = [float(row["latitude"]) for row in rows]
    xs, ys = transform("EPSG:4326", "EPSG:6933", longitude, latitude)
    frame = pd.DataFrame({
        "incident_id": [str(row["UniqueFireIdentifier"]) for row in rows],
        "discovery_ordinal": [date.fromisoformat(row["discovery_utc"][:10]).toordinal() for row in rows],
        "cell_x": np.floor(np.asarray(xs) / 5000).astype(int),
        "cell_y": np.floor(np.asarray(ys) / 5000).astype(int),
    }).sort_values(["discovery_ordinal", "incident_id"]).reset_index(drop=True)
    return frame, hashes


def build_cell_index(incidents: pd.DataFrame) -> dict[tuple[int, int], list[tuple[int, str]]]:
    result = defaultdict(list)
    for row in incidents.itertuples(index=False):
        result[(int(row.cell_x), int(row.cell_y))].append((int(row.discovery_ordinal), str(row.incident_id)))
    for key in result:
        result[key].sort()
    return result


def slice_events(events: list[tuple[int, str]], start: int, end: int) -> list[tuple[int, str]]:
    return events[bisect.bisect_left(events, (start, "")):bisect.bisect_left(events, (end, ""))]


def label_rows(samples: pd.DataFrame, index: dict) -> pd.DataFrame:
    labels = []
    for row in samples.itertuples(index=False):
        issue = int(row.issue_ordinal)
        cell = (int(row.cell_x), int(row.cell_y))
        history = []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                history.extend(slice_events(index.get((cell[0] + dx, cell[1] + dy), []), issue - 30, issue))
        outcome = slice_events(index.get(cell, []), issue, issue + 7)
        labels.append({
            "quiet_history": not history,
            "label": int(not history and bool(outcome)),
            "outcome_incident_ids": "|".join(sorted({identifier for _, identifier in outcome})) if not history else "",
            "history_incident_ids": "|".join(sorted({identifier for _, identifier in history})),
        })
    return pd.DataFrame(labels)


def history_features(samples: pd.DataFrame, incidents: pd.DataFrame, config: dict, chunk_size: int = 2000) -> pd.DataFrame:
    tree = cKDTree(incidents[["cell_x", "cell_y"]].to_numpy(dtype=float))
    incident_dates = incidents.discovery_ordinal.to_numpy(dtype=int)
    radii = [int(value) for value in config["features"]["spatial_radii_cells"]]
    windows = [tuple(map(int, values)) for values in config["features"]["history_windows_days"]]
    outputs = []
    for offset in range(0, len(samples), chunk_size):
        rows = samples.iloc[offset:offset + chunk_size]
        points = rows[["cell_x", "cell_y"]].to_numpy(dtype=float)
        issue_dates = rows.issue_ordinal.to_numpy(dtype=int)
        result = pd.DataFrame(index=rows.index)
        for radius in radii:
            neighborhoods = tree.query_ball_point(points, r=radius, p=np.inf, workers=-1)
            counts = {window: np.zeros(len(rows), dtype=np.int32) for window in windows}
            since = np.full(len(rows), int(config["features"]["days_since_last_max"]) + 1, dtype=np.int32)
            for index, incident_indices in enumerate(neighborhoods):
                dates = incident_dates[np.asarray(incident_indices, dtype=int)] if incident_indices else np.empty(0, dtype=int)
                issue = issue_dates[index]
                for minimum_days, maximum_days in windows:
                    counts[(minimum_days, maximum_days)][index] = int(
                        ((dates >= issue - maximum_days) & (dates < issue - (minimum_days - 1))).sum()
                    )
                prior = dates[(dates >= issue - int(config["features"]["days_since_last_max"])) & (dates < issue - 30)]
                if len(prior):
                    since[index] = int(issue - prior.max())
            for minimum_days, maximum_days in windows:
                result[f"wfigs_r{radius}_count_d{minimum_days}_{maximum_days}"] = counts[(minimum_days, maximum_days)]
            result[f"wfigs_r{radius}_days_since_last_before_quiet"] = since
        outputs.append(result)
        print(f"history features: {min(offset + chunk_size, len(samples)):,}/{len(samples):,}", flush=True)
    return pd.concat(outputs).sort_index()


def main() -> None:
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    protected_before = {path.relative_to(ROOT).as_posix(): sha256(path) for path in PROTECTED}
    prehistory_manifest = json.loads((ROOT / config["prehistory_manifest"]).read_text(encoding="utf-8"))
    if prehistory_manifest["acceptance_accessed"]:
        raise ValueError("Prehistory acquisition accessed acceptance")
    incidents, source_hashes = load_incidents(config)
    cell_index = build_cell_index(incidents)
    output_root = ROOT / config["output_root"]
    output_root.mkdir(parents=True, exist_ok=True)
    year_manifests = {}
    all_years = config["years"]["train"] + [config["years"]["evaluation"]]
    for year in all_years:
        output = output_root / f"cohort_{year}.csv"
        if output.exists():
            year_manifests[str(year)] = {"rows": sum(1 for _ in output.open(encoding="utf-8")) - 1, "sha256": sha256(output), "resumed": True}
            print(f"resume cohort {year}: {year_manifests[str(year)]['rows']:,}", flush=True)
            continue
        samples = pd.read_csv(ROOT / config["samples_root"] / f"{year}.csv", low_memory=False)
        samples["issue_ordinal"] = pd.to_datetime(samples.issue_date).map(lambda value: value.date().toordinal())
        samples["cell_x"] = np.floor(samples.grid_x / 5000).astype(int)
        samples["cell_y"] = np.floor(samples.grid_y / 5000).astype(int)
        issue = pd.to_datetime(samples.issue_date)
        samples["day_of_year_sin"] = np.sin(2 * np.pi * (issue.dt.dayofyear - 1) / 365.2425)
        samples["day_of_year_cos"] = np.cos(2 * np.pi * (issue.dt.dayofyear - 1) / 365.2425)
        samples["month_sin"] = np.sin(2 * np.pi * (issue.dt.month - 1) / 12)
        samples["month_cos"] = np.cos(2 * np.pi * (issue.dt.month - 1) / 12)
        features = history_features(samples, incidents, config)
        labels = label_rows(samples, cell_index)
        frame = pd.concat([samples.reset_index(drop=True), features.reset_index(drop=True), labels], axis=1)
        frame = frame.loc[frame.quiet_history].copy()
        frame["spatial_block100km"] = (np.floor(frame.grid_x / 100000).astype(int).astype(str) + ":" + np.floor(frame.grid_y / 100000).astype(int).astype(str))
        atomic_csv(output, frame)
        year_manifests[str(year)] = {
            "rows": len(frame), "positives": int(frame.label.sum()),
            "unique_positive_incidents": len({value for text in frame.loc[frame.label.eq(1), "outcome_incident_ids"] for value in str(text).split("|") if value}),
            "prevalence": float(frame.label.mean()), "sha256": sha256(output), "resumed": False,
        }
        print(json.dumps({"year": year, **year_manifests[str(year)]}, indent=2), flush=True)
    protected_after = {path.relative_to(ROOT).as_posix(): sha256(path) for path in PROTECTED}
    if protected_before != protected_after:
        raise ValueError("Signed Dataset V2 inputs changed during local cohort build")
    manifest = {
        "version": config["experiment_id"], "config_sha256": sha256(CONFIG),
        "prehistory_manifest_sha256": sha256(ROOT / config["prehistory_manifest"]),
        "source_hashes": source_hashes, "incident_rows": len(incidents), "years": year_manifests,
        "protected_dataset_v2_hashes": protected_after, "acceptance_accessed": False,
        "earth_engine_used": False,
    }
    (output_root / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": "complete", "incident_rows": len(incidents), "years": year_manifests, "acceptance_accessed": False, "earth_engine_used": False}, indent=2))


if __name__ == "__main__":
    main()