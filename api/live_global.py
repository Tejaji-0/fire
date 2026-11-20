"""Live global fire-activity forecast.

Data (no API keys):
  * NASA FIRMS VIIRS active fires, NOAA-20 + NOAA-21, last 7 days (NRT)
  * Open-Meteo daily weather: past 7 days + 7-day forecast, on a 3 deg land grid

Target: probability that VIIRS detects >= 1 fire (nominal/high confidence) in a
1 deg land cell on a given UTC day.

Model: HistGradientBoosting trained on the most recent week, re-fit at every
refresh. Each training row is (cell, target day d, horizon h): features are the
weather on d plus fire activity known at issue day d-h. Forecasts are issued
from the last complete FIRMS day.

Validation: the last complete day is held out and scored by a model trained
only on earlier target days (strictly forward), and compared with a
persistence baseline. Past-day predictions shown in the UI are
leave-one-day-out cross-validated, horizon 1.

Rate limits: Open-Meteo's free tier allows 10,000 location-calls per day; one
weather download is ~2,500. Weather is therefore refreshed at most every
WEATHER_TTL_H hours, a failed refresh is not retried for FAILURE_COOLDOWN_S,
and if Open-Meteo refuses, the last weather download (<= STALE_WEATHER_MAX_H
old) is reused and flagged as stale.

Caveats: past-day weather is Open-Meteo analysis (not the forecast that was
available then), and FIRMS includes persistent non-vegetation heat sources
(gas flares, volcanoes, industry).
"""
from __future__ import annotations

import io
import json
import threading
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import requests
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import average_precision_score, roc_auc_score

ROOT = Path(__file__).resolve().parent.parent
NE = ROOT / "data" / "reference" / "natural_earth"
CACHE = ROOT / "data" / "live_cache"

FIRMS_URLS = {
    "NOAA-20": "https://firms.modaps.eosdis.nasa.gov/data/active_fire/noaa-20-viirs-c2/csv/J1_VIIRS_C2_Global_7d.csv",
    "NOAA-21": "https://firms.modaps.eosdis.nasa.gov/data/active_fire/noaa-21-viirs-c2/csv/J2_VIIRS_C2_Global_7d.csv",
}
METEO_URL = "https://api.open-meteo.com/v1/forecast"
METEO_VARS = ["temperature_2m_max", "relative_humidity_2m_min", "wind_speed_10m_max",
              "precipitation_sum", "vapour_pressure_deficit_max", "et0_fao_evapotranspiration"]
CELL = 1.0        # target / fire-history resolution (deg)
NODE = 3.0        # weather grid resolution (deg)
MIN_LAT = -60.0   # exclude Antarctica
CHUNK = 100       # locations per Open-Meteo request
CHUNK_PAUSE = 12  # seconds between requests (~500 locations/min, under the 600/min limit)
REFRESH_H = 3              # rebuild forecast (new FIRMS detections) this often
WEATHER_TTL_H = 12         # re-download weather at most this often (~5,000 calls/day)
STALE_WEATHER_MAX_H = 72   # fall back to an older weather download if Open-Meteo refuses
FIRMS_TTL_H = 1
FAILURE_COOLDOWN_S = 30 * 60
MAX_H = 7


# --------------------------------------------------------------------------- grid

def _land_grid():
    """1 deg land cells (with country name) and the 3 deg weather nodes covering them."""
    path = CACHE / "grid.parquet"
    if path.exists():
        return pd.read_parquet(path)
    from shapely.geometry import Point, box, shape
    from shapely.ops import unary_union
    from shapely.prepared import prep

    land = unary_union([shape(f["geometry"]) for f in json.loads((NE / "ne_50m_land.geojson").read_text(encoding="utf-8"))["features"]])
    pl = prep(land)
    countries = [(f["properties"]["NAME"], prep(shape(f["geometry"])), shape(f["geometry"]))
                 for f in json.loads((NE / "ne_110m_admin_0_countries.geojson").read_text(encoding="utf-8"))["features"]]
    rows = []
    for lat0 in np.arange(MIN_LAT, 90, CELL):
        for lon0 in np.arange(-180, 180, CELL):
            if not pl.intersects(box(lon0, lat0, lon0 + CELL, lat0 + CELL)):
                continue
            c = Point(lon0 + CELL / 2, lat0 + CELL / 2)
            name = next((n for n, pg, _ in countries if pg.contains(c)), None)
            if name is None:  # coastal cell: nearest country
                name = min(countries, key=lambda t: t[2].distance(c))[0]
            rows.append((lat0 + CELL / 2, lon0 + CELL / 2, name))
    g = pd.DataFrame(rows, columns=["lat", "lon", "country"])
    g["node_lat"] = np.floor(g.lat / NODE) * NODE + NODE / 2
    g["node_lon"] = np.floor((g.lon + 180) / NODE) * NODE - 180 + NODE / 2
    CACHE.mkdir(parents=True, exist_ok=True)
    g.to_parquet(path, index=False)
    return g


# --------------------------------------------------------------------------- sources

def _age_h(path: Path) -> float:
    return (time.time() - path.stat().st_mtime) / 3600 if path.exists() else float("inf")


def _fresh(path: Path, hours: float) -> bool:
    return _age_h(path) < hours


def _fetch_firms(status) -> pd.DataFrame:
    path = CACHE / "firms.parquet"
    if _fresh(path, FIRMS_TTL_H):
        return pd.read_parquet(path)
    frames = []
    for i, (sat, url) in enumerate(FIRMS_URLS.items()):
        status(f"Downloading NASA FIRMS {sat} detections", 0.02 + 0.04 * i)
        r = requests.get(url, timeout=180)
        r.raise_for_status()
        df = pd.read_csv(io.StringIO(r.text), usecols=["latitude", "longitude", "acq_date", "acq_time", "confidence", "frp", "daynight"])
        df["satellite"] = sat
        frames.append(df)
    df = pd.concat(frames, ignore_index=True)
    df = df[df.confidence.isin(["nominal", "high"])].reset_index(drop=True)
    df.to_parquet(path, index=False)
    return df


def _download_weather(nodes: pd.DataFrame, status) -> pd.DataFrame:
    out = []
    n = len(nodes)
    for start in range(0, n, CHUNK):
        part = nodes.iloc[start:start + CHUNK]
        status(f"Fetching Open-Meteo weather ({start:,}/{n:,} grid points)", 0.1 + 0.75 * start / n)
        params = {
            "latitude": ",".join(f"{v:.2f}" for v in part.node_lat), "longitude": ",".join(f"{v:.2f}" for v in part.node_lon),
            "daily": ",".join(METEO_VARS), "past_days": 7, "forecast_days": 7, "timezone": "UTC",
        }
        for attempt in range(3):
            r = requests.get(METEO_URL, params=params, timeout=120)
            if r.status_code == 429:
                status(f"Open-Meteo rate limit, waiting ({start:,}/{n:,})", 0.1 + 0.75 * start / n)
                time.sleep(60)
                continue
            r.raise_for_status()
            break
        else:
            raise RuntimeError("Open-Meteo rate limit reached")
        payload = r.json()
        payload = payload if isinstance(payload, list) else [payload]
        for (nlat, nlon), item in zip(part[["node_lat", "node_lon"]].itertuples(index=False), payload):
            d = pd.DataFrame(item["daily"])
            d["node_lat"], d["node_lon"] = nlat, nlon
            out.append(d)
        if start + CHUNK < n:
            time.sleep(CHUNK_PAUSE)
    w = pd.concat(out, ignore_index=True).rename(columns={"time": "date"})
    w["date"] = pd.to_datetime(w["date"]).dt.date
    return w


def _fetch_weather(nodes: pd.DataFrame, status) -> tuple[pd.DataFrame, bool]:
    """Returns (weather, is_stale)."""
    path = CACHE / "weather.parquet"
    if _fresh(path, WEATHER_TTL_H):
        return pd.read_parquet(path), False
    try:
        w = _download_weather(nodes, status)
        w.to_parquet(path, index=False)
        return w, False
    except Exception:
        if _fresh(path, STALE_WEATHER_MAX_H):
            traceback.print_exc()
            status("Open-Meteo unavailable; reusing last weather download", 0.85)
            return pd.read_parquet(path), True
        raise


# --------------------------------------------------------------------------- features

FEATURES = ["tmax", "rhmin", "wind", "precip", "vpd", "et0", "precip_3d", "vpd_3d",
            "fire_issue", "fire_3d", "fire_7d", "nbr_issue", "nbr_3d", "frp_3d", "days_since_fire",
            "horizon", "abs_lat", "lat", "lon_sin", "lon_cos", "doy_sin", "doy_cos"]


def _cell_index(lat, lon):
    i = np.floor((np.asarray(lat) - MIN_LAT) / CELL).astype(int)
    j = np.floor((np.asarray(lon) + 180) / CELL).astype(int)
    return i, j


def _fire_cube(firms, grid, days):
    """counts[cell, day], frp[cell, day] for the grid cells."""
    key = {(a, b): k for k, (a, b) in enumerate(zip(*_cell_index(grid.lat, grid.lon)))}
    day_ix = {d: k for k, d in enumerate(days)}
    f = firms[firms.latitude >= MIN_LAT]
    ci, cj = _cell_index(f.latitude, f.longitude)
    dd = pd.to_datetime(f.acq_date).dt.date.map(day_ix)
    cell = np.array([key.get((a, b), -1) for a, b in zip(ci, cj)])
    ok = (cell >= 0) & dd.notna().to_numpy()
    counts = np.zeros((len(grid), len(days)), np.float32)
    frp = np.zeros_like(counts)
    np.add.at(counts, (cell[ok], dd[ok].astype(int).to_numpy()), 1)
    np.add.at(frp, (cell[ok], dd[ok].astype(int).to_numpy()), f.frp.to_numpy()[ok])
    return counts, frp


def _neighbors(grid):
    ci, cj = _cell_index(grid.lat, grid.lon)
    key = {(a, b): k for k, (a, b) in enumerate(zip(ci, cj))}
    ncol = int(round(360 / CELL))
    return [[key[(a + da, (b + db) % ncol)] for da in (-1, 0, 1) for db in (-1, 0, 1)
             if (da or db) and (a + da, (b + db) % ncol) in key] for a, b in zip(ci, cj)]


def _rows(grid, wx, counts, frp, nb, days, pairs):
    """Feature rows for (target_day_index, horizon) pairs; issue day = target - horizon."""
    n = len(grid)
    nb_sum = lambda m: np.array([m[ix].sum() if ix else 0.0 for ix in nb])
    out = []
    for d, h in pairs:
        t = d - h
        lo3, lo7 = max(0, t - 2), max(0, t - 6)
        c3 = counts[:, lo3:t + 1].sum(1)
        seen = counts[:, :t + 1] > 0
        days_since = np.where(seen.any(1), np.argmax(seen[:, ::-1], 1), np.nan)  # 0 = fire on issue day
        doy = days[d].timetuple().tm_yday
        w = wx[d]
        w3 = wx[max(0, d - 2):d + 1]
        out.append(pd.DataFrame({
            "cell": np.arange(n), "day": d, "horizon": h,
            "tmax": w["tmax"], "rhmin": w["rhmin"], "wind": w["wind"], "precip": w["precip"], "vpd": w["vpd"], "et0": w["et0"],
            "precip_3d": sum(x["precip"] for x in w3), "vpd_3d": sum(x["vpd"] for x in w3) / len(w3),
            "fire_issue": counts[:, t], "fire_3d": c3, "fire_7d": counts[:, lo7:t + 1].sum(1),
            "nbr_issue": nb_sum(counts[:, t]), "nbr_3d": nb_sum(c3), "frp_3d": frp[:, lo3:t + 1].sum(1),
            "days_since_fire": days_since,
            "abs_lat": np.abs(grid.lat.to_numpy()), "lat": grid.lat.to_numpy(),
            "lon_sin": np.sin(np.radians(grid.lon.to_numpy())), "lon_cos": np.cos(np.radians(grid.lon.to_numpy())),
            "doy_sin": np.sin(2 * np.pi * doy / 365.25), "doy_cos": np.cos(2 * np.pi * doy / 365.25),
            "y": (counts[:, d] > 0).astype(int) if d < counts.shape[1] else -1,
        }))
    return pd.concat(out, ignore_index=True)


def _model():
    return HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=100,
                                          l2_regularization=1.0, early_stopping=True, validation_fraction=0.15,
                                          n_iter_no_change=25, random_state=42)


def _skill(y, p):
    return {"rows": int(len(y)), "positives": int(y.sum()), "base_rate": float(y.mean()),
            "auc": float(roc_auc_score(y, p)), "ap": float(average_precision_score(y, p))}


# --------------------------------------------------------------------------- pipeline

def build(status=lambda msg, frac: None) -> dict:
    CACHE.mkdir(parents=True, exist_ok=True)
    status("Preparing global land grid", 0.01)
    grid = _land_grid()
    firms = _fetch_firms(status)
    nodes = grid[["node_lat", "node_lon"]].drop_duplicates().reset_index(drop=True)
    weather, weather_stale = _fetch_weather(nodes, status)

    status("Assembling features", 0.88)
    today = datetime.now(timezone.utc).date()
    firms_days = sorted(pd.to_datetime(firms.acq_date).dt.date.unique())
    last_obs = max(d for d in firms_days if d < today)  # last complete UTC day
    first_obs = min(firms_days)
    days = [d for d in sorted(weather.date.unique()) if d >= first_obs]
    if last_obs not in days:
        raise RuntimeError("Weather does not cover the latest fire observations")
    nd = len(days)
    obs_idx = days.index(last_obs)

    wmap = weather.set_index(["node_lat", "node_lon", "date"])
    keys = list(zip(grid.node_lat, grid.node_lon))
    wx = []
    for d in days:
        sub = wmap.xs(d, level="date").reindex(keys)
        wx.append({"tmax": sub.temperature_2m_max.to_numpy(), "rhmin": sub.relative_humidity_2m_min.to_numpy(),
                   "wind": sub.wind_speed_10m_max.to_numpy(), "precip": sub.precipitation_sum.to_numpy(),
                   "vpd": sub.vapour_pressure_deficit_max.to_numpy(), "et0": sub.et0_fao_evapotranspiration.to_numpy()})

    counts, frp = _fire_cube(firms, grid, days[: obs_idx + 1])
    nb = _neighbors(grid)

    train_pairs = [(d, h) for d in range(1, obs_idx + 1) for h in range(1, MAX_H + 1) if d - h >= 0]
    train = _rows(grid, wx, counts, frp, nb, days, train_pairs)

    status("Validating on the most recent day (held out)", 0.92)
    fit = train[train.day < obs_idx]
    test = train[train.day == obs_idx]
    val_model = _model().fit(fit[FEATURES], fit.y)
    test_p = val_model.predict_proba(test[FEATURES])[:, 1]
    # Persistence baseline: rank cells by recent fire activity only (no weather, no model).
    persist = (test.fire_issue * 1e6 + test.fire_3d * 1e3 + test.nbr_3d).to_numpy()
    validation = {"day": str(days[obs_idx]), "overall": _skill(test.y.to_numpy(), test_p),
                  "persistence_baseline": _skill(test.y.to_numpy(), persist), "by_horizon": {}}
    for h, g in test.assign(p=test_p, b=persist).groupby("horizon"):
        if g.y.nunique() == 2:
            validation["by_horizon"][int(h)] = {**_skill(g.y.to_numpy(), g.p.to_numpy()),
                                                "persistence_auc": float(roc_auc_score(g.y, g.b))}

    status("Cross-validated predictions for past days", 0.95)
    hind = np.full((len(grid), nd), np.nan, np.float32)
    h1 = train[train.horizon == 1]
    for d in range(1, obs_idx + 1):
        m = _model().fit(train.loc[train.day != d, FEATURES], train.loc[train.day != d, "y"])
        rows = h1[h1.day == d]
        hind[rows.cell.to_numpy(), d] = m.predict_proba(rows[FEATURES])[:, 1]

    status("Training on all observed days and forecasting", 0.97)
    final = _model().fit(train[FEATURES], train.y)
    max_trained_h = int(train.horizon.max())
    pred = np.full((len(grid), nd), np.nan, np.float32)
    for d in range(obs_idx + 1, nd):  # issued from the last observed day
        h = d - obs_idx
        if h > MAX_H:
            continue
        r = _rows(grid, wx, counts, frp, nb, days, [(d, h)])
        r["horizon"] = min(h, max_trained_h)  # longest lead seen in training (weather is still day d's)
        pred[r.cell.to_numpy(), d] = final.predict_proba(r[FEATURES])[:, 1]

    # Fire detections aggregated to 0.25 deg per day, for display.
    f = firms.copy()
    f["date"] = pd.to_datetime(f.acq_date).dt.date
    f = f[f.date.isin(days[: obs_idx + 1])]
    f["plat"] = (np.floor(f.latitude * 4) / 4 + 0.125).round(3)
    f["plon"] = (np.floor(f.longitude * 4) / 4 + 0.125).round(3)
    f["is_high"] = (f.confidence == "high").astype(int)
    pts = f.groupby(["date", "plat", "plon"]).agg(n=("frp", "size"), frp=("frp", "sum"), frp_max=("frp", "max"),
                                                   high=("is_high", "sum"), last=("acq_time", "max")).reset_index()
    day_ix = {d: k for k, d in enumerate(days)}

    payload = {
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "today": str(today), "last_observed": str(last_obs),
        "days": [str(d) for d in days], "observed_through_index": obs_idx,
        "cell_deg": CELL,
        "sources": {"fires": "NASA FIRMS VIIRS NRT (NOAA-20, NOAA-21), nominal+high confidence",
                    "weather": f"Open-Meteo daily ({len(nodes)} grid points at {NODE:g} deg)",
                    "weather_stale": weather_stale,
                    "firms_detections": int(len(firms)), "firms_fetched_utc": _mtime(CACHE / "firms.parquet"),
                    "weather_fetched_utc": _mtime(CACHE / "weather.parquet")},
        "model": {"type": "HistGradientBoostingClassifier", "features": FEATURES, "iterations": int(final.n_iter_),
                  "train_rows": int(len(train)), "train_positive_rate": float(train.y.mean()),
                  "max_trained_horizon": max_trained_h,
                  "target": f"P(VIIRS detects >= 1 fire in a {CELL:g} deg land cell that day)"},
        "validation": validation,
        "cells": {"lat": grid.lat.round(2).tolist(), "lon": grid.lon.round(2).tolist(), "country": grid.country.tolist()},
        "observed": [_round(counts[:, k], 0) for k in range(obs_idx + 1)],
        "hindcast": [_round(hind[:, k], 4) for k in range(nd)],
        "forecast": [_round(pred[:, k], 4) for k in range(nd)],
        "weather": {k: [_round(wx[d][k], 1) for d in range(nd)] for k in ("tmax", "rhmin", "wind", "precip", "vpd")},
        "points": {"day": pts.date.map(day_ix).tolist(), "lat": pts.plat.tolist(), "lon": pts.plon.tolist(),
                   "n": pts.n.tolist(), "frp": pts.frp.round(1).tolist(), "frp_max": pts.frp_max.round(1).tolist(),
                   "high": pts.high.tolist(), "last": pts["last"].astype(int).tolist()},
    }
    (CACHE / "live.json").write_text(json.dumps(payload, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    return payload


def _round(a, k):
    a = np.asarray(a, dtype=float)
    return [None if np.isnan(v) else (int(v) if k == 0 else round(float(v), k)) for v in a]


def _mtime(p: Path):
    return datetime.fromtimestamp(p.stat().st_mtime, timezone.utc).isoformat(timespec="seconds") if p.exists() else None


# --------------------------------------------------------------------------- service

class LiveService:
    """Builds the live forecast in a background thread and serves the latest result."""

    def __init__(self, refresh_hours: float = REFRESH_H):
        self.refresh_hours = refresh_hours
        self.state = {"state": "idle", "message": "", "progress": 0.0, "error": None}
        self.payload_path = CACHE / "live.json"
        self._lock = threading.Lock()
        self._thread = None
        self._last_failure = 0.0

    def _status(self, msg, frac):
        self.state.update(state="building", message=msg, progress=round(frac, 3))

    def _run(self):
        try:
            build(self._status)
            self.state.update(state="ready", message="Up to date", progress=1.0, error=None)
        except Exception as e:  # keep serving the previous payload if there is one
            traceback.print_exc()
            self._last_failure = time.time()
            self.state.update(state="ready" if self.payload_path.exists() else "error",
                              message="Refresh failed; retrying later", error=f"{type(e).__name__}: {e}")

    def ensure(self, force: bool = False):
        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            if not force:
                if _fresh(self.payload_path, self.refresh_hours):
                    self.state.update(state="ready", message="Up to date", progress=1.0)
                    return
                if time.time() - self._last_failure < FAILURE_COOLDOWN_S:
                    return  # don't hammer upstream services after a failure
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()

    def status(self):
        s = dict(self.state)
        s["has_data"] = self.payload_path.exists()
        s["data_generated_utc"] = _mtime(self.payload_path)
        return s


# --------------------------------------------------------------------------- point weather

_WX_CACHE: dict = {}
CURRENT_VARS = ["temperature_2m", "relative_humidity_2m", "apparent_temperature", "precipitation", "weather_code",
                "cloud_cover", "wind_speed_10m", "wind_direction_10m", "wind_gusts_10m", "vapour_pressure_deficit", "is_day"]


class WeatherUnavailable(Exception):
    """Open-Meteo could not be reached (network/DNS) or refused the request."""


WX_FRESH_S = 600            # serve from cache without asking upstream
WX_STALE_MAX_S = 6 * 3600   # fall back to a cached reading this old if upstream is unreachable


def current_weather(lat: float, lon: float) -> dict:
    """Current conditions + today's extremes at a point (Open-Meteo), cached 10 min per ~1 km.

    Transient network/DNS failures are retried; if Open-Meteo stays unreachable, the last
    cached reading for the spot (<= 6 h old) is returned with ``stale: True``.
    """
    key = (round(lat, 2), round(lon, 2))
    hit = _WX_CACHE.get(key)
    if hit and time.time() - hit[0] < WX_FRESH_S:
        return hit[1]
    params = {
        "latitude": key[0], "longitude": key[1], "current": ",".join(CURRENT_VARS),
        "daily": "temperature_2m_max,relative_humidity_2m_min,wind_speed_10m_max,precipitation_sum",
        "forecast_days": 1, "timezone": "auto", "wind_speed_unit": "kmh",
    }
    last_err = None
    for attempt in range(3):
        try:
            r = requests.get(METEO_URL, params=params, timeout=15)
            if r.status_code == 429:
                raise WeatherUnavailable("Open-Meteo rate limit reached; try again in a minute.")
            r.raise_for_status()
            j = r.json()
            out = {"lat": key[0], "lon": key[1], "timezone": j.get("timezone"), "elevation_m": j.get("elevation"),
                   "current": j["current"], "units": j["current_units"],
                   "today": {k: v[0] for k, v in j["daily"].items() if k != "time"}, "stale": False}
            if len(_WX_CACHE) > 2000:
                _WX_CACHE.clear()
            _WX_CACHE[key] = (time.time(), out)
            return out
        except (requests.ConnectionError, requests.Timeout) as e:  # DNS failure, dropped connection, timeout
            last_err = e
            time.sleep(1.0 * (attempt + 1))
        except requests.HTTPError as e:
            last_err = e
            break
    if hit and time.time() - hit[0] < WX_STALE_MAX_S:
        return {**hit[1], "stale": True, "cached_age_s": int(time.time() - hit[0])}
    if isinstance(last_err, (requests.ConnectionError, requests.Timeout)):
        raise WeatherUnavailable("Couldn't reach the weather service (network or DNS problem). "
                                 "Check the internet connection and retry.") from last_err
    raise WeatherUnavailable(f"Weather service error: {last_err}") from last_err
