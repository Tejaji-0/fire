"""Download resumable Open-Meteo ERA5 daily weather for local 100-km blocks."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config/local_weather_augmentation_v1.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def block_centers(history_root: Path) -> pd.DataFrame:
    rows = []
    for year in range(2018, 2024):
        frame = pd.read_csv(history_root / f"cohort_{year}.csv", usecols=["spatial_block100km", "longitude", "latitude"])
        rows.append(frame)
    combined = pd.concat(rows, ignore_index=True)
    return combined.groupby("spatial_block100km", as_index=False).agg(latitude=("latitude", "mean"), longitude=("longitude", "mean")).sort_values("spatial_block100km").reset_index(drop=True)


def request_batch(session: requests.Session, config: dict, batch: pd.DataFrame) -> object:
    source = config["source"]
    params = {
        "latitude": ",".join(f"{value:.6f}" for value in batch.latitude),
        "longitude": ",".join(f"{value:.6f}" for value in batch.longitude),
        "start_date": source["start_date"], "end_date": source["end_date"],
        "daily": ",".join(source["daily_variables"]), "timezone": source["timezone"],
        "models": source["model"],
    }
    response = session.get(source["endpoint"], params=params, timeout=180)
    response.raise_for_status()
    payload = response.json()
    if isinstance(payload, dict) and payload.get("error"):
        raise ValueError(payload)
    return payload


def main() -> None:
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    inputs = config["inputs"]
    history_root = ROOT / inputs["local_history_cohort_root"]
    raw_root = ROOT / inputs["weather_raw_root"]
    processed_root = ROOT / inputs["weather_processed_root"]
    raw_root.mkdir(parents=True, exist_ok=True)
    processed_root.mkdir(parents=True, exist_ok=True)
    blocks = block_centers(history_root)
    blocks.to_csv(processed_root / "block_centers.csv", index=False)
    session = requests.Session()
    batch_size = int(config["source"]["batch_locations"])
    frames = []
    raw_hashes = {}
    for offset in range(0, len(blocks), batch_size):
        batch = blocks.iloc[offset:offset + batch_size].reset_index(drop=True)
        path = raw_root / f"batch_{offset // batch_size:03d}.json"
        if path.exists():
            payload = json.loads(path.read_text(encoding="utf-8"))
        else:
            payload = request_batch(session, config, batch)
            temporary = path.with_suffix(".json.tmp")
            temporary.write_text(json.dumps(payload, separators=(",", ":"), allow_nan=False), encoding="utf-8")
            temporary.replace(path)
        records = payload if isinstance(payload, list) else [payload]
        if len(records) != len(batch):
            raise ValueError(f"Weather batch location mismatch: {len(records)} != {len(batch)}")
        for index, record in enumerate(records):
            daily = record["daily"]
            expected_dates = pd.date_range(config["source"]["start_date"], config["source"]["end_date"], freq="D")
            if len(daily["time"]) != len(expected_dates) or list(daily["time"])[0] != str(expected_dates[0].date()):
                raise ValueError("Weather daily date coverage mismatch")
            frame = pd.DataFrame(daily)
            frame.insert(0, "spatial_block100km", batch.iloc[index].spatial_block100km)
            frame.insert(1, "requested_latitude", batch.iloc[index].latitude)
            frame.insert(2, "requested_longitude", batch.iloc[index].longitude)
            if frame[config["source"]["daily_variables"]].isna().any().any():
                raise ValueError(f"Weather source returned null values for {batch.iloc[index].spatial_block100km}")
            frames.append(frame)
        raw_hashes[path.name] = sha256(path)
        print(f"weather blocks: {min(offset + batch_size, len(blocks))}/{len(blocks)}", flush=True)
    weather = pd.concat(frames, ignore_index=True)
    output = processed_root / "weather_daily.csv.gz"
    weather.to_csv(output, index=False, compression="gzip", float_format="%.8g")
    manifest = {
        "version": config["experiment_id"], "config_sha256": sha256(CONFIG),
        "source": config["source"], "blocks": len(blocks), "rows": len(weather),
        "date_min": weather.time.min(), "date_max": weather.time.max(),
        "raw_hashes": raw_hashes, "weather_sha256": sha256(output),
        "weather_bytes": output.stat().st_size,
        "earth_engine_used": False, "acceptance_accessed": False,
    }
    (processed_root / "weather_manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"blocks": len(blocks), "rows": len(weather), "bytes": output.stat().st_size, "earth_engine_used": False, "acceptance_accessed": False}, indent=2))


if __name__ == "__main__":
    main()