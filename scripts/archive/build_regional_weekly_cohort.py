"""Build the complete 100 km block-week WFIGS wildfire-activity cohort."""

from __future__ import annotations

import hashlib
import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from rasterio.warp import transform

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config/regional_weekly_v1.json"
WEATHER_COLUMNS = ["T2M_MAX", "T2M_MIN", "PRECTOTCORR", "WS10M", "RH2M"]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")


def block_key(x, y, size: int) -> np.ndarray:
    bx = np.floor(np.asarray(x) / size).astype(int).astype(str)
    by = np.floor(np.asarray(y) / size).astype(int).astype(str)
    return np.char.add(np.char.add(bx, ":"), by)


def load_incidents(config: dict) -> tuple[pd.DataFrame, dict]:
    spec = config["incidents"]
    paths = [ROOT / spec["prehistory_root"] / f"{year}.jsonl" for year in spec["prehistory_years"]]
    paths += [ROOT / spec["development_root"] / f"{year}.jsonl" for year in spec["development_years"]]
    records, hashes = [], {}
    for path in paths:
        if "acceptance" in path.as_posix() or "2024" in path.name:
            raise ValueError("Acceptance path is forbidden")
        with path.open("r", encoding="utf-8") as stream:
            records.extend(json.loads(line) for line in stream if line.strip())
        hashes[path.relative_to(ROOT).as_posix()] = sha256(path)
    records.sort(key=lambda row: (row["discovery_utc"], int(row["OBJECTID"])))
    earliest = {}
    for record in records:
        identifier = str(record.get("UniqueFireIdentifier") or "").strip()
        if not identifier or record.get("IncidentTypeCategory") != spec["incident_type_category"]:
            continue
        if record.get("longitude") is None or record.get("latitude") is None:
            continue
        earliest.setdefault(identifier, record)
    rows = list(earliest.values())
    xs, ys = transform("EPSG:4326", spec["projection"], [float(r["longitude"]) for r in rows], [float(r["latitude"]) for r in rows])
    frame = pd.DataFrame({
        "incident_id": [str(r["UniqueFireIdentifier"]) for r in rows],
        "discovery_ordinal": [date.fromisoformat(r["discovery_utc"][:10]).toordinal() for r in rows],
        "spatial_block100km": block_key(xs, ys, spec["block_size_m"]),
    })
    return frame, hashes


def block_states(config: dict) -> pd.Series:
    parts = [
        pd.read_csv(path, usecols=["spatial_block100km", "state"])
        for path in sorted((ROOT / config["block_state_source"]).glob("cohort_*.csv"))
    ]
    combined = pd.concat(parts, ignore_index=True)
    return combined.groupby("spatial_block100km").state.agg(lambda values: values.value_counts().index[0])


def main() -> None:
    config = json.loads(CONFIG.read_text())
    output = ROOT / config["output_root"]
    output.mkdir(parents=True, exist_ok=True)
    centers = pd.read_csv(ROOT / config["block_centers"]).set_index("spatial_block100km")
    blocks = list(centers.index)
    states = block_states(config).reindex(blocks)
    if states.isna().any():
        raise ValueError("Block state assignment incomplete")

    incidents, hashes = load_incidents(config)
    in_domain = incidents.spatial_block100km.isin(blocks)
    origin = date(2015, 1, 1).toordinal()
    days = date(2023, 12, 31).toordinal() - origin + 1
    counts = np.zeros((days, len(blocks)), dtype=np.int32)
    block_index = {block: i for i, block in enumerate(blocks)}
    for row in incidents[in_domain].itertuples(index=False):
        counts[row.discovery_ordinal - origin, block_index[row.spatial_block100km]] += 1
    cumulative = np.vstack([np.zeros((1, len(blocks)), dtype=np.int64), np.cumsum(counts, axis=0)])

    neighbors = np.zeros((len(blocks), len(blocks)), dtype=np.int8)
    for block, i in block_index.items():
        bx, by = (int(value) for value in block.split(":"))
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                other = f"{bx + dx}:{by + dy}"
                if (dx or dy) and other in block_index:
                    neighbors[i, block_index[other]] = 1
    neighbor_cumulative = cumulative @ neighbors.T

    weather = pd.read_csv(ROOT / config["weather_daily"], parse_dates=["date"])
    weather["row"] = (weather.date.map(pd.Timestamp.toordinal) - origin).astype(int)
    weather_cubes = {}
    for column in WEATHER_COLUMNS:
        cube = np.full((days, len(blocks)), np.nan)
        pivot = weather.pivot(index="row", columns="spatial_block100km", values=column).reindex(columns=blocks)
        cube[pivot.index.to_numpy()] = pivot.to_numpy()
        weather_cubes[column] = cube

    features = config["features"]
    season = config["season"]
    cutoff = features["available_cutoff_days"]
    target_days = season["target_days"]
    frames = []
    for year in config["incidents"]["development_years"]:
        first = date.fromisoformat(f"{year}-{season['first_issue_month_day']}")
        last_target = date.fromisoformat(f"{year}-{season['last_target_day_month_day']}")
        issue = first
        while issue + timedelta(days=target_days - 1) <= last_target:
            t = issue.toordinal() - origin
            c = t - cutoff
            rows = {
                "spatial_block100km": blocks,
                "state": states.to_numpy(),
                "latitude": centers.latitude.to_numpy(),
                "longitude": centers.longitude.to_numpy(),
                "issue_date": issue.isoformat(),
                "year": year,
                "day_of_year_sin": np.sin(2 * np.pi * issue.timetuple().tm_yday / 365.25),
                "day_of_year_cos": np.cos(2 * np.pi * issue.timetuple().tm_yday / 365.25),
            }
            index = np.arange(len(blocks))
            rows["target_incidents"] = cumulative[t + target_days, index] - cumulative[t, index]
            for w in features["block_count_windows_days"]:
                rows[f"block_count_{w}d"] = cumulative[c + 1, index] - cumulative[c + 1 - w, index]
            for w in features["neighbor_count_windows_days"]:
                rows[f"neighbor_count_{w}d"] = neighbor_cumulative[c + 1, index] - neighbor_cumulative[c + 1 - w, index]
            prior = []
            for k in features["prior_year_same_window_years"]:
                start = t - 365 * k
                value = cumulative[start + target_days, index] - cumulative[start, index]
                rows[f"prior_year_{k}_same_window"] = value
                prior.append(value)
            rows["prior_year_mean_same_window"] = np.mean(prior, axis=0)
            rows["prior_year_any_same_window"] = np.mean([value > 0 for value in prior], axis=0)
            for w in features["weather_windows_days"]:
                span = slice(c + 1 - w, c + 1)
                rows[f"t2m_max_mean_{w}d"] = np.nanmean(weather_cubes["T2M_MAX"][span], axis=0)
                rows[f"t2m_max_max_{w}d"] = np.nanmax(weather_cubes["T2M_MAX"][span], axis=0)
                rows[f"t2m_min_mean_{w}d"] = np.nanmean(weather_cubes["T2M_MIN"][span], axis=0)
                rows[f"precip_sum_{w}d"] = np.nansum(weather_cubes["PRECTOTCORR"][span], axis=0)
                rows[f"ws10m_mean_{w}d"] = np.nanmean(weather_cubes["WS10M"][span], axis=0)
                rows[f"ws10m_max_{w}d"] = np.nanmax(weather_cubes["WS10M"][span], axis=0)
                rows[f"rh2m_mean_{w}d"] = np.nanmean(weather_cubes["RH2M"][span], axis=0)
                rows[f"rh2m_min_{w}d"] = np.nanmin(weather_cubes["RH2M"][span], axis=0)
            rows["dry_days_30d"] = (weather_cubes["PRECTOTCORR"][c - 29:c + 1] < 1.0).sum(axis=0)
            frames.append(pd.DataFrame(rows))
            issue += timedelta(days=season["stride_days"])

    cohort = pd.concat(frames, ignore_index=True)
    for name, target in config["targets"].items():
        cohort[f"label_{target['name']}"] = (cohort.target_incidents >= target["minimum_incidents"]).astype(int)
    cohort.to_csv(output / "cohort.csv.gz", index=False, compression="gzip")
    write_json(output / "manifest.json", {
        "config_sha256": sha256(CONFIG),
        "incident_hashes": hashes,
        "incidents_total": int(len(incidents)),
        "incidents_in_domain": int(in_domain.sum()),
        "blocks": len(blocks),
        "rows": int(len(cohort)),
        "rows_by_year": {str(k): int(v) for k, v in cohort.year.value_counts().sort_index().items()},
        "acceptance_2024_accessed": False,
        "cohort_sha256": sha256(output / "cohort.csv.gz"),
    })
    print(f"rows {len(cohort):,}; incidents in domain {int(in_domain.sum()):,}/{len(incidents):,}")


if __name__ == "__main__":
    main()
