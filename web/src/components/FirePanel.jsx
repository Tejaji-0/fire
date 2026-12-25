import { useEffect, useState } from 'react';
import { FIRE, probRGB } from '../lib/color';
import { cellAt, fmtChance, fmtCoord, fmtDay, fmtUtcTime } from '../lib/live';

const WMO = {
  0: 'Clear sky', 1: 'Mainly clear', 2: 'Partly cloudy', 3: 'Overcast', 45: 'Fog', 48: 'Rime fog',
  51: 'Light drizzle', 53: 'Drizzle', 55: 'Heavy drizzle', 61: 'Light rain', 63: 'Rain', 65: 'Heavy rain',
  71: 'Light snow', 73: 'Snow', 75: 'Heavy snow', 80: 'Rain showers', 81: 'Heavy showers', 82: 'Violent showers',
  95: 'Thunderstorm', 96: 'Thunderstorm, hail', 99: 'Thunderstorm, heavy hail',
};
const COMPASS = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'];

// Same request and response shape as the API's /api/live/weather (api/live_global.py current_weather).
const CURRENT_VARS = ['temperature_2m', 'relative_humidity_2m', 'apparent_temperature', 'precipitation', 'weather_code',
  'cloud_cover', 'wind_speed_10m', 'wind_direction_10m', 'wind_gusts_10m', 'vapour_pressure_deficit', 'is_day'];

async function openMeteoDirect(lat, lon) {
  const la = Math.round(lat * 100) / 100, lo = Math.round(lon * 100) / 100;
  const q = new URLSearchParams({
    latitude: la, longitude: lo, current: CURRENT_VARS.join(','),
    daily: 'temperature_2m_max,relative_humidity_2m_min,wind_speed_10m_max,precipitation_sum',
    forecast_days: 1, timezone: 'auto', wind_speed_unit: 'kmh',
  });
  const r = await fetch(`https://api.open-meteo.com/v1/forecast?${q}`);
  if (r.status === 429) throw new Error('Open-Meteo rate limit reached; try again in a minute.');
  if (!r.ok) throw new Error(`Weather service error (HTTP ${r.status}).`);
  const j = await r.json();
  const today = Object.fromEntries(Object.entries(j.daily).filter(([k]) => k !== 'time').map(([k, v]) => [k, v[0]]));
  return { lat: la, lon: lo, timezone: j.timezone, elevation_m: j.elevation, current: j.current, units: j.current_units, today, stale: false };
}

/** Clicked fire hotspot: satellite detection details + live weather at that exact point. */
export function FirePanel({ live, fire, day, onOpenCell, onClose }) {
  const [wx, setWx] = useState(null);
  const [err, setErr] = useState(null);
  const [attempt, setAttempt] = useState(0);
  const cell = cellAt(live, fire.lat, fire.lng);
  const p = cell == null ? null : live.probOf(day, cell);
  const pToday = cell == null ? null : live.probOf(live.todayIdx, cell);

  useEffect(() => {
    let alive = true;
    setWx(null); setErr(null);
    fetch(`/api/live/weather?lat=${fire.lat}&lon=${fire.lng}`)
      .then(async r => {
        if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || `Weather request failed (HTTP ${r.status}).`);
        return r.json();
      })
      .catch(() => openMeteoDirect(fire.lat, fire.lng)) // static hosting: no API, ask Open-Meteo from the browser
      .then(j => alive && setWx(j))
      .catch(e => alive && setErr(e instanceof TypeError ? 'Couldn’t reach the weather service. Check the connection and retry.' : e.message));
    return () => { alive = false; };
  }, [fire.lat, fire.lng, attempt]);

  const c = wx?.current;
  const checks = c ? [
    { label: 'Dry air', on: c.relative_humidity_2m < 30, detail: `RH ${c.relative_humidity_2m}%` },
    { label: 'Hot', on: c.temperature_2m >= 30, detail: `${c.temperature_2m}°C` },
    { label: 'Windy', on: c.wind_gusts_10m >= 30, detail: `gusts ${c.wind_gusts_10m} km/h` },
    { label: 'No rain now', on: c.precipitation === 0, detail: `${c.precipitation} mm` },
  ] : [];

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-start justify-between border-b border-[var(--color-border)] px-4 py-3">
        <div>
          <div className="flex items-center gap-1.5 text-[10px] uppercase tracking-wider text-[var(--color-muted)]">
            <span className="h-2 w-2 rounded-full" style={{ background: FIRE }} /> Active fire · VIIRS
          </div>
          <div className="mt-0.5 text-sm font-semibold">{cell != null ? live.cells.country[cell] : 'Fire hotspot'}</div>
          <div className="text-xs text-[var(--color-muted)]">{fmtCoord(fire.lat, fire.lng)} · {fmtDay(live.days[fire.day])}</div>
        </div>
        <button onClick={onClose} className="rounded px-2 py-1 text-[var(--color-muted)] hover:bg-white/5 hover:text-white" aria-label="Close">✕</button>
      </div>

      <div className="flex-1 space-y-4 overflow-auto px-4 py-3">
        <div className="grid grid-cols-2 gap-2">
          <Stat label="Detections" value={fire.n.toLocaleString('en-US')} sub={`${fire.high ?? 0} high-confidence · ~28 km area`} />
          <Stat label="Fire power" value={`${Math.round(fire.frp).toLocaleString('en-US')} MW`} sub={`peak pixel ${fire.frpMax ?? '—'} MW`} />
        </div>
        <div className="text-[11px] text-[var(--color-muted)]">Last satellite pass over this spot: <span className="text-[var(--color-text)]">{fmtUtcTime(fire.last)}</span></div>

        <div className="rounded-md border border-[#2a3a50] bg-gradient-to-br from-[#13233a] to-[#0d1220] p-3">
          <div className="flex items-baseline justify-between">
            <div className="text-[10px] uppercase tracking-wider text-[var(--color-muted)]">Current weather here</div>
            {c && <div className="text-[10px] text-[var(--color-muted)]">{c.time.replace('T', ' ')} local</div>}
          </div>
          {!wx && !err && <div className="mt-2 animate-pulse text-xs text-[var(--color-muted)]">Fetching live conditions…</div>}
          {err && (
            <div className="mt-2 text-xs">
              <div className="text-[#e6a167]">⚠ {err}</div>
              <button className="btn-scientific mt-2" onClick={() => setAttempt(a => a + 1)}>↻ Retry</button>
            </div>
          )}
          {wx?.stale && (
            <div className="mt-1 text-[10px] text-[#e6a167]">
              Weather service unreachable — showing reading cached {Math.round((wx.cached_age_s ?? 0) / 60)} min ago.
            </div>
          )}
          {c && (
            <>
              <div className="mt-1 flex items-end justify-between">
                <div>
                  <div className="data-value text-3xl font-semibold">{Math.round(c.temperature_2m)}°C</div>
                  <div className="text-xs text-[var(--color-muted)]">feels {Math.round(c.apparent_temperature)}° · {WMO[c.weather_code] ?? `code ${c.weather_code}`}</div>
                </div>
                <WindDial dir={c.wind_direction_10m} speed={c.wind_speed_10m} />
              </div>
              <table className="data-table mt-2">
                <tbody>
                  <Row k="Humidity" v={`${c.relative_humidity_2m}%`} />
                  <Row k="Wind" v={`${c.wind_speed_10m} km/h from ${COMPASS[Math.round(c.wind_direction_10m / 45) % 8]}`} />
                  <Row k="Gusts" v={`${c.wind_gusts_10m} km/h`} />
                  <Row k="Precipitation" v={`${c.precipitation} mm`} />
                  <Row k="Vapour-pressure deficit" v={`${c.vapour_pressure_deficit} kPa`} />
                  <Row k="Cloud cover" v={`${c.cloud_cover}%`} />
                  <Row k="Today" v={`max ${wx.today.temperature_2m_max}°C · min RH ${wx.today.relative_humidity_2m_min}%`} />
                </tbody>
              </table>
              <div className="mt-3 text-[10px] uppercase tracking-wider text-[var(--color-muted)]">Fire-weather check (rule of thumb)</div>
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                {checks.map(ch => (
                  <span key={ch.label} title={ch.detail}
                        className={`rounded-full border px-2 py-0.5 text-[11px] ${ch.on ? 'border-[#ec835a] text-[#ec835a]' : 'border-[#2a3a50] text-[var(--color-muted)]'}`}>
                    {ch.on ? '▲' : '·'} {ch.label}
                  </span>
                ))}
              </div>
            </>
          )}
          <div className="mt-2 text-[9px] text-[#5d6d80]">Open-Meteo, {wx ? `${wx.elevation_m} m elevation` : 'live'}</div>
        </div>

        {cell != null && (
          <div className="rounded-md border border-[var(--color-border)] bg-[#0d1220] p-3">
            <div className="text-[10px] uppercase tracking-wider text-[var(--color-muted)]">Model for this 1° cell</div>
            <div className="mt-1 grid grid-cols-2 gap-2 text-xs">
              <div>
                <div className="text-[var(--color-muted)]">{day <= live.obsIdx ? 'Model predicted that day' : 'Forecast that day'}</div>
                <Chance p={p} />
              </div>
              <div>
                <div className="text-[var(--color-muted)]">Forecast today</div>
                <Chance p={pToday} />
              </div>
            </div>
            <button className="btn-scientific mt-3 w-full" onClick={() => onOpenCell(cell)}>View 14-day cell timeline →</button>
          </div>
        )}
      </div>
    </div>
  );
}

function Chance({ p }) {
  return (
    <div className="data-value mt-0.5 flex items-center gap-1.5 text-base font-semibold">
      {p != null && <span className="h-2.5 w-2.5 rounded-full" style={{ background: `rgb(${probRGB(p)})` }} />}
      {fmtChance(p)}
    </div>
  );
}

function Stat({ label, value, sub }) {
  return (
    <div className="rounded-md border border-[var(--color-border)] bg-[#0d1220] p-2.5">
      <div className="text-[10px] uppercase tracking-wider text-[var(--color-muted)]">{label}</div>
      <div className="data-value mt-0.5 text-lg font-semibold">{value}</div>
      <div className="text-[10px] leading-tight text-[var(--color-muted)]">{sub}</div>
    </div>
  );
}

const Row = ({ k, v }) => <tr><td className="text-[var(--color-muted)]">{k}</td><td className="data-value text-right">{v}</td></tr>;

function WindDial({ dir, speed }) {
  // Arrow points where the wind blows TO (meteorological direction + 180).
  return (
    <div className="flex flex-col items-center" title={`Wind from ${dir}°`}>
      <svg width="48" height="48" viewBox="-24 -24 48 48">
        <circle r="21" fill="none" stroke="#2a3a50" />
        <text y="-13" textAnchor="middle" className="fill-[#5d6d80] text-[8px]">N</text>
        <g transform={`rotate(${dir + 180})`}>
          <path d="M0,-15 L5,4 L0,0 L-5,4 Z" fill="#e8eef4" />
          <line x1="0" y1="0" x2="0" y2="14" stroke="#e8eef4" strokeWidth="2" strokeLinecap="round" />
        </g>
      </svg>
      <span className="data-value text-[10px] text-[var(--color-muted)]">{Math.round(speed)} km/h</span>
    </div>
  );
}
