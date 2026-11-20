"""Efficient development-only label/prevalence audit for frozen Dataset V2 samples."""

from __future__ import annotations

from bisect import bisect_left
from collections import defaultdict
from datetime import date
import json
from pathlib import Path

import pandas as pd
from rasterio.warp import transform

from scripts.build_dataset_v2 import load_config, load_development_incidents, sha256_file

ROOT = Path(__file__).resolve().parents[1]


def ordinal(value: str) -> int:
    return date.fromisoformat(value[:10]).toordinal()


def build_index(records: list[dict], cell_size: int) -> tuple[dict, dict]:
    cells: dict[tuple[int, int], list[tuple[int, str]]] = defaultdict(list)
    missing_coordinates = 0
    for record in records:
        longitude, latitude = record.get("longitude"), record.get("latitude")
        if longitude is None or latitude is None:
            missing_coordinates += 1; continue
        xs, ys = transform("EPSG:4326", "EPSG:6933", [float(longitude)], [float(latitude)])
        cell = (int(xs[0] // cell_size), int(ys[0] // cell_size))
        cells[cell].append((ordinal(record["discovery_utc"]), str(record["UniqueFireIdentifier"])))
    for key in cells:
        cells[key].sort()
    return cells, {"records": len(records), "indexed_cells": len(cells), "missing_coordinates": missing_coordinates}


def window(events: list[tuple[int, str]], start: int, end: int) -> list[tuple[int, str]]:
    return events[bisect_left(events, (start, "")):bisect_left(events, (end, ""))]


def main() -> None:
    config = load_config()
    sealed = ROOT / config["paths"]["acceptance_sealed"]
    sealed_before = {"exists": sealed.exists(), "bytes": sealed.stat().st_size if sealed.exists() else None,
                     "sha256_from_metadata": json.loads(sealed.with_suffix(".metadata.json").read_text(encoding="utf-8"))["sha256"]}
    incidents = load_development_incidents(config)  # hard guard forbids acceptance path
    index, index_audit = build_index(incidents, config["population"]["grid"]["cell_size_m"])
    output = {"scope": "frozen_uniform_samples_before_observation_and_vegetation_filter",
              "acceptance_file_opened": False, "acceptance_seal": sealed_before,
              "incident_index": index_audit, "years": {}, "total": {}}
    all_positive_ids: set[str] = set(); total_rows = total_quiet = total_positive = 0
    for year in config["population"]["years"]["train"] + config["population"]["years"]["development"]:
        samples = pd.read_csv(ROOT / config["paths"]["processed_root"] / "frozen" / "samples" / f"{year}.csv")
        positive_ids: set[str] = set(); quiet = positives = 0
        for row in samples.itertuples():
            issue = date.fromisoformat(row.issue_date).toordinal()
            cell_x = int(row.grid_x // config["population"]["grid"]["cell_size_m"])
            cell_y = int(row.grid_y // config["population"]["grid"]["cell_size_m"])
            prior = []
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    prior.extend(window(index.get((cell_x+dx, cell_y+dy), []), issue-30, issue))
            is_quiet = not prior
            outcome = window(index.get((cell_x, cell_y), []), issue, issue+7)
            quiet += int(is_quiet)
            positives += int(is_quiet and bool(outcome))
            if is_quiet:
                positive_ids.update(identifier for _, identifier in outcome)
        rows = len(samples)
        output["years"][str(year)] = {"sampled_rows": rows, "quiet_rows": quiet,
            "positive_rows_before_observation_filter": positives,
            "sampled_positive_prevalence": positives/rows,
            "quiet_positive_prevalence": positives/quiet if quiet else None,
            "unique_positive_incidents": len(positive_ids),
            "sampling_file_sha256": sha256_file(ROOT / config["paths"]["processed_root"] / "frozen" / "samples" / f"{year}.csv")}
        total_rows += rows; total_quiet += quiet; total_positive += positives; all_positive_ids.update(positive_ids)
    output["total"] = {"sampled_rows": total_rows, "quiet_rows": total_quiet,
        "positive_rows_before_observation_filter": total_positive,
        "sampled_positive_prevalence": total_positive/total_rows,
        "quiet_positive_prevalence": total_positive/total_quiet if total_quiet else None,
        "unique_positive_incidents": len(all_positive_ids)}
    current_metadata = json.loads(sealed.with_suffix(".metadata.json").read_text(encoding="utf-8"))
    if current_metadata["sha256"] != sealed_before["sha256_from_metadata"] or sealed.stat().st_size != sealed_before["bytes"]:
        raise ValueError("Acceptance seal changed during development audit.")
    path = ROOT / config["paths"]["processed_root"] / "label_only_audit.json"
    path.write_text(json.dumps(output, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    lines = ["# Dataset V2 Audit", "", "Status: **feature extraction incomplete; label-only development audit complete**", "",
        "This audit covers all 600,000 frozen 2018–2023 uniform opportunities before VIIRS observation and lagged-vegetation eligibility. It is not a substitute for the completed modeling cohort.", "",
        "| Year | Sampled | Quiet | Positive rows | Unique incidents | Sampled prevalence |",
        "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for year, values in output["years"].items():
        lines.append(f"| {year} | {values['sampled_rows']:,} | {values['quiet_rows']:,} | {values['positive_rows_before_observation_filter']:,} | {values['unique_positive_incidents']:,} | {values['sampled_positive_prevalence']:.4%} |")
    total = output["total"]
    lines.extend(["", f"Total sampled prevalence before observation/vegetation filtering: **{total['sampled_positive_prevalence']:.4%}**.",
        f"Quiet-eligible prevalence before observation/vegetation filtering: **{total['quiet_positive_prevalence']:.4%}**.",
        f"Unique positive WFIGS incidents represented: **{total['unique_positive_incidents']:,}**.", "",
        "WFIGS discovery is a reported timestamp, not exact ignition. Initial coordinates can be uncertain; records are deduplicated by UniqueFireIdentifier and the earliest valid discovery. No-detection can reflect incomplete incident reporting. VIIRS observation eligibility and vegetation filters remain pending, so these are not final cohort counts.", "",
        "The sealed 2024 acceptance JSONL was not opened; only its metadata checksum and file size were checked.", ""])
    (ROOT / config["paths"]["audit"]).write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps(output, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
