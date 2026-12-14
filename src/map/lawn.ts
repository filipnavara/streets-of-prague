// Engine-independent lawn placement. Inputs are metres east and north.
// Each set of four vertices is one tuft, sorted by increasing fade rank.
export const LAWN_CELL = 6;
export const GRASS_REACH = 24, GRASS_FADE = 17, GRASS_THIN = 5;
const PER_M2 = 34;
const SLOPE_STEP = 2; // m between the points where a cell's slope is read
export interface GrassGround {
  grass: (x: number, y: number) => boolean;
  height: (x: number, y: number) => number;
}

const hash = (x: number, y: number, salt: number) => {
  const s = Math.sin(x * 127.1 + y * 311.7 + salt * 74.7) * 43758.5453;
  return s - Math.floor(s);
};
function patch(x: number, y: number, spacing: number, salt: number) {
  const u = x / spacing, v = y / spacing, i = Math.floor(u), j = Math.floor(v);
  const a = hash(i, j, salt), b = hash(i + 1, j, salt), c = hash(i, j + 1, salt), d = hash(i + 1, j + 1, salt);
  const fx = u - i, fy = v - j;
  return a + (b - a) * fx + (c - a) * fy + (a - b - c + d) * fx * fy;
}

// Distance at which a tuft has finished fading. Also used to omit the
// invisible suffix of a cell's index buffer on the CPU.
export function grassLimit(rank: number) {
  const t = Math.max(0, Math.min(1, (.85 - rank) / .7));
  return GRASS_THIN + (GRASS_REACH - GRASS_THIN) * t * t * (3 - 2 * t);
}

export function lawnElements(distance: number, ranks: Float32Array) {
  // A lower bound on distance to any tuft centre, even on a slope.
  const nearest = distance - LAWN_CELL * Math.SQRT1_2 - .01;
  let lo = 0, hi = ranks.length / 12;
  if (nearest <= GRASS_THIN) return hi * 6;
  while (lo < hi) {
    const m = (lo + hi) >>> 1;
    if (grassLimit(ranks[12 * m + 1]) >= nearest) lo = m + 1;
    else hi = m;
  }
  return lo * 6;
}

export function* lawnCell(i: number, j: number, ground: GrassGround) {
  const at: number[] = [], corner: number[] = [], uv: number[] = [], blade: number[] = [], lie: number[] = [], index: number[] = [];
  let seed = (Math.imul(i, 73856093) ^ Math.imul(j, 19349663)) >>> 0 || 1;
  const rand = () => ((seed = (Math.imul(seed ^ (seed >>> 15), 2246822519) + 0x9e3779b9) >>> 0) >>> 8) / 16777216;
  const columns = LAWN_CELL ** 2, rows = PER_M2, total = columns * rows;
  // How the ground lies across the cell, at a lattice of points SLOPE_STEP apart: its rise
  // a metre east and a metre north. A tuft takes the light of the ground it stands on,
  // so a bank's grass is as dark or as bright as the bank.
  const N = LAWN_CELL / SLOPE_STEP + 1, level: number[] = [];
  for (let b = -1; b <= N; b++) for (let a = -1; a <= N; a++) level.push(ground.height((i * LAWN_CELL) + a * SLOPE_STEP, (j * LAWN_CELL) + b * SLOPE_STEP));
  const rise = (a: number, b: number, da: number, db: number) => {
    const at = (a: number, b: number) => level[(b + 1) * (N + 2) + a + 1];
    const d = (at(a + da, b + db) - at(a - da, b - db)) / (2 * SLOPE_STEP);
    return Number.isFinite(d) ? Math.max(-1.5, Math.min(1.5, d)) : 0;
  };
  const slopeAt = (x: number, y: number, da: number, db: number) => {
    const u = Math.min(N - 1.001, Math.max(0, (x - i * LAWN_CELL) / SLOPE_STEP)), v = Math.min(N - 1.001, Math.max(0, (y - j * LAWN_CELL) / SLOPE_STEP));
    const a = Math.floor(u), b = Math.floor(v), fu = u - a, fv = v - b;
    return (rise(a, b, da, db) * (1 - fu) + rise(a + 1, b, da, db) * fu) * (1 - fv) + (rise(a, b + 1, da, db) * (1 - fu) + rise(a + 1, b + 1, da, db) * fu) * fv;
  };
  // Visit a jittered lattice in an interleaved order. 461 and 1224 are
  // coprime, so every patch gets one candidate and distant tufts stay spread.
  const shift = Math.floor(total * rand());
  for (let n = 0; n < total; n++) {
    if (n && n % 24 === 0) yield;
    const slot = (shift + 461 * n) % total;
    const x = (i + (slot % columns + .08 + .84 * rand()) / columns) * LAWN_CELL;
    const y = (j + (Math.floor(slot / columns) + .08 + .84 * rand()) / rows) * LAWN_CELL;
    const turn = rand() * Math.PI, cos = Math.cos(turn), sin = Math.sin(turn);
    const wide = .181 + .143 * rand(), rank = (n + rand()) / total;
    let dx = cos * wide / 2, dy = sin * wide / 2;
    if (!ground.grass(x, y)) continue;
    // At paving, shorten the odd tuft that fits right up against the edge.
    // Sample the ends again after narrowing it, keeping the roots on grass.
    let verge = 1;
    if (!ground.grass(x + dx, y + dy) || !ground.grass(x - dx, y - dy)) {
      if (rand() > .47) continue;
      dx *= .45; dy *= .45;
      if (!ground.grass(x + dx, y + dy) || !ground.grass(x - dx, y - dy)) continue;
      verge = .54;
    } else {
      const margin = .17 + rand() * .23;
      if (!ground.grass(x - sin * margin, y + cos * margin) || !ground.grass(x + sin * margin, y - cos * margin)) {
        verge = .58 + .28 * rand();
      }
    }
    const a = ground.height(x - dx, y - dy), b = ground.height(x + dx, y + dy);
    if (!Number.isFinite(a + b) || Math.abs(a - b) > 1.58 * Math.hypot(dx, dy)) continue;
    const h = (a + b) / 2, v = at.length / 3;
    // A close-cut lawn with softer islands of longer growth. The length,
    // tint and tilt are correlated locally without repeating straight rows.
    const growth = patch(x, y, 4.65, 3), clump = patch(x, y, .83, 6);
    const short = rand() < .31;
    const tall = (.112 + .099 * growth ** 2 + .067 * clump ** 2) * (.84 + .32 * rand()) * verge * (short ? .72 : 1);
    const tone = .65 * rand() + .35 * clump;
    const lean = (rand() - .5) * (short ? .88 : .43) * tall, fan = (rand() - .5) * .417 * tall;
    const spread = (short ? 1.05 : .72) + rand() * .36, skew = (rand() - .5) * .49;
    const u0 = rand(), root = .061 + .118 * rand();
    const east = slopeAt(x, y, 1, 0), north = slopeAt(x, y, 0, 1);
    for (let k = 0; k < 4; k++) {
      const side = k === 1 || k === 2 ? 1 : -1, up = k > 1;
      const span = up ? side * spread + skew : side;
      const tip = up ? lean + side * fan : 0;
      const height = up ? tall * (1 + side * skew) : 0;
      at.push(x, h, -y);
      corner.push(span * dx - sin * tip, (side < 0 ? a : b) - h - .012 + height,
        -span * dy - cos * tip);
      uv.push(u0 + (side > 0 ? wide / .55 : 0), up ? 1 : root);
      blade.push(tone, rank, tall);
      lie.push(east, north);
    }
    index.push(v, v + 1, v + 2, v, v + 2, v + 3);
  }
  return { at, corner, uv, blade, lie, index };
}
