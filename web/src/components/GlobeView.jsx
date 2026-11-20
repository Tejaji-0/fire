import { useEffect, useMemo, useRef, useState } from 'react';
import Globe from 'react-globe.gl';
import * as THREE from 'three';
import { FIRE, barRGB } from '../lib/color';
import { barAltitude, barCells, fmtChance, fmtUtcTime } from '../lib/live';

const TEX_W = 4096, TEX_H = 2048;
const px = lon => ((lon + 180) / 360) * TEX_W;
const py = lat => ((90 - lat) / 180) * TEX_H;

// Detection dots are split into size classes (particle size is per set).
const DOT_CLASSES = [
  { max: 3, size: 3.2 },
  { max: 15, size: 5 },
  { max: Infinity, size: 7.5 },
];

function useSize(ref) {
  const [s, setS] = useState({ width: 0, height: 0 });
  useEffect(() => {
    const ro = new ResizeObserver(([e]) => setS({ width: Math.floor(e.contentRect.width), height: Math.floor(e.contentRect.height) }));
    ro.observe(ref.current);
    return () => ro.disconnect();
  }, [ref]);
  return s;
}

function dotTexture() {
  const c = document.createElement('canvas');
  c.width = c.height = 64;
  const g = c.getContext('2d');
  g.beginPath(); g.arc(32, 32, 27, 0, Math.PI * 2);
  g.fillStyle = FIRE; g.fill(); // three-globe forces white material colour when a texture is set
  g.lineWidth = 6; g.strokeStyle = 'rgba(5,8,13,0.9)'; g.stroke(); // surface ring so overlapping dots stay distinct
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

const tip = html => `<div style="background:#0d1220;border:1px solid #2a3a50;border-radius:6px;padding:6px 9px;font:12px Inter,sans-serif;color:#e8eef4;box-shadow:0 6px 20px rgba(0,0,0,.5)">${html}</div>`;

/**
 * 3D globe.
 *  - observed fire detections: round dots (size class by detection count), clickable
 *  - model probability: 3D bars per 1-degree cell, height and colour by probability, clickable
 */
export function GlobeView({ live, countries, day, layers, selection, onSelectCell, onSelectFire, focus }) {
  const wrapRef = useRef(null);
  const globeRef = useRef(null);
  const { width, height } = useSize(wrapRef);

  const { material, dotTex } = useMemo(() => {
    const canvas = document.createElement('canvas');
    canvas.width = TEX_W; canvas.height = TEX_H;
    const ctx = canvas.getContext('2d');
    ctx.fillStyle = '#081221';
    ctx.fillRect(0, 0, TEX_W, TEX_H);
    ctx.strokeStyle = 'rgba(90,130,180,0.10)';
    ctx.lineWidth = 1;
    for (let lon = -180; lon <= 180; lon += 30) { ctx.beginPath(); ctx.moveTo(px(lon), 0); ctx.lineTo(px(lon), TEX_H); ctx.stroke(); }
    for (let lat = -60; lat <= 60; lat += 30) { ctx.beginPath(); ctx.moveTo(0, py(lat)); ctx.lineTo(TEX_W, py(lat)); ctx.stroke(); }
    ctx.beginPath();
    for (const c of countries) for (const poly of c.polys) for (const ring of poly) {
      ring.forEach(([lon, lat], k) => (k ? ctx.lineTo(px(lon), py(lat)) : ctx.moveTo(px(lon), py(lat))));
      ctx.closePath();
    }
    ctx.fillStyle = '#1a2840';
    ctx.fill('evenodd');
    ctx.strokeStyle = 'rgba(150,175,205,0.5)';
    ctx.lineWidth = 1.6;
    ctx.stroke();
    const texture = new THREE.CanvasTexture(canvas);
    texture.colorSpace = THREE.SRGBColorSpace;
    texture.anisotropy = 8;
    const material = new THREE.MeshPhongMaterial({ map: texture, shininess: 6, specular: new THREE.Color('#1a2a40') });
    return { material, dotTex: dotTexture() };
  }, [countries]);

  // Future days: forecast bars. Past days: observed fires only, unless the user opts in to compare with the model.
  const showBars = day > live.obsIdx ? layers.bars : layers.hindcast;
  const bars = useMemo(() => (showBars ? barCells(live, day, layers.minP) : []), [live, day, showBars, layers.minP]);

  // Each dot set must be a plain array: globe.gl resolves the clicked/hovered dot as set[intersection.index].
  const dotSets = useMemo(() => {
    if (!layers.fires || day > live.obsIdx) return [];
    const sets = DOT_CLASSES.map(c => Object.assign([], { size: c.size, max: c.max }));
    for (const f of live.pointsByDay[day]) sets.find(s => f.n <= s.max).push(f);
    return sets.filter(s => s.length);
  }, [live, day, layers.fires]);
  const isDot = f => f != null && typeof f.lat === 'number' && typeof f.n === 'number';

  const rings = useMemo(() => {
    if (selection?.kind === 'cell') return [{ lat: live.cells.lat[selection.i], lng: live.cells.lon[selection.i] }];
    if (selection?.kind === 'fire') return [{ lat: selection.fire.lat, lng: selection.fire.lng }];
    return [];
  }, [live, selection]);

  useEffect(() => {
    const g = globeRef.current;
    if (!g) return;
    const c = g.controls();
    c.autoRotate = true;
    c.autoRotateSpeed = 0.3;
    const stop = () => { c.autoRotate = false; };
    c.addEventListener('start', stop);
    g.pointOfView({ lat: 12, lng: 15, altitude: 1.75 }, 0);
    return () => c.removeEventListener('start', stop);
  }, [width]);

  useEffect(() => {
    if (!focus || !globeRef.current) return;
    globeRef.current.controls().autoRotate = false;
    globeRef.current.pointOfView({ lat: focus.lat, lng: focus.lng, altitude: 1.3 }, 1200);
  }, [focus]);

  const kind = day <= live.obsIdx ? 'hindcast' : 'forecast';

  return (
    <div ref={wrapRef} className="absolute inset-0">
      {width > 0 && (
        <Globe
          ref={globeRef}
          width={width}
          height={height}
          backgroundColor="#05080d"
          globeMaterial={material}
          showAtmosphere
          atmosphereColor="#3987e5"
          atmosphereAltitude={0.15}
          // Model probability: bars (taller + brighter = more likely)
          pointsData={bars}
          pointLat="lat"
          pointLng="lng"
          pointAltitude={d => barAltitude(d.p, layers.minP)}
          pointRadius={0.3}
          pointResolution={8}
          pointColor={d => `rgb(${barRGB(d.p, layers.minP)})`}
          pointsMerge={false}
          pointsTransitionDuration={350}
          pointLabel={d => !d ? '' : tip(`<b>${live.cells.country[d.i]}</b><br/><span style="color:#7a8a9a">${kind === 'forecast' ? 'Forecast' : 'Model predicted (before seeing this day)'}</span> · <b>${fmtChance(d.p)}</b> chance of fire`)}
          onPointClick={d => { if (d) onSelectCell(d.i); }}
          // Observed detections: dots
          particlesData={dotSets}
          particlesList={d => d}
          particleLat="lat"
          particleLng="lng"
          particleAltitude={0.004}
          particlesSize={d => d.size}
          particlesSizeAttenuation={false}
          particlesTexture={() => dotTex}
          particleLabel={f => !isDot(f) ? '' : tip(`<b>${f.n} fire detection${f.n > 1 ? 's' : ''}</b><br/><span style="color:#7a8a9a">FRP ${f.frp} MW · last pass ${fmtUtcTime(f.last)}</span><br/><span style="color:#86b6ef">Click for current weather</span>`)}
          onParticleClick={f => { if (isDot(f)) onSelectFire(f); }}
          ringsData={rings}
          ringColor={() => () => 'rgba(232,238,244,0.95)'}
          ringMaxRadius={1.2}
          ringPropagationSpeed={0.8}
          ringRepeatPeriod={900}
          onGlobeClick={({ lat, lng }) => onSelectCell(null, { lat, lng })}
        />
      )}
    </div>
  );
}
