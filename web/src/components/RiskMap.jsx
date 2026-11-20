import { useEffect, useMemo, useRef, useState } from 'react';
import { fitProjection, ringCentroid, ringPath } from '../lib/geo';
import { FIRE, riskColor } from '../lib/color';
import { fmtDate, fmtProb } from '../lib/replay';

function useSize(ref) {
  const [size, setSize] = useState({ width: 0, height: 0 });
  useEffect(() => {
    const ro = new ResizeObserver(([e]) => {
      const { width, height } = e.contentRect;
      setSize({ width: Math.floor(width), height: Math.floor(height) });
    });
    ro.observe(ref.current);
    return () => ro.disconnect();
  }, [ref]);
  return size;
}

export function RiskMap({ replay, states, from, to, threshold, selected, onSelect }) {
  const wrapRef = useRef(null);
  const canvasRef = useRef(null);
  const { width, height } = useSize(wrapRef);
  const [hover, setHover] = useState(null);
  const { c, p } = replay;

  const project = useMemo(() => (width && height ? fitProjection(states, width, height) : null), [states, width, height]);

  const statePaths = useMemo(() => {
    if (!project) return [];
    return states.map(s => {
      const largest = s.rings.reduce((a, b) => (b.length > a.length ? b : a));
      return { id: s.id, name: s.name, d: s.rings.map(r => ringPath(r, project)).join(''), label: ringCentroid(largest, project) };
    });
  }, [states, project]);

  // Window rows projected to screen, drawn low-risk first so high risk sits on top.
  const points = useMemo(() => {
    if (!project) return [];
    const out = [];
    for (let i = from; i < to; i++) {
      const [x, y] = project(c.lon[i], c.lat[i]);
      out.push({ i, x, y });
    }
    return out.sort((a, b) => p[a.i] - p[b.i]);
  }, [project, from, to, c, p]);

  const fires = useMemo(() => points.filter(pt => c.y[pt.i]), [points, c]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !width) return;
    const dpr = window.devicePixelRatio || 1;
    canvas.width = width * dpr;
    canvas.height = height * dpr;
    const ctx = canvas.getContext('2d');
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, width, height);
    const dense = points.length > 4000;
    for (const { i, x, y } of points) {
      const flagged = p[i] >= threshold;
      const r = flagged ? (dense ? 2.6 : 3.4) : (dense ? 1.6 : 2.2);
      ctx.beginPath();
      ctx.arc(x, y, r, 0, Math.PI * 2);
      ctx.fillStyle = riskColor(p[i]);
      ctx.fill();
      if (flagged) {
        ctx.lineWidth = 1;
        ctx.strokeStyle = 'rgba(232,238,244,0.55)';
        ctx.stroke();
      }
    }
  }, [points, threshold, width, height, p]);

  const nearest = (mx, my) => {
    let best = null, bd = 100; // 10px radius
    for (const pt of points) {
      const d = (pt.x - mx) ** 2 + (pt.y - my) ** 2;
      if (d <= bd) { bd = d; best = pt; }
    }
    return best;
  };

  const onMove = e => {
    const r = wrapRef.current.getBoundingClientRect();
    setHover(nearest(e.clientX - r.left, e.clientY - r.top));
  };

  const sel = selected != null && project ? (() => { const [x, y] = project(c.lon[selected], c.lat[selected]); return { x, y }; })() : null;
  const selInWindow = selected != null && selected >= from && selected < to;

  return (
    <div ref={wrapRef} className="absolute inset-0 cursor-crosshair" onMouseMove={onMove} onMouseLeave={() => setHover(null)}
         onClick={() => hover && onSelect(hover.i)}>
      <svg width={width} height={height} className="absolute inset-0">
        {statePaths.map(s => <path key={s.id} d={s.d} fill="#141d2b" stroke="#2a3a50" strokeWidth={1} />)}
      </svg>
      <canvas ref={canvasRef} style={{ width, height }} className="absolute inset-0" />
      <svg width={width} height={height} className="absolute inset-0 pointer-events-none">
        {statePaths.map(s => (
          <text key={s.id} x={s.label[0]} y={s.label[1]} textAnchor="middle" className="fill-[#c3cbd6] text-[12px] font-bold tracking-widest"
                stroke="#0a0f16" strokeWidth={3} paintOrder="stroke" strokeLinejoin="round">{s.id}</text>
        ))}
        {fires.map(({ i, x, y }) => p[i] >= threshold ? (
          <g key={i}>
            <circle cx={x} cy={y} r={7} fill="none" stroke="#0a0f16" strokeWidth={4} />
            <circle cx={x} cy={y} r={7} fill="none" stroke={FIRE} strokeWidth={2} />
            <circle cx={x} cy={y} r={2.5} fill={FIRE} />
          </g>
        ) : (
          <g key={i} stroke={FIRE} strokeWidth={2.5} strokeLinecap="round">
            <path d={`M${x - 5},${y - 5}L${x + 5},${y + 5}M${x + 5},${y - 5}L${x - 5},${y + 5}`} stroke="#0a0f16" strokeWidth={5} />
            <path d={`M${x - 5},${y - 5}L${x + 5},${y + 5}M${x + 5},${y - 5}L${x - 5},${y + 5}`} />
          </g>
        ))}
        {sel && (
          <circle cx={sel.x} cy={sel.y} r={11} fill="none" stroke="#e8eef4" strokeWidth={2} strokeDasharray={selInWindow ? undefined : '3 3'} />
        )}
        {hover && <circle cx={hover.x} cy={hover.y} r={6} fill="none" stroke="#e8eef4" strokeWidth={1.5} />}
      </svg>
      {hover && <Tooltip replay={replay} i={hover.i} x={hover.x} y={hover.y} width={width} threshold={threshold} />}
    </div>
  );
}

function Tooltip({ replay, i, x, y, width, threshold }) {
  const { c, p, states } = replay;
  const left = x > width - 230 ? x - 222 : x + 14;
  const fire = c.y[i] === 1;
  const flagged = p[i] >= threshold;
  return (
    <div className="pointer-events-none absolute z-10 w-52 rounded-md border border-[#2a3a50] bg-[#0d1220]/95 px-3 py-2 text-xs shadow-xl"
         style={{ left, top: Math.max(8, y - 40) }}>
      <div className="text-[var(--color-muted)]">{states[c.state[i]] ?? '—'} · {c.lat[i].toFixed(2)}°, {c.lon[i].toFixed(2)}°</div>
      <div className="text-[var(--color-muted)]">{fmtDate(replay.dateOf(c.day[i]))}</div>
      <div className="mt-1.5 flex items-baseline justify-between">
        <span className="text-[var(--color-muted)]">Model risk</span>
        <span className="data-value text-sm font-semibold">{fmtProb(p[i])}</span>
      </div>
      <div className="flex items-baseline justify-between">
        <span className="text-[var(--color-muted)]">Flagged</span>
        <span>{flagged ? 'Yes' : 'No'}</span>
      </div>
      <div className="flex items-baseline justify-between">
        <span className="text-[var(--color-muted)]">Fire started</span>
        <span className={fire ? 'font-semibold' : ''}>{fire ? (flagged ? '● Yes — caught' : '✕ Yes — missed') : 'No'}</span>
      </div>
      <div className="mt-1 text-[10px] text-[var(--color-muted)]">Click to inspect</div>
    </div>
  );
}
