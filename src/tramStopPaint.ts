// Tram stops without an island: the passengers step off into the cars' lane between the
// track and the kerb, so the lane at the stop is painted against driving into it (Vítězná,
// Újezd platform D): a solid line along the track, a white zigzag from it to just short of
// the kerb for the length of a tram behind the stop, and TRAM across the lane at each end,
// reading for the cars coming up to it, framed.
import { onPolygons, type Bounds, type Point2, type Polygons } from './map/geo.ts';
import { segDist } from './network.ts';

// Where a tram halts, on its track: `ang` the way it runs (radians, anticlockwise from east).
export interface TramHaltPoint { x: number; y: number; ang: number }

// The halts of the lines (lines.json: `stops` are [metres along `pts`, name, platform]),
// one for each stop and way the trams run there.
export function tramHalts(lines: { pts: Point2[]; stops: [number, string, string?][] }[]): TramHaltPoint[] {
  const out: TramHaltPoint[] = [];
  for (const { pts, stops } of lines) {
    if (pts.length < 2) continue;
    let i = 1, run = 0;
    for (const [s] of [...stops].sort((a, b) => a[0] - b[0])) {
      while (i < pts.length - 1 && run + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]) < s) {
        run += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]); i++;
      }
      const [ax, ay] = pts[i - 1], [bx, by] = pts[i], len = Math.hypot(bx - ax, by - ay) || 1;
      const f = Math.min(1, Math.max(0, (s - run) / len));
      const h = { x: ax + (bx - ax) * f, y: ay + (by - ay) * f, ang: Math.atan2(by - ay, bx - ax) };
      if (!out.some(o => Math.hypot(o.x - h.x, o.y - h.y) < 8 && Math.cos(o.ang - h.ang) > .5)) out.push(h);
    }
  }
  return out;
}

const LINE_AT = 1.5; // m from the track's middle: the line between the tram and the lane
const LINE = .15, ZIG = .2; // m: the line's and the zigzag's width
const KERB_GAP = -.05; // m: the zigzag's points and the frames' far side this far in from the kerb (out: up under its stone)
const LANE = [1.5, 6]; // m: the lane between the line and the kerb, at least and at most (cars use the rails beside a narrow one)
const ZONE = [20, 52]; // m: the zigzag's length behind the stop, at least and at most
const PEAK = 11; // m: about this far from one point of the zigzag to the next
const WORD = { h: 1.6, w: .48, gap: .14, stroke: .16 }; // m: TRAM's letters: length, width, the gaps, strokes
// m: the frame round TRAM, as wide as the zigzag's band and against its end: the letters'
// margin across and along, its line.
const FRAME = { across: .25, along: .3, w: .12 };
const BOX = WORD.h + 2 * FRAME.along; // m: the frame's length
const BEHIND = .8; // m: the first frame this far behind the halt
const PIECE = 1; // m: the lines in pieces this long, each painted by the tile its middle is in

// The letters as strokes, x across (0 to 1, the lane's left to right as the driver sees
// it) and y along (0 to 1, the way the cars go).
const LETTERS: Record<string, Point2[][]> = {
  T: [[[0, 1], [1, 1]], [[.5, 1], [.5, 0]]],
  R: [[[0, 0], [0, 1], [.78, 1], [1, .88], [1, .62], [.78, .5], [0, .5]], [[.5, .5], [1, 0]]],
  A: [[[0, 0], [.5, 1], [1, 0]], [[.24, .4], [.76, .4]]],
  M: [[[0, 0], [0, 1], [.5, .5], [1, 1], [1, 0]]],
};

// A stroke of width w from a to b as a quad, a little longer at each end to meet the next.
function stroke(a: Point2, b: Point2, w: number, ends = 0): Point2[][] {
  const dx = b[0] - a[0], dy = b[1] - a[1], l = Math.hypot(dx, dy) || 1, ux = dx / l, uy = dy / l, nx = -uy * w / 2, ny = ux * w / 2;
  const p: Point2 = [a[0] - ux * ends, a[1] - uy * ends], q: Point2 = [b[0] + ux * ends, b[1] + uy * ends];
  return [[[p[0] + nx, p[1] + ny], [q[0] + nx, q[1] + ny], [q[0] - nx, q[1] - ny], [p[0] - nx, p[1] - ny]]];
}

// A stop's lane: at the halt (x, y, the trams heading `ang`), `near` to `far` m out to the
// trams' right, from `from` to `to` m behind the halt. Cars keep out of it while a tram
// stands at the stop.
export interface TramStopLane extends TramHaltPoint { near: number; far: number; from: number; to: number }

export interface TramStopPaint { paint: Polygons; area: Polygons; lanes: TramStopLane[] }

// (`bays`: the parking along the kerbs, TSK's: a lane cars park in is no stop lane, Spálená's.)
export function tramStopPaint(halts: TramHaltPoint[], pavements: Polygons, roads: Polygons, trams: Point2[][], crossings: Point2[][] = [], box?: Bounds, bays: Polygons = []): TramStopPaint {
  const out: TramStopPaint = { paint: [], area: [], lanes: [] };
  if (!halts.length || !roads.length) return out;
  const reach = ZONE[1] + 10;
  const here = box ? halts.filter(h => h.x > box[0] - reach && h.y > box[1] - reach && h.x < box[2] + reach && h.y < box[3] + reach) : halts;
  if (!here.length) return out;
  // Only the streets round these stops.
  const span = ZONE[1] + 20;
  const sx0 = Math.min(...here.map(h => h.x)) - span, sy0 = Math.min(...here.map(h => h.y)) - span;
  const sx1 = Math.max(...here.map(h => h.x)) + span, sy1 = Math.max(...here.map(h => h.y)) + span;
  const nearby = (polys: Polygons) => polys.filter(([ring]) => {
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (const [x, y] of ring) { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); }
    return x1 > sx0 && y1 > sy0 && x0 < sx1 && y0 < sy1;
  });
  const onRoad = onPolygons(nearby(roads)), onPavement = onPolygons(nearby(pavements)), parked = onPolygons(nearby(bays));
  const free = (p: Point2) => onRoad(...p) && !onPavement(...p);
  const near = (p: Point2, r: number, lines: Point2[][]) => lines.some(l => l.some((a, i) => i + 1 < l.length && segDist(p[0], p[1], a, l[i + 1]) < r));
  const inBox = (p: Point2) => !box || (p[0] >= box[0] && p[1] >= box[1] && p[0] < box[2] && p[1] < box[3]);
  // Lines with a point within r of (x, y)'s neighbourhood: those to check for a stop.
  const around = (lines: Point2[][], x: number, y: number, r: number) => lines.filter(l => {
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (const [px, py] of l) { x0 = Math.min(x0, px); y0 = Math.min(y0, py); x1 = Math.max(x1, px); y1 = Math.max(y1, py); }
    return x > x0 - r && y > y0 - r && x < x1 + r && y < y1 + r;
  });
  for (const h of here) {
    const fx = Math.cos(h.ang), fy = Math.sin(h.ang), rx = fy, ry = -fx;
    const nearCrossings = around(crossings, h.x, h.y, span);
    // The other tracks (not the stop's own, which runs through the halt).
    const others = around(trams, h.x, h.y, span).filter(l => !near([h.x, h.y], .5, [l]));
    // s along the way the trams go (0 at the halt, behind it negative), d out to their right.
    const at = (s: number, d: number): Point2 => [h.x + fx * s + rx * d, h.y + fy * s + ry * d];
    // The kerb on the right: how far out from the track the lane ends (null where there's
    // no lane of carriageway in the street with the track: a bed of its own, an island).
    const kerb = (s: number) => {
      if (!free(at(s, 1.1))) return null;
      let d = 1.1;
      while (d < LINE_AT + LANE[1] + .25 && free(at(s, d + .5))) d += .5;
      if (free(at(s, d + .25))) d += .25;
      for (let k = 0; k < 4 && free(at(s, d + .05)); k++) d += .05;
      const mid = at(s, (d + LINE_AT) / 2);
      return d - LINE_AT >= LANE[0] && d - LINE_AT <= LANE[1] && !near(mid, 1.6, others) && !parked(...mid) && !parked(...at(s, d - .8)) ? d : null;
    };
    if (kerb(-BEHIND - BOX / 2) == null) continue;
    // Back from the stop for as long as the lane runs on (to a junction, a crossing).
    const start = BEHIND + BOX;
    let end = start, edge = Infinity;
    for (let s = start; s <= start + ZONE[1]; s += 2) {
      const d = kerb(-s);
      if (d == null || near(at(-s, (d + LINE_AT) / 2), 2, nearCrossings)) break;
      edge = Math.min(edge, d); end = s;
    }
    const zone = end - start;
    if (zone < ZONE[0]) continue;
    const apex = edge - KERB_GAP;
    const lines: Point2[][] = [[at(-BEHIND, LINE_AT), at(-(end + BOX), LINE_AT)]];
    const peaks = Math.max(2, Math.round(zone / PEAK)), step = zone / peaks;
    const zig: Point2[] = [];
    for (let k = 0; k <= peaks * 2; k++) zig.push(at(-(start + k * step / 2), k % 2 ? apex : LINE_AT));
    lines.push(zig);
    // In pieces, each in the tile its middle is in.
    const keep = (poly: Point2[][]) => {
      const ring = poly[0];
      const c: Point2 = [ring.reduce((a, p) => a + p[0], 0) / ring.length, ring.reduce((a, p) => a + p[1], 0) / ring.length];
      if (inBox(c)) out.paint.push(poly);
    };
    const pieces = (line: Point2[], w: number, ends: number) => {
      for (let i = 1; i < line.length; i++) {
        const a = line[i - 1], b = line[i], l = Math.hypot(b[0] - a[0], b[1] - a[1]), parts = Math.max(1, Math.ceil(l / PIECE));
        for (let j = 0; j < parts; j++) {
          const p: Point2 = [a[0] + (b[0] - a[0]) * j / parts, a[1] + (b[1] - a[1]) * j / parts];
          const q: Point2 = [a[0] + (b[0] - a[0]) * (j + 1) / parts, a[1] + (b[1] - a[1]) * (j + 1) / parts];
          keep(stroke(p, q, w, ends));
        }
      }
    };
    lines.forEach((line, n) => pieces(line, n ? ZIG : LINE, n ? ZIG / 2 : 0));
    // TRAM at each end in its frame: the zigzag's band from the line to its points, the
    // frame against the zigzag's end, the letters as wide as there's room for.
    const room = apex - LINE_AT - 2 * FRAME.across, natural = 4 * WORD.w + 3 * WORD.gap, scale = Math.min(1, room / natural);
    for (const f0 of [-start, -(end + BOX)]) {
      // f0: the frame's end nearer the cars coming up; s0 the letters' foot.
      const s0 = f0 + FRAME.along, f1 = f0 + BOX;
      const left = LINE_AT + FRAME.across + (room - natural * scale) / 2;
      pieces([at(f0, LINE_AT), at(f0, apex), at(f1, apex), at(f1, LINE_AT), at(f0, LINE_AT)], FRAME.w, FRAME.w / 2);
      [...'TRAM'].forEach((ch, k) => {
        const x0 = left + k * (WORD.w + WORD.gap) * scale;
        for (const line of LETTERS[ch]) for (let i = 1; i < line.length; i++) {
          const p = line[i - 1], q = line[i];
          keep(stroke(at(s0 + p[1] * WORD.h, x0 + p[0] * WORD.w * scale), at(s0 + q[1] * WORD.h, x0 + q[0] * WORD.w * scale), WORD.stroke * scale, WORD.stroke * scale / 2));
        }
      });
    }
    // The lane through the stop, for other paint to keep out of.
    out.area.push([[at(-(BEHIND - .5), LINE_AT - .3), at(-(end + BOX + .5), LINE_AT - .3), at(-(end + BOX + .5), edge), at(-(BEHIND - .5), edge)]]);
    out.lanes.push({ x: h.x, y: h.y, ang: h.ang, near: LINE_AT, far: edge, from: BEHIND, to: end + BOX });
  }
  return out;
}
