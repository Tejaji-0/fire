"""Download resumable SRTMGL3 terrain tiles from OpenTopography."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import winreg

import rasterio
import requests

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config/local_terrain_v1.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def api_key() -> str:
    value = os.getenv("OPENTOPOGRAPHY_API_KEY")
    if value:
        return value
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
        value, _ = winreg.QueryValueEx(key, "OPENTOPOGRAPHY_API_KEY")
    if not value:
        raise RuntimeError("OpenTopography key is not configured")
    return str(value)


def main() -> None:
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    source = config["source"]
    bounds = source["bounds"]
    size = int(source["tiles_degrees"])
    raw_root = ROOT / config["raw_root"]
    raw_root.mkdir(parents=True, exist_ok=True)
    key = api_key()
    session = requests.Session()
    records = []
    tile_index = 0
    for south in range(int(bounds["south"]), int(bounds["north"]), size):
        for west in range(int(bounds["west"]), int(bounds["east"]), size):
            north, east = south + size, west + size
            path = raw_root / f"srtmgl3_{south}_{north}_{west}_{east}.tif"
            if not path.exists():
                temporary = path.with_suffix(".tif.tmp")
                response = session.get(source["endpoint"], params={
                    "demtype": source["demtype"], "south": south, "north": north,
                    "west": west, "east": east, "outputFormat": source["output_format"],
                    "API_Key": key,
                }, timeout=(30, 900), stream=True)
                if response.status_code != 200:
                    raise RuntimeError(f"OpenTopography request failed: status={response.status_code}, tile={tile_index}")
                with temporary.open("wb") as stream:
                    for chunk in response.iter_content(1024 * 1024):
                        if chunk: stream.write(chunk)
                temporary.replace(path)
            with rasterio.open(path) as dataset:
                if dataset.count != 1 or dataset.crs is None or dataset.width < 100 or dataset.height < 100:
                    raise ValueError(f"Invalid terrain tile: {path.name}")
                actual = [dataset.bounds.left, dataset.bounds.bottom, dataset.bounds.right, dataset.bounds.top]
                shape = [dataset.height, dataset.width]
            records.append({"tile": path.name, "requested_bounds": [west, south, east, north], "actual_bounds": actual, "shape": shape, "bytes": path.stat().st_size, "sha256": sha256(path)})
            tile_index += 1
            print(f"terrain tiles: {tile_index}/20", flush=True)
    manifest = {
        "version": config["version"], "config_sha256": sha256(CONFIG),
        "source": {key: value for key, value in source.items() if key != "API_Key"},
        "tiles": records, "total_bytes": sum(record["bytes"] for record in records),
        "credential_stored": False, "earth_engine_used": False,
        "acceptance_accessed": False,
    }
    (raw_root / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"tiles": len(records), "bytes": manifest["total_bytes"], "credential_stored": False, "earth_engine_used": False}, indent=2))


if __name__ == "__main__":
    main()