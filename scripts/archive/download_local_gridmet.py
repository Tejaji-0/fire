"""Download frozen annual gridMET fire-danger files with resume and hashes."""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

import requests


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "config/local_gridmet_v1.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def download(session: requests.Session, url: str, output: Path, request: dict) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    partial = output.with_suffix(output.suffix + ".part")
    attempts = int(request["attempts"])
    for attempt in range(1, attempts + 1):
        offset = partial.stat().st_size if partial.exists() else 0
        headers = {"Range": f"bytes={offset}-"} if offset else {}
        try:
            with session.get(
                url,
                headers=headers,
                stream=True,
                timeout=(
                    float(request["connect_timeout_seconds"]),
                    float(request["read_timeout_seconds"]),
                ),
            ) as response:
                response.raise_for_status()
                if offset and response.status_code != 206:
                    partial.unlink()
                    offset = 0
                mode = "ab" if offset and response.status_code == 206 else "wb"
                with partial.open(mode) as stream:
                    for block in response.iter_content(chunk_size=int(request["chunk_bytes"])):
                        if block:
                            stream.write(block)
            partial.replace(output)
            return
        except (requests.RequestException, OSError):
            if attempt == attempts:
                raise
            time.sleep(min(2**attempt, 30))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--year", type=int, action="append")
    args = parser.parse_args()

    config_path = args.config if args.config.is_absolute() else ROOT / args.config
    config = json.loads(config_path.read_text(encoding="utf-8"))
    source = config["source"]
    years = args.year or source["years"]
    forbidden_years = set(config["forbidden"]["years"])
    if set(years) & forbidden_years:
        raise ValueError("Sealed 2024/2025 data cannot be downloaded during development")
    if not set(years).issubset(source["years"]):
        raise ValueError("Requested year is outside the frozen development source")

    raw_root = ROOT / config["raw_root"]
    session = requests.Session()
    session.headers["User-Agent"] = "fire-research-gridmet/1.0"
    files = {}
    for year in years:
        for variable in source["variables"]:
            name = f"{variable}_{year}.nc"
            output = raw_root / name
            url = f"{source['base_url']}/{name}"
            if not output.exists():
                print(f"downloading {name}", flush=True)
                download(session, url, output, config["request"])
            files[name] = {
                "url": url,
                "bytes": output.stat().st_size,
                "sha256": sha256(output),
            }
            print(f"verified {name}: {files[name]['bytes']:,} bytes", flush=True)

    manifest = {
        "version": config["version"],
        "config_sha256": sha256(config_path),
        "provider": source["provider"],
        "years": years,
        "variables": source["variables"],
        "files": files,
        "acceptance_2024_accessed": False,
        "acceptance_2025_accessed": False,
        "south_africa_reused": False,
        "earth_engine_used": False,
    }
    raw_root.mkdir(parents=True, exist_ok=True)
    (raw_root / "source_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps({"files": len(files), "bytes": sum(item["bytes"] for item in files.values())}))


if __name__ == "__main__":
    main()