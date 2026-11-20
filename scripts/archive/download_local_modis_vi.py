"""Download the frozen eight-tile MOD13A2 development archive."""

import hashlib
import json
import time
from pathlib import Path

import earthaccess
from pyhdf.SD import SD, SDC


ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config/local_modis_vi_v1.json"


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def valid_hdf(path):
    if not path.exists() or path.stat().st_size == 0:
        return False
    try:
        handle = SD(str(path), SDC.READ)
        handle.end()
        return True
    except Exception:
        return False


def main():
    config = json.loads(CONFIG.read_text())
    source = config["source"]
    if set(source["years"]) & set(config["forbidden"]["years"]):
        raise ValueError("Sealed year requested")
    output = ROOT / config["raw_root"]
    output.mkdir(parents=True, exist_ok=True)
    earthaccess.login(strategy="netrc")
    expected = {}
    tiles = set(source["tiles"])
    for year in source["years"]:
        granules = earthaccess.search_data(
            short_name=source["short_name"], version=source["version"],
            bounding_box=(-125, 30, -100, 50),
            temporal=(f"{year}-01-01", f"{year}-12-31"),
        )
        selected = [item for item in granules if any(tile in item["meta"]["native-id"] for tile in tiles)]
        if not selected:
            raise ValueError(f"No MODIS granules for {year}")
        names = {item["meta"]["native-id"] + ".hdf": item for item in selected}
        print(f"MODIS {year}: {len(selected)} granules", flush=True)
        for attempt in range(1, 6):
            for name in names:
                path = output / name
                if path.exists() and not valid_hdf(path):
                    corrupt = path.with_suffix(path.suffix + ".corrupt")
                    if corrupt.exists():
                        corrupt.unlink()
                    path.replace(corrupt)
            missing = [item for name, item in names.items() if not valid_hdf(output / name)]
            if not missing:
                break
            print(f"attempt {attempt}: {len(missing)} missing", flush=True)
            try:
                earthaccess.download(missing, output, threads=2)
            except Exception as error:
                print(f"retryable download failure: {type(error).__name__}", flush=True)
            if attempt < 5:
                time.sleep(2**attempt)
        missing_names = [name for name in names if not valid_hdf(output / name)]
        if missing_names:
            raise RuntimeError(f"Incomplete MODIS year {year}: {len(missing_names)} granules missing")
        for name in names:
            path = output / name
            expected[path.name] = {"bytes": path.stat().st_size, "sha256": sha256(path)}
    manifest = {
        "version": config["version"], "config_sha256": sha256(CONFIG),
        "files": dict(sorted(expected.items())), "file_count": len(expected),
        "bytes": sum(item["bytes"] for item in expected.values()),
        "acceptance_2024_accessed": False, "acceptance_2025_accessed": False,
        "south_africa_reused": False, "earth_engine_used": False,
    }
    (output / "source_manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"files": len(expected), "bytes": manifest["bytes"]}))


if __name__ == "__main__":
    main()