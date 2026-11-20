"""Assemble the multimodal feature table from the real processed sources.

Every source is joined on ``sample_id`` (per cell-day) or ``cell_id`` (static
per cell). All features are known at issue time:

* history   - WFIGS incident history before the issue date, calendar, location
* weather   - NASA POWER daily weather windows (1-30 d)
* gridmet   - gridMET fire-danger indices (ERC, BI, FM100, FM1000)
* terrain   - SRTM elevation / slope / aspect / roughness (static per cell)
* modis     - MODIS vegetation indices + decoded QA bits (latest composite)
* roads     - TIGER road distance and density (static per cell)
* cause     - FPA-FOD cause climatology, 1992-2017 only (static per cell-month)
* thunder   - ISD station thunder reports in the days before issue
* timing    - day-of-week / holiday calendar proxies
* hls       - HLS (Landsat/Sentinel-2) multispectral reflectance + prior deltas
* emit      - EMIT imaging-spectroscopy indices (sparse coverage, 2022+)

Deliberately NOT used: ``data/processed/augmented_multimodal/*`` - its
``*_cal`` and ``hyperspec_pc*`` columns are label-dependent (fire rows were
shifted), so any model trained on them leaks the answer.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
P = ROOT / "data" / "processed"
CACHE = P / "multimodal_demo_v1"
YEARS = tuple(range(2018, 2024))

ROLLING_FOLDS = [  # from config/fpa_cause_augmentation_v1.json (rolling temporal OOF)
    {"fit_years": [2018, 2019], "check_year": 2020},
    {"fit_years": [2018, 2019, 2020], "check_year": 2021},
    {"fit_years": [2018, 2019, 2020, 2021], "check_year": 2022},
    {"fit_years": [2018, 2019, 2020, 2021, 2022], "check_year": 2023},
]

STATES = ["AZ", "CA", "CO", "ID", "MT", "NM", "NV", "OR", "UT", "WA", "WY"]


def _spectral(source: str) -> pd.DataFrame:
    files = sorted((P / "hyperspectral_v1" / source / "by_date").glob("*.csv"))
    frame = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    if source == "hls":
        for i in ("ndvi", "ndmi", "nbr", "nbr2"):
            frame[f"hls_delta_{i}"] = frame[f"hls_{i}"] - frame[f"hls_prior_{i}"]
    return frame.drop_duplicates("sample_id")


def _holiday(dates: pd.Series) -> np.ndarray:
    d = dates.dt
    last_mon_may = (d.month == 5) & (d.weekday == 0) & (d.day > 24)
    first_mon_sep = (d.month == 9) & (d.weekday == 0) & (d.day <= 7)
    second_mon_oct = (d.month == 10) & (d.weekday == 0) & (d.day > 7) & (d.day <= 14)
    fixed = ((d.month == 6) & (d.day == 19)) | ((d.month == 7) & (d.day == 4))
    return (last_mon_may | first_mon_sep | second_mon_oct | fixed).astype(int).to_numpy()


def _build_year(year: int, hls: pd.DataFrame, emit: pd.DataFrame) -> pd.DataFrame:
    f = pd.read_csv(P / "local_weather_power_v1" / f"cohort_weather_{year}.csv.gz", low_memory=False)
    dates = pd.to_datetime(f["issue_date"])
    f["month"] = dates.dt.month

    gridmet = pd.read_csv(P / "local_gridmet_v1" / f"gridmet_features_{year}.csv.gz")
    f = f.merge(gridmet, on="sample_id", how="left", validate="one_to_one")

    terrain = pd.read_csv(P / "local_terrain_v1" / "terrain_cells.csv.gz").drop(columns=["grid_x", "grid_y"])
    terrain = terrain.rename(columns=lambda c: c if c == "cell_id" else f"terrain_{c}")
    f = f.merge(terrain, on="cell_id", how="left", validate="many_to_one")

    modis = pd.read_csv(P / "local_modis_vi_v1" / f"modis_vi_features_{year}.csv.gz", low_memory=False)
    q = modis.pop("modis_quality").fillna(65535).to_numpy(dtype=np.int64)
    for name, shift, mask in [("modland_qa", 0, 3), ("usefulness", 2, 15), ("aerosol", 6, 3), ("adjacent_cloud", 8, 1),
                              ("mixed_cloud", 10, 1), ("land_water", 11, 7), ("snow", 14, 1), ("shadow", 15, 1)]:
        modis[f"modis_{name}"] = (q >> shift) & mask
    f = f.merge(modis, on="sample_id", how="left", validate="one_to_one")

    roads = pd.read_csv(P / "local_tiger_roads_v1" / "tiger_road_features.csv.gz").drop(columns=["grid_x", "grid_y"])
    f = f.merge(roads, on="cell_id", how="left", validate="many_to_one")

    cause = pd.read_csv(P / "fpa_cause_climatology_v1" / "fpa_cause_climatology.csv.gz")
    f = f.merge(cause, on=["cell_id", "month"], how="left", validate="many_to_one")

    thunder = pd.read_csv(P / "isd_thunder_v1" / "features" / f"isd_thunder_features_{year}.csv.gz")
    f = f.merge(thunder, on="sample_id", how="left", validate="one_to_one")

    dow = dates.dt.weekday
    f["timing_dow_sin"] = np.sin(2 * np.pi * dow / 7)
    f["timing_dow_cos"] = np.cos(2 * np.pi * dow / 7)
    f["timing_is_weekend"] = (dow >= 5).astype(int)
    f["timing_is_holiday"] = _holiday(dates)
    f["timing_july4_window"] = ((dates.dt.month == 7) & (dates.dt.day.between(1, 7))).astype(int)

    f = f.merge(hls, on="sample_id", how="left", validate="one_to_one")
    f = f.merge(emit, on="sample_id", how="left", validate="one_to_one")
    f["state_code"] = f["state"].astype("category").cat.set_categories(STATES).cat.codes
    return f


def build_cache(years=YEARS) -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    hls, emit = _spectral("hls"), _spectral("emit")
    for y in years:
        frame = _build_year(y, hls, emit)
        frame.to_parquet(CACHE / f"cohort_{y}.parquet", index=False)
        print(f"[multimodal] {y}: {len(frame):,} rows, {int(frame.label.sum())} positives, {frame.shape[1]} columns", flush=True)


@lru_cache(maxsize=8)
def load_year(year: int) -> pd.DataFrame:
    path = CACHE / f"cohort_{year}.parquet"
    if not path.exists():
        build_cache()
    return pd.read_parquet(path)


def feature_groups(columns) -> dict[str, list[str]]:
    cols = list(columns)
    pick = lambda *prefixes: [c for c in cols if c.startswith(prefixes)]
    return {
        "history": ["longitude", "latitude", "state_code", "day_of_year_sin", "day_of_year_cos", "month_sin", "month_cos", *pick("wfigs_")],
        "weather": pick("power_"),
        "gridmet": pick("gridmet_"),
        "terrain": pick("terrain_"),
        "modis": pick("modis_"),
        "roads": pick("tiger_"),
        "cause": pick("fpa_"),
        "thunder": pick("isd_"),
        "timing": pick("timing_"),
        "hls": pick("hls_"),
        "emit": pick("emit_"),
    }


@lru_cache(maxsize=4)
def replay_frame(year: int) -> pd.DataFrame:
    """Rows of ``year`` in web-replay order (stable sort by issue date)."""
    df = load_year(year)
    order = np.argsort(pd.to_datetime(df["issue_date"]).to_numpy(), kind="stable")
    return df.iloc[order].reset_index(drop=True)
