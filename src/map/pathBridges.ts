import { onPolygons, type Bounds, type Point2, type Polygons } from './geo.ts';
import type { Ramp, Terrace } from '../terrain.ts';
import type { Crosser } from '../stepEdges.ts';
import { stairInfluence, type StairFit } from './stairFit.ts';

// The full OSM way, even where it crosses a tile border. Only terminal
// nodes can be landings. An internal join high over another path is not one.
export interface PathBridge {
  id: number; hw: string; pts: Point2[]; ends: number[]; level: number;
  surveyedEnds?: [point: number, elevation: number][];
}
// This footbridge lands on the adult hospital terrace (IPR 91822, face 152).
// The ground sampler at that end measures the parking spaces one floor below.
export function motolFootbridge(paths: PathBridge[] | undefined, level: number): Ramp | undefined {
  const path = paths?.find(p => p.level === level && p.id === 107440106);
  if (!path || path.pts.length !== 2) return;
  const [a, b] = path.pts;
  const [bank, door] = a[1] > b[1] ? [a, b] : [b, a];
  const dx = (door[0] - bank[0]) * .04, dy = (door[1] - bank[1]) * .04;
  return { w: 4, pts: [[bank[0] - dx, bank[1] - dy, 307.73], [...bank, 307.73],
    [...door, 308.76], [door[0] + dx, door[1] + dy, 308.76]] };
}

export interface Landing {
  x: number; y: number; dx: number; dy: number; half: number; level: number;
  z: number; inside: number; outside: number; length: number; approach: boolean; pad?: number; surveyed?: boolean;
}
type Height = (x: number, y: number, side?: number | boolean) => number;
interface Deck { level: number; polys: Polygons; height: Height }

export function pathLandings(paths: PathBridge[], decks: Deck[], terraces: Terrace[], ground: Height,
  box: Bounds, ref: number): Landing[] {
  const out: Landing[] = [];
  const pads = terraces.filter(t => t.h !== undefined).map(t => ({ ...t, on: onPolygons(t.polys) }));
  for (const deck of decks) {
    const on = onPolygons(deck.polys);
    for (const path of paths) {
      if (path.level !== deck.level || path.hw === 'steps') continue;
      for (const i of path.ends) {
        const [x, y] = path.pts[i], [u, v] = path.pts[i ? i - 1 : 1], len = Math.hypot(u - x, v - y);
        if (len < .2 || x < box[0] || y < box[1] || x >= box[2] || y >= box[3]) continue;
        const dx = (u - x) / len, dy = (v - y) / len;
        const at = (s: number, d = 0): Point2 => [x + dx * s - dy * d, y + dy * s + dx * d];
        const inside = Math.min(1.5, len / 2);
        if (!on(...at(inside)) || on(...at(-1))) continue;
        const z = deck.height(...at(.05)) + ref;
        if (!Number.isFinite(z)) continue;
        // The bare scan and the exposed deck can both be flat while
        // the lattice already slopes down into the underpass.
        const surveyed = path.surveyedEnds?.some(([k, h]) => k === i && Math.abs(h - z) < .4);
        const pad = pads.find(p => p.on(...at(-.1)) && Math.abs(p.h! - z) < .75);
        // Measure the usable width perpendicular to this path, not the
        // width of its landing, which can include a flight of stairs.
        const side = (sign: number) => {
          let d = .1;
          while (d < 4 && on(...at(inside, d * sign))) d += .1;
          return d - .05;
        };
        const left = side(1), right = side(-1), half = Math.min(left, right);
        // On a shared bridge the path can have a carriageway to one side.
        // Use the nearer edge only, and require an identified landing there.
        if (half < .6 || half > 3.6 || (!pad && !surveyed && Math.max(left, right) > 3.95)) continue;
        let outside = 0;
        if (pad) while (outside < 12 && pad.on(...at(-outside - .1))) outside += .25;
        const length = outside + (surveyed ? 4 : 3);
        const [ax, ay] = at(-length);
        const beyond = ground(ax, ay) + ref;
        const within = ax > box[0] + half && ax < box[2] - half && ay > box[1] + half && ay < box[3] - half;
        // Don't pull a lower street up to a bridge, or cut a way through a
        // real drop. Only grade the short join if the bank meets the deck.
        const samples = [0, .5, 1, 1.5, 2, 2.5, 3].map(d => ground(...at(-outside - d)) + ref - z);
        const grade = within && Number.isFinite(beyond) && Math.abs(beyond - z) <= .6 &&
          samples.every(h => Math.abs(h) < (surveyed ? 2.7 : 1.4)) &&
          !paths.some(w => w.hw === 'steps' && w.pts.some(([a, b]) => Math.hypot(a - x, b - y) < 4)) &&
          !terraces.some(t => t.h === undefined && t.label !== 1 && onPolygons(t.polys)(...at(-1)));
        const needsGrade = Math.abs(ground(...at(-.1)) + ref - z) > .08 ||
          samples.some((h, i) => i > 0 && Math.abs(h - samples[i - 1]) > .2);
        if (!pad && (!grade || (!surveyed && Math.abs(ground(x, y) + ref - z) > .85))) continue;
        // The pad's outer edge can still be a cliff, for example beside
        // stairs. Keep that edge closed unless there is a landing beyond it.
        const approach = grade || samples.slice(1, 4).every(h => Math.abs(h) < .75);
        out.push({ x, y, dx, dy, half, level: deck.level, z: z - ref, inside, outside, approach,
          length: grade && needsGrade ? length : 0, pad: pad?.label, surveyed });
      }
    }
  }
  return out;
}

export function landingCrossers(landings: Landing[]): Crosser[] {
  return landings.map(l => ({
    pts: [[l.x - l.dx * l.outside, l.y - l.dy * l.outside], [l.x + l.dx * 3, l.y + l.dy * 3]],
    hw: 'bridge', half: l.half, landing: l
  }));
}

// Both the tile workers and the surface used for movement need the same
// grade. Only change the outside of the deck. Keep the low ground under it.
export function withLandings(base: Height, landings: Landing[] | undefined, stairs?: StairFit[]): Height {
  const fits = landings?.filter(l => l.length);
  if (!fits?.length) return base;
  return (x, y, side = false) => {
    const original = base(x, y, side);
    if (side === true || side === 1) return original;
    for (const l of fits) {
      const px = x - l.x, py = y - l.y, d = -(px * l.dx + py * l.dy);
      if (d < 0 || d > l.length || (side && side !== l.pad)) continue;
      const across = Math.abs(px * l.dy - py * l.dx);
      if (across > l.half + .5 || Math.abs(original - l.z) > (l.surveyed ? 2.8 : 1.6)) continue;
      const mix = Math.min(1, (l.length - d) / 3, (l.half + .5 - across) * 2);
      // The rectangular approach may run across the first few treads
      // of a neighbouring flight. Keep the stone and walking floor
      // together, easing the approach back in across the shoulder.
      return original + (l.z - original) * mix * mix * (3 - 2 * mix) * (1 - stairInfluence(stairs, x, y));
    }
    return original;
  };
}

// Some tram stations map the canopy (building=roof) over a landing with
// no minimum height. A walking route that continues under it is open.
export function landingCanopy(rings: Polygons[number], paths: PathBridge[], walks: { pts: Point2[]; bridge?: boolean; tunnel?: boolean }[]) {
  const under = onPolygons([rings]);
  for (const path of paths) for (const i of path.ends) {
    const p = path.pts[i];
    for (const walk of walks) {
      if (walk.bridge || walk.tunnel || walk.pts.length < 2) continue;
      for (const k of [0, walk.pts.length - 1]) {
        const [x, y] = walk.pts[k], [u, v] = walk.pts[k ? k - 1 : 1];
        if (Math.hypot(x - p[0], y - p[1]) > .3) continue;
        const len = Math.hypot(u - x, v - y);
        if (len >= 2 && under(x + (u - x) / len, y + (v - y) / len) && under(x + 2 * (u - x) / len, y + 2 * (v - y) / len)) return p;
      }
    }
  }
}
