"""Derive terrain summaries for every frozen candidate cell from local SRTM tiles."""

from __future__ import annotations

import gc
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from rasterio.transform import rowcol
from scipy.ndimage import distance_transform_edt, uniform_filter

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config/local_terrain_v1.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    raw_root = ROOT / config["raw_root"]
    processed_root = ROOT / config["processed_root"]
    processed_root.mkdir(parents=True, exist_ok=True)
    source_manifest = json.loads((raw_root / "manifest.json").read_text(encoding="utf-8"))
    cells = pd.read_csv(ROOT / config["candidate_cells"], low_memory=False)
    cells["elevation_m"] = np.nan
    cells["slope_degrees"] = np.nan
    cells["aspect_sin"] = np.nan
    cells["aspect_cos"] = np.nan
    cells["roughness_m"] = np.nan
    cells["terrain_imputed_nearest"] = np.nan
    covered = np.zeros(len(cells), dtype=bool)
    for tile_index, record in enumerate(source_manifest["tiles"], 1):
        west, south, east, north = record["requested_bounds"]
        final_east = east == config["source"]["bounds"]["east"]
        final_north = north == config["source"]["bounds"]["north"]
        mask = (
            cells.longitude.ge(west) & (cells.longitude.le(east) if final_east else cells.longitude.lt(east))
            & cells.latitude.ge(south) & (cells.latitude.le(north) if final_north else cells.latitude.lt(north))
        )
        indices = np.flatnonzero(mask.to_numpy())
        if not len(indices):
            continue
        path = raw_root / record["tile"]
        if sha256(path) != record["sha256"]:
            raise ValueError(f"Terrain tile hash mismatch: {path.name}")
        with rasterio.open(path) as dataset:
            elevation = dataset.read(1).astype(np.float32)
            if dataset.nodata is not None:
                elevation[elevation == dataset.nodata] = np.nan
            original_valid = np.isfinite(elevation)
            if not original_valid.all():
                nearest = distance_transform_edt(~original_valid, return_distances=False, return_indices=True)
                filled_elevation = elevation[tuple(nearest)]
            else:
                filled_elevation = elevation
            mean_latitude = (south + north) / 2
            dx = abs(dataset.transform.a) * 111_320 * np.cos(np.deg2rad(mean_latitude))
            dy = abs(dataset.transform.e) * 111_320
            filled = filled_elevation
            valid = np.ones_like(filled, dtype=np.float32)
            gradient_y, gradient_x = np.gradient(filled, dy, dx)
            slope = np.degrees(np.arctan(np.hypot(gradient_x, gradient_y))).astype(np.float32)
            aspect = np.arctan2(-gradient_x, gradient_y)
            count = uniform_filter(valid, size=11, mode="nearest")
            local_mean = uniform_filter(filled, size=11, mode="nearest") / np.maximum(count, 1e-6)
            local_mean_square = uniform_filter(filled * filled, size=11, mode="nearest") / np.maximum(count, 1e-6)
            roughness = np.sqrt(np.maximum(0, local_mean_square - local_mean * local_mean)).astype(np.float32)
            rows, columns = rowcol(dataset.transform, cells.loc[indices, "longitude"].to_numpy(), cells.loc[indices, "latitude"].to_numpy())
            rows = np.clip(np.asarray(rows), 0, dataset.height - 1)
            columns = np.clip(np.asarray(columns), 0, dataset.width - 1)
            imputed = ~original_valid[rows, columns]
            values = filled_elevation[rows, columns]
            cells.loc[indices, "elevation_m"] = values
            cells.loc[indices, "slope_degrees"] = slope[rows, columns]
            cells.loc[indices, "aspect_sin"] = np.sin(aspect[rows, columns])
            cells.loc[indices, "aspect_cos"] = np.cos(aspect[rows, columns])
            cells.loc[indices, "roughness_m"] = roughness[rows, columns]
            cells.loc[indices, "terrain_imputed_nearest"] = imputed.astype(int)
            covered[indices] = True
        del elevation, filled_elevation, original_valid, filled, valid, gradient_y, gradient_x, slope, aspect, count, local_mean, local_mean_square, roughness
        gc.collect()
        print(f"terrain features: tile {tile_index}/{len(source_manifest['tiles'])}, cells {covered.sum():,}/{len(cells):,}", flush=True)
    if not covered.all() or cells[config["features"]].isna().any().any():
        raise ValueError(f"Terrain coverage incomplete: {int((~covered).sum())} cells")
    output = processed_root / "terrain_cells.csv.gz"
    cells[["cell_id", "grid_x", "grid_y", *config["features"]]].to_csv(output, index=False, compression="gzip", float_format="%.8g")
    manifest = {
        "version": config["version"], "config_sha256": sha256(CONFIG),
        "source_manifest_sha256": sha256(raw_root / "manifest.json"),
        "candidate_cells_sha256": sha256(ROOT / config["candidate_cells"]),
        "rows": len(cells), "features": config["features"],
        "terrain_sha256": sha256(output), "terrain_bytes": output.stat().st_size,
        "earth_engine_used": False, "acceptance_accessed": False,
    }
    (processed_root / "terrain_manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"rows": len(cells), "bytes": output.stat().st_size, "earth_engine_used": False}, indent=2))


if __name__ == "__main__":
    main()