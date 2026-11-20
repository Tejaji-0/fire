// Albers equal-area conic (USGS parameters, centred on the western US).
const RAD = Math.PI / 180;
const PHI1 = 29.5 * RAD, PHI2 = 45.5 * RAD, PHI0 = 40 * RAD, LAM0 = -112 * RAD;
const N = (Math.sin(PHI1) + Math.sin(PHI2)) / 2;
const C = Math.cos(PHI1) ** 2 + 2 * N * Math.sin(PHI1);
const RHO0 = Math.sqrt(C - 2 * N * Math.sin(PHI0)) / N;

function albers(lon, lat) {
  const rho = Math.sqrt(C - 2 * N * Math.sin(lat * RAD)) / N;
  const theta = N * (lon * RAD - LAM0);
  return [rho * Math.sin(theta), RHO0 - rho * Math.cos(theta)];
}

/** Returns a lon/lat -> screen-pixel projection fitted to the given rings. */
export function fitProjection(states, width, height, pad = 24) {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const s of states) for (const ring of s.rings) for (const [lon, lat] of ring) {
    const [x, y] = albers(lon, lat);
    if (x < x0) x0 = x; if (x > x1) x1 = x;
    if (y < y0) y0 = y; if (y > y1) y1 = y;
  }
  const k = Math.min((width - 2 * pad) / (x1 - x0), (height - 2 * pad) / (y1 - y0));
  const ox = (width - k * (x1 - x0)) / 2, oy = (height - k * (y1 - y0)) / 2;
  return (lon, lat) => {
    const [x, y] = albers(lon, lat);
    return [ox + (x - x0) * k, oy + (y1 - y) * k];
  };
}

export function ringPath(ring, project) {
  return ring.map(([lon, lat], i) => {
    const [x, y] = project(lon, lat);
    return `${i ? 'L' : 'M'}${x.toFixed(1)},${y.toFixed(1)}`;
  }).join('') + 'Z';
}

export function ringCentroid(ring, project) {
  let sx = 0, sy = 0;
  for (const [lon, lat] of ring) { const [x, y] = project(lon, lat); sx += x; sy += y; }
  return [sx / ring.length, sy / ring.length];
}
