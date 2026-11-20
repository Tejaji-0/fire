// Sequential single-hue (blue) ramp for model risk, dark surface:
// low risk recedes toward the surface, high risk is brightest.
const RAMP = ['#0d366b', '#184f95', '#256abf', '#3987e5', '#6da7ec', '#9ec5f4', '#cde2fb'];
export const RISK_MIN = 2e-4;
export const RISK_MAX = 0.1;

const rgb = RAMP.map(h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)));

/** Position of probability `p` on the log-scaled risk axis (0..1). */
export function riskT(p) {
  const t = (Math.log10(Math.max(p, RISK_MIN)) - Math.log10(RISK_MIN)) / (Math.log10(RISK_MAX) - Math.log10(RISK_MIN));
  return Math.min(1, Math.max(0, t));
}

export function riskColor(p) {
  const t = riskT(p) * (rgb.length - 1);
  const i = Math.min(Math.floor(t), rgb.length - 2);
  const f = t - i;
  const [a, b] = [rgb[i], rgb[i + 1]];
  return `rgb(${a.map((v, k) => Math.round(v + (b[k] - v) * f)).join(',')})`;
}

export const RAMP_CSS = `linear-gradient(to right, ${RAMP.join(',')})`;
export const FIRE = '#d95926'; // categorical orange (dark step) for observed fires

// Forecast colours for the live global view: one-hue orange ramp, pale (low) -> deep (high).
const ORANGE_RAMP = ['#fad3bf', '#f4a985', '#ec835a', '#d95926', '#a24216', '#74300f', '#4a1c0b'];
const orgb = ORANGE_RAMP.map(h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)));
export const ORANGE_RAMP_CSS = `linear-gradient(to right, ${ORANGE_RAMP.join(',')})`;
export const ORANGE = '#ec835a';
const mix = (ramp, t01) => {
  const t = Math.min(1, Math.max(0, t01)) * (ramp.length - 1);
  const i = Math.min(Math.floor(t), ramp.length - 2);
  const f = t - i;
  return ramp[i].map((v, k) => Math.round(v + (ramp[i + 1][k] - v) * f));
};

// Probability ramp for the live global forecast (log scale, 0.5% .. 80%).
export const PROB_MIN = 0.005;
export const PROB_MAX = 0.8;
export function probT(p) {
  const t = (Math.log10(Math.max(p, PROB_MIN)) - Math.log10(PROB_MIN)) / (Math.log10(PROB_MAX) - Math.log10(PROB_MIN));
  return Math.min(1, Math.max(0, t));
}
/** Ramp colour for the globe bars: same linear threshold..100% scale as their height. */
export const barRGB = (p, minP) => mix(orgb, (p - minP) / (1 - minP));
export const probRGB = p => mix(orgb, probT(p));
