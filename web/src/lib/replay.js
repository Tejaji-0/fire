// Loading, indexing and metrics for the scored replay cohort.

export async function loadReplay(year, onProgress) {
  const res = await fetch(`/demo/replay_${year}.json`);
  if (!res.ok) throw new Error(`Could not load replay_${year}.json (HTTP ${res.status}). Run scripts/build_web_demo_data.py.`);
  const total = Number(res.headers.get('content-length')) || 0;
  let text;
  if (res.body && total && onProgress) {
    const reader = res.body.getReader();
    const chunks = [];
    let received = 0;
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      chunks.push(value);
      received += value.length;
      onProgress(Math.min(received / total, 1));
    }
    text = new TextDecoder().decode(concat(chunks, received));
  } else {
    text = await res.text();
  }
  return indexReplay(JSON.parse(text));
}

function concat(chunks, size) {
  const out = new Uint8Array(size);
  let o = 0;
  for (const c of chunks) { out.set(c, o); o += c.length; }
  return out;
}

function indexReplay(raw) {
  const { columns: c, n, n_days: nDays } = raw;
  // Rows are sorted by day; dayStart[d]..dayStart[d+1] are the rows of day d.
  const dayStart = new Int32Array(nDays + 1);
  for (let i = 0; i < n; i++) dayStart[c.day[i] + 1]++;
  for (let d = 0; d < nDays; d++) dayStart[d + 1] += dayStart[d];

  const firesPerDay = new Int32Array(nDays);
  for (let i = 0; i < n; i++) if (c.y[i]) firesPerDay[c.day[i]]++;

  const p = Float64Array.from(c.p);
  const sortedP = Float64Array.from(p).sort();
  const start = new Date(`${raw.start_date}T00:00:00Z`);

  return {
    ...raw,
    c,
    p,
    dayStart,
    firesPerDay,
    sortedP,
    dateOf: d => new Date(start.getTime() + d * 86400000),
    yearMetrics: rankingMetrics(p, c.y),
  };
}

/** Share of the season's scores strictly below `v` (0..1). */
export function percentileOf(replay, v) {
  const a = replay.sortedP;
  let lo = 0, hi = a.length;
  while (lo < hi) { const m = (lo + hi) >> 1; if (a[m] < v) lo = m + 1; else hi = m; }
  return lo / a.length;
}

/** Average precision, ROC-AUC and top-k capture over a full set of scores. */
export function rankingMetrics(p, y) {
  const idx = Array.from(p.keys()).sort((a, b) => p[b] - p[a]);
  const pos = y.reduce((s, v) => s + v, 0);
  const neg = y.length - pos;
  const cuts = [0.01, 0.05, 0.1, 0.2];
  const capture = {};
  let tp = 0, ap = 0, aucSum = 0;
  for (let k = 0; k < idx.length; k++) {
    if (y[idx[k]]) { tp++; ap += tp / (k + 1); }
    else aucSum += tp; // positives ranked above this negative
    for (const f of cuts) if (k + 1 === Math.round(idx.length * f)) capture[f] = pos ? tp / pos : 0;
  }
  // capture[f]: share of all fires that fall in the riskiest fraction f of cells.
  return { ap: pos ? ap / pos : 0, auc: pos && neg ? aucSum / (pos * neg) : 0, capture, positives: pos, rows: y.length, baseRate: pos / y.length };
}

/** Confusion counts for rows in [from, to) at `threshold`. */
export function windowStats(replay, from, to, threshold) {
  const { p, c } = replay;
  let tp = 0, fp = 0, fn = 0, tn = 0;
  for (let i = from; i < to; i++) {
    const f = p[i] >= threshold;
    if (c.y[i]) f ? tp++ : fn++;
    else f ? fp++ : tn++;
  }
  return {
    rows: to - from, tp, fp, fn, tn,
    fires: tp + fn, flagged: tp + fp,
    precision: tp + fp ? tp / (tp + fp) : null,
    recall: tp + fn ? tp / (tp + fn) : null,
  };
}

export const fmtPct = (v, digits = 1) => (v == null ? '—' : `${(v * 100).toFixed(digits)}%`);
export const fmtProb = v => (v >= 0.01 ? `${(v * 100).toFixed(1)}%` : `${(v * 100).toFixed(2)}%`);
export const fmtDate = d => d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC' });
