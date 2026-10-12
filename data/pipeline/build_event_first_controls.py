"""Construct same-scene non-fire controls without changing the onset definition."""

from __future__ import annotations

import argparse
import json
import random
import sqlite3
from pathlib import Path

import pandas as pd
from rasterio.warp import transform
from shapely.geometry import Point

from data.pipeline.extract_emit_onset import REGIONS, SPECTRAL, extract_scene
from data.pipeline.match_onsets_to_emit import footprints, quiet
from labels.build_matched_no_fire_controls import initialize_earth_engine


def no_fire_window(connection: sqlite3.Connection, column: int, row: int, prediction: str) -> bool:
    cutoff = pd.Timestamp(prediction)
    if not quiet(connection, column, row, cutoff):
        return False
    end = (cutoff + pd.Timedelta(days=7)).date().isoformat()
    return connection.execute("SELECT 1 FROM events WHERE grid_x=? AND grid_y=? AND event_date>=? AND event_date<? LIMIT 1", (column,row,prediction,end)).fetchone() is None


def quality_pass(frame: pd.DataFrame) -> pd.Series:
    flags = frame.reindex(columns=["inside_country","clear_fraction","vegetation_fraction"])
    return flags.inside_country.eq(True) & flags.clear_fraction.ge(0.5) & flags.vegetation_fraction.ge(0.5) & frame.reindex(columns=SPECTRAL).notna().sum(axis=1).ge(200)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit-positives", type=int)
    parser.add_argument("--controls-per-positive", type=int, default=2)
    parser.add_argument("--candidates-per-round", type=int, default=10)
    parser.add_argument("--rounds", type=int, default=4)
    arguments = parser.parse_args()
    if min(arguments.controls_per_positive, arguments.candidates_per_round, arguments.rounds) < 1:
        raise ValueError("Search and control counts must be positive.")
    root = Path("data/processed/event_first_onset")
    files = sorted((root / "spectral_candidates").glob("*.csv"))
    if not files:
        raise ValueError("No extracted event candidates.")
    positives = pd.concat([pd.read_csv(path) for path in files], ignore_index=True)
    positives = positives.loc[positives.spectral_quality_pass.eq(True)].drop_duplicates("event_id").sort_values("event_id")
    if arguments.limit_positives is not None:
        positives = positives.head(arguments.limit_positives)
    if positives.empty:
        raise ValueError("No quality-passing positives.")
    output = root / "control_candidates"
    output.mkdir(exist_ok=True)
    catalogs = {}
    for path in root.glob("emit_catalog_*.json"):
        for scene in json.loads(path.read_text(encoding="utf-8"))["scenes"]:
            if scene["scene_id"]:
                catalogs[scene["scene_id"]] = scene
    database = Path("data/processed/emit_onset/firms_5km.sqlite").resolve()
    initialize_earth_engine("pre-ignition-prediction")
    with sqlite3.connect(f"file:{database.as_posix()}?mode=ro",uri=True) as connection:
        for positive in positives.to_dict("records"):
            target = output / f"{positive['event_id']}.csv"
            saved = pd.read_csv(target) if target.exists() else pd.DataFrame()
            if len(saved) and int(saved.spectral_quality_pass.eq(True).sum()) >= arguments.controls_per_positive:
                continue
            polygons = footprints(catalogs[positive["scene_id"]])
            offsets = [(delta_x,delta_y) for delta_x in range(-8,9) for delta_y in range(-8,9) if (delta_x,delta_y)!=(0,0)]
            random.Random(int(positive["event_id"][:8],16)).shuffle(offsets)
            seen = set(zip(saved.grid_x,saved.grid_y)) if len(saved) else set()
            proposed = []
            for delta_x,delta_y in offsets:
                column,row = int(positive["grid_x"])+delta_x,int(positive["grid_y"])+delta_y
                if (column,row) in seen or not no_fire_window(connection,column,row,positive["prediction_date"]):
                    continue
                longitude,latitude = transform("EPSG:6933","EPSG:4326",[(column+0.5)*5000],[(row+0.5)*5000])
                west,south,east,north = REGIONS[positive["region"]]
                if not (west<=longitude[0]<=east and south<=latitude[0]<=north):
                    continue
                if not any(polygon.covers(Point(longitude[0],latitude[0])) for polygon in polygons):
                    continue
                proposed.append({"sample_id":f"control:{positive['event_id']}:{column}:{row}","event_id":positive["event_id"],"region":positive["region"],"scene_id":positive["scene_id"],"grid_x":column,"grid_y":row,"longitude":longitude[0],"latitude":latitude[0],"prediction_date":positive["prediction_date"],"label":0,"sampling_role":"same_scene_date_event_matched_control_not_representative_evaluation"})
            for offset in range(0,min(len(proposed),arguments.rounds*arguments.candidates_per_round),arguments.candidates_per_round):
                batch = proposed[offset:offset+arguments.candidates_per_round]
                frame = extract_scene(positive["scene_id"],positive["region"],len(batch),5,target_records=batch)
                frame["spectral_quality_pass"] = quality_pass(frame)
                frame["quiet_30d_neighborhood"] = True
                frame["no_firms_in_outcome_window"] = True
                saved = pd.concat([saved,frame],ignore_index=True)
                temporary = target.with_suffix(".csv.tmp")
                saved.to_csv(temporary,index=False)
                temporary.replace(target)
                count = int(saved.spectral_quality_pass.eq(True).sum())
                print(f"Controls for {positive['event_id']}: {count} quality-passing candidates",flush=True)
                if count>=arguments.controls_per_positive:
                    break
            if not len(saved):
                print(f"No eligible local control proposals for {positive['event_id']}",flush=True)


if __name__=="__main__":
    main()