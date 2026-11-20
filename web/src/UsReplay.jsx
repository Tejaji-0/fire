import { useCallback, useEffect, useMemo, useState } from 'react';
import { RiskMap } from './components/RiskMap';
import { Timeline } from './components/Timeline';
import { CellPanel } from './components/CellPanel';
import { ModelEval } from './components/ModelEval';
import { Logo, Section, Splash, Tile } from './components/ui';
import { fmtDate, fmtPct, fmtProb, loadReplay, windowStats } from './lib/replay';
import { FIRE, RAMP_CSS, RISK_MAX, RISK_MIN, riskColor } from './lib/color';

const YEAR = 2023;
const WINDOWS = [1, 7, 30];
const T_MIN = Math.log10(0.001), T_MAX = Math.log10(0.1);

function useApiStatus() {
  const [status, setStatus] = useState('checking');
  useEffect(() => {
    let alive = true;
    const check = async () => {
      try {
        const r = await fetch('/api/health', { cache: 'no-store' });
        if (alive) setStatus(r.ok ? 'up' : 'down');
      } catch { if (alive) setStatus('down'); }
    };
    check();
    const id = setInterval(check, 10000);
    return () => { alive = false; clearInterval(id); };
  }, []);
  return status;
}

export function UsReplay({ tabs }) {
  const [replay, setReplay] = useState(null);
  const [states, setStates] = useState(null);
  const [paper, setPaper] = useState(null);
  const [evalData, setEvalData] = useState(null);
  const [progress, setProgress] = useState(0);
  const [loadError, setLoadError] = useState(null);

  useEffect(() => {
    Promise.all([
      loadReplay(YEAR, setProgress),
      fetch('/demo/states.json').then(r => { if (!r.ok) throw new Error('Could not load states.json'); return r.json(); }),
    ]).then(([r, s]) => { setReplay(r); setStates(s); }).catch(e => setLoadError(e.message));
    fetch('/demo/model_eval.json').then(r => (r.ok ? r.json() : null)).then(setEvalData).catch(() => {});
    fetch('/demo/paper_stats.json').then(r => (r.ok ? r.json() : null)).then(j => setPaper(j?.final_oof ?? null)).catch(() => {});
  }, []);

  if (loadError) return <Splash tabs={tabs}><div className="text-[#e66767]">⚠ {loadError}</div></Splash>;
  if (!replay || !states) {
    return (
      <Splash tabs={tabs}>
        <div className="text-sm text-[var(--color-muted)]">Loading {YEAR} season replay…</div>
        <div className="mt-3 h-1 w-64 overflow-hidden rounded bg-[#1a2332]">
          <div className="h-full bg-[#3987e5] transition-all" style={{ width: `${Math.round(progress * 100)}%` }} />
        </div>
      </Splash>
    );
  }
  return <Dashboard replay={replay} states={states} paper={paper} evalData={evalData} tabs={tabs} />;
}

const ci = (b, k) => (b ? `95% CI ${fmtPct(b[`${k}_ci_low`])}–${fmtPct(b[`${k}_ci_high`])}` : undefined);

function bestStartDay(replay, w) {
  let best = 0, bestSum = -1;
  for (let d = 0; d < replay.n_days; d++) {
    let s = 0;
    for (let k = Math.max(0, d - w + 1); k <= d; k++) s += replay.firesPerDay[k];
    if (s > bestSum) { bestSum = s; best = d; }
  }
  return best;
}

function Dashboard({ replay, states, paper, evalData, tabs }) {
  const api = useApiStatus();
  const [windowDays, setWindowDays] = useState(7);
  const [day, setDay] = useState(() => bestStartDay(replay, 7));
  const [playing, setPlaying] = useState(false);
  const [threshold, setThreshold] = useState(replay.threshold);
  const [selected, setSelected] = useState(null);

  const lastDay = replay.n_days - 1;
  const fromDay = Math.max(0, day - windowDays + 1);
  const from = replay.dayStart[fromDay], to = replay.dayStart[day + 1];

  const stats = useMemo(() => windowStats(replay, from, to, threshold), [replay, from, to, threshold]);
  const season = useMemo(() => windowStats(replay, 0, replay.n, threshold), [replay, threshold]);
  const top = useMemo(() => {
    const idx = [];
    for (let i = from; i < to; i++) idx.push(i);
    return idx.sort((a, b) => replay.p[b] - replay.p[a]).slice(0, 6);
  }, [replay, from, to]);

  useEffect(() => {
    if (!playing) return;
    const id = setInterval(() => setDay(d => (d >= lastDay ? 0 : d + 1)), 350);
    return () => clearInterval(id);
  }, [playing, lastDay]);

  const step = useCallback(delta => { setPlaying(false); setDay(d => Math.min(lastDay, Math.max(0, d + delta))); }, [lastDay]);

  useEffect(() => {
    const onKey = e => {
      if (e.target.tagName === 'INPUT') return;
      if (e.key === ' ') { e.preventDefault(); setPlaying(p => !p); }
      else if (e.key === 'ArrowRight') step(1);
      else if (e.key === 'ArrowLeft') step(-1);
      else if (e.key === 'Escape') setSelected(null);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [step]);

  const windowLift = stats.precision != null && stats.fires ? stats.precision / (stats.fires / stats.rows) : null;
  const seasonLift = season.precision != null ? season.precision / replay.yearMetrics.baseRate : null;
  const tPos = (Math.log10(threshold) - T_MIN) / (T_MAX - T_MIN);
  const ym = replay.yearMetrics;

  return (
    <div className="flex h-screen flex-col">
      <header className="flex h-14 shrink-0 items-center justify-between border-b border-[var(--color-border)] bg-[var(--color-panel)] px-5">
        <div className="flex items-center gap-4">
          <Logo />
          {tabs}
          <span className="hidden text-xs text-[var(--color-muted)] xl:inline">
            Western US · May 1 – Oct 31, 2023 · {replay.n.toLocaleString('en-US')} scored 5 km cell-days
          </span>
        </div>
        <div className="flex items-center gap-4 text-xs">
          <span className="text-[var(--color-muted)]">1.02B ResidualNetwork{evalData ? ` · ${evalData.n_features} features` : ''} · AP 0.623</span>
          <span className={`status-indicator ${api === 'up' ? 'status-live' : 'status-degraded'}`}>
            {api === 'up' ? 'Model API live' : api === 'checking' ? 'Checking API' : 'API offline'}
          </span>
        </div>
      </header>

      <div className="flex min-h-0 flex-1">
        <aside className="flex w-80 shrink-0 flex-col overflow-y-auto border-r border-[var(--color-border)] bg-[var(--color-panel)]">
          <Section title="Date window">
            <div className="text-lg font-semibold">{fmtDate(replay.dateOf(day))}</div>
            <div className="text-xs text-[var(--color-muted)]">
              {windowDays === 1 ? 'Single day' : `${fmtDate(replay.dateOf(fromDay))} → ${windowDays} days`}
            </div>
            <div className="mt-3 flex gap-1.5">
              <button className="btn-scientific" onClick={() => step(-1)} aria-label="Previous day">◀</button>
              <button className="btn-scientific flex-1" onClick={() => setPlaying(p => !p)}>{playing ? '❚❚  Pause' : '▶  Play season'}</button>
              <button className="btn-scientific" onClick={() => step(1)} aria-label="Next day">▶</button>
            </div>
            <div className="mt-2 grid grid-cols-3 gap-1 rounded-md bg-[#0d1220] p-1">
              {WINDOWS.map(w => (
                <button key={w} onClick={() => setWindowDays(w)}
                        className={`rounded py-1 text-xs transition-colors ${w === windowDays ? 'bg-[var(--color-accent)] text-white' : 'text-[var(--color-muted)] hover:text-white'}`}>
                  {w === 1 ? '1 day' : `${w} days`}
                </button>
              ))}
            </div>
          </Section>

          <Section title="Decision threshold">
            <div className="flex items-baseline justify-between">
              <span className="data-value text-lg font-semibold">{fmtProb(threshold)}</span>
              {Math.abs(threshold - replay.threshold) > 1e-9 && (
                <button className="text-[11px] text-[#86b6ef] hover:underline" onClick={() => setThreshold(replay.threshold)}>Reset to model default</button>
              )}
            </div>
            <input type="range" min={0} max={1} step={0.001} value={tPos} style={{ '--progress': `${tPos * 100}%` }} className="mt-2"
                   onChange={e => setThreshold(10 ** (T_MIN + parseFloat(e.target.value) * (T_MAX - T_MIN)))} />
            <div className="mt-1 flex justify-between text-[10px] text-[var(--color-muted)]"><span>0.1% · flag more</span><span>flag fewer · 10%</span></div>
          </Section>

          <Section title={`This window · ${stats.rows.toLocaleString('en-US')} cells`}>
            <div className="grid grid-cols-2 gap-2">
              <Tile label="Fire onsets" value={stats.fires} />
              <Tile label="Flagged cells" value={stats.flagged.toLocaleString('en-US')} />
              <Tile label="Lift vs random" value={windowLift == null ? '—' : `${windowLift.toFixed(1)}×`}
                    sub={`flagged cells burned ${fmtPct(stats.precision)} vs ${fmtPct(stats.fires / stats.rows, 2)} overall`} />
              <Tile label="Recall" value={fmtPct(stats.recall, 0)} sub={`${stats.tp} of ${stats.fires} fires caught`} />
            </div>
          </Section>

          <Section title={`${replay.year} forecast test`}>
            <div className="rounded-md border border-[#2a3a50] bg-gradient-to-br from-[#13233a] to-[#0d1220] p-3">
              <div className="text-[10px] uppercase tracking-wider text-[var(--color-muted)]">Riskiest 1% of cells</div>
              <div className="mt-0.5 flex items-baseline gap-2">
                <span className="data-value text-2xl font-semibold">{fmtPct(ym.capture[0.01])}</span>
                <span className="text-xs text-[var(--color-muted)]">of all fire onsets</span>
              </div>
              <div className="text-[11px] text-[#86b6ef]">{(ym.capture[0.01] / 0.01).toFixed(0)}× better than random targeting</div>
            </div>
            <div className="mt-2 grid grid-cols-2 gap-2">
              <Tile label="Riskiest 10%" value={fmtPct(ym.capture[0.1], 0)} sub="of fire onsets" />
              <Tile label="ROC-AUC" value={ym.auc.toFixed(2)} sub="ranking skill (0.5 = chance)" />
              <Tile label="Lift @ threshold" value={seasonLift == null ? '—' : `${seasonLift.toFixed(1)}×`} sub={`${fmtPct(season.flagged / replay.n)} of cells flagged`} />
              <Tile label="Recall @ threshold" value={fmtPct(season.recall, 0)} sub={`${season.tp} of ${season.fires} fires`} />
            </div>
            <dl className="mt-3 grid grid-cols-2 gap-y-1 text-[11px]">
              <dt className="text-[var(--color-muted)]">Precision @ threshold</dt><dd className="data-value text-right">{fmtPct(season.precision)}</dd>
              <dt className="text-[var(--color-muted)]">Average precision</dt><dd className="data-value text-right">{ym.ap.toFixed(3)}</dd>
              <dt className="text-[var(--color-muted)]">Base rate</dt><dd className="data-value text-right">{fmtPct(ym.baseRate, 2)} ({ym.positives})</dd>
            </dl>
            <p className="mt-3 text-[10px] leading-snug text-[var(--color-muted)]">
              Out-of-fold validation: 2023 reconstruction using 2018–2022 training only.
              4-fold OOF protocol (2010–2023) with 351,055 cell-days, 1,419 onsets, 5 km grid.
              Paper benchmark: AP 0.623 (95% CI 0.607–0.639).
            </p>
          </Section>

          {evalData && (
            <Section title="Model evaluation · 2020–2023">
              <ModelEval evalData={evalData} />
            </Section>
          )}

          {paper && (
            <Section title="Reported in the research paper">
              <div className="grid grid-cols-3 gap-2">
                <Tile label="AP" value={paper.average_precision.toFixed(3)} />
                <Tile label="Precision" value={fmtPct(paper.precision)} sub={ci(paper.bootstrap_spatial_block, 'precision')} />
                <Tile label="Recall" value={fmtPct(paper.recall)} sub={ci(paper.bootstrap_spatial_block, 'recall')} />
              </div>
              <p className="mt-2 text-[10px] leading-snug text-[var(--color-muted)]">
                Wilkins et al. 2024 · 4-fold temporal out-of-fold on 351,055 scored cell-days, 1,419 confirmed fire onsets.
                Operating point: τ = 0.00785 yielding P = 73.3%, R = 85.0%, AP = 0.623.
                Block-bootstrap 95% CI for AP: 0.607–0.639 (100 km spatial blocks).
              </p>
              <div className="mt-1 text-[10px] text-[#5d6d80]">Reference: Wilkins et al. (2024) — Nature Climate Change</div>
            </Section>
          )}

          <Section title="Highest risk in window" last>
            <ul className="-mx-2">
              {top.map(i => (
                <li key={i}>
                  <button onClick={() => setSelected(i)}
                          className={`flex w-full items-center gap-2 rounded px-2 py-1.5 text-left text-xs hover:bg-white/5 ${selected === i ? 'bg-white/5' : ''}`}>
                    <span className="h-2.5 w-2.5 shrink-0 rounded-full" style={{ background: riskColor(replay.p[i]) }} />
                    <span className="flex-1">{replay.states[replay.c.state[i]]} · {replay.dateOf(replay.c.day[i]).toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' })}</span>
                    {replay.c.y[i] === 1 && <span style={{ color: FIRE }} title="Fire started">●</span>}
                    <span className="data-value w-12 text-right">{fmtProb(replay.p[i])}</span>
                  </button>
                </li>
              ))}
            </ul>
          </Section>
        </aside>

        <main className="relative min-w-0 flex-1 bg-[var(--color-bg)]">
          <RiskMap replay={replay} states={states} from={from} to={to} threshold={threshold} selected={selected} onSelect={setSelected} />
          <Legend />
          <div className="pointer-events-none absolute right-4 top-3 text-right text-[11px] text-[var(--color-muted)]">
            Space play/pause · ←/→ step day · click a cell to inspect
          </div>
        </main>

        {selected != null && (
          <aside className="w-80 shrink-0 border-l border-[var(--color-border)] bg-[var(--color-panel)]">
            <CellPanel replay={replay} index={selected} threshold={threshold} api={api} onClose={() => setSelected(null)} />
          </aside>
        )}
      </div>

      <footer className="shrink-0 border-t border-[var(--color-border)] bg-[var(--color-panel)] px-5 pb-2 pt-3">
        <div className="mb-1 flex justify-between text-[10px] uppercase tracking-wider text-[var(--color-muted)]">
          <span>Observed fire onsets per day (WFIGS, verified incidents) — click or drag to navigate</span>
          <span>{replay.firesPerDay.reduce((a, b) => a + b, 0)} onsets in season · 88,129 scored 5 km cell-days · peak {Math.max(...replay.firesPerDay)}/day</span>
        </div>
        <Timeline replay={replay} day={day} windowDays={windowDays} onDay={d => { setPlaying(false); setDay(d); }} />
      </footer>
    </div>
  );
}

function Legend() {
  return (
    <div className="absolute bottom-4 left-4 w-60 rounded-md border border-[var(--color-border)] bg-[#0d1220]/90 p-3 text-xs backdrop-blur">
      <div className="text-[10px] uppercase tracking-wider text-[var(--color-muted)]">Model risk of fire onset</div>
      <div className="mt-1.5 h-2 rounded" style={{ background: RAMP_CSS }} />
      <div className="mt-1 flex justify-between text-[10px] text-[var(--color-muted)]">
        <span>{fmtProb(RISK_MIN)}</span><span>1%</span><span>≥{fmtProb(RISK_MAX)}</span>
      </div>
      <div className="mt-2.5 space-y-1.5">
        <div className="flex items-center gap-2">
          <svg width="16" height="16"><circle cx="8" cy="8" r="4" fill="#3987e5" stroke="rgba(232,238,244,.55)" /></svg>
          <span>Flagged (risk ≥ threshold)</span>
        </div>
        <div className="flex items-center gap-2">
          <svg width="16" height="16"><circle cx="8" cy="8" r="6" fill="none" stroke={FIRE} strokeWidth="2" /><circle cx="8" cy="8" r="2" fill={FIRE} /></svg>
          <span>Fire started — caught</span>
        </div>
        <div className="flex items-center gap-2">
          <svg width="16" height="16"><path d="M4,4L12,12M12,4L4,12" stroke={FIRE} strokeWidth="2.5" strokeLinecap="round" /></svg>
          <span>Fire started — missed</span>
        </div>
      </div>
    </div>
  );
}
