import { throughStairOpening, type StairPortal } from './map/stairPortal.ts';
import { tunnelClearance } from './map/tunnelInterior.ts';
// The tops of the steps in the ground (quay walls, retaining walls: terrain.ts): where
// a step is high enough to fall off, its edge stops cars and people like a wall, and
// has a parapet along it. Open where a street, a path or stairs really crosses the
// step, and where the step is low (the top of a ramp). Runs in the tile workers.
import { wallPanels } from './map/wallPanels.ts';
import { onPolygons, PARTIAL_WALL } from './map/geo.ts';
import type { Bounds, Point2, Polygons, WallBand, WallCells } from './map/geo.ts';
import { WATER } from './terrain.ts';
import type { Portal, TerrainFit } from './terrain-banks.ts';
import type { Terrace } from './terrain.ts';

export const EDGE_DROP = 0.8; // m: a lower step is one you drive or walk down
export const BOUNDARY_PROBE = .001; // m to each side of a surveyed outline
const PIECE = 1; // m: an edge is judged piece by piece
const PARAPET_WATER = 2.5; // m above the water: a lower quay has no parapet (the water stops you)
const SQUARE = 0.35; // sine of the angle to the edge: a way running along it doesn't cross it
const PARAPET_H = 0.9, PARAPET_W = 0.4; // m
const CELL = 8;

type HeightAt = (x: number, y: number, side?: number | boolean) => number;
// A way that may cross a step: its centre line and half its width.
export interface Crosser { landing?: import('./map/pathBridges.ts').Landing; pts: Point2[]; half: number; hw?: string }
// A piece of a step's top edge: from a to b, (nx, ny) towards the higher ground, whose
// heights at the two ends are ha and hb, `drop` m above the lower (`wet`: the water). `parapet`: one stands on it. `first`, `last`:
// the edge starts or stops here (a gap, the step's end).
export interface StepEdge { a: Point2; b: Point2; nx: number; ny: number; ha: number; hb: number; drop: number; wet: boolean; parapet: boolean; railing?: boolean; measured?: boolean; first: boolean; last: boolean }

// Which side of the steps a point is on (its label), and the steps' outlines: the water
// as the terrain has it (else the map's) and the terraces, with the label of each in
// `owners`. null with no steps.
// Two terraces side by side (a wall's foot and its top) share the edge between them: it
// counts in the outline of the higher label only (`boundary`), or its wall and parapet were
// drawn twice, one over the other, and flickered.
export function stepSides(steps: Terrace[] | null | undefined, mapWater: Polygons) {
  const water = steps?.find((t) => t.label === WATER)?.polys ?? mapWater;
  const terraces = (steps ?? []).filter((t) => t.label !== WATER);
  if (!steps || !(water.length || terraces.length)) return null;
  // (The flat terraces, the last of a street before its bridge, lie over the water too.)
  const wet = onPolygons(water), on = terraces.map((t) => onPolygons(t.polys));
  const priority = terraces.find(t => t.priorityCuts);
  const crest = priority && onPolygons(priority.polys.slice(0, priority.priorityCuts));
  const kept = terraces.flatMap(t => t.quayCrests ?? []);
  const retained = kept.length ? onPolygons(kept) : undefined;
  const at = (x: number, y: number) => {
    // A replacement is measured and constrained entirely to dry land.
    // A short existing flat approach may end midway across that crest.
    if (priority && crest?.(x, y)) return priority.label;
    for (let k = 0; k < on.length; k++) if (terraces[k].h !== undefined && on[k](x, y)) return terraces[k].label;
    if (wet(x, y)) return WATER;
    for (let k = 0; k < on.length; k++) if (terraces[k].h === undefined && on[k](x, y)) return terraces[k].label;
    return 0;
  };
  const outlines = [...water, ...terraces.flatMap(t => t.polys)];
  const owners = [...water.map(() => WATER), ...terraces.flatMap((t) => t.polys.map(() => t.label))];
  const measured = priority && new Set(priority.polys.slice(0, priority.priorityCuts));
  // Suppress a duplicate only if the other outline can actually
  // supply the wall. Where the polygons overlap, the second edge
  // is hidden inside the first terrace and sees no change of side.
  const boundary = (outline: number, x: number, y: number, nx: number, ny: number) => {
    const own = owners[outline];
    const left = at(x + nx * BOUNDARY_PROBE, y + ny * BOUNDARY_PROBE), right = at(x - nx * BOUNDARY_PROBE, y - ny * BOUNDARY_PROBE);
    if (left === right) return;
    // Both the original high terrace and its foot can share a crest
    // with the replacement. Neither needs a second face (or a second
    // collision strip). A label alone cannot identify the replacement
    // since all bank outlines in a tile share the same label.
    if (crest && !measured?.has(outlines[outline]) &&
        crest(x + nx * BOUNDARY_PROBE, y + ny * BOUNDARY_PROBE) !==
        crest(x - nx * BOUNDARY_PROBE, y - ny * BOUNDARY_PROBE)) return;
    if ((left === own || right === own) && Math.max(left, right) !== own) {
      const other = terraces.findIndex(t => t.label === Math.max(left, right));
      const d = left === own ? BOUNDARY_PROBE : -BOUNDARY_PROBE;
      if (other < 0 || !on[other](x + nx * d, y + ny * d)) return;
    }
    return { left, right };
  };
  return { boundary, at, outlines, owners, measured, retained, guards: priority?.guards, abutments: priority?.abutments };
}

// The rail sits just inboard of the edge. A transverse handrail
// returning up the stairs does not replace a length of parapet.
export function followsGuard(lines: Point2[][], x: number, y: number, nx: number, ny: number) {
  for (const line of lines) for (let i = 1; i < line.length; i++) {
    const [a, b] = line[i - 1], dx = line[i][0] - a, dy = line[i][1] - b;
    const r = dx * dx + dy * dy;
    if (!r || (nx * dx + ny * dy) ** 2 > .16 * r) continue;
    const t = Math.max(0, Math.min(1, ((x-a)*dx + (y-b)*dy) / r));
    if ((x-a-t*dx) ** 2 + (y-b-t*dy) ** 2 < .18 ** 2) return true;
  }
  return false;
}

// m of a way before it goes on into a tunnel that crosses no step (see tiles.ts, crossers).
export const INTO_TUNNEL = 4;
export const RAIL_GAP = 2.2; // m either side of a railway track crossing a step or a deck's side: no parapet there

// A way's line without its last `cut` m at each end that lies on one of `ends` (a
// tunnel's ends): the pieces left, none if nothing is.
export function shortenInto(pts: Point2[], ends: Point2[], cut: number): Point2[][] {
  const on = (p: Point2) => ends.some((q) => Math.hypot(p[0] - q[0], p[1] - q[1]) < 0.5);
  let line = pts;
  const trim = (l: Point2[]) => {
    // (From the line's start.)
    let left = cut;
    for (let i = 0; i < l.length - 1; i++) {
      const [ax, ay] = l[i], [bx, by] = l[i + 1], d = Math.hypot(bx - ax, by - ay);
      if (d >= left) {
        const u = d ? left / d : 0;
        return [[ax + (bx - ax) * u, ay + (by - ay) * u] as Point2, ...l.slice(i + 1)];
      }
      left -= d;
    }
    return [];
  };
  if (on(line[0])) line = trim(line);
  if (line.length > 1 && on(line[line.length - 1])) line = trim([...line].reverse()).reverse();
  return line.length > 1 ? [line] : [];
}

// Surveyed cuts are clipped to 0.1 mm. At a shallow crossing both
// endpoints of the last real panel can lie within the 5 cm allowance
// used for older map outlines. Keep that panel and its barrier together.
export function tileCut(a: Point2, b: Point2, [x0, y0, x1, y1]: Bounds, measured = false) {
  const gap = measured ? BOUNDARY_PROBE : .05;
  return (Math.abs(a[0] - x0) < gap && Math.abs(b[0] - x0) < gap) ||
    (Math.abs(a[0] - x1) < gap && Math.abs(b[0] - x1) < gap) ||
    (Math.abs(a[1] - y0) < gap && Math.abs(b[1] - y0) < gap) ||
    (Math.abs(a[1] - y1) < gap && Math.abs(b[1] - y1) < gap);
}

// A retaining edge crosses the headwall diagonally where a cutting opens
// onto a tram track or road. Don't drape its guard down into the bore.
// The flat crest over the opening and the guards along the cutting stay.
function acrossBore(cap: NonNullable<TerrainFit['tunnelCaps']>[number], nx: number, ny: number,
  p: Point2, h: number) {
  if (!cap.floor) return false;
  const {start, end, half, floor} = cap;
  const dx = end[0] - start[0], dy = end[1] - start[1], length = Math.hypot(dx,dy);
  if (length < .1) return false;
  const x = p[0] - start[0], y = p[1] - start[1], d = (x*dx + y*dy)/length;
  const across = Math.abs(x*dy - y*dx)/length;
  if (d < -(cap.tram ? 4 : 3) || d > length || across > half) return false;
  // The mapped terrace can turn along the wedge between converging
  // lanes. A return inside their shared opening has no supporting wall.
  if (Math.abs(nx*dx + ny*dy) < SQUARE*length && !(cap.merged && across < half-.5)) return false;
  const above = h - (floor[0] + (floor[1]-floor[0]) * d/length);
  return above >= -.3 && above < tunnelClearance(half*2, .5);
}

// The edges to stop at in a tile. `height`: the terrain with its sides (heightSampler);
// `box`: the tile, whose border the clipped outlines run along; `ways`: what may cross;
// `crossed`: told of each crossing and the way's direction there (for the checks).
export function stepEdges(steps: Terrace[] | null | undefined, mapWater: Polygons, height: HeightAt, box: Bounds, ways: Crosser[],
  crossed: ((way: Crosser, x: number, y: number, drop: number, dx: number, dy: number) => void) | null = null,
  stairs?: StairPortal[], caps?: TerrainFit['tunnelCaps']): StepEdge[] {
  const sides = stepSides(steps, mapWater);
  if (!sides) return [];
  const found: StepEdge[] = [];
  const openings = ways.flatMap(w => w.landing ? [w.landing] : []);
  for (const [o, rings] of sides.outlines.entries()) {
    const measured = sides.measured?.has(rings);
    // The survey already follows the coping down to the end of the
    // wing. An added parapet here would poke up through the embankment.
    const abutment = sides.abutments?.includes(rings);
    // At a surveyed cutting, the half-metre safety band can extend
    // all the way across the footway between two retaining walls.
    const narrow = steps?.some(t => t.surveyedCut && t.label === sides.owners[o]);
    for (const ring of rings) {
      for (let i = 0; i < ring.length; i++) {
        const a = ring[i], b = ring[(i + 1) % ring.length], dx = b[0] - a[0], dy = b[1] - a[1], len = Math.hypot(dx, dy);
        if (len < 1e-6 || tileCut(a, b, box, measured)) continue;
        // The sides on the left of a → b and on its right, as the walls are drawn (ground.ts).
        const nx = -dy / len, ny = dx / len;
        const n = Math.max(1, Math.ceil(len / PIECE));
        for (let k = 0; k < n; k++) {
          const p: Point2 = [a[0] + dx * (k / n), a[1] + dy * (k / n)], r: Point2 = [a[0] + dx * ((k + 1) / n), a[1] + dy * ((k + 1) / n)];
          // A second outline can cross the panel or run centimetres
          // beside it. Read the immediate neighbours of this piece.
          const mx = (p[0] + r[0]) / 2, my = (p[1] + r[1]) / 2;
          const face = sides.boundary(o, mx, my, nx, ny);
          if (!face) continue;
          const { left, right } = face;
          const pl = height(p[0], p[1], left), pr = height(p[0], p[1], right), rl = height(r[0], r[1], left), rr = height(r[0], r[1], right);
          const drop = (pl + rl - pr - rr) / 2; // the left above the right
          if (!(Math.abs(drop) >= EDGE_DROP)) continue;
          // (A bank lower than the water is no wall, see stepWalls.)
          if (left === WATER ? drop > 0 : right === WATER && drop < 0) continue;
          const up = drop > 0 ? 1 : -1, wet = (drop > 0 ? right : left) === WATER;
          // A flat landing can be flush down its middle with a drop only
          // at the corners. Open its transverse pieces across the deck width,
          // including for collision. Keep the longitudinal guard on each side.
          let railing = !!(measured && sides.guards && followsGuard(sides.guards, mx, my, nx, ny)), open = false;
          for (const l of openings) {
            if (l.pad !== sides.owners[o] && !wet) continue;
            const x = (p[0] + r[0])/2 - l.x, y = (p[1] + r[1])/2 - l.y;
            const along = x*l.dx + y*l.dy, across = Math.abs(x*l.dy - y*l.dx);
            if (along < -l.outside-.5 || along > 3 || across > l.half+1.5) continue;
            const transverse = Math.abs(nx*l.dx + ny*l.dy) >= .55;
            // A quay can cross the first metres of a path deck. Only
            // open the land-facing edge directly over that deck, never
            // the bank before it or the far side of the same stream.
            if (wet) {
              if (along >= 0 && along <= l.inside && across < l.half && up*(nx*l.dx+ny*l.dy) < -.55 &&
                Math.abs(Math.max(pl,pr)-l.z)<.6 && Math.abs(Math.max(rl,rr)-l.z)<.6) open = true;
              continue;
            }
            if (transverse && across < l.half+.5 && (along >= 0 || l.approach)) open = true;
            if (!transverse || along >= 0 || l.approach) railing = true;
          }
          // A staggered wall can drop from the garden to the foot of a
          // stair in one segment. Its parapet would hang across the door.
          // Keep the guard and collision on the high, level wall above.
          if (!wet && stairs?.some(s => throughStairOpening(s, ...p, Math.max(pl, pr)) ||
            throughStairOpening(s, ...r, Math.max(rl, rr)))) continue;
          if (!wet && caps?.some(c => acrossBore(c, nx, ny, p, Math.max(pl, pr)) ||
            acrossBore(c, nx, ny, r, Math.max(rl, rr)))) continue;
          if (open) continue;
          const surveyed = measured || (!wet && (narrow || sides.retained?.(mx, my)));
          found.push({ a: p, b: r, nx: nx * up, ny: ny * up, ha: Math.max(pl, pr), hb: Math.max(rl, rr),
            drop: Math.abs(drop), wet, parapet: !abutment && (!wet || Math.abs(drop) >= PARAPET_WATER),
            ...(railing ? { railing } : {}), ...(surveyed ? { measured: true } : {}), first: false, last: false });
        }
      }
    }
  }
  if (!found.length) return found;
  // Where a way crosses an edge, the edge is open over the way's width.
  const cells = new Map<number, number[]>(), key = (cx: number, cy: number) => (cx + 32768) * 65536 + cy + 32768;
  found.forEach((e, k) => {
    const c = key(Math.floor((e.a[0] + e.b[0]) / 2 / CELL), Math.floor((e.a[1] + e.b[1]) / 2 / CELL));
    const cell = cells.get(c);
    if (cell) cell.push(k); else cells.set(c, [k]);
  });
  const gaps: [number, number, number][] = [];
  for (const w of ways) {
    if (w.landing) continue;
    for (let i = 0; i < w.pts.length - 1; i++) {
      const [cx, cy] = w.pts[i], [ex, ey] = w.pts[i + 1], wx = ex - cx, wy = ey - cy, wl = Math.hypot(wx, wy);
      if (wl < 1e-6) continue;
      for (let gx = Math.floor((Math.min(cx, ex) - PIECE) / CELL); gx <= Math.floor((Math.max(cx, ex) + PIECE) / CELL); gx++) {
        for (let gy = Math.floor((Math.min(cy, ey) - PIECE) / CELL); gy <= Math.floor((Math.max(cy, ey) + PIECE) / CELL); gy++) {
          for (const k of cells.get(key(gx, gy)) ?? []) {
            const e = found[k], px = e.b[0] - e.a[0], py = e.b[1] - e.a[1], pl = Math.hypot(px, py);
            const den = wx * py - wy * px;
            if (Math.abs(den) < SQUARE * wl * pl) continue;
            const t = ((e.a[0] - cx) * py - (e.a[1] - cy) * px) / den, u = ((e.a[0] - cx) * wy - (e.a[1] - cy) * wx) / den;
            if (t < 0 || t > 1 || u < 0 || u > 1) continue;
            gaps.push([cx + wx * t, cy + wy * t, w.half]);
            crossed?.(w, cx + wx * t, cy + wy * t, e.drop, wx / wl, wy / wl);
          }
        }
      }
    }
  }
  const kept = found.filter((e) => {
    const mx = (e.a[0] + e.b[0]) / 2, my = (e.a[1] + e.b[1]) / 2;
    return !gaps.some(([x, y, half]) => Math.hypot(x - mx, y - my) < half + PIECE / 2);
  });
  for (let k = 0; k < kept.length; k++) {
    const e = kept[k], before = kept[k - 1], after = kept[k + 1];
    e.first = !before || Math.hypot(before.b[0] - e.a[0], before.b[1] - e.a[1]) > 0.01;
    e.last = !after || Math.hypot(after.a[0] - e.b[0], after.a[1] - e.b[1]) > 0.01;
    // On a surveyed tunnel crest the path can skirt the very end of
    // the parapet. Test its actual band instead of closing a whole cell.
    // Keep the conservative stamp on the flanks and at exposed drops.
    if (caps?.length && (e.first || e.last) && e.parapet && !e.wet && !e.railing &&
        caps.some(c => {
          if (!c.crest || !c.floor) return false;
          const dx = c.end[0] - c.start[0], dy = c.end[1] - c.start[1];
          const length = Math.hypot(dx, dy);
          const x = (e.a[0] + e.b[0]) / 2 - c.start[0], y = (e.a[1] + e.b[1]) / 2 - c.start[1];
          const d = (x*dx + y*dy) / length;
          return d >= 0 && d <= c.crest.length && Math.abs(x*dy - y*dx) < c.half*length &&
            Math.min(e.ha, e.hb) > Math.max(...c.floor) + tunnelClearance(2*c.half, .5);
        })) e.measured = true;
  }
  return kept;
}

export function hasCopingBand(e: StepEdge) {
  return !e.railing && (e.measured || (!e.wet && e.parapet));
}

function copingBand(e: StepEdge) {
  const dx = e.b[0] - e.a[0], dy = e.b[1] - e.a[1], length = Math.hypot(dx, dy);
  if (!length) return;
  return { x: e.a[0] + e.nx * PARAPET_W / 2, y: e.a[1] + e.ny * PARAPET_W / 2,
    dx: dx/length, dy: dy/length, length, half: PARAPET_W / 2 + .03, walkOnly: !e.measured };
}

export function stampBand(band: WallBand, cells: Uint8Array, w: number, h: number,
  px: (x: number, y: number) => [number, number], wallCells: WallCells) {
  const { x, y, half, length } = band;
  const dx = band.dx*length, dy = band.dy*length;
  const [u,v] = px(x,y), [a,b] = px(x+dx,y+dy);
  const sx = a-u, sy = b-v, len2 = sx*sx + sy*sy;
  const r = Math.hypot(half, .03) * Math.sqrt(len2) / length + Math.SQRT1_2;
  for (let j = Math.max(0, Math.floor(Math.min(v,b)-r)); j < h && j <= Math.max(v,b)+r; j++)
    for (let i = Math.max(0, Math.floor(Math.min(u,a)-r)); i < w && i <= Math.max(u,a)+r; i++) {
      const key = j*w + i;
      if (cells[key] === 255) continue;
      const p = i+.5-u, q = j+.5-v;
      const t = Math.max(0, Math.min(1, (p*sx + q*sy) / len2));
      if ((p-t*sx)**2 + (q-t*sy)**2 > r*r) continue;
      const list = wallCells.get(key);
      if (list) list.push(band);
      else wallCells.set(key, [band]);
      cells[key] = PARTIAL_WALL;
    }
}

// The edges in a collision grid (`cells`, rows from the north, `res` cells per metre,
// `px`: a point's column and row): solid from the wall's face to half a metre back
// from the edge, so a car stops with its wheels on the ground.
export function stampEdges(edges: StepEdge[], cells: Uint8Array, w: number, h: number, px: (x: number, y: number) => [number, number],
  wallCells?: WallCells) {
  for (const e of edges) {
    if (e.measured) {
      if (wallCells && !e.railing) {
        // The coping sits on the high side. A whole half-metre cell on
        // the low side can block the path round a corner. Index a band
        // extending from the face to the back of the coping, with a
        // small overlap at joints. The walker adds its own clearance.
        const band = copingBand(e);
        if (!band) continue;
        stampBand(band, cells, w, h, px, wallCells);
        continue;
      }
      // On a surveyed pavement, stamping every cell touched by a half
      // metre buffer can block a walker a full metre inland. Test the
      // centres instead. Half a cell diagonal still covers every cell
      // crossed by the face, including a corner of a diagonal wall.
      const [x, y] = px(...e.a), [u, v] = px(...e.b), dx = u - x, dy = v - y;
      const length2 = dx * dx + dy * dy;
      const scale = Math.sqrt(length2) / Math.hypot(e.b[0] - e.a[0], e.b[1] - e.a[1]);
      const r = Math.max(Math.SQRT1_2, PARAPET_W * scale);
      for (let j = Math.max(0, Math.floor(Math.min(y, v) - r)); j < h && j <= Math.max(y, v) + r; j++) {
        for (let i = Math.max(0, Math.floor(Math.min(x, u) - r)); i < w && i <= Math.max(x, u) + r; i++) {
          const a = i + .5 - x, b = j + .5 - y;
          // A rail has no band of stone behind it. Mark every cell
          // actually intersected by the segment, including a diagonal
          // through the corner. The walker adds its own clearance.
          if (e.railing) {
            if (i <= Math.max(x, u) && i + 1 >= Math.min(x, u) &&
                j <= Math.max(y, v) && j + 1 >= Math.min(y, v) &&
                Math.abs(a*dy-b*dx) <= .5*(Math.abs(dx)+Math.abs(dy))) cells[j * w + i] = 255;
            continue;
          }
          const t = Math.max(0, Math.min(1, (a * dx + b * dy) / length2));
          if ((a - t * dx) ** 2 + (b - t * dy) ** 2 <= r * r) cells[j * w + i] = 255;
        }
      }
      continue;
    }
    // Keep the full safety buffer for wheels and flood fill. On dry
    // paths a walker can use the space beside the actual coping.
    const band = wallCells && hasCopingBand(e) ? copingBand(e) : undefined;
    const len = Math.hypot(e.b[0] - e.a[0], e.b[1] - e.a[1]), n = Math.max(1, Math.ceil(len / 0.25));
    for (let s = 0; s <= n; s++) {
      const x = e.a[0] + (e.b[0] - e.a[0]) * s / n, y = e.a[1] + (e.b[1] - e.a[1]) * s / n;
      for (let d = -0.25; d <= 0.5; d += 0.25) {
        const [u, v] = px(x + e.nx * d, y + e.ny * d), i = Math.floor(u), j = Math.floor(v);
        if (i < 0 || j < 0 || i >= w || j >= h) continue;
        const key = j * w + i;
        if (!band || !wallCells || cells[key] === 255) cells[key] = 255;
        else {
          const list = wallCells.get(key);
          if (!list) wallCells.set(key, [band]);
          else if (list.at(-1) !== band) list.push(band);
          cells[key] = PARTIAL_WALL;
        }
      }
    }
  }
}

// A bridge's deck over a step too low for anyone to stand on the step under it: the step's
// edge has no parapet there. Under the railway's deck at Vysočany the top of its
// abutment ran across the tracks under the deck's end, and its parapet stood 0.6 m up
// through the deck, across them. (Under a deck high enough to stand beneath, the parapet
// stays: a retaining wall under a viaduct.) `decks`: each bridge level's outline and its
// height.
export const DECK_ROOM = 2.5; // m between a step's top and a deck over it to stand there
export function underDecks(edges: StepEdge[], decks: { on: (x: number, y: number) => boolean; at: (x: number, y: number) => number }[]) {
  if (!decks.length) return edges;
  for (const e of edges) {
    if (!e.parapet) continue;
    const mx = (e.a[0] + e.b[0]) / 2, my = (e.a[1] + e.b[1]) / 2, top = Math.max(e.ha, e.hb);
    // (Not a deck below the step's top: one in a cutting runs under the ground there.)
    if (decks.some((d) => { const h = d.at(mx, my); return d.on(mx, my) && h > top - 0.3 && h - top < DECK_ROOM; })) e.parapet = false;
  }
  return edges;
}

// The parapets as the walls are drawn (wallArrays in map/buildings.ts): the outer face
// flush with the step's wall.
export function parapetArrays(edges: StepEdge[], terrain?: (x: number, y: number) => number) {
  const { quad, finish } = wallPanels();
  let station = 0;
  for (const e of edges) {
    if (!e.parapet || e.railing) continue;
    const ox = e.nx * PARAPET_W, oy = e.ny * PARAPET_W, sink = 0.1;
    if (e.first) station = 0;
    const start = station;
    station += Math.hypot(e.b[0] - e.a[0], e.b[1] - e.a[1]);
    // Trace with high ground on the left. Otherwise double-sided lighting
    // flips all three normals, making sunlit coping appear dark.
    const flip = (e.b[0] - e.a[0]) * oy < (e.b[1] - e.a[1]) * ox;
    const A = flip ? e.b : e.a, B = flip ? e.a : e.b;
    const Ai = [A[0] + ox, A[1] + oy], Bi = [B[0] + ox, B[1] + oy];
    const ha = flip ? e.hb : e.ha, hb = flip ? e.ha : e.hb;
    const a0 = ha - sink, a1 = ha + PARAPET_H, b0 = hb - sink, b1 = hb + PARAPET_H;
    // A fitted bank may already descend beneath the inner face of
    // the coping. Follow it down without moving the top or outer face.
    const foot = (p: number[], base: number) => {
      if (!terrain) return base;
      const z = terrain(p[0], p[1]);
      return Number.isFinite(z) ? Math.min(base, z-sink) : base;
    };
    const ai = foot(Ai,a0), bi = foot(Bi,b0);
    const u = flip ? station : start, v = flip ? start : station;
    quad([...A, a0], [...B, b0], [...B, b1], [...A, a1], [-e.nx, -e.ny, 0], u, v);
    quad([...Bi, bi], [...Ai, ai], [...Ai, a1], [...Bi, b1], [e.nx, e.ny, 0], v, u);
    quad([...A, a1], [...B, b1], [...Bi, b1], [...Ai, a1], [0, 0, 1], u, v, true);
    if (flip ? e.last : e.first) quad([...Ai, ai], [...A, a0], [...A, a1], [...Ai, a1], [-e.ny, e.nx, 0], u - PARAPET_W, u);
    if (flip ? e.first : e.last) quad([...B, b0], [...Bi, bi], [...Bi, b1], [...B, b1], [e.ny, -e.nx, 0], v, v + PARAPET_W);
  }
  return finish();
}

// A survey often traces both edges of the coping on top of a retaining
// wall as ordinary garden walls. Draping those across a step makes long
// diagonal fins. Both a parapet and a measured guard rail already
// protect the edge. Omit the duplicate from geometry and collision.
export function separateWalls<T extends { kind: string; h?: number; pts: Point2[] }>(
  walls: T[], edges: StepEdge[], portals: Portal[] = [], caps: TerrainFit['tunnelCaps'] = [],
) {
  if (!walls.length || (!edges.length && !portals.length && !caps.length)) return walls;
  const cells = new Map<number, StepEdge[]>();
  const key = (i: number, j: number) => i * 65536 + j;
  const cell = (x: number) => Math.floor(x / CELL);
  for (const e of edges) {
    if (e.wet || !e.parapet || e.drop < 1.5) continue;
    const px = (e.a[0] + e.b[0]) / 2, py = (e.a[1] + e.b[1]) / 2;
    for (let i = cell(px - 2); i <= cell(px + 2); i++) for (let j = cell(py - 2); j <= cell(py + 2); j++) {
      const k = key(i, j);
      if (!cells.has(k)) cells.set(k, []);
      cells.get(k)!.push(e);
    }
  }
  if (!cells.size && !portals.length && !caps.length) return walls;
  // A fitted tunnel can have a narrower mouth than the inferred portals.
  // The mapped coping sits on the headwall, sometimes a little in front
  // of the survey terrace. Keep the two returns parallel to the lanes.
  const mouths = caps.flatMap(({start: [x,y], end, half}) => {
    const length = Math.hypot(end[0]-x, end[1]-y);
    return length < .1 ? [] : [{x, y, half, dx: (end[0]-x)/length, dy: (end[1]-y)/length}];
  });
  // A survey line across a broad portal is the coping above the road.
  // Leave the opening to the terrace wall and the tunnel level beneath it.
  const covered = (x: number, y: number, dx: number, dy: number) => portals.some(p =>
    Math.abs(dx * p.dx + dy * p.dy) < .25 && Math.abs((x - p.x) * p.dy - (y - p.y) * p.dx) <= p.half + 2 &&
    Math.abs((x - p.x) * p.dx + (y - p.y) * p.dy - p.depth / 2) <= p.depth / 2 + 1.5) ||
    mouths.some(p => Math.abs(dx*p.dx + dy*p.dy) < .25 &&
      Math.abs((x-p.x)*p.dy - (y-p.y)*p.dx) <= p.half + .5 &&
      Math.abs((x-p.x)*p.dx + (y-p.y)*p.dy) <= 2) ||
    cells.get(key(cell(x), cell(y)))?.some(e =>
      Math.abs(dx * e.nx + dy * e.ny) < .25 && (x - (e.a[0] + e.b[0]) / 2) ** 2 + (y - (e.a[1] + e.b[1]) / 2) ** 2 < 1.25 ** 2);
  return walls.flatMap(w => {
    if (w.kind !== 'wall' || !w.h || w.h > 2.5) return [w];
    const out: T[] = [];
    let line: Point2[] = [];
    const flush = () => { if (line.length) out.push({ ...w, pts: line }); line = []; };
    for (let i = 1; i < w.pts.length; i++) {
      const a = w.pts[i - 1], b = w.pts[i], dx = b[0] - a[0], dy = b[1] - a[1];
      const len = Math.hypot(dx, dy), n = Math.ceil(len);
      const at = (u: number): Point2 => [a[0] + u * dx, a[1] + u * dy];
      let start = 0;
      for (let j = 0; j < n; j++) {
        const [x, y] = at((j + .5) / n);
        if (!covered(x, y, dx / len, dy / len)) continue;
        if (j > start) { if (!line.length) line.push(at(start / n)); line.push(at(j / n)); }
        flush();
        start = j + 1;
      }
      if (start < n) { if (!line.length) line.push(at(start / n)); line.push(b); }
    }
    flush();
    return out;
  });
}
