import { useEffect, useRef, useState } from 'react';
import { FIRE } from '../lib/color';
import { fmtDay } from '../lib/live';

/**
 * One measure on one axis: land cells with fire activity per day.
 * Past = observed (solid) with the model's cross-validated prediction as a tick;
 * future = expected count from the forecast (hatched).
 */
export function LiveTimeline({ live, day, onDay }) {
  const ref = useRef(null);
  const [w, setW] = useState(0);
  const [hover, setHover] = useState(null);
  useEffect(() => {
    const ro = new ResizeObserver(([e]) => setW(Math.floor(e.contentRect.width)));
    ro.observe(ref.current);
    return () => ro.disconnect();
  }, []);

  const H = 96, TOP = 10, BOT = 26;
  const n = live.nDays;
  const S = live.daySummary;
  const val = d => (S[d].past ? S[d].burning : S[d].expected);
  const max = Math.max(...S.map((s, d) => Math.max(val(d) ?? 0, s.past ? s.expected : 0)), 1) * 1.1;
  const bw = w / n, plotH = H - TOP - BOT;
  const y = v => TOP + plotH - (v / max) * plotH;
  const nowX = (live.obsIdx + 1) * bw;
  const at = clientX => {
    const r = ref.current.getBoundingClientRect();
    return Math.max(0, Math.min(n - 1, Math.floor(((clientX - r.left) / r.width) * n)));
  };

  return (
    <div ref={ref} className="relative select-none" style={{ height: H }}
         onMouseMove={e => setHover(at(e.clientX))} onMouseLeave={() => setHover(null)} onClick={e => onDay(at(e.clientX))}>
      {w > 0 && (
        <svg width={w} height={H} className="absolute inset-0 cursor-pointer">
          <defs>
            <pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
              <rect width="6" height="6" fill="rgba(217,89,38,0.28)" />
              <line x1="0" y1="0" x2="0" y2="6" stroke="rgba(236,131,90,0.75)" strokeWidth="2" />
            </pattern>
          </defs>
          <rect x={nowX} y={0} width={w - nowX} height={TOP + plotH} fill="rgba(57,135,229,0.06)" />
          <line x1={0} x2={w} y1={TOP + plotH} y2={TOP + plotH} stroke="#2a3a50" />
          {S.map((s, d) => {
            const v = val(d) ?? 0;
            const x = d * bw + bw * 0.18, bwid = bw * 0.64;
            const sel = d === day;
            return (
              <g key={d}>
                {sel && <rect x={d * bw + 2} y={2} width={bw - 4} height={TOP + plotH - 2} rx={4} fill="#1e3a5f" opacity={0.6} />}
                <rect x={x} y={y(v)} width={bwid} height={TOP + plotH - y(v)} rx={4}
                      fill={s.past ? FIRE : 'url(#hatch)'} stroke={s.past ? 'none' : 'rgba(236,131,90,0.8)'} strokeWidth={1} />
                {s.past && s.expected > 0 && (
                  <line x1={x - 3} x2={x + bwid + 3} y1={y(s.expected)} y2={y(s.expected)} stroke="#e8eef4" strokeWidth={2} strokeLinecap="round" />
                )}
                <text x={d * bw + bw / 2} y={H - 12} textAnchor="middle" className={`text-[10px] ${sel ? 'fill-[#e8eef4] font-semibold' : 'fill-[#7a8a9a]'}`}>
                  {fmtDay(live.days[d]).replace(/^\w+, /, '')}
                </text>
                <text x={d * bw + bw / 2} y={H - 1} textAnchor="middle" className="fill-[#5d6d80] text-[9px]">
                  {d === live.todayIdx ? 'today' : d - live.todayIdx > 0 ? `+${d - live.todayIdx}d` : `${d - live.todayIdx}d`}
                </text>
              </g>
            );
          })}
          <line x1={nowX} x2={nowX} y1={0} y2={TOP + plotH} stroke="#e8eef4" strokeWidth={1.5} strokeDasharray="4 3" />
          <text x={nowX - 6} y={10} textAnchor="end" className="fill-[#c3cbd6] text-[10px] font-semibold">◀ observed</text>
          <text x={nowX + 6} y={10} className="fill-[#c3cbd6] text-[10px] font-semibold">forecast ▶</text>
        </svg>
      )}
      {hover != null && (
        <div className="pointer-events-none absolute -top-12 z-10 rounded border border-[#2a3a50] bg-[#0d1220] px-2.5 py-1.5 text-[11px] whitespace-nowrap shadow-lg"
             style={{ left: Math.min(Math.max(0, (hover + 0.5) * bw - 90), w - 200) }}>
          <div className="font-semibold">{fmtDay(live.days[hover])}</div>
          {S[hover].past ? (
            <div className="text-[var(--color-muted)]">
              <span className="data-value text-[var(--color-text)]">{S[hover].burning.toLocaleString('en-US')}</span> cells burned ·
              model predicted <span className="data-value text-[var(--color-text)]">{Math.round(S[hover].expected).toLocaleString('en-US')}</span>
            </div>
          ) : (
            <div className="text-[var(--color-muted)]">
              expected <span className="data-value text-[var(--color-text)]">{Math.round(S[hover].expected).toLocaleString('en-US')}</span> cells with fire
            </div>
          )}
        </div>
      )}
    </div>
  );
}
