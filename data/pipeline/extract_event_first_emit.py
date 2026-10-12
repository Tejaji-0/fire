"""Extract only metadata-matched fire cells, keeping forecast-time context aligned."""

import argparse
from pathlib import Path

import pandas as pd

from data.pipeline.extract_emit_onset import extract_scene, SPECTRAL
from labels.build_matched_no_fire_controls import initialize_earth_engine


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit-events",type=int)
    parser.add_argument("--batch-size",type=int,default=5)
    arguments=parser.parse_args()
    root=Path("data/processed/event_first_onset")
    matches=pd.read_csv(root / "pre_forecast_scene_matches.csv")
    if arguments.limit_events is not None:
        matches=matches.head(arguments.limit_events)
    if matches.empty:
        raise ValueError("No metadata-matched candidates.")
    output=root / "spectral_candidates"
    output.mkdir(exist_ok=True)
    initialize_earth_engine("pre-ignition-prediction")
    for (region,scene_id,prediction),group in matches.groupby(["region","scene_id","prediction_date"],sort=True):
        path=output / f"{region}_{scene_id}_{prediction}.csv"
        if path.exists():
            saved=pd.read_csv(path)
            if set(group.event_id).issubset(set(saved.event_id)):
                continue
        records=[]
        for record in group.to_dict("records"):
            record["sample_id"] = f"{record['event_id']}:{scene_id}:{prediction}"
            records.append(record)
        frame=extract_scene(scene_id,region,len(records),arguments.batch_size,target_records=records)
        frame["spectral_quality_pass"] = frame.inside_country.eq(True) & frame.clear_fraction.ge(0.5) & frame.vegetation_fraction.ge(0.5) & frame.reindex(columns=SPECTRAL).notna().sum(axis=1).ge(200)
        temporary=path.with_suffix(".csv.tmp")
        frame.to_csv(temporary,index=False)
        temporary.replace(path)
        print(f"Targeted cells saved: {len(frame)}; spectral quality passes: {int(frame.spectral_quality_pass.sum())}; {scene_id}",flush=True)


if __name__=="__main__":
    main()