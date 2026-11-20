"""Download resumable NASA POWER tiles and extract nearest block weather series."""

from __future__ import annotations

import hashlib
import json
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import requests
from requests import RequestException
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config/local_weather_power_v1.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=CONFIG)
    arguments = parser.parse_args()
    config_path = arguments.config if arguments.config.is_absolute() else ROOT / arguments.config
    config = json.loads(config_path.read_text(encoding="utf-8"))
    source = config["source"]
    raw_root = ROOT / config["raw_root"]
    processed_root = ROOT / config["processed_root"]
    raw_root.mkdir(parents=True, exist_ok=True)
    processed_root.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    hashes = {}
    parameter_points = {parameter: {} for parameter in source["parameters"]}
    for tile_index, (south, north, west, east) in enumerate(source["tiles"]):
        for parameter in source["parameters"]:
            for year in source["year_chunks"]:
                path = raw_root / f"tile_{tile_index:02d}_{parameter}_{year}.json"
                if path.exists():
                    payload = json.loads(path.read_text(encoding="utf-8"))
                else:
                    parameters = {
                        "latitude-min": south, "latitude-max": north,
                        "longitude-min": west, "longitude-max": east,
                        "parameters": parameter, "community": source["community"],
                        "start": f"{year}0101", "end": f"{year}1231", "format": "JSON",
                    }
                    for attempt in range(1, 4):
                        try:
                            response = session.get(source["endpoint"], params=parameters, timeout=600)
                            response.raise_for_status()
                            payload = response.json()
                            break
                        except RequestException as error:
                            if attempt == 3:
                                raise RuntimeError(f"NASA POWER request failed after {attempt} attempts: tile={tile_index}, parameter={parameter}, year={year}") from error
                            print(f"retry POWER tile={tile_index} parameter={parameter} year={year} attempt={attempt}", flush=True)
                    if payload.get("messages"):
                        raise ValueError(payload["messages"])
                    temporary = path.with_suffix(".json.tmp")
                    temporary.write_text(json.dumps(payload, separators=(",", ":"), allow_nan=False), encoding="utf-8")
                    temporary.replace(path)
                if payload["header"]["start"] != f"{year}0101" or payload["header"]["end"] != f"{year}1231":
                    raise ValueError("NASA POWER date coverage mismatch")
                for feature in payload["features"]:
                    longitude, latitude = feature["geometry"]["coordinates"][:2]
                    values = feature["properties"]["parameter"][parameter]
                    parameter_points[parameter].setdefault((float(longitude), float(latitude)), {}).update(values)
                hashes[path.name] = sha256(path)
                print(f"POWER tile {tile_index + 1}/{len(source['tiles'])}: {parameter} {year}", flush=True)

    centers = pd.read_csv(ROOT / config["block_centers"])
    parameter_trees = {}
    for parameter, points in parameter_points.items():
        coordinates = sorted(points)
        parameter_trees[parameter] = (coordinates, cKDTree(np.asarray(coordinates, dtype=float)), points)
    dates = pd.date_range(pd.to_datetime(source["start"]), pd.to_datetime(source["end"]), freq="D")
    date_keys = [date.strftime("%Y%m%d") for date in dates]
    outputs = []
    grid_mapping = []
    for row in centers.itertuples(index=False):
        result = pd.DataFrame({"date": dates.strftime("%Y-%m-%d")})
        result.insert(0, "spatial_block100km", row.spatial_block100km)
        for parameter in source["parameters"]:
            coordinates, tree, points = parameter_trees[parameter]
            _, nearest_index = tree.query([float(row.longitude), float(row.latitude)], k=1)
            coordinate = coordinates[int(nearest_index)]
            values = points[coordinate]
            series = [values.get(key, -999.0) for key in date_keys]
            result[parameter] = pd.Series(pd.to_numeric(series, errors="coerce"), dtype=float).replace(-999.0, np.nan)
            grid_mapping.append({"spatial_block100km": row.spatial_block100km, "parameter": parameter, "grid_longitude": coordinate[0], "grid_latitude": coordinate[1]})
        if result[source["parameters"]].isna().any().any():
            raise ValueError(f"NASA POWER missing data for block {row.spatial_block100km}")
        outputs.append(result)
    weather = pd.concat(outputs, ignore_index=True)
    output = processed_root / "weather_daily.csv.gz"
    weather.to_csv(output, index=False, compression="gzip", float_format="%.8g")
    pd.DataFrame(grid_mapping).drop_duplicates().to_csv(processed_root / "grid_mapping.csv", index=False)
    manifest = {
        "version": config["version"], "config_sha256": sha256(config_path),
        "source": source, "raw_hashes": hashes, "blocks": len(centers),
        "rows": len(weather), "date_min": weather.date.min(), "date_max": weather.date.max(),
        "weather_sha256": sha256(output), "weather_bytes": output.stat().st_size,
        "earth_engine_used": False, "acceptance_accessed": False,
    }
    (processed_root / "weather_manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"blocks": len(centers), "rows": len(weather), "bytes": output.stat().st_size, "earth_engine_used": False}, indent=2))


if __name__ == "__main__":
    main()