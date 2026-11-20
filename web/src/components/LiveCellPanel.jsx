import { FIRE, ORANGE, probRGB } from '../lib/color';
import { fmtChance, fmtCoord, fmtDay } from '../lib/live';

/** Selected 1-degree cell: probability across the whole timeline, detections, weather. */
export function LiveCellPanel({ live, cell, day, onDay, onClose }) {
  const lat = live.cells.lat[cell], lon = live.cells.lon[cell];
  const p = live.probOf(day, cell);
  const obs = day <= live.obsIdx ? live.observed[day][cell] : null;
  const wx = k => live.weather[k][day]?.[cell];

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-start justify-between border-b border-[var(--color-border)] px-4 py-3">
        <div>
          <div className="text-[10px] uppercase tracking-wider text-[var(--color-muted)]">Selected 1° cell</div>
          <div className="mt-0.5 text-sm font-semibold">{live.cells.country[cell]}</div>
          <div className="text-xs text-[var(--color-muted)]">{fmtCoord(lat, lon)} · ~110 km</div>
        </div>
        <button onClick={onClose} className="rounded px-2 py-1 text-[var(--color-muted)] hover:bg-white/5 hover:text-white" aria-label="Close">✕</button>
      </div>
      <div className="flex-1 space-y-4 overflow-auto px-4 py-3">
        <div className="grid grid-cols-2 gap-2">
          <div className="rounded-md border border-[var(--color-border)] bg-[#0d1220] p-2.5">
            <div className="text-[10px] uppercase tracking-wider text-[var(--color-muted)]">{day <= live.obsIdx ? 'Model predicted' : 'Forecast'} · {fmtDay(live.days[day])}</div>
            <div className="data-value mt-0.5 flex items-center gap-1.5 text-lg font-semibold">
              {p != null && <span className="h-2.5 w-2.5 rounded-full" style={{ background: `rgb(${probRGB(p)})` }} />}
              {fmtChance(p)}
            </div>
            <div className="text-[10px] text-[var(--color-muted)]">chance of satellite-detected fire</div>
          </div>
          <div className="rounded-md border border-[var(--color-border)] bg-[#0d1220] p-2.5">
            <div className="text-[10px] uppercase tracking-wider text-[var(--color-muted)]">Observed</div>
            <div className="data-value mt-0.5 text-lg font-semibold">{obs == null ? 'pending' : obs.toLocaleString('en-US')}</div>
            <div className="text-[10px] text-[var(--color-muted)]">{obs == null ? 'future day' : 'VIIRS detections'}</div>
          </div>
        </div>

        <div>
          <div className="text-[10px] uppercase tracking-wider text-[var(--color-muted)]">Fire probability over time</div>
          <ProbChart live={live} cell={cell} day={day} onDay={onDay} />
        </div>
        <div>
          <div className="text-[10px] uppercase tracking-wider text-[var(--color-muted)]">VIIRS detections per day</div>
          <ObsChart live={live} cell={cell} day={day} onDay={onDay} />
        </div>

        <div>
          <div className="text-[10px] uppercase tracking-wider text-[var(--color-muted)]">Weather · {fmtDay(live.days[day])} {day > live.obsIdx ? '(forecast)' : '(analysis)'}</div>
          <table className="data-table mt-1">
            <tbody>
              {[['Max temperature', wx('tmax'), '°C'], ['Min humidity', wx('rhmin'), '%'], ['Max wind', wx('wind'), 'km/h'],
                ['Precipitation', wx('precip'), 'mm'], ['Max vapour-pressure deficit', wx('vpd'), 'kPa']].map(([l, v, u]) => (
                <tr key={l}><td className="text-[var(--color-muted)]">{l}</td><td className="data-value text-right">{v == null ? '—' : `${v} ${u}`}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

const W = 272, H = 92, PAD = { l: 30, r: 6, t: 8, b: 16 };

function frame(live) {
  const n = live.nDays, iw = W - PAD.l - PAD.r;
  return { n, iw, x: d => PAD.l + ((d + 0.5) / n) * iw, bw: iw / n, ih: H - PAD.t - PAD.b, nowX: PAD.l + ((live.obsIdx + 1) / n) * iw };
}

function Axis({ f, max, fmt, day, onDay }) {
  return (
    <>
      {[0, max / 2, max].map(v => {
        const yy = PAD.t + f.ih - (v / max) * f.ih;
        return (
          <g key={v}>
            <line x1={PAD.l} x2={W - PAD.r} y1={yy} y2={yy} stroke="#1a2332" />
            <text x={PAD.l - 4} y={yy + 3} textAnchor="end" className="fill-[#5d6d80] text-[9px]">{fmt(v)}</text>
          </g>
        );
      })}
      <line x1={f.nowX} x2={f.nowX} y1={PAD.t} y2={PAD.t + f.ih} stroke="#7a8a9a" strokeDasharray="3 3" />
      <text x={f.nowX + 3} y={H - 4} className="fill-[#7a8a9a] text-[9px]">now</text>
      <rect x={f.x(day) - f.bw / 2} y={PAD.t} width={f.bw} height={f.ih} fill="#1e3a5f" opacity={0.45} />
      {Array.from({ length: f.n }, (_, d) => (
        <rect key={d} x={f.x(d) - f.bw / 2} y={0} width={f.bw} height={H} fill="transparent" className="cursor-pointer" onClick={() => onDay(d)} />
      ))}
    </>
  );
}

function ProbChart({ live, cell, day, onDay }) {
  const f = frame(live);
  const vals = live.days.map((_, d) => live.probOf(d, cell));
  const max = Math.max(0.1, ...vals.filter(v => v != null)) * 1.1;
  const yy = v => PAD.t + f.ih - (v / max) * f.ih;
  const seg = (from, to) => vals.map((v, d) => [d, v]).filter(([d, v]) => v != null && d >= from && d <= to);
  const path = pts => pts.map(([d, v], k) => `${k ? 'L' : 'M'}${f.x(d)},${yy(v)}`).join('');
  const past = seg(0, live.obsIdx), fut = seg(live.obsIdx, f.n - 1);
  const bridge = past.length && fut.length ? [past.at(-1), ...fut] : fut;
  return (
    <svg width={W} height={H} className="mt-1">
      <Axis f={f} max={max} fmt={v => `${Math.round(v * 100)}%`} day={day} onDay={onDay} />
      <path d={path(past)} fill="none" stroke={ORANGE} strokeWidth={2} />
      <path d={path(bridge)} fill="none" stroke={ORANGE} strokeWidth={2} strokeDasharray="5 3" />
      {vals.map((v, d) => v != null && <circle key={d} cx={f.x(d)} cy={yy(v)} r={d === day ? 4 : 2.5} fill={d === day ? '#e8eef4' : ORANGE} stroke="#111824" strokeWidth={1.5} pointerEvents="none" />)}
    </svg>
  );
}

function ObsChart({ live, cell, day, onDay }) {
  const f = frame(live);
  const vals = live.days.map((_, d) => (d <= live.obsIdx ? live.observed[d][cell] : null));
  const max = Math.max(4, ...vals.filter(v => v != null)) * 1.1;
  const yy = v => PAD.t + f.ih - (v / max) * f.ih;
  return (
    <svg width={W} height={H} className="mt-1">
      <Axis f={f} max={max} fmt={v => Math.round(v)} day={day} onDay={onDay} />
      {vals.map((v, d) => v != null && v > 0 && (
        <rect key={d} x={f.x(d) - f.bw * 0.3} y={yy(v)} width={f.bw * 0.6} height={PAD.t + f.ih - yy(v)} rx={2} fill={FIRE} pointerEvents="none" />
      ))}
      {vals.map((v, d) => v == null && (
        <text key={d} x={f.x(d)} y={PAD.t + f.ih - 3} textAnchor="middle" className="fill-[#3a4a5a] text-[9px]" pointerEvents="none">?</text>
      ))}
    </svg>
  );
}
