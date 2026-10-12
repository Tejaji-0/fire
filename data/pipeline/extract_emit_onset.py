"""Extract measured EMIT spectra on a fixed 5 km equal-area grid."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import ee
import pandas as pd
from rasterio.warp import transform

from labels.build_matched_no_fire_controls import initialize_earth_engine


REGIONS = {"India": [72, 16, 84, 26], "Brazil": [-55, -20, -42, -5], "Australia": [125, -32, 145, -15]}
MONTHS = [1, 3, 5, 9, 11]
SPECTRAL = [f"reflectance_{index}" for index in range(285)]
WEATHER = ["temperature_2m", "dewpoint_temperature_2m", "u_component_of_wind_10m", "v_component_of_wind_10m", "volumetric_soil_water_layer_1"]


def grid_records(bounds: list, region: str, scene_id: str, acquisition: str, maximum: int) -> list[dict]:
    longitude = [point[0] for point in bounds]
    latitude = [point[1] for point in bounds]
    eastings, northings = transform("EPSG:4326", "EPSG:6933", longitude, latitude)
    records = []
    for column in range(math.floor(min(eastings) / 5000), math.ceil(max(eastings) / 5000)):
        for row in range(math.floor(min(northings) / 5000), math.ceil(max(northings) / 5000)):
            center_lon, center_lat = transform("EPSG:6933", "EPSG:4326", [(column + 0.5) * 5000], [(row + 0.5) * 5000])
            west, south, east, north = REGIONS[region]
            if west <= center_lon[0] <= east and south <= center_lat[0] <= north:
                records.append({"sample_id": f"{scene_id}:{column}:{row}", "scene_id": scene_id, "region": region, "grid_x": column, "grid_y": row, "longitude": center_lon[0], "latitude": center_lat[0], "acquisition_time": acquisition, "prediction_date": (pd.Timestamp(acquisition).normalize() + pd.Timedelta(days=1)).date().isoformat()})
    if len(records) > maximum:
        records = pd.DataFrame(records).sample(n=maximum, random_state=42).to_dict("records")
    return records


def extract_scene(scene_id: str, region: str, maximum: int, batch_size: int, target_records: list[dict] | None = None) -> pd.DataFrame:
    image = ee.Image(f"NASA/EMIT/L2A/RFL/{scene_id}")
    metadata = image.toDictionary(["system:time_start", "reflectance_wavelengths", "reflectance_fwhm"]).getInfo()
    wavelengths = metadata["reflectance_wavelengths"]
    if len(wavelengths) != 285:
        raise ValueError("Expected 285 calibrated EMIT wavelengths.")
    acquisition = pd.Timestamp(metadata["system:time_start"], unit="ms", tz="UTC").isoformat()
    if target_records is None:
        bounds = image.geometry().bounds(100).coordinates().getInfo()[0]
        records = grid_records(bounds, region, scene_id, acquisition, maximum)
    else:
        records = [dict(record, acquisition_time=acquisition) for record in target_records]
        if len({record["prediction_date"] for record in records}) != 1:
            raise ValueError("Targeted batches must share a forecast date for weather alignment.")
        for record in records:
            age = pd.Timestamp(record["prediction_date"],tz="UTC") - pd.Timestamp(acquisition)
            if record["scene_id"] != scene_id or record["region"] != region or not pd.Timedelta(0) < age <= pd.Timedelta(days=30):
                raise ValueError("Invalid targeted scene, region or pre-forecast imagery age.")
    if not records:
        return pd.DataFrame()
    countries = ee.FeatureCollection("FAO/GAUL/2015/level0").filter(ee.Filter.eq("ADM0_NAME", region))
    clear = image.select("aggregate_flag").eq(0).And(image.select("water_flag").eq(0))
    spectral = image.select(SPECTRAL).updateMask(clear)
    clear_fraction = clear.updateMask(image.select("reflectance_50").mask()).rename("clear_fraction")
    cutoff = ee.Date(records[0]["prediction_date"])
    weather = ee.ImageCollection("ECMWF/ERA5_LAND/DAILY_AGGR").filterDate(cutoff.advance(-30, "day"), cutoff)
    context = weather.select(WEATHER).mean().addBands(weather.select("total_precipitation_sum").sum().rename("precipitation_30d"))
    land_year = pd.Timestamp(acquisition).year - 2
    land = ee.ImageCollection("MODIS/061/MCD12Q1").filterDate(f"{land_year}-01-01", f"{land_year+1}-01-01").first().select("LC_Type1")
    vegetated = land.gte(1).And(land.lte(12)).Or(land.eq(14)).rename("vegetation_fraction")
    combined = spectral.addBands(clear_fraction).addBands(context).addBands(vegetated)
    results = []
    for offset in range(0, len(records), batch_size):
        batch = records[offset:offset + batch_size]
        features = []
        for record in batch:
            column, row = record["grid_x"], record["grid_y"]
            corners_lon, corners_lat = transform("EPSG:6933", "EPSG:4326", [column * 5000, (column + 1) * 5000], [row * 5000, (row + 1) * 5000])
            geometry = ee.Geometry.Rectangle([corners_lon[0], corners_lat[0], corners_lon[1], corners_lat[1]], geodesic=False)
            features.append(ee.Feature(geometry, record).set("inside_country", countries.geometry().contains(geometry.centroid(1), 1)))
        sampled = combined.reduceRegions(collection=ee.FeatureCollection(features), reducer=ee.Reducer.mean(), scale=60, tileScale=4).getInfo()["features"]
        results.extend(feature["properties"] for feature in sampled)
        print(f"EMIT {scene_id}: {min(offset + batch_size, len(records))}/{len(records)} cells", flush=True)
    metadata_path = Path("data/processed/emit_onset/scenes") / f"{scene_id}.json"
    metadata_path.parent.mkdir(parents=True, exist_ok=True)
    metadata_path.write_text(json.dumps({"asset": f"NASA/EMIT/L2A/RFL/{scene_id}", "metadata": metadata, "region": region, "acquisition": acquisition, "mask": "aggregate_flag=0 and water_flag=0", "grid_crs": "EPSG:6933", "grid_meters": 5000, "native_reduction_scale_meters": 60}, indent=2), encoding="utf-8")
    return pd.DataFrame(results)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--years", type=int, nargs="+", default=[2023, 2024])
    parser.add_argument("--regions", nargs="+", choices=list(REGIONS), default=list(REGIONS))
    parser.add_argument("--months", type=int, nargs="+", default=MONTHS)
    parser.add_argument("--scenes-per-month", type=int, default=2)
    parser.add_argument("--cells-per-scene", type=int, default=120)
    parser.add_argument("--batch-size", type=int, default=20)
    arguments = parser.parse_args()
    initialize_earth_engine("pre-ignition-prediction")
    root = Path("data/processed/emit_onset")
    root.mkdir(parents=True, exist_ok=True)
    completion = root / "extraction_complete.json"
    completion.unlink(missing_ok=True)
    selections = []
    for region in arguments.regions:
        for year in arguments.years:
            for month in arguments.months:
                start = f"{year}-{month:02d}-01"
                end = (pd.Timestamp(start) + pd.offsets.MonthBegin(1)).date().isoformat()
                collection = ee.ImageCollection("NASA/EMIT/L2A/RFL").filterDate(start, end).filterBounds(ee.Geometry.Rectangle(REGIONS[region]))
                ids = collection.limit(arguments.scenes_per_month).aggregate_array("system:index").getInfo()
                selections.append({"region":region,"year":year,"month":month,"scene_ids":ids})
                for scene_id in ids:
                    path = root / f"{region}_{scene_id}.csv"
                    if path.exists():
                        continue
                    frame = extract_scene(scene_id, region, arguments.cells_per_scene, arguments.batch_size)
                    if not frame.empty:
                        temporary = path.with_suffix(".csv.tmp")
                        frame.to_csv(temporary, index=False)
                        temporary.replace(path)
                        print(f"Checkpointed {path.name}: {len(frame)} spectral cells", flush=True)
    completion.write_text(json.dumps({"status":"completed","selection":selections,"years":arguments.years,"regions":arguments.regions,"months":arguments.months,"scenes_per_month":arguments.scenes_per_month,"cells_per_scene":arguments.cells_per_scene},indent=2),encoding="utf-8")


if __name__ == "__main__":
    main()