"""Join observed fire-onset candidates to pre-forecast EMIT metadata before pixels."""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sqlite3
from collections import defaultdict
from pathlib import Path
from urllib.parse import unquote

import pandas as pd
import requests
from rasterio.warp import transform
from shapely.geometry import Point, Polygon

from data.pipeline.extract_emit_onset import REGIONS


def quiet(connection: sqlite3.Connection, column: int, row: int, cutoff: pd.Timestamp) -> bool:
    start=(cutoff-pd.Timedelta(days=30)).date().isoformat()
    end=cutoff.date().isoformat()
    for delta_x,delta_y in [(0,0)]+[(dx,dy) for dx in (-1,0,1) for dy in (-1,0,1) if (dx,dy)!=(0,0)]:
        found=connection.execute("SELECT 1 FROM events WHERE grid_x=? AND grid_y=? AND event_date>=? AND event_date<? LIMIT 1",(column+delta_x,row+delta_y,start,end)).fetchone()
        if found:
            return False
    return True


def candidates(database: Path, year: int, reservoir_size: int) -> pd.DataFrame:
    records=[]
    with sqlite3.connect(f"file:{database.resolve().as_posix()}?mode=ro",uri=True) as connection:
        if connection.execute("SELECT COUNT(*) FROM sources").fetchone()[0]==0:
            raise ValueError("Event index has no source provenance.")
        for region,bounds in REGIONS.items():
            eastings,northings=transform("EPSG:4326","EPSG:6933",[bounds[0],bounds[2]],[bounds[1],bounds[3]])
            pools=defaultdict(list)
            seen=defaultdict(int)
            randomizer=random.Random(42)
            rows=connection.execute("SELECT grid_x,grid_y,event_date FROM events WHERE grid_x BETWEEN ? AND ? AND grid_y BETWEEN ? AND ? AND event_date>=? AND event_date<? ORDER BY grid_x,grid_y,event_date",(int(eastings[0]//5000),int(eastings[1]//5000),int(northings[0]//5000),int(northings[1]//5000),f"{year}-01-01",f"{year+1}-01-01"))
            for column,row,date in rows:
                month=date[:7]
                seen[month]+=1
                pool=pools[month]
                if len(pool)<reservoir_size:
                    pool.append((column,row,date))
                else:
                    replacement=randomizer.randrange(seen[month])
                    if replacement<reservoir_size:
                        pool[replacement]=(column,row,date)
            for month,pool in sorted(pools.items()):
                for column,row,date in sorted(pool):
                    onset=pd.Timestamp(date)
                    if not quiet(connection,column,row,onset):
                        continue
                    identifier=hashlib.sha256(f"{column}:{row}:{date}".encode()).hexdigest()[:24]
                    lead=int(identifier[:8],16)%7
                    issue=onset-pd.Timedelta(days=lead)
                    if not quiet(connection,column,row,issue):
                        continue
                    longitude,latitude=transform("EPSG:6933","EPSG:4326",[(column+0.5)*5000],[(row+0.5)*5000])
                    records.append({"event_id":identifier,"region":region,"grid_x":column,"grid_y":row,"longitude":longitude[0],"latitude":latitude[0],"observed_onset_date":date,"prediction_date":issue.date().isoformat(),"lead_days":lead,"label":1})
                print(f"Onset screening {region} {month}: {len(pool)} sampled cell-days; {len(records)} cumulative candidates",flush=True)
    return pd.DataFrame(records,columns=["event_id","region","grid_x","grid_y","longitude","latitude","observed_onset_date","prediction_date","lead_days","label"])


def catalog(region: str, year: int, cache: Path) -> list[dict]:
    if cache.exists():
        stored=json.loads(cache.read_text(encoding="utf-8"))
        if stored["region"]!=region or stored["year"]!=year:
            raise ValueError("Catalog cache scope mismatch.")
        return stored["scenes"]
    scenes=[]
    start=f"{year-1}-12-01T00:00:00Z"
    end=f"{year}-12-31T23:59:59Z"
    for page in range(1,101):
        response=requests.get("https://cmr.earthdata.nasa.gov/search/granules.json",params={"short_name":"EMITL2ARFL","version":"001","bounding_box":",".join(map(str,REGIONS[region])),"temporal":f"{start},{end}","page_size":500,"page_num":page,"sort_key":"start_date"},timeout=60)
        response.raise_for_status()
        entries=response.json()["feed"]["entry"]
        for entry in entries:
            names=[entry.get("title","")]+[unquote(link.get("href","")) for link in entry.get("links",[])]
            scene_ids=[match.group(0) for name in names for match in re.finditer(r"EMIT_L2A_RFL_001_\d{8}T\d{6}_\d+_\d+",name)]
            scenes.append({"granule_id":entry["id"],"scene_id":scene_ids[0] if scene_ids else None,"time_start":entry["time_start"],"time_end":entry.get("time_end",entry["time_start"]),"polygons":entry.get("polygons",[])})
        print(f"Metadata only {region}: page {page}, {len(scenes)} scenes",flush=True)
        if len(entries)<500:
            break
    else:
        raise ValueError("Catalog pagination limit reached; refusing incomplete metadata.")
    cache.parent.mkdir(parents=True,exist_ok=True)
    temporary=cache.with_suffix(".json.tmp")
    temporary.write_text(json.dumps({"region":region,"year":year,"source":"NASA CMR EMITL2ARFL v001","scenes":scenes},indent=2),encoding="utf-8")
    temporary.replace(cache)
    return scenes


def footprints(scene: dict) -> list[Polygon]:
    polygons=[]
    for group in scene["polygons"]:
        for ring in group:
            values=list(map(float,ring.split()))
            if len(values)<6 or len(values)%2:
                continue
            polygon=Polygon([(values[index+1],values[index]) for index in range(0,len(values),2)])
            if polygon.is_valid and not polygon.is_empty:
                polygons.append(polygon)
    return polygons


def match_event(event: dict, scenes: list[dict], maximum_age_days: int) -> dict | None:
    issue=pd.Timestamp(event["prediction_date"],tz="UTC")
    earliest=issue-pd.Timedelta(days=maximum_age_days)
    location=Point(event["longitude"],event["latitude"])
    eligible=[]
    for scene in scenes:
        start=pd.Timestamp(scene["time_start"])
        end=pd.Timestamp(scene["time_end"])
        if not scene["scene_id"] or not (earliest<=start and end<issue):
            continue
        if any(polygon.covers(location) for polygon in footprints(scene)):
            eligible.append((end,scene))
    if not eligible:
        return None
    _,chosen=max(eligible,key=lambda item:(item[0],item[1]["scene_id"]))
    return {**event,"scene_id":chosen["scene_id"],"granule_id":chosen["granule_id"],"acquisition_time":chosen["time_start"],"image_age_days":(issue-pd.Timestamp(chosen["time_start"])).total_seconds()/86400,"match_status":"metadata_overlap_only_quality_and_corrobation_pending","sampling_role":"event_enriched_training_candidate_not_representative_test"}


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year",type=int,default=2023,choices=[2023])
    parser.add_argument("--reservoir-per-region-month",type=int,default=1000)
    parser.add_argument("--maximum-image-age-days",type=int,default=30)
    arguments=parser.parse_args()
    if arguments.reservoir_per_region_month<=0 or not 1<=arguments.maximum_image_age_days<=30:
        raise ValueError("Positive reservoir size and image age between 1 and 30 days are required.")
    output=Path("data/processed/event_first_onset")
    output.mkdir(parents=True,exist_ok=True)
    events=candidates(Path("data/processed/emit_onset/firms_5km.sqlite"),arguments.year,arguments.reservoir_per_region_month)
    events.to_csv(output / "onset_candidates.csv",index=False)
    matches=[]
    for region,group in events.groupby("region"):
        scenes=catalog(region,arguments.year,output / f"emit_catalog_{region}_{arguments.year}.json")
        for event in group.to_dict("records"):
            match=match_event(event,scenes,arguments.maximum_image_age_days)
            if match:
                matches.append(match)
    table=pd.DataFrame(matches)
    table.to_csv(output / "pre_forecast_scene_matches.csv",index=False)
    report={"year":arguments.year,"candidate_onsets":len(events),"metadata_matched_onsets":len(table),"distinct_scenes":int(table.scene_id.nunique()) if len(table) else 0,"matches_by_region":table.region.value_counts().to_dict() if len(table) else {},"maximum_image_age_days":arguments.maximum_image_age_days,"pixel_extraction_started":False,"evaluation_policy":"2024 and scene-first observations are not used to enrich this training-candidate search; representative evaluation is still required","limitations":["Not a complete global wildfire registry; these are observed vegetation-fire onset candidates within the existing three study boxes.","Incident clustering and burned-area corroboration are pending.","Metadata center-point overlap does not establish clear usable cell spectra.","No-detection history is not proof of satellite observation coverage.","Event-focused sampling cannot establish deployment precision or calibrated probabilities."]}
    (output / "matching_summary.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report,indent=2))


if __name__=="__main__":
    main()