"""Extract pre-cutoff gridMET fire-danger windows for frozen opportunities."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr
from rasterio.warp import transform


ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config/local_gridmet_v1.json"
COHORT_ROOT = ROOT / "data/processed/local_weather_power_v1"
WINDOWS = (1, 3, 7, 30)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def nearest_indices(coordinates: np.ndarray, targets: np.ndarray) -> np.ndarray:
    descending = coordinates[0] > coordinates[-1]
    ordered = coordinates[::-1] if descending else coordinates
    right = np.searchsorted(ordered, targets).clip(1, len(ordered) - 1)
    left = right - 1
    selected = np.where(
        np.abs(targets - ordered[left]) <= np.abs(targets - ordered[right]), left, right
    )
    return len(coordinates) - 1 - selected if descending else selected


def load_variable(raw_root: Path, token: str, variable: str, year: int):
    arrays = []
    for source_year in (year - 1, year):
        dataset = xr.open_dataset(raw_root / f"{token}_{source_year}.nc")
        arrays.append(dataset[variable].load())
        dataset.close()
    combined = xr.concat(arrays, dim="day").sortby("day")
    return (
        np.asarray(combined.values, dtype=np.float32),
        pd.DatetimeIndex(combined.day.values).normalize(),
        np.asarray(combined.lat.values),
        np.asarray(combined.lon.values),
    )


def main() -> None:
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    raw_root = ROOT / config["raw_root"]
    output_root = ROOT / config["processed_root"]
    output_root.mkdir(parents=True, exist_ok=True)
    source_manifest = json.loads((raw_root / "source_manifest.json").read_text())
    if source_manifest["acceptance_2024_accessed"] or source_manifest["acceptance_2025_accessed"]:
        raise ValueError("Acceptance data firewall failed")

    outputs = {}
    for year in range(2018, 2024):
        output = output_root / f"gridmet_features_{year}.csv.gz"
        if output.exists():
            outputs[str(year)] = {"sha256": sha256(output), "resumed": True}
            continue
        cohort = pd.read_csv(
            COHORT_ROOT / f"cohort_weather_{year}.csv.gz",
            usecols=["sample_id", "grid_x", "grid_y", "issue_date"],
        )
        longitude, latitude = transform(
            "EPSG:6933", "EPSG:4326", cohort.grid_x.to_list(), cohort.grid_y.to_list()
        )
        issues = pd.DatetimeIndex(pd.to_datetime(cohort.issue_date)).normalize()
        result = cohort[["sample_id"]].copy()
        missing = {}
        for token, variable in config["source"]["variables"].items():
            values, dates, latitudes, longitudes = load_variable(raw_root, token, variable, year)
            date_indices = dates.get_indexer(issues - pd.Timedelta(days=2))
            if (date_indices < 29).any():
                raise ValueError(f"Insufficient prehistory for {token} {year}")
            lat_indices = nearest_indices(latitudes, np.asarray(latitude))
            lon_indices = nearest_indices(longitudes, np.asarray(longitude))
            reducer = "max" if token in {"erc", "bi"} else "min"
            for window in WINDOWS:
                offsets = np.arange(window - 1, -1, -1)
                sampled = values[
                    date_indices[:, None] - offsets[None, :],
                    lat_indices[:, None],
                    lon_indices[:, None],
                ]
                mean_name = f"gridmet_{token}_mean_{window}d"
                extreme_name = f"gridmet_{token}_{reducer}_{window}d"
                result[mean_name] = np.nanmean(sampled, axis=1)
                result[extreme_name] = (
                    np.nanmax(sampled, axis=1) if reducer == "max" else np.nanmin(sampled, axis=1)
                )
                missing[mean_name] = float(result[mean_name].isna().mean())
                missing[extreme_name] = float(result[extreme_name].isna().mean())
            del values
            print(f"gridMET {year} {token}: {len(result):,} rows", flush=True)
        result.to_csv(output, index=False, compression="gzip", float_format="%.7g")
        outputs[str(year)] = {
            "rows": len(result),
            "features": len(result.columns) - 1,
            "missing_fraction": missing,
            "sha256": sha256(output),
            "resumed": False,
        }

    manifest = {
        "version": config["version"],
        "config_sha256": sha256(CONFIG),
        "source_manifest_sha256": sha256(raw_root / "source_manifest.json"),
        "windows_days": list(WINDOWS),
        "latest_source_day_before_issue": 2,
        "years": outputs,
        "acceptance_2024_accessed": False,
        "acceptance_2025_accessed": False,
        "south_africa_reused": False,
        "earth_engine_used": False,
    }
    (output_root / "feature_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({"complete": True, "years": list(outputs)}))


if __name__ == "__main__":
    main()