"""Build land-cover-matched no-fire controls from the complete local FIRMS archive."""

from __future__ import annotations

import argparse
import random
import sqlite3
from pathlib import Path

import ee
import h3
import pandas as pd


EARTH_ENGINE_DEADLINE_MS = 120000
EARTH_ENGINE_MAX_ATTEMPTS = 3


def initialize_earth_engine(project: str) -> None:
    ee.Initialize(project=project)
    ee.data.setDeadline(EARTH_ENGINE_DEADLINE_MS)


def random_descendant(parent: str, target_resolution: int, randomizer: random.Random) -> str:
    cell = parent
    while h3.get_resolution(cell) < target_resolution:
        cell = randomizer.choice(list(h3.cell_to_children(cell, h3.get_resolution(cell) + 1)))
    return cell


def h3_geometry(cell: str) -> ee.Geometry:
    boundary = h3.cell_to_boundary(cell)
    coordinates = [[longitude, latitude] for latitude, longitude in boundary]
    coordinates.append(coordinates[0])
    return ee.Geometry.Polygon([coordinates])


def sample_band(image: ee.Image, records: pd.DataFrame, identifier: str, band: str, scale: int, reduction: str = "mode") -> pd.DataFrame:
    if reduction not in {"mode", "max"}:
        raise ValueError("Unsupported spatial reduction.")
    features = [
        ee.Feature(h3_geometry(record.h3_cell), {identifier: str(getattr(record, identifier))})
        for record in records.itertuples(index=False)
    ]
    for attempt in range(1, EARTH_ENGINE_MAX_ATTEMPTS + 1):
        try:
            sampled = image.select(band).reduceRegions(
                collection=ee.FeatureCollection(features), reducer=getattr(ee.Reducer, reduction)(), scale=scale
            ).getInfo()["features"]
            break
        except Exception as error:
            if attempt == EARTH_ENGINE_MAX_ATTEMPTS:
                raise RuntimeError(f"Earth Engine request failed after {attempt} attempts.") from error
            print(f"Earth Engine request attempt {attempt} failed; retrying.")
    return pd.DataFrame(
        {
            identifier: str(feature["properties"][identifier]),
            band: feature["properties"].get(reduction),
        }
        for feature in sampled
    )


def enrich_land_cover(records: pd.DataFrame, identifier: str, project: str, batch_size: int) -> pd.DataFrame:
    enriched = []
    for year, group in records.groupby("year", sort=True):
        image = ee.ImageCollection("MODIS/061/MCD12Q1").filterDate(f"{year}-01-01", f"{year + 1}-01-01").first()
        if image is None:
            raise ValueError(f"MCD12Q1 has no image for {year}.")
        for offset in range(0, len(group), batch_size):
            chunk = group.iloc[offset : offset + batch_size]
            enriched.append(sample_band(image, chunk, identifier, "LC_Type1", 500))
            print(f"Land cover {year}: {min(offset + len(chunk), len(group)):,} / {len(group):,}")
    values = pd.concat(enriched, ignore_index=True)
    result = records.merge(values, on=identifier, how="left", validate="one_to_one")
    result["LC_Type1"] = pd.to_numeric(result["LC_Type1"], errors="coerce").astype("Int64")
    return result


def build_candidates(
    positives: pd.DataFrame,
    region_resolution: int,
    candidates_per_positive: int,
    randomizer: random.Random,
    candidate_prefix: str = "",
) -> pd.DataFrame:
    records = []
    for positive in positives.itertuples(index=False):
        parent = h3.cell_to_parent(positive.h3_cell, region_resolution)
        neighborhood = [
            cell
            for cell in h3.grid_disk(positive.h3_cell, 4)
            if cell != positive.h3_cell and h3.cell_to_parent(cell, region_resolution) == parent
        ]
        randomizer.shuffle(neighborhood)
        candidate_cells = neighborhood[: candidates_per_positive // 2]
        while len(candidate_cells) < candidates_per_positive:
            candidate_cell = random_descendant(parent, h3.get_resolution(positive.h3_cell), randomizer)
            if candidate_cell != positive.h3_cell:
                candidate_cells.append(candidate_cell)
        for attempt, candidate_cell in enumerate(candidate_cells):
            latitude, longitude = h3.cell_to_latlng(candidate_cell)
            records.append(
                {
                    "candidate_id": f"{positive.positive_id}-{candidate_prefix}{attempt}",
                    "positive_id": positive.positive_id,
                    "h3_cell": candidate_cell,
                    "region_h3_parent": parent,
                    "latitude": latitude,
                    "longitude": longitude,
                    "prediction_date": positive.prediction_date,
                    "outcome_date": positive.outcome_date,
                    "year": positive.year,
                    "month": positive.month,
                }
            )
    return pd.DataFrame(records).drop_duplicates(["positive_id", "h3_cell"])


def select_land_cover_matches(positives: pd.DataFrame, candidates: pd.DataFrame, candidates_per_positive: int) -> pd.DataFrame:
    candidates = candidates.merge(
        positives[["positive_id", "h3_cell", "LC_Type1"]].rename(columns={"h3_cell": "positive_h3_cell", "LC_Type1": "positive_LC_Type1"}),
        on="positive_id",
        how="inner",
        validate="many_to_one",
    )
    matches = candidates[
        candidates["LC_Type1"].notna()
        & candidates["positive_LC_Type1"].notna()
        & (candidates["LC_Type1"] == candidates["positive_LC_Type1"])
        & (candidates["h3_cell"] != candidates["positive_h3_cell"])
    ].copy()
    return matches.sort_values("candidate_id").groupby("positive_id", as_index=False).head(candidates_per_positive)


def mark_firms_events(candidates: pd.DataFrame, event_index: Path) -> pd.Series:
    if not event_index.exists():
        raise FileNotFoundError(f"FIRMS event index does not exist: {event_index}")
    windows = []
    for candidate in candidates.itertuples(index=False):
        for date in pd.date_range(pd.Timestamp(candidate.prediction_date) + pd.Timedelta(days=1), candidate.outcome_date):
            windows.append((date.strftime("%Y-%m-%d"), candidate.h3_cell, candidate.candidate_id))
    connection = sqlite3.connect(event_index)
    connection.execute("CREATE TEMP TABLE candidate_windows (event_date TEXT NOT NULL, h3_cell TEXT NOT NULL, candidate_id TEXT NOT NULL)")
    connection.executemany("INSERT INTO candidate_windows (event_date, h3_cell, candidate_id) VALUES (?, ?, ?)", windows)
    connection.execute("CREATE INDEX candidate_windows_lookup ON candidate_windows (event_date, h3_cell)")
    event_ids = {
        row[0]
        for row in connection.execute(
            """
            SELECT DISTINCT candidate_windows.candidate_id
            FROM candidate_windows
            INNER JOIN events USING (event_date, h3_cell)
            """
        )
    }
    connection.close()
    return candidates["candidate_id"].isin(event_ids)


def burn_exclusion_image(image: ee.Image) -> ee.Image:
    quality = image.select("QA").unmask(0)
    valid_land = quality.bitwiseAnd(3).eq(3)
    full_period = quality.bitwiseAnd(4).eq(0)
    no_special_condition = quality.rightShift(5).bitwiseAnd(7).eq(0)
    observed = valid_land.And(full_period).And(no_special_condition)
    return image.select("BurnDate").unmask(0).gt(0).Or(observed.Not()).rename("BurnDate")


def mark_mcd64_monthly_burns(candidates: pd.DataFrame, project: str, batch_size: int) -> pd.Series:
    initialize_earth_engine(project)
    checks = []
    for candidate in candidates.itertuples(index=False):
        for month in pd.period_range(pd.Timestamp(candidate.prediction_date), pd.Timestamp(candidate.outcome_date), freq="M"):
            checks.append({"check_id": f"{candidate.candidate_id}-{month}", "candidate_id": candidate.candidate_id, "h3_cell": candidate.h3_cell, "month": str(month)})
    check_frame = pd.DataFrame(checks)
    burned_ids: set[str] = set()
    for month, group in check_frame.groupby("month", sort=True):
        start = pd.Period(month, freq="M").start_time.strftime("%Y-%m-%d")
        end = (pd.Period(month, freq="M").end_time + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
        image = ee.ImageCollection("MODIS/061/MCD64A1").filterDate(start, end).first()
        for offset in range(0, len(group), batch_size):
            chunk = group.iloc[offset : offset + batch_size]
            sampled = sample_band(burn_exclusion_image(image), chunk, "check_id", "BurnDate", 500, reduction="max")
            burn_values = pd.to_numeric(sampled["BurnDate"], errors="coerce")
            burned_ids.update(sampled.loc[burn_values.isna() | (burn_values > 0), "check_id"])
            print(f"MCD64A1 {month}: {min(offset + len(chunk), len(group)):,} / {len(group):,}")
    burned_candidates = set(check_frame.loc[check_frame["check_id"].isin(burned_ids), "candidate_id"])
    return candidates["candidate_id"].isin(burned_candidates)


def apply_fire_exclusions(candidates: pd.DataFrame, event_index: Path, project: str, batch_size: int) -> pd.DataFrame:
    candidates["firms_event_in_outcome_window"] = mark_firms_events(candidates, event_index)
    candidates["mcd64_burn_in_touched_month"] = mark_mcd64_monthly_burns(candidates, project, batch_size)
    return candidates


def choose_controls(candidates: pd.DataFrame) -> pd.DataFrame:
    eligible = candidates[~candidates["firms_event_in_outcome_window"] & ~candidates["mcd64_burn_in_touched_month"]].copy()
    return eligible.sort_values("candidate_id").groupby("positive_id", as_index=False).head(1)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build H3 no-fire controls matched to verified positives.")
    parser.add_argument("--positives", default="data/processed/occurrence_positive_cells.csv")
    parser.add_argument("--firms-index", default="data/processed/firms_h3_event_index.sqlite")
    parser.add_argument("--output", default="data/processed/occurrence_matched_no_fire_controls.csv")
    parser.add_argument("--candidate-output", default="data/processed/occurrence_control_candidates.csv")
    parser.add_argument("--project", default="pre-ignition-prediction")
    parser.add_argument("--region-resolution", type=int, default=3)
    parser.add_argument("--candidates-per-positive", type=int, default=30)
    parser.add_argument("--fallback-candidates-per-round", type=int, default=50)
    parser.add_argument("--fallback-rounds", type=int, default=20)
    parser.add_argument("--batch-size", type=int, default=200)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--start-index", type=int, default=0)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--append", action="store_true", help="Append this completed batch to existing output CSV files.")
    arguments = parser.parse_args()
    initialize_earth_engine(arguments.project)
    positives = pd.read_csv(arguments.positives, parse_dates=["prediction_date", "outcome_date"]).copy()
    positives = positives.iloc[arguments.start_index :].copy()
    if arguments.limit is not None:
        positives = positives.head(arguments.limit).copy()
    if positives.empty:
        raise ValueError("The selected positive-label batch is empty.")
    positives["positive_id"] = [f"positive-{index}" for index in positives.index]
    positives["year"] = positives["outcome_date"].dt.year
    positives["month"] = positives["outcome_date"].dt.month
    positives = enrich_land_cover(positives, "positive_id", arguments.project, arguments.batch_size)
    if positives["LC_Type1"].isna().any():
        raise ValueError("At least one positive could not be assigned an annual MCD12Q1 land-cover class.")
    candidates = build_candidates(positives, arguments.region_resolution, arguments.candidates_per_positive, random.Random(arguments.seed))
    candidates = enrich_land_cover(candidates, "candidate_id", arguments.project, arguments.batch_size)
    candidates = select_land_cover_matches(positives, candidates, arguments.candidates_per_positive)
    if candidates.empty:
        raise ValueError("No same-land-cover candidates were generated.")
    candidates = apply_fire_exclusions(candidates, Path(arguments.firms_index), arguments.project, arguments.batch_size)
    controls = choose_controls(candidates)
    unmatched = positives[~positives["positive_id"].isin(controls["positive_id"])].copy()
    for fallback_round in range(1, arguments.fallback_rounds + 1):
        if unmatched.empty:
            break
        fallback = build_candidates(
            unmatched,
            arguments.region_resolution,
            arguments.fallback_candidates_per_round,
            random.Random(arguments.seed + fallback_round),
            candidate_prefix=f"fallback-{fallback_round}-",
        )
        fallback = enrich_land_cover(fallback, "candidate_id", arguments.project, arguments.batch_size)
        fallback = select_land_cover_matches(unmatched, fallback, arguments.fallback_candidates_per_round)
        if not fallback.empty:
            fallback = apply_fire_exclusions(fallback, Path(arguments.firms_index), arguments.project, arguments.batch_size)
            candidates = pd.concat([candidates, fallback], ignore_index=True)
            controls = choose_controls(candidates)
        unmatched = positives[~positives["positive_id"].isin(controls["positive_id"])].copy()
        print(f"Fallback round {fallback_round}: {len(unmatched):,} positives still require controls")
    candidate_output = Path(arguments.candidate_output)
    candidate_output.parent.mkdir(parents=True, exist_ok=True)
    candidates.to_csv(candidate_output, mode="a" if arguments.append else "w", header=not arguments.append or not candidate_output.exists(), index=False)
    controls["label"] = 0
    controls["label_provenance"] = "matched_MCD12Q1_control_no_standard_quality_FIRMS_event_in_exact_7_day_window_and_no_MCD64A1_burn_in_touched_month"
    controls = controls.merge(
        positives[["positive_id", "country", "source_file", "representative_detection_id"]], on="positive_id", how="left", validate="one_to_one"
    )
    output = Path(arguments.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    controls.to_csv(output, mode="a" if arguments.append else "w", header=not arguments.append or not output.exists(), index=False)
    print(f"Saved {len(controls):,} matched no-fire controls to {output}")
    print(f"Positives with controls: {controls['positive_id'].nunique():,} / {len(positives):,}")


if __name__ == "__main__":
    main()