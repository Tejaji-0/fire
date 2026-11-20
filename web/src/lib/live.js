import { rankingMetrics } from './replay';

/** Index the live payload and precompute per-day summaries. */
export function indexLive(raw) {
  const nCells = raw.cells.lat.length;
  const nDays = raw.days.length;
  const obsIdx = raw.observed_through_index;
  const todayIdx = raw.days.indexOf(raw.today);

  const cellKey = new Map();
  for (let i = 0; i < nCells; i++) cellKey.set(`${Math.floor(raw.cells.lat[i])},${Math.floor(raw.cells.lon[i])}`, i);

  const pointsByDay = Array.from({ length: nDays }, () => []);
  const pt = raw.points;
  for (let k = 0; k < pt.day.length; k++) {
    pointsByDay[pt.day[k]].push({
      id: k, day: pt.day[k], lat: pt.lat[k], lng: pt.lon[k], n: pt.n[k], frp: pt.frp[k],
      frpMax: pt.frp_max?.[k], high: pt.high?.[k], last: pt.last?.[k],
    });
  }

  const probOf = (d, i) => (d <= obsIdx ? raw.hindcast[d]?.[i] : raw.forecast[d]?.[i]) ?? null;

  const daySummary = raw.days.map((_, d) => {
    const past = d <= obsIdx;
    let expected = 0, high = 0, burning = 0, detections = 0;
    const ps = [], ys = [];
    for (let i = 0; i < nCells; i++) {
      const p = probOf(d, i);
      if (p != null) { expected += p; if (p >= 0.5) high++; }
      if (past) {
        const c = raw.observed[d][i];
        detections += c;
        if (c > 0) burning++;
        if (p != null) { ps.push(p); ys.push(c > 0 ? 1 : 0); }
      }
    }
    const skill = past && ps.length && ys.some(Boolean) ? rankingMetrics(ps, ys) : null;
    return { past, expected, high, burning: past ? burning : null, detections: past ? detections : null, skill, hasPred: ps.length > 0 || !past };
  });

  return { ...raw, nCells, nDays, obsIdx, todayIdx, cellKey, pointsByDay, probOf, daySummary };
}

export function cellAt(live, lat, lng) {
  return live.cellKey.get(`${Math.floor(lat)},${Math.floor(lng)}`) ?? null;
}

/** Highest-ranked cells for a day: observed detections (past) or probability (future). */
export function topCells(live, d, k = 8) {
  const out = [];
  for (let i = 0; i < live.nCells; i++) {
    const v = d <= live.obsIdx ? live.observed[d][i] : live.forecast[d]?.[i];
    if (v) out.push([i, v]);
  }
  return out.sort((a, b) => b[1] - a[1]).slice(0, k).map(([i]) => i);
}

/** Expected (future) or observed (past) burning cells per country for a day. */
export function countryTotals(live, d, k = 6) {
  const m = new Map();
  for (let i = 0; i < live.nCells; i++) {
    const v = d <= live.obsIdx ? (live.observed[d][i] > 0 ? 1 : 0) : live.forecast[d]?.[i] ?? 0;
    if (v) m.set(live.cells.country[i], (m.get(live.cells.country[i]) ?? 0) + v);
  }
  return [...m.entries()].sort((a, b) => b[1] - a[1]).slice(0, k);
}

/** Cells to draw as prediction bars for a day: probability >= minP (highest first if more than `cap`). */
export function barCells(live, d, minP = 0.25, cap = 5000) {
  const out = [];
  for (let i = 0; i < live.nCells; i++) {
    const p = live.probOf(d, i);
    if (p != null && p >= minP) out.push({ i, p, lat: live.cells.lat[i], lng: live.cells.lon[i] });
  }
  if (out.length <= cap) return out;
  out.sort((a, b) => b.p - a.p);
  return out.slice(0, cap);
}

/** Bar height (globe radii): 0 at the display threshold, max at 100%, linear in between. */
export const barAltitude = (p, minP) => 0.002 + Math.max(0, (p - minP) / (1 - minP)) * 0.09;

export const fmtDay = s => new Date(`${s}T00:00:00Z`).toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric', timeZone: 'UTC' });
export const fmtCoord = (lat, lon) => `${Math.abs(lat).toFixed(1)}°${lat >= 0 ? 'N' : 'S'} ${Math.abs(lon).toFixed(1)}°${lon >= 0 ? 'E' : 'W'}`;
export const fmtUtcTime = hhmm => (hhmm == null ? '—' : `${String(Math.floor(hhmm / 100)).padStart(2, '0')}:${String(hhmm % 100).padStart(2, '0')} UTC`);
/** Probability label that never claims certainty. */
export const fmtChance = p => (p == null ? '—' : p > 0.99 ? '>99%' : p < 0.01 ? '<1%' : `${Math.round(p * 100)}%`);

export function dayLabel(live, d) {
  const rel = d - live.todayIdx;
  if (d <= live.obsIdx) return rel === -1 ? 'Yesterday · observed' : `${-rel} days ago · observed`;
  if (rel === 0) return 'Today · forecast';
  return `+${rel} day${rel > 1 ? 's' : ''} · forecast`;
}
