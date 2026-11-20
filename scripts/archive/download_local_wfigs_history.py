"""Download pre-2018 WFIGS history into an isolated local-only namespace."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import requests

from scripts.build_dataset_v2 import deduplicate_incidents, iter_arcgis_incidents, load_config, normalize_incident, sha256_file

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config/local_wfigs_history_v1.json"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true")
    arguments = parser.parse_args()
    local = json.loads(CONFIG.read_text(encoding="utf-8"))
    dataset = load_config()
    output_root = (ROOT / local["output_root"]).resolve()
    forbidden = [(ROOT / path).resolve() for path in local["forbidden_roots"]]
    if any(output_root.is_relative_to(path) or path.is_relative_to(output_root) for path in forbidden):
        raise ValueError("Local history output overlaps a protected Dataset V2 path")
    output_root.mkdir(parents=True, exist_ok=True)
    manifest = {
        "version": local["version"],
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "dataset_v2_config_sha256": sha256_file(ROOT / local["dataset_v2_config"]),
        "service": dataset["sources"]["wfigs"],
        "years": {},
        "acceptance_accessed": False,
    }
    session = requests.Session()
    for year in local["years"]:
        path = output_root / f"{year}.jsonl"
        if not arguments.verify_only:
            records = [normalize_incident(feature, year) for feature in iter_arcgis_incidents(session, dataset, year)]
            expected = int(local["expected_service_counts"][str(year)])
            if len(records) != expected:
                raise ValueError(f"WFIGS count changed for {year}: {len(records)} != {expected}")
            deduplicated = deduplicate_incidents(records)
            temporary = path.with_suffix(".jsonl.tmp")
            with temporary.open("w", encoding="utf-8") as stream:
                for record in deduplicated:
                    stream.write(json.dumps(record, sort_keys=True, allow_nan=False) + "\n")
            temporary.replace(path)
            metadata = {"downloaded": len(records), "deduplicated": len(deduplicated)}
        else:
            if not path.exists():
                raise FileNotFoundError(path)
            metadata = {"downloaded": int(local["expected_service_counts"][str(year)]), "deduplicated": sum(1 for line in path.open(encoding="utf-8") if line.strip())}
        metadata.update({"sha256": sha256_file(path), "bytes": path.stat().st_size})
        manifest["years"][str(year)] = metadata
    manifest_path = ROOT / local["manifest"]
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"years": manifest["years"], "acceptance_accessed": False, "output": str(output_root)}, indent=2))


if __name__ == "__main__":
    main()