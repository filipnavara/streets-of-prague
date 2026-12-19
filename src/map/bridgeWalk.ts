// Beneath the southern abutment of Štefánikův most the bare-earth mesh picks up
// the road above. The DTM ZPS transport edges alongside the lower path are at
// 186.6–187.1 m Bpv, six metres below the bridge. The OSM stair ways and their
// surveyed landings identify the walking surface even on older map builds. The
// intermediate stair landings are cross-checked against IPR’s 2023 terrain raster.
import type { Bounds, Point2 } from './geo.ts';
import type { RawStreetEdge } from '../network.ts';
import { WATER, type Ramp } from '../terrain.ts';
import { stairInfluence, type StairFit } from './stairFit.ts';

const landings: Record<string, number> = {
  '1238413407': 187.0,
  '1548698464': 186.7, // west and east ends of the lower sidewalk
  '3426549812': 191.2,
  '354686149': 191.35,
  '3426549809': 191.7,
  '3426549808': 192.45,
  '3426549813': 187.15,
  '3426549811': 191.35,
  '3426549810': 192.38,
};
// OSM ways 31696002 and 48051057 both record a handrail. Keep one slim rail
// on the bridge side of each flight, clear of the walking line.
const railSide = new Map([['1238413407>3426549812', 1], ['3426549810>3426549811', 1], ['3426549811>3426549813', 1]]);

type Segment = {
  rail?: number;
  x: number;
  y: number;
  dx: number;
  dy: number;
  d2: number;
  z: number;
  dz: number;
  half: number;
};
export interface BridgeWalk {
  box: Bounds;
  segments: Segment[];
  charlesJoin?: { x: number; y: number; ux: number; uy: number; width: number; level: number; square?: boolean };
}
type Height = (x: number, y: number, side?: number | boolean) => number;

export function bridgeWalk(ways: RawStreetEdge[] | undefined): BridgeWalk | undefined {
  if (!ways) return;
  // The short pedestrian edge ends exactly at the western abutment of Karlův most
  // on both projections. Its direction points back along the physical deck.
  const stub = ways.find(e => e.u === '2455467935' && e.v === '5070400055' && e.bridge);
  if (stub?.level && stub.pts.length >= 2) {
    const [x, y] = stub.pts[stub.pts.length - 1], [ex, ey] = stub.pts[0];
    const length = Math.hypot(ex - x, ey - y);
    if (length > .01) return {
      box: [x - 19, y - 19, x + 19, y + 19], segments: [],
      charlesJoin: { x, y, ux: (ex - x) / length, uy: (ey - y) / length, width: stub.width, level: stub.level },
    };
  }
  // The mapped deck extends beyond the Old Town tower and under part of the
  // square. Its eastern tip lies at the intermediate vertex of this walkway.
  const square = ways.find(e => e.u === '295173688' && e.v === '5010098613');
  const bridge = ways.find(e => e.u === '1083674658' && e.v === '2596760291' && e.bridge);
  if (square && bridge?.level && square.pts.length >= 3) {
    const [x, y] = square.pts[1], [ex, ey] = square.pts[0];
    const length = Math.hypot(ex - x, ey - y);
    if (length > .01) return {
      box: [x - 34, y - 34, x + 34, y + 34], segments: [],
      charlesJoin: { x, y, ux: (ex - x) / length, uy: (ey - y) / length,
        width: square.width, level: bridge.level, square: true },
    };
  }
  if (!ways.some((e) => e.u === '1238413407' || e.v === '1238413407')) return;
  const box: Bounds = [Infinity, Infinity, -Infinity, -Infinity], segments: Segment[] = [];
  for (const e of ways) {
    const z = landings[e.u], end = landings[e.v];
    if (z === undefined || end === undefined || e.bridge || e.tunnel || e.level || e.pts.length < 2) continue;
    const pts = e.pts, half = Math.min(2, Math.max(1, e.width / 2));
    const lengths = pts.slice(1).map((p, i) => Math.hypot(p[0] - pts[i][0], p[1] - pts[i][1]));
    const total = lengths.reduce((sum, n) => sum + n, 0);
    let s = 0;
    for (let i = 1; i < pts.length; i++) {
      const [x, y] = pts[i - 1], [bx, by] = pts[i], d = lengths[i - 1];
      if (d < .001) continue;
      const pad = half + 1.4;
      box[0] = Math.min(box[0], x - pad, bx - pad);
      box[1] = Math.min(box[1], y - pad, by - pad);
      box[2] = Math.max(box[2], x + pad, bx + pad);
      box[3] = Math.max(box[3], y + pad, by + pad);
      segments.push({
        x,
        y,
        dx: bx - x,
        dy: by - y,
        d2: d * d,
        z: z + (end - z) * s / total,
        dz: (end - z) * d / total,
        half,
        rail: e.hw === 'steps' ? railSide.get(e.u + '>' + e.v) ?? -(railSide.get(e.v + '>' + e.u) ?? 0) : 0,
      });
      s += d;
    }
  }
  return segments.length ? { box, segments } : undefined;
}

// On the town side the surveyed DTM ZPS pavement edges rise from 192.39 m at
// station -11.6 to 192.75–192.78 m at -3.7. The bare-earth grid there also
// samples the lower riverside, and the deck raster contains a 2.6 m pit at zero.
// On the Old Town side ZPS pavement edges read 193.24 m three metres out
// from the deck and 192.19 m at twenty metres. The deck and the upper square
// must share a height wherever the pedestrian changes level.
function bankHeight(s: number, square?: boolean) {
  return square ? 193.43 + .061 * s : 192.94 + .046 * s;
}

export function charlesDeckRamp(fit: BridgeWalk | undefined, level: number, heightAt: (x: number, y: number) => number, ref: number): Ramp | undefined {
  const j = fit?.charlesJoin;
  if (!j || j.level !== level) return;
  const at = (s: number): Point2 => [j.x + s * j.ux, j.y + s * j.uy];
  const inside = at(j.square ? 22 : 16), deck = heightAt(...inside) + ref;
  if (!Number.isFinite(deck)) return;
  return { w: j.width + 0.6, pts: [[...at(-1.5), bankHeight(-1.5, j.square)],
    [...at(0), bankHeight(0, j.square)], [...inside, deck]] };
}

export function withBridgeWalk(base: Height, fit: BridgeWalk | undefined, ref: number, stairs?: StairFit[]): Height {
  if (!fit) return base;
  const [x0, y0, x1, y1] = fit.box;
  const j = fit.charlesJoin;
  if (j) return (x, y, side = false) => {
    const original = base(x, y, side);
    if (side === WATER || side === true || x < x0 || y < y0 || x > x1 || y > y1) return original;
    const dx = x - j.x, dy = y - j.y, s = dx * j.ux + dy * j.uy;
    // Keep the low shore under the bridge intact. Only the landing and a
    // short overlap beneath the end of the deck carry the upper pavement.
    const across = Math.abs(dx * j.uy - dy * j.ux);
    const outside = j.square ? (s + 27) / 5 : s + 13;
    const inside = j.square ? (16 - s) / 3 : 1.8 - s;
    const mix = Math.max(0, Math.min(1, outside, inside, j.width / 2 + 1 - across));
    return original + (bankHeight(s, j.square) - ref - original) * mix * mix * (3 - 2 * mix);
  };
  return (x, y, side = false) => {
    const h = base(x, y, side);
    if (side === WATER || side === true || x < x0 || x > x1 || y < y0 || y > y1) return h;
    let nearest = Infinity, target = h, width = 0;
    for (const s of fit.segments) {
      const dx = x - s.x, dy = y - s.y, t = Math.max(0, Math.min(1, (dx * s.dx + dy * s.dy) / s.d2));
      const d = (dx - t * s.dx) ** 2 + (dy - t * s.dy) ** 2;
      if (d < nearest) {
        nearest = d;
        target = s.z + t * s.dz - ref;
        width = s.half;
      }
    }
    const mix = Math.max(0, Math.min(1, (width + 1.4 - Math.sqrt(nearest)) / 1.4));
    return h + (target - h) * mix * mix * (3 - 2 * mix) * (1-stairInfluence(stairs,x,y));
  };
}
