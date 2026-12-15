import { PROFILE_MARGIN } from '../src/magistrala.ts';

// Fit the carriageway after meshing, when both sides of every tile seam are
// available. Samples run along the whole way, including the junctions.
const clamp = (x, max) => Math.max(-max, Math.min(max, x));
const ease = (x) => (x <= 0 ? 0 : x >= 1 ? 1 : x * x * (3 - 2 * x));
const median = (values) => values.sort((a, b) => a - b)[values.length >> 1];

// A sustained bank, a sudden reversal of crossfall, or a short vertical
// kink on any tyre line. Ignore samples outside the mapped carriageway.
function rough(points, i, end, length) {
  const p = points[i];
  const lean = (q) => (q.on.l && q.on.r ? (q.l - q.r) / q.width : NaN);
  const across = (j) => {
    const values = points.slice(j - 2, j + 3).map(lean);
    return values.length === 5 && values.every(Number.isFinite) ? median(values) : NaN;
  };
  const slope = across(i);
  if (Math.abs(slope) > 0.135 || (points[i - 4].s >= end && Math.abs(slope - across(i - 4)) > 0.1)) return true;
  for (const d of [2, 5, 12]) {
    const a = points[i - d],
      b = points[i + d];
    if (!a || !b || a.s < end || length - b.s < end || a.level || b.level) continue;
    const u = (p.s - a.s) / (b.s - a.s);
    for (let k = 0; k < p.hs.length; k++) {
      if (!a.ons[k] || !p.ons[k] || !b.ons[k]) continue;
      const chord = a.hs[k] + u * (b.hs[k] - a.hs[k]);
      if (Math.abs(p.hs[k] - chord) > 0.115 * d + 0.035) return true;
    }
  }
  return false;
}

export function fitGrades(points, end, ref) {
  const hits = [];
  const length = points.at(-1)?.s ?? 0;
  for (let i = 4; i + 3 < points.length; i++) {
    const p = points[i];
    if (p.s < end || length - p.s < end || p.level || !p.road || !rough(points, i, end, length)) continue;
    hits.push(i);
  }
  if (!hits.length) return [];
  // The median rejects an edge that fell into a cutting or picked up the
  // bank. Fit a straight grade locally so a real climb survives smoothing.
  const stations = points.map((p) => {
    const h = p.hs.filter((z, k) => Number.isFinite(z) && p.ons[k]);
    if (p.level || !h.length) return null;
    const z = median(h);
    const cross = (p.r - p.l) / p.width;
    return { z, cross: Number.isFinite(cross) ? clamp(cross, 0.04) : 0 };
  });
  // Reduce the grade around tight bends. The inside wheel travels
  // a much shorter distance through the turn than the centre line.
  const limit = points.map((p, i) => {
    const a = points[Math.max(0, i - 4)],
      b = points[Math.min(points.length - 1, i + 4)];
    return a.ux * b.ux + a.uy * b.uy < 0.72 ? 0.025 : 0.16;
  });
  const low = stations.map((p) => p?.z),
    high = low.slice();
  for (const step of [1, -1]) {
    for (let i = step === 1 ? 1 : points.length - 2; i >= 0 && i < points.length; i += step) {
      const j = i - step;
      if (!stations[i] || !stations[j]) continue;
      const rise = Math.min(limit[i], limit[j]) * Math.abs(points[i].s - points[j].s);
      low[i] = Math.min(low[i], low[j] + rise);
      high[i] = Math.max(high[i], high[j] - rise);
    }
  }
  stations.forEach((p, i) => {
    if (p) p.z = (low[i] + high[i]) / 2;
  });
  const result = [];
  let previous,
    nearest = 0;
  for (let i = 0; i < points.length; i++) {
    const p = points[i];
    while (nearest + 1 < hits.length && Math.abs(hits[nearest + 1] - i) < Math.abs(hits[nearest] - i)) nearest++;
    const distance = Math.abs(i - hits[nearest]);
    if (distance > 20 || !stations[i]) {
      previous = undefined;
      continue;
    }
    let w = 0,
      s = 0,
      ss = 0,
      z = 0,
      sz = 0,
      cross = 0;
    for (let j = Math.max(0, i - 16); j <= Math.min(i + 16, points.length - 1); j++) {
      const q = stations[j];
      if (!q) continue;
      const d = points[j].s - p.s,
        a = Math.exp((-d * d) / 36);
      w += a;
      s += a * d;
      ss += a * d * d;
      z += a * q.z;
      sz += a * d * q.z;
      cross += a * q.cross;
    }
    const det = w * ss - s * s;
    if (det < 0.01) {
      previous = undefined;
      continue;
    }
    const height = (z * ss - s * sz) / det;
    const weight = ease((20 - distance) / 12) * ease(Math.min(p.s, length - p.s) / end);
    const node = [+p.x.toFixed(2), +p.y.toFixed(2), Math.round((height + ref) * 100), Math.round((cross / w) * 1000)];
    if (previous && (node[0] !== previous.node[0] || node[1] !== previous.node[1])) {
      result.push([
        0,
        Math.max(p.left, p.width - p.left) + PROFILE_MARGIN,
        ...previous.node,
        ...node,
        previous.weight,
        Math.round(100 * weight),
      ]);
    }
    previous = { node, weight: Math.round(100 * weight) };
  }
  return result;
}

export function groupGrades(parts, { tile, origin: [ox, oy] }) {
  const byTile = {};
  for (const part of parts) {
    const [, half, x, y, , , u, v] = part,
      pad = half + 3;
    for (
      let i = Math.floor((Math.min(x, u) + ox - pad) / tile);
      i <= Math.floor((Math.max(x, u) + ox + pad) / tile);
      i++
    )
      for (
        let j = Math.floor((Math.min(y, v) + oy - pad) / tile);
        j <= Math.floor((Math.max(y, v) + oy + pad) / tile);
        j++
      )
        (byTile[i + '_' + j] ??= []).push(part);
  }
  return byTile;
}

// A second street can run along the top of the bank just outside the
// kerb. Keep its own profile, even where the two road outlines overlap.
export function protectNeighbours(parts, edges) {
  const bins = new Map(),
    cell = (x) => Math.floor(x / 24);
  for (const p of parts) {
    const key = cell(p[2]) * 65536 + cell(p[3]);
    if (!bins.has(key)) bins.set(key, []);
    bins.get(key).push(p);
  }
  const guards = [],
    fitting = new Set(parts.map((p) => p.edge));
  for (const e of edges) {
    if (fitting.has(e.id) || e.level || e.bridge || e.tunnel || e.levels) continue;
    const half = (e.width || 6) / 2;
    for (let i = 1; i < e.pts.length; i++) {
      const [x, y] = e.pts[i - 1],
        [u, v] = e.pts[i],
        dx = u - x,
        dy = v - y,
        len2 = dx * dx + dy * dy;
      if (len2 < 0.01) continue;
      const pad = half + 14;
      let touch = false;
      for (let a = cell(Math.min(x, u) - pad); a <= cell(Math.max(x, u) + pad) && !touch; a++)
        for (let b = cell(Math.min(y, v) - pad); b <= cell(Math.max(y, v) + pad) && !touch; b++)
          touch = bins.get(a * 65536 + b)?.some((p) => {
            const ux = p[6] - p[2],
              uy = p[7] - p[3];
            if (Math.abs(dx * ux + dy * uy) < 0.6 * Math.sqrt(len2 * (ux * ux + uy * uy))) return false;
            const t = Math.max(0, Math.min(1, ((p[2] - x) * dx + (p[3] - y) * dy) / len2));
            return Math.hypot(p[2] - x - t * dx, p[3] - y - t * dy) < half + p[1] + 1.5;
          });
      if (touch) guards.push([0, half, x, y, 0, 0, u, v, 0, 0, -1, -1]);
    }
  }
  return parts.concat(guards);
}
