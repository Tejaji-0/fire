"""Label EMIT grid samples using observed FIRMS onset, never exact ignition times."""

from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
from rasterio.warp import transform

from data.pipeline.extract_emit_onset import REGIONS, SPECTRAL


def outcome(connection: sqlite3.Connection, column: int, row: int, prediction: str) -> tuple[bool, int]:
    cutoff = pd.Timestamp(prediction)
    start = (cutoff - pd.Timedelta(days=30)).date().isoformat()
    end = (cutoff + pd.Timedelta(days=7)).date().isoformat()
    previous = connection.execute("SELECT 1 FROM events WHERE grid_x BETWEEN ? AND ? AND grid_y BETWEEN ? AND ? AND event_date >= ? AND event_date < ? LIMIT 1", (column-1, column+1, row-1, row+1, start, prediction)).fetchone()
    future = connection.execute("SELECT 1 FROM events WHERE grid_x=? AND grid_y=? AND event_date>=? AND event_date<? LIMIT 1", (column, row, prediction, end)).fetchone()
    return previous is None, int(future is not None)


def index_archive(root: Path, database: Path) -> None:
    database.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(database) as connection:
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("CREATE TABLE IF NOT EXISTS events(grid_x INTEGER,grid_y INTEGER,event_date TEXT,PRIMARY KEY(grid_x,grid_y,event_date)) WITHOUT ROWID")
        connection.execute("CREATE TABLE IF NOT EXISTS sources(path TEXT PRIMARY KEY,bytes INTEGER,mtime_ns INTEGER)")
        files = []
        for year in (2022, 2023, 2024):
            selected = sorted(root.glob(f"viirs-snpp_{year}_all_countries/viirs-snpp/{year}/viirs-snpp_{year}_*.csv"))
            if not selected:
                raise FileNotFoundError(f"Missing FIRMS archive year {year}")
            files.extend(selected)
        for file_index, path in enumerate(files, 1):
            stamp = path.stat()
            prior = connection.execute("SELECT bytes,mtime_ns FROM sources WHERE path=?", (str(path),)).fetchone()
            if prior:
                if prior != (stamp.st_size, stamp.st_mtime_ns):
                    raise ValueError(f"Archive changed after indexing: {path.name}")
                continue
            with connection:
                for frame in pd.read_csv(path, usecols=["latitude", "longitude", "acq_date", "confidence", "type"], chunksize=100000):
                    keep = pd.Series(False, index=frame.index)
                    for west,south,east,north in REGIONS.values():
                        keep |= frame.longitude.between(west-1,east+1) & frame.latitude.between(south-1,north+1)
                    frame = frame.loc[keep & frame.type.eq(0) & frame.confidence.isin(["n", "h"])]
                    if frame.empty:
                        continue
                    eastings,northings = transform("EPSG:4326", "EPSG:6933", frame.longitude.tolist(), frame.latitude.tolist())
                    columns = np.floor(np.asarray(eastings)/5000).astype(int)
                    rows = np.floor(np.asarray(northings)/5000).astype(int)
                    connection.executemany("INSERT OR IGNORE INTO events VALUES(?,?,?)", [(int(column),int(row),str(date)) for column,row,date in zip(columns,rows,frame.acq_date)])
                connection.execute("INSERT INTO sources VALUES(?,?,?)", (str(path),stamp.st_size,stamp.st_mtime_ns))
            print(f"Local 5km FIRMS index: {file_index}/{len(files)} files", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-index", action="store_true")
    arguments = parser.parse_args()
    root = Path("data/processed/emit_onset")
    database = root / "firms_5km.sqlite"
    if not arguments.skip_index:
        index_archive(Path("data/raw/firms"), database)
    frames = [pd.read_csv(path) for path in sorted(root.glob("*_EMIT_*.csv"))]
    if not frames:
        raise ValueError("No extracted EMIT scenes.")
    records = pd.concat(frames, ignore_index=True)
    records = records.sort_values("acquisition_time").drop_duplicates(["grid_x", "grid_y", "prediction_date"], keep="last")
    records["quality_eligible"] = records.inside_country.eq(True) & records.clear_fraction.ge(0.5) & records.vegetation_fraction.ge(0.5) & records.reindex(columns=SPECTRAL).notna().sum(axis=1).ge(200)
    with sqlite3.connect(f"file:{database.resolve().as_posix()}?mode=ro", uri=True) as connection:
        labels = [outcome(connection,int(record.grid_x),int(record.grid_y),str(record.prediction_date)) for record in records.itertuples()]
    records["quiet_30d_neighborhood"] = [quiet for quiet,label in labels]
    records["label"] = [label for quiet,label in labels]
    records["eligible"] = records.quality_eligible & records.quiet_30d_neighborhood
    records.to_csv(root / "onset_label_audit.csv", index=False)
    eligible = records.loc[records.eligible].copy()
    eligible.to_csv(root / "onset_cohort.csv", index=False)
    report = {"sample_rows":len(records),"eligible_rows":len(eligible),"positive_rows":int(eligible.label.sum()),"scene_count":int(eligible.scene_id.nunique()),"support":eligible.assign(year=pd.to_datetime(eligible.prediction_date).dt.year).groupby(["region","year"]).label.agg(["count","sum"]).reset_index().to_dict("records"),"label_scope":"nominal_or_high_confidence_SNPP_observed_vegetation_fire_onset_after_30d_no_detections_in_3x3_grid", "limitations":["No-detection windows do not guarantee satellite observation availability.","Not exact ignition times or wildfire-only labels.","Geography is limited to the specified three regional boxes.","Retrospective weather products do not establish issue-time availability."]}
    (root / "cohort_summary.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report,indent=2))


if __name__ == "__main__":
    main()