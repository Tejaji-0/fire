"""Extract causal pixel-level MOD13A2 features for frozen opportunities."""

from __future__ import annotations

import bisect
import hashlib
import json
import re
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from pyhdf.SD import SD, SDC
from rasterio.warp import transform


ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config/local_modis_vi_v1.json"
COHORT_ROOT = ROOT / "data/processed/local_weather_power_v1"
PATTERN = re.compile(r"\.A(\d{4})(\d{3})\.(h\d{2}v\d{2})\.")
TILE_SIZE = 1111950.5196666666
PIXEL_SIZE = TILE_SIZE / 1200
GLOBAL_LEFT = -20015109.354
GLOBAL_TOP = 10007554.677
LAYERS = {
    "ndvi": "1 km 16 days NDVI",
    "evi": "1 km 16 days EVI",
    "red": "1 km 16 days red reflectance",
    "nir": "1 km 16 days NIR reflectance",
    "blue": "1 km 16 days blue reflectance",
    "mir": "1 km 16 days MIR reflectance",
    "quality": "1 km 16 days VI Quality",
    "reliability": "1 km 16 days pixel reliability",
    "composite_doy": "1 km 16 days composite day of the year",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def parse_file(path: Path):
    match = PATTERN.search(path.name)
    if not match:
        raise ValueError(path.name)
    year, day, tile = match.groups()
    return tile, datetime(int(year), 1, 1) + timedelta(days=int(day) - 1)


def locate_cells(frame: pd.DataFrame) -> pd.DataFrame:
    longitude, latitude = transform(
        "EPSG:6933", "EPSG:4326", frame.grid_x.to_list(), frame.grid_y.to_list()
    )
    x, y = transform(
        "EPSG:4326", "+proj=sinu +R=6371007.181 +nadgrids=@null +wktext", longitude, latitude
    )
    x = np.asarray(x); y = np.asarray(y)
    horizontal = np.floor((x - GLOBAL_LEFT) / TILE_SIZE).astype(int)
    vertical = np.floor((GLOBAL_TOP - y) / TILE_SIZE).astype(int)
    left = GLOBAL_LEFT + horizontal * TILE_SIZE
    top = GLOBAL_TOP - vertical * TILE_SIZE
    result = frame.copy()
    result["tile"] = [f"h{h:02d}v{v:02d}" for h, v in zip(horizontal, vertical)]
    result["pixel_col"] = np.floor((x - left) / PIXEL_SIZE).astype(int).clip(0, 1199)
    result["pixel_row"] = np.floor((top - y) / PIXEL_SIZE).astype(int).clip(0, 1199)
    return result


def sample_file(path: Path, rows: np.ndarray, columns: np.ndarray) -> dict[str, np.ndarray]:
    hdf = SD(str(path), SDC.READ)
    values = {}
    try:
        for key, layer in LAYERS.items():
            dataset = hdf.select(layer)
            array = np.asarray(dataset.get())
            values[key] = array[rows, columns]
            dataset.endaccess()
    finally:
        hdf.end()
    return values


def main() -> None:
    config = json.loads(CONFIG.read_text())
    raw_root = ROOT / config["raw_root"]
    output_root = ROOT / config["processed_root"]
    output_root.mkdir(parents=True, exist_ok=True)
    source_manifest = json.loads((raw_root / "source_manifest.json").read_text())
    if source_manifest["acceptance_2024_accessed"] or source_manifest["acceptance_2025_accessed"]:
        raise ValueError("Acceptance firewall failed")
    by_tile = defaultdict(list)
    for name in source_manifest["files"]:
        path = raw_root / name
        tile, date = parse_file(path)
        by_tile[tile].append((date, path))
    for tile in by_tile:
        by_tile[tile].sort()

    outputs = {}
    for year in range(2018, 2024):
        output = output_root / f"modis_vi_features_{year}.csv.gz"
        if output.exists():
            outputs[str(year)] = {"sha256": sha256(output), "resumed": True}
            continue
        cohort = pd.read_csv(
            COHORT_ROOT / f"cohort_weather_{year}.csv.gz",
            usecols=["sample_id", "grid_x", "grid_y", "issue_date"],
        )
        cohort = locate_cells(cohort)
        cutoff = pd.to_datetime(cohort.issue_date) - pd.Timedelta(days=config["predictor_cutoff_days"])
        feature_names = ["ndvi", "evi", "red", "nir", "blue", "mir", "nbr", "quality", "reliability", "observation_age_days"]
        result = {name: np.full(len(cohort), np.nan) for name in feature_names}
        unresolved = np.ones(len(cohort), dtype=bool)
        for fallback in range(config["maximum_composite_fallbacks"] + 1):
            groups = defaultdict(list)
            for index in np.flatnonzero(unresolved):
                tile = cohort.tile.iat[index]
                dates = [item[0] for item in by_tile[tile]]
                position = bisect.bisect_right(dates, cutoff.iat[index].to_pydatetime()) - 1 - fallback
                if position >= 0:
                    groups[by_tile[tile][position][1]].append(index)
            for path, indices_list in groups.items():
                indices = np.asarray(indices_list, dtype=int)
                sampled = sample_file(
                    path,
                    cohort.pixel_row.to_numpy()[indices],
                    cohort.pixel_col.to_numpy()[indices],
                )
                nominal_year = parse_file(path)[1].year
                observation = pd.to_datetime(
                    [datetime(nominal_year, 1, 1) + timedelta(days=int(day) - 1) if day > 0 else pd.NaT for day in sampled["composite_doy"]]
                )
                causal = observation <= cutoff.iloc[indices].to_numpy()
                valid = causal & (sampled["ndvi"] >= -2000) & (sampled["ndvi"] <= 10000)
                accepted = indices[valid]
                if not len(accepted):
                    continue
                local = np.flatnonzero(valid)
                for name in ("ndvi", "evi", "red", "nir", "blue", "mir"):
                    result[name][accepted] = sampled[name][local] / 10000.0
                denominator = result["nir"][accepted] + result["mir"][accepted]
                result["nbr"][accepted] = np.divide(
                    result["nir"][accepted] - result["mir"][accepted], denominator,
                    out=np.full(len(accepted), np.nan), where=denominator != 0,
                )
                result["quality"][accepted] = sampled["quality"][local]
                result["reliability"][accepted] = sampled["reliability"][local]
                result["observation_age_days"][accepted] = (
                    cutoff.iloc[accepted].to_numpy() - observation.to_numpy()[local]
                ).astype("timedelta64[D]").astype(float)
                unresolved[accepted] = False
            print(f"MODIS {year} fallback {fallback}: unresolved {unresolved.sum():,}", flush=True)
        features = pd.DataFrame({"sample_id": cohort.sample_id, **{f"modis_{key}": value for key, value in result.items()}})
        features["modis_missing"] = unresolved.astype(int)
        features.to_csv(output, index=False, compression="gzip", float_format="%.7g")
        outputs[str(year)] = {
            "rows": len(features), "missing_rows": int(unresolved.sum()),
            "missing_fraction": float(unresolved.mean()), "sha256": sha256(output), "resumed": False,
        }
    manifest = {
        "version": config["version"], "config_sha256": sha256(CONFIG),
        "source_manifest_sha256": sha256(raw_root / "source_manifest.json"),
        "years": outputs, "predictor_cutoff_days": config["predictor_cutoff_days"],
        "acceptance_2024_accessed": False, "acceptance_2025_accessed": False,
        "south_africa_reused": False, "earth_engine_used": False,
    }
    (output_root / "feature_manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"complete": True, "years": outputs}))


if __name__ == "__main__":
    main()