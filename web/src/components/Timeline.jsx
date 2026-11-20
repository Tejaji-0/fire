import { useEffect, useRef, useState } from 'react';
import { FIRE } from '../lib/color';
import { fmtDate } from '../lib/replay';

/** Daily observed fire onsets across the season; click or drag to move the window. */
export function Timeline({ replay, day, windowDays, onDay }) {
  const ref = useRef(null);
  const [w, setW] = useState(0);
  const [hover, setHover] = useState(null);
  const dragging = useRef(false);
  const H = 72, TOP = 14, BOT = 18;

  useEffect(() => {
    const ro = new ResizeObserver(([e]) => setW(Math.floor(e.contentRect.width)));
    ro.observe(ref.current);
    return () => ro.disconnect();
  }, []);

  const n = replay.n_days;
  const max = Math.max(...replay.firesPerDay, 1);
  const bw = w / n;
  const plotH = H - TOP - BOT;
  const dayAt = clientX => {
    const r = ref.current.getBoundingClientRect();
    return Math.max(0, Math.min(n - 1, Math.floor(((clientX - r.left) / r.width) * n)));
  };

  const months = [];
  for (let d = 0; d < n; d++) if (replay.dateOf(d).getUTCDate() === 1) months.push(d);
  const winStart = Math.max(0, day - windowDays + 1);

  return (
    <div ref={ref} className="relative select-none" style={{ height: H }}
         onMouseDown={e => { dragging.current = true; onDay(dayAt(e.clientX)); }}
         onMouseMove={e => { const d = dayAt(e.clientX); setHover(d); if (dragging.current) onDay(d); }}
         onMouseUp={() => { dragging.current = false; }}
         onMouseLeave={() => { dragging.current = false; setHover(null); }}>
      {w > 0 && (
        <svg width={w} height={H} className="absolute inset-0 cursor-pointer">
          <rect x={winStart * bw} y={TOP - 6} width={(day - winStart + 1) * bw} height={plotH + 6} fill="#1e3a5f" opacity={0.55} rx={2} />
          <line x1={0} x2={w} y1={TOP + plotH} y2={TOP + plotH} stroke="#2a3a50" />
          {[...replay.firesPerDay].map((v, d) => v > 0 && (
            <rect key={d} x={d * bw + Math.max(0.5, bw * 0.15)} width={Math.max(1, bw * 0.7)}
                  y={TOP + plotH - (v / max) * plotH} height={(v / max) * plotH} rx={Math.min(2, bw * 0.35)}
                  fill={FIRE} opacity={d >= winStart && d <= day ? 1 : 0.55} />
          ))}
          <line x1={(day + 0.5) * bw} x2={(day + 0.5) * bw} y1={TOP - 8} y2={TOP + plotH} stroke="#e8eef4" strokeWidth={2} />
          {months.map(d => (
            <text key={d} x={d * bw + 2} y={H - 4} className="fill-[#7a8a9a] text-[10px]">
              {replay.dateOf(d).toLocaleDateString('en-US', { month: 'short', timeZone: 'UTC' })}
            </text>
          ))}
          {hover != null && <line x1={(hover + 0.5) * bw} x2={(hover + 0.5) * bw} y1={TOP} y2={TOP + plotH} stroke="#7a8a9a" strokeDasharray="2 2" />}
        </svg>
      )}
      {hover != null && (
        <div className="pointer-events-none absolute -top-9 rounded border border-[#2a3a50] bg-[#0d1220] px-2 py-1 text-[11px] whitespace-nowrap"
             style={{ left: Math.min(Math.max(0, (hover + 0.5) * bw - 70), w - 150) }}>
          {fmtDate(replay.dateOf(hover))} · <span className="data-value">{replay.firesPerDay[hover]}</span> fire onset{replay.firesPerDay[hover] === 1 ? '' : 's'}
        </div>
      )}
    </div>
  );
}
