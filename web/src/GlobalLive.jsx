import { useCallback, useEffect, useMemo, useState } from 'react';
import { GlobeView } from './components/GlobeView';
import { LiveTimeline } from './components/LiveTimeline';
import { LiveCellPanel } from './components/LiveCellPanel';
import { FirePanel } from './components/FirePanel';
import { Logo, Section, Splash, Tile } from './components/ui';
import { barCells, cellAt, countryTotals, dayLabel, fmtChance, fmtCoord, fmtDay, indexLive, topCells } from './lib/live';
import { fmtPct } from './lib/replay';
import { FIRE, ORANGE, ORANGE_RAMP_CSS, probRGB } from './lib/color';

const API_CMD = 'py -3.13 -m uvicorn api.main:app --port 8000';
// Saved forecast bundled with static deployments (no API): copy of data/live_cache/live.json.
const SNAPSHOT_URL = '/demo/live.json';

async function fetchJson(url, opts) {
  const r = await fetch(url, opts);
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return r.json(); // throws on an HTML fallback page, e.g. a static host's 404
}

function useLiveData() {
  const [status, setStatus] = useState(null);
  const [live, setLive] = useState(null);
  const [error, setError] = useState(null);
  const [stamp, setStamp] = useState(null);

  useEffect(() => {
    let alive = true, timer;
    const poll = async () => {
      try {
        const s = await fetchJson('/api/live/status', { cache: 'no-store' });
        if (!alive) return;
        setStatus(s); setError(null);
        if (s.has_data && s.data_generated_utc !== stamp) {
          const raw = await fetchJson('/api/live/data', { cache: 'no-store' });
          if (!alive) return;
          setLive(indexLive(raw)); setStamp(s.data_generated_utc);
        }
        timer = setTimeout(poll, s.state === 'building' ? 2000 : 60000);
      } catch {
        if (!alive) return;
        if (stamp === null) {
          // No API (static hosting): show the bundled snapshot instead of an "offline" screen.
          try {
            const raw = await fetchJson(SNAPSHOT_URL);
            if (!alive) return;
            setLive(indexLive(raw)); setStatus({ state: 'snapshot' }); setError(null); setStamp('snapshot');
            return; // stop polling
          } catch { /* no snapshot either */ }
        }
        if (!alive) return;
        setError('offline');
        timer = setTimeout(poll, 5000);
      }
    };
    if (stamp !== 'snapshot') poll();
    return () => { alive = false; clearTimeout(timer); };
  }, [stamp]);

  const refresh = useCallback(async () => {
    try { setStatus(await (await fetch('/api/live/refresh', { method: 'POST' })).json()); } catch { /* polled again */ }
  }, []);
  return { status, live, error, refresh };
}

export function GlobalLive({ tabs }) {
  const { status, live, error, refresh } = useLiveData();
  const [countries, setCountries] = useState(null);
  useEffect(() => { fetch('/geo/countries_110m.json').then(r => r.json()).then(setCountries); }, []);

  if (!live || !countries) {
    return (
      <Splash tabs={tabs}>
        {error ? (
          <div className="max-w-md text-center text-sm text-[var(--color-muted)]">
            <div className="mb-2 text-[#e66767]">⚠ Live forecast API is offline</div>
            Start it from the repo root:
            <code className="mt-2 block rounded bg-black/40 px-3 py-2 font-mono text-xs text-[var(--color-text)]">{API_CMD}</code>
          </div>
        ) : (
          <div className="w-96 text-center">
            <div className="text-sm">Building today's global fire forecast…</div>
            <div className="mt-1 text-xs text-[var(--color-muted)]">{status?.message || 'Connecting…'}</div>
            <div className="mt-3 h-1 overflow-hidden rounded bg-[#1a2332]">
              <div className="h-full bg-[#3987e5] transition-all" style={{ width: `${Math.round((status?.progress ?? 0) * 100)}%` }} />
            </div>
            <div className="mt-3 text-[11px] text-[var(--color-muted)]">First run downloads NASA FIRMS fire detections and Open-Meteo weather for ~2,500 points (a few minutes). Results are cached.</div>
          </div>
        )}
      </Splash>
    );
  }
  return <GlobalDashboard live={live} countries={countries} status={status} refresh={refresh} tabs={tabs} />;
}

function GlobalDashboard({ live, countries, status, refresh, tabs }) {
  const [day, setDay] = useState(() => {
    const q = live.days.indexOf(new URLSearchParams(window.location.search).get('day'));
    return q >= 0 ? q : live.todayIdx >= 0 ? live.todayIdx : live.obsIdx + 1;
  });
  const [selection, setSelection] = useState(null); // {kind:'cell', i} | {kind:'fire', fire}
  const [layers, setLayers] = useState({ fires: true, bars: true, hindcast: false, minP: 0.25 });
  const [focus, setFocus] = useState(null);
  const [playing, setPlaying] = useState(false);
  const S = live.daySummary[day];
  const v = live.validation;

  useEffect(() => {
    if (!playing) return;
    const id = setInterval(() => setDay(d => (d >= live.nDays - 1 ? 0 : d + 1)), 1100);
    return () => clearInterval(id);
  }, [playing, live.nDays]);

  const step = useCallback(delta => { setPlaying(false); setDay(d => Math.min(live.nDays - 1, Math.max(0, d + delta))); }, [live.nDays]);
  useEffect(() => {
    const onKey = e => {
      if (e.key === ' ') { e.preventDefault(); setPlaying(p => !p); }
      else if (e.key === 'ArrowRight') step(1);
      else if (e.key === 'ArrowLeft') step(-1);
      else if (e.key === 'Escape') setSelection(null);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [step]);

  const top = useMemo(() => topCells(live, day, 7), [live, day]);
  const byCountry = useMemo(() => countryTotals(live, day, 6), [live, day]);
  const select = (i, at) => {
    if (i == null && at) i = cellAt(live, at.lat, at.lng);  // click on bare land picks the 1° cell
    setSelection(i == null ? null : { kind: 'cell', i });
    if (i != null && !at) setFocus({ lat: live.cells.lat[i], lng: live.cells.lon[i], t: Date.now() });
  };
  const selectFire = fire => setSelection({ kind: 'fire', fire });
  const selectedCell = selection?.kind === 'cell' ? selection.i : null;
  const horizons = Object.entries(v.by_horizon);
  const building = status?.state === 'building';
  const snapshot = status?.state === 'snapshot';
  const updated = new Date(live.generated_utc).toLocaleString('en-US', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });

  return (
    <div className="flex h-screen flex-col">
      <header className="flex h-14 shrink-0 items-center justify-between border-b border-[var(--color-border)] bg-[var(--color-panel)] px-5">
        <div className="flex items-center gap-6"><Logo />{tabs}</div>
        <div className="flex items-center gap-4 text-xs">
          <span className="hidden text-[var(--color-muted)] xl:inline">
            {live.nCells.toLocaleString('en-US')} land cells · {live.sources.firms_detections.toLocaleString('en-US')} VIIRS detections
          </span>
          <span className={`status-indicator ${building || snapshot || live.sources.weather_stale ? 'status-degraded' : 'status-live'}`}>
            {building ? `Refreshing ${Math.round(status.progress * 100)}%`
              : snapshot ? `Saved snapshot · ${updated}`
              : `Live · updated ${updated}${live.sources.weather_stale ? ' · weather stale' : ''}`}
          </span>
        </div>
      </header>

      <div className="flex min-h-0 flex-1">
        <aside className="flex w-80 shrink-0 flex-col overflow-y-auto border-r border-[var(--color-border)] bg-[var(--color-panel)]">
          <Section title="Selected day">
            <div className="text-lg font-semibold">{fmtDay(live.days[day])}</div>
            <div className={`text-xs ${S.past ? 'text-[var(--color-muted)]' : 'text-[#86b6ef]'}`}>{dayLabel(live, day)}</div>
            <div className="mt-3 flex gap-1.5">
              <button className="btn-scientific" onClick={() => step(-1)} aria-label="Previous day">◀</button>
              <button className="btn-scientific flex-1" onClick={() => setPlaying(p => !p)}>{playing ? '❚❚  Pause' : '▶  Play timeline'}</button>
              <button className="btn-scientific" onClick={() => step(1)} aria-label="Next day">▶</button>
            </div>
            <button className="mt-1.5 w-full rounded py-1 text-[11px] text-[#86b6ef] hover:bg-white/5" onClick={() => { setPlaying(false); setDay(live.todayIdx); }}>Jump to today</button>
          </Section>

          <Section title={S.past ? 'Observed vs model' : 'Forecast'}>
            {S.past ? (
              <div className="grid grid-cols-2 gap-2">
                <Tile label="Cells burning" value={S.burning.toLocaleString('en-US')} sub={`${S.detections.toLocaleString('en-US')} VIIRS detections`} />
                <Tile label="Model expected" value={Math.round(S.expected).toLocaleString('en-US')} sub="predicted without seeing this day" />
                <Tile label="Ranking skill" value={S.skill ? S.skill.auc.toFixed(2) : '—'} sub="ROC-AUC that day" />
                <Tile label="Avg precision" value={S.skill ? S.skill.ap.toFixed(2) : '—'} sub={S.skill ? `base rate ${fmtPct(S.skill.baseRate)}` : ''} />
              </div>
            ) : (
              <div className="grid grid-cols-2 gap-2">
                <Tile label="Expected burning" value={Math.round(S.expected).toLocaleString('en-US')} sub="land cells (sum of probabilities)" />
                <Tile label="High risk ≥50%" value={S.high.toLocaleString('en-US')} sub="cells" />
              </div>
            )}
            <div className="mt-3 text-[10px] uppercase tracking-wider text-[var(--color-muted)]">{S.past ? 'Burning cells by country' : 'Expected burning cells by country'}</div>
            <ul className="mt-1 space-y-1">
              {byCountry.map(([c, n]) => (
                <li key={c} className="text-[11px]">
                  <div className="flex justify-between"><span>{c}</span><span className="data-value">{Math.round(n)}</span></div>
                  <div className="mt-0.5 h-1 rounded-sm bg-[#1a2332]"><div className="h-full rounded-sm" style={{ width: `${(n / byCountry[0][1]) * 100}%`, background: S.past ? FIRE : ORANGE }} /></div>
                </li>
              ))}
            </ul>
          </Section>

          <Section title={S.past ? 'Most active cells' : 'Highest-risk cells'}>
            <ul className="-mx-2">
              {top.map(i => {
                const p = live.probOf(day, i);
                return (
                  <li key={i}>
                    <button onClick={() => select(i)} className={`flex w-full items-center gap-2 rounded px-2 py-1.5 text-left text-xs hover:bg-white/5 ${selectedCell === i ? 'bg-white/5' : ''}`}>
                      <span className="h-2.5 w-2.5 shrink-0 rounded-full" style={{ background: S.past ? FIRE : `rgb(${probRGB(p)})` }} />
                      <span className="flex-1 truncate">{live.cells.country[i]} <span className="text-[var(--color-muted)]">· {fmtCoord(live.cells.lat[i], live.cells.lon[i])}</span></span>
                      <span className="data-value">{S.past ? live.observed[day][i] : fmtChance(p)}</span>
                    </button>
                  </li>
                );
              })}
            </ul>
          </Section>

          <Section title={`Model skill · held-out ${fmtDay(v.day)}`}>
            <div className="grid grid-cols-2 gap-2">
              <Tile label="ROC-AUC" value={v.overall.auc.toFixed(3)} sub={v.persistence_baseline ? `persistence only: ${v.persistence_baseline.auc.toFixed(3)}` : 'all lead times'} />
              <Tile label="Avg precision" value={v.overall.ap.toFixed(3)} sub={v.persistence_baseline ? `persistence only: ${v.persistence_baseline.ap.toFixed(3)}` : `base rate ${fmtPct(v.overall.base_rate)}`} />
            </div>
            <div className="mt-3 flex items-center justify-between text-[10px] uppercase tracking-wider text-[var(--color-muted)]">
              <span>ROC-AUC by lead time</span>
              <span className="normal-case tracking-normal"><span className="text-[#3987e5]">■</span> model <span className="ml-1 text-[#e8eef4]">━</span> persistence</span>
            </div>
            <HorizonChart horizons={horizons} />
            <p className="mt-3 text-[10px] leading-snug text-[var(--color-muted)]">
              Gradient-boosting model re-trained on the last week at every refresh ({live.model.train_rows.toLocaleString('en-US')} rows).
              The most recent day is held out and scored by a model trained only on earlier days. "Persistence" ranks cells by recent
              fire activity alone; the gap is what weather adds. Base rate {fmtPct(v.overall.base_rate)} of cells.
            </p>
          </Section>

          <Section title="Data" last>
            <dl className="space-y-1 text-[11px]">
              <div><dt className="text-[var(--color-muted)]">Fires</dt><dd>{live.sources.fires}</dd></div>
              <div><dt className="text-[var(--color-muted)]">Weather</dt><dd>{live.sources.weather} · past 7 + next 7 days{live.sources.weather_stale ? ' · reused (Open-Meteo unavailable)' : ''}</dd></div>
              <div><dt className="text-[var(--color-muted)]">Target</dt><dd>{live.model.target}</dd></div>
            </dl>
            <p className="mt-2 text-[10px] leading-snug text-[var(--color-muted)]">
              FIRMS also detects persistent industrial heat (gas flares, volcanoes). Past-day weather is analysis, not the forecast available then.
            </p>
            {status?.error && !building && <p className="mt-2 text-[10px] text-[#e6a167]">Last refresh failed: {status.error}</p>}
            {snapshot ? (
              <p className="mt-2 text-[10px] leading-snug text-[#e6a167]">
                Static demo: this is a saved forecast from {updated}. Run the model API locally for live updates.
              </p>
            ) : (
              <button className="btn-scientific mt-3 w-full disabled:opacity-50" disabled={building} onClick={refresh}>
                {building ? status.message : '↻ Refresh live data'}
              </button>
            )}
          </Section>
        </aside>

        <main className="relative min-w-0 flex-1 bg-[#05080d]">
          <GlobeView live={live} countries={countries} day={day} layers={layers} selection={selection} onSelectCell={select} onSelectFire={selectFire} focus={focus} />
          <GlobeLegend past={S.past} layers={layers} onLayers={setLayers} shown={(S.past ? layers.hindcast : layers.bars) ? barCells(live, day, layers.minP).length : 0} />
          <div className="pointer-events-none absolute right-4 top-3 text-right text-[11px] text-[var(--color-muted)]">
            Drag to rotate · scroll to zoom · click a fire dot for live weather · click a bar for its forecast
          </div>
        </main>

        {selection?.kind === 'fire' && (
          <aside className="w-[304px] shrink-0 border-l border-[var(--color-border)] bg-[var(--color-panel)]">
            <FirePanel live={live} fire={selection.fire} day={day} onOpenCell={i => select(i)} onClose={() => setSelection(null)} />
          </aside>
        )}
        {selectedCell != null && (
          <aside className="w-[304px] shrink-0 border-l border-[var(--color-border)] bg-[var(--color-panel)]">
            <LiveCellPanel live={live} cell={selectedCell} day={day} onDay={d => { setPlaying(false); setDay(d); }} onClose={() => setSelection(null)} />
          </aside>
        )}
      </div>

      <footer className="shrink-0 border-t border-[var(--color-border)] bg-[var(--color-panel)] px-5 pb-1 pt-3">
        <div className="mb-1 flex justify-between text-[10px] uppercase tracking-wider text-[var(--color-muted)]">
          <span>Land cells with fire per day — <span style={{ color: FIRE }}>■</span> observed · <span className="text-[#e8eef4]">━</span> model predicted · <span className="text-[#ec835a]">▨</span> forecast (expected)</span>
          <span>Click a day</span>
        </div>
        <LiveTimeline live={live} day={day} onDay={d => { setPlaying(false); setDay(d); }} />
      </footer>
    </div>
  );
}

function HorizonChart({ horizons }) {
  const lo = 0.8, hi = 1, H = 56;
  const y = a => H - ((Math.min(Math.max(a, lo), hi) - lo) / (hi - lo)) * H;
  return (
    <div className="mt-1">
      <div className="flex items-end gap-2" style={{ height: H + 14 }}>
        {horizons.map(([h, s]) => (
          <div key={h} className="relative flex-1" style={{ height: H + 14 }}
               title={`${h}-day lead · model AUC ${s.auc.toFixed(3)} · persistence ${s.persistence_auc?.toFixed(3) ?? '—'}`}>
            <span className="data-value absolute inset-x-0 text-center text-[9px] text-[var(--color-muted)]" style={{ top: y(s.auc) - 12 }}>{s.auc.toFixed(2)}</span>
            <div className="absolute inset-x-1 rounded-t-sm bg-[#3987e5]" style={{ top: y(s.auc), height: H - y(s.auc) }} />
            {s.persistence_auc != null && <div className="absolute inset-x-0 h-0.5 rounded bg-[#e8eef4]" style={{ top: y(s.persistence_auc) }} />}
            <span className="absolute inset-x-0 text-center text-[9px] text-[var(--color-muted)]" style={{ top: H + 2 }}>{h}d</span>
          </div>
        ))}
      </div>
      <div className="text-right text-[9px] text-[#5d6d80]">axis {lo.toFixed(1)}–1.0</div>
    </div>
  );
}

const THRESHOLDS = [0.05, 0.1, 0.25, 0.5, 0.75];

function GlobeLegend({ past, layers, onLayers, shown }) {
  const toggle = k => onLayers(l => ({ ...l, [k]: !l[k] }));
  const barsOn = past ? layers.hindcast : layers.bars;
  const ramp = (
    <span className="block">
      <span className="mt-2 flex items-center justify-between text-[10px] text-[var(--color-muted)]">
        <span>Show cells with chance ≥</span>
        <span className="data-value text-[var(--color-text)]">{shown.toLocaleString('en-US')} cells</span>
      </span>
      <span className="mt-1 grid grid-cols-5 gap-1 rounded bg-[#05080d] p-0.5">
        {THRESHOLDS.map(t => (
          <button key={t} type="button" onClick={e => { e.preventDefault(); onLayers(l => ({ ...l, minP: t })); }}
                  className={`rounded py-0.5 text-[10px] ${layers.minP === t ? 'bg-[var(--color-accent)] text-white' : 'text-[var(--color-muted)] hover:text-white'}`}>
            {Math.round(t * 100)}%
          </button>
        ))}
      </span>
      <span className="mt-2 block h-2 rounded" style={{ background: ORANGE_RAMP_CSS }} />
      <span className="mt-0.5 flex justify-between text-[10px] text-[var(--color-muted)]">
        <span>{Math.round(layers.minP * 100)}%</span><span>{Math.round((layers.minP + (1 - layers.minP) / 2) * 100)}%</span><span>100%</span>
      </span>
      <span className="block text-[10px] leading-snug text-[var(--color-muted)]">
        Bar height and colour: flat and pale at {Math.round(layers.minP * 100)}%, tallest and deepest at 100% (linear).
      </span>
    </span>
  );
  const bars = <svg width="18" height="16"><rect x="2" y="9" width="4" height="6" rx="1" fill="#f4a985" /><rect x="7" y="5" width="4" height="10" rx="1" fill="#d95926" /><rect x="12" y="1" width="4" height="14" rx="1" fill="#74300f" /></svg>;
  return (
    <div className="absolute bottom-4 left-4 w-72 rounded-md border border-[var(--color-border)] bg-[#0d1220]/90 p-3 text-xs backdrop-blur">
      {past ? (
        <>
          <div className="text-[10px] uppercase tracking-wider text-[var(--color-muted)]">Observed day · what actually burned</div>
          <label className="mt-1.5 flex cursor-pointer items-center gap-2">
            <input type="checkbox" checked={layers.fires} onChange={() => toggle('fires')} />
            <svg width="18" height="16"><circle cx="5" cy="9" r="2.5" fill={FIRE} /><circle cx="12" cy="8" r="4.5" fill={FIRE} /></svg>
            <span>Satellite fire detections · dot size = count</span>
          </label>
          <label className="mt-2.5 flex cursor-pointer items-start gap-2">
            <input type="checkbox" className="mt-0.5" checked={layers.hindcast} onChange={() => toggle('hindcast')} />
            <span className="flex-1">
              <span className="flex items-center gap-2">{bars} Compare with model</span>
              <span className="block text-[10px] leading-snug text-[var(--color-muted)]">What the model predicted for this day without seeing its fires — check how well it did.</span>
              {barsOn && ramp}
            </span>
          </label>
        </>
      ) : (
        <>
          <div className="text-[10px] uppercase tracking-wider text-[#86b6ef]">Forecast · fires not yet observed</div>
          <label className="mt-1.5 flex cursor-pointer items-start gap-2">
            <input type="checkbox" className="mt-0.5" checked={layers.bars} onChange={() => toggle('bars')} />
            <span className="flex-1">
              <span className="flex items-center gap-2">{bars} Predicted chance of fire</span>
              {barsOn && ramp}
            </span>
          </label>
        </>
      )}
    </div>
  );
}
