import { useEffect, useRef, useState } from 'react';
import { fmtDate, fmtProb, percentileOf } from '../lib/replay';
import { riskColor } from '../lib/color';

const SLIDERS = [
  { key: 'temp_c', label: 'Temperature', unit: '°C', min: -10, max: 10, step: 1, zero: 0 },
  { key: 'rh_pct', label: 'Relative humidity', unit: 'pts', min: -30, max: 30, step: 1, zero: 0 },
  { key: 'wind_ms', label: 'Wind speed', unit: 'm/s', min: -5, max: 10, step: 0.5, zero: 0 },
  { key: 'erc', label: 'Energy release (ERC)', unit: '', min: -30, max: 30, step: 1, zero: 0 },
  { key: 'fm100', label: '100-hr fuel moisture', unit: '%', min: -8, max: 8, step: 0.5, zero: 0 },
  { key: 'precip_factor', label: 'Precipitation ×', unit: '', min: 0, max: 3, step: 0.1, zero: 1 },
];
const ZERO = Object.fromEntries(SLIDERS.map(s => [s.key, s.zero]));

const DRIVERS = [
  ['t', 'Max temperature', '°C'],
  ['rh', 'Min humidity', '%'],
  ['ws', 'Max wind', 'm/s'],
  ['pr', 'Precip (30 d)', 'mm'],
  ['erc', 'ERC', ''],
  ['fm', '100-hr fuel moisture', '%'],
  ['el', 'Elevation', 'm'],
  ['nd', 'HLS NDVI', ''],
  ['th', 'Thunder reports (100 km, 3 d)', ''],
];

export function CellPanel({ replay, index, threshold, api, onClose }) {
  const { c, p, states } = replay;
  const [deltas, setDeltas] = useState(ZERO);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const seq = useRef(0);

  useEffect(() => { setDeltas(ZERO); setResult(null); setError(null); }, [index]);

  const changed = SLIDERS.some(s => deltas[s.key] !== s.zero);

  useEffect(() => {
    if (!changed || api !== 'up') { setResult(null); return; }
    const id = ++seq.current;
    setBusy(true);
    const t = setTimeout(async () => {
      try {
        const res = await fetch('/api/whatif', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ year: replay.year, index, deltas }),
        });
        if (!res.ok) throw new Error(`API ${res.status}: ${(await res.text()).slice(0, 120)}`);
        const json = await res.json();
        if (id === seq.current) { setResult(json); setError(null); }
      } catch (e) {
        if (id === seq.current) setError(e.message);
      } finally {
        if (id === seq.current) setBusy(false);
      }
    }, 180);
    return () => clearTimeout(t);
  }, [deltas, index, changed, api, replay.year]);

  const base = p[index];
  const scenario = result?.probability ?? base;
  const fire = c.y[index] === 1;

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-start justify-between border-b border-[var(--color-border)] px-4 py-3">
        <div>
          <div className="text-xs uppercase tracking-wider text-[var(--color-muted)]">Selected cell</div>
          <div className="mt-0.5 text-sm font-semibold">{states[c.state[index]]} · {c.lat[index].toFixed(3)}°, {c.lon[index].toFixed(3)}°</div>
          <div className="text-xs text-[var(--color-muted)]">{fmtDate(replay.dateOf(c.day[index]))} · 5 km cell</div>
        </div>
        <button onClick={onClose} className="rounded px-2 py-1 text-[var(--color-muted)] hover:bg-white/5 hover:text-white" aria-label="Close">✕</button>
      </div>

      <div className="flex-1 overflow-auto px-4 py-3">
        <div className="grid grid-cols-2 gap-2">
          <Stat label="Model risk" value={fmtProb(base)} sub={`${Math.round(percentileOf(replay, base) * 100)}th pct of season`} swatch={riskColor(base)} />
          <Stat label="Outcome" mono={false} value={fire ? 'Fire started' : 'No fire'} sub={base >= threshold ? 'Flagged by model' : 'Not flagged'} />
        </div>

        <div className="mt-4 text-[10px] uppercase tracking-wider text-[var(--color-muted)]">Conditions that day</div>
        <table className="data-table mt-1">
          <tbody>
            {DRIVERS.map(([k, label, unit]) => (
              <tr key={k}><td className="text-[var(--color-muted)]">{label}</td><td className="data-value text-right">{c[k]?.[index] == null ? '—' : `${c[k][index]}${unit ? ` ${unit}` : ''}`}</td></tr>
            ))}
          </tbody>
        </table>

        <div className="mt-5 flex items-center justify-between">
          <div className="text-[10px] uppercase tracking-wider text-[var(--color-muted)]">What-if: shift the weather</div>
          {changed && <button className="text-[11px] text-[#86b6ef] hover:underline" onClick={() => setDeltas(ZERO)}>Reset</button>}
        </div>

        {api !== 'up' ? (
          <div className="mt-2 rounded border border-dashed border-[#2a3a50] p-3 text-xs text-[var(--color-muted)]">
            {api === 'checking' ? 'Connecting to model API…' : (
              <>
                What-if re-scoring needs the Python model API, which isn't running here (the hosted demo is static).
                To try it, clone the repo and start the API from the repo root:
                <code className="mt-2 block rounded bg-black/40 px-2 py-1.5 font-mono text-[11px] text-[var(--color-text)]">python -m uvicorn api.main:app --port 8000</code>
              </>
            )}
          </div>
        ) : (
          <>
            <div className="mt-2 space-y-2.5">
              {SLIDERS.map(s => (
                <label key={s.key} className="block">
                  <div className="flex justify-between text-xs">
                    <span className="text-[var(--color-muted)]">{s.label}</span>
                    <span className="data-value">
                      {s.key === 'precip_factor' ? `×${deltas[s.key].toFixed(1)}` : `${deltas[s.key] > 0 ? '+' : ''}${deltas[s.key]} ${s.unit}`}
                    </span>
                  </div>
                  <input type="range" min={s.min} max={s.max} step={s.step} value={deltas[s.key]}
                         style={{ '--progress': `${((deltas[s.key] - s.min) / (s.max - s.min)) * 100}%` }}
                         onChange={e => setDeltas(d => ({ ...d, [s.key]: parseFloat(e.target.value) }))} />
                </label>
              ))}
            </div>
            <div className="mt-4 rounded-md border border-[var(--color-border)] bg-[#0d1220] p-3">
              <div className="flex items-baseline justify-between text-xs">
                <span className="text-[var(--color-muted)]">Scenario risk</span>
                <span className={`data-value text-lg font-semibold ${busy ? 'opacity-50' : ''}`}>{fmtProb(scenario)}</span>
              </div>
              <RiskBar base={base} scenario={scenario} threshold={threshold} />
              <div className="mt-1 text-[11px] text-[var(--color-muted)]">
                {changed ? (
                  <>{scenario >= threshold ? 'Would be flagged' : 'Would not be flagged'} · {scenario > base ? '+' : ''}{((scenario - base) * 100).toFixed(2)} pts vs actual</>
                ) : 'Move a slider to re-score this cell with the live model.'}
              </div>
              {error && <div className="mt-2 text-[11px] text-[#e66767]">⚠ {error}</div>}
            </div>
          </>
        )}
      </div>
    </div>
  );
}

function Stat({ label, value, sub, swatch, mono = true }) {
  return (
    <div className="rounded-md border border-[var(--color-border)] bg-[#0d1220] p-2.5">
      <div className="text-[10px] uppercase tracking-wider text-[var(--color-muted)]">{label}</div>
      <div className="mt-0.5 flex items-center gap-1.5 text-sm font-semibold">
        {swatch && <span className="h-2.5 w-2.5 rounded-full" style={{ background: swatch }} />}
        <span className={mono ? 'data-value' : ''}>{value}</span>
      </div>
      <div className="text-[10px] text-[var(--color-muted)]">{sub}</div>
    </div>
  );
}

// Log-scaled bar 0.01%..20% with the decision threshold marked.
function RiskBar({ base, scenario, threshold }) {
  const lo = Math.log10(1e-4), hi = Math.log10(0.2);
  const pos = v => `${Math.min(100, Math.max(0, ((Math.log10(Math.max(v, 1e-4)) - lo) / (hi - lo)) * 100))}%`;
  return (
    <div className="relative mt-2 h-5">
      <div className="absolute top-2 h-1 w-full rounded bg-[#1a2332]" />
      <div className="absolute top-0 h-5 w-px bg-[#7a8a9a]" style={{ left: pos(threshold) }} title="Decision threshold" />
      <div className="absolute top-1 h-3 w-3 -translate-x-1/2 rounded-full border-2 border-[#7a8a9a] bg-[#0d1220]" style={{ left: pos(base) }} title="Actual" />
      <div className="absolute top-1 h-3 w-3 -translate-x-1/2 rounded-full bg-[#e8eef4] transition-all" style={{ left: pos(scenario) }} title="Scenario" />
      <div className="absolute -bottom-3 text-[9px] text-[var(--color-muted)]" style={{ left: pos(threshold) }}>threshold</div>
    </div>
  );
}
