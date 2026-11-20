
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union
import xarray as xr
import pandas as pd
import numpy as np
import requests
from shapely.geometry import box
import geopandas as gpd
class GridMETDownloader:
    BASE_URL = "http://thredds.northwestknowledge.net:8080/thredds/dodsC"
    VARIABLES = {
        'pr': 'precipitation_amount',
        'tmmn': 'air_temperature',
        'tmmx': 'air_temperature',
        'tmean': 'air_temperature',
        'rmin': 'relative_humidity',
        'rmax': 'relative_humidity',
        'sph': 'specific_humidity',
        'srad': 'surface_downwelling_shortwave_flux_in_air',
        'wind_speed': 'wind_speed',
        'th': 'wind_from_direction',
        'pet': 'potential_evapotranspiration',
        'etr': 'reference_evapotranspiration',
        'bi': 'burning_index_g',
        'erc': 'energy_release_component_g',
        'fm100': 'dead_fuel_moisture_100hr',
        'fm1000': 'dead_fuel_moisture_1000hr',
        'pdsi': 'palmer_drought_severity_index',
        'vpd': 'vapor_pressure_deficit'
    }
    def __init__(self, output_dir: Path):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.logger = logging.getLogger(__name__)
        self._cache = {}
    def get_dataset_url(self, variable: str, year: int) -> str:
        return f"{self.BASE_URL}/MET/{variable}_{year}.nc"
    def download_variable(
        self,
        variable: str,
        year: int,
        bbox: Optional[Tuple] = None,
        time_slice: Optional[slice] = None
    ) -> xr.Dataset:
        url = self.get_dataset_url(variable, year)
        self.logger.info(f"Opening {url}")
        ds = xr.open_dataset(url, engine='netcdf4')
        if time_slice:
            ds = ds.isel(day=time_slice)
        if bbox:
            min_lon, min_lat, max_lon, max_lat = bbox
            ds = ds.sel(
                lon=slice(min_lon, max_lon),
                lat=slice(max_lat, min_lat)
            )
        return ds
    def get_fire_weather_indices(
        self,
        year: int,
        bbox: Tuple
    ) -> xr.Dataset:
        variables = ['erc', 'bi', 'fm100', 'fm1000', 'vpd']
        datasets = []
        for var in variables:
            try:
                ds = self.download_variable(var, year, bbox=bbox)
                datasets.append(ds)
            except Exception as e:
                self.logger.error(f"Failed to download {var}: {e}")
        if not datasets:
            raise RuntimeError("No datasets could be downloaded")
        combined = xr.merge(datasets)
        return combined
    def extract_timeseries(
        self,
        dataset: xr.Dataset,
        lat: float,
        lon: float,
        variables: List[str]
    ) -> pd.DataFrame:
        data_slice = dataset.sel(lat=lat, lon=lon, method='nearest')
        df = data_slice.to_dataframe().reset_index()
        cols = ['day'] + [v for v in variables if v in df.columns]
        df = df[cols]
        df = df.rename(columns={'day': 'date'})
        return df
    def download_regional_timeseries(
        self,
        locations: List[Tuple[float, float]],
        years: List[int],
        bbox: Tuple,
        output_file: Optional[Path] = None
    ) -> pd.DataFrame:
        all_data = []
        for year in years:
            self.logger.info(f"Processing year {year}")
            try:
                ds = self.get_fire_weather_indices(year, bbox)
                for lat, lon in locations:
                    df = self.extract_timeseries(
                        ds, lat, lon,
                        ['erc', 'bi', 'fm100', 'vpd']
                    )
                    df['latitude'] = lat
                    df['longitude'] = lon
                    df['year'] = year
                    all_data.append(df)
            except Exception as e:
                self.logger.error(f"Failed for year {year}: {e}")
        if not all_data:
            return pd.DataFrame()
        combined = pd.concat(all_data, ignore_index=True)
        if output_file:
            combined.to_csv(output_file, index=False)
            self.logger.info(f"Saved to {output_file}")
        return combined