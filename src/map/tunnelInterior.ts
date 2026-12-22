// Downward-facing soffits and inward-facing wall lining for the street camera.
// Use the actual floor mesh and the terrain over its centre. A shallow cutting
// or a portal approach remains open to daylight.
import type { Bounds, Point2, Polygons } from './geo.ts';
import type { GroundLayer } from '../surface.ts';

type Geometry = GroundLayer['geometry'];
type Height = (x: number, y: number) => number;
interface Frame {
  x: number;
  y: number;
  dx: number;
  dy: number;
  length: number;
  before: number;
  after: number;
}
interface Slice {
  x: number;
  y: number;
  floor: number;
  ceiling: number;
  along: number;
  across: number;
  nx: number;
  ny: number;
  inside: number;
  mouth?: boolean;
}
interface Buffers {
  position: number[];
  normal: number[];
  index: number[];
  uv: number[];
}

function frames(lines: Point2[][], box?: Bounds) {
  const onEdge = ([x, y]: Point2) =>
    box && Math.min(Math.abs(x - box[0]), Math.abs(x - box[2]), Math.abs(y - box[1]), Math.abs(y - box[3])) < .1;
  const continuation = box ? Math.hypot(box[2] - box[0], box[3] - box[1]) : 0;
  const all: Frame[] = [];
  for (const pts of lines) {
    let before = 0;
    const length = pts.slice(1).reduce((n, b, i) => n + Math.hypot(b[0] - pts[i][0], b[1] - pts[i][1]), 0);
    for (let i = 1; i < pts.length; i++) {
      const a = pts[i - 1], b = pts[i], d = Math.hypot(b[0] - a[0], b[1] - a[1]);
      if (d < .02) continue;
      all.push({
        x: a[0],
        y: a[1],
        dx: (b[0] - a[0]) / d,
        dy: (b[1] - a[1]) / d,
        length: d,
        before: onEdge(pts[0]) ? continuation : before,
        after: onEdge(pts[pts.length - 1]) ? continuation : length - before - d,
      });
      before += d;
    }
  }
  return all;
}
function clip(points: Slice[], ground: Height, minCover: number) {
  const out: Slice[] = [];
  for (let i = 0; i < points.length; i++) {
    const a = points[i], b = points[(i + 1) % points.length];
    if (a.inside >= 0) out.push(a);
    if ((a.inside >= 0) === (b.inside >= 0)) continue;
    const t = a.inside / (a.inside - b.inside);
    const lerp = (key: 'x' | 'y' | 'floor' | 'along' | 'across') => a[key] + (b[key] - a[key]) * t;
    // The cut can have less cover than the first panel inside a sloping
    // bore. Sample it directly. At a vertical mouth the sample can fall
    // outside, at road height. Never pull the ceiling down across the exit.
    const covered = a.inside >= 0 ? a : b, floor = lerp('floor');
    // On a continuous ramp the cut itself has enough cover. Cap both
    // lining meshes there. At a cliff the cut can already be in open air.
    const x = lerp('x'), y = lerp('y'), cover = ground(x, y) - floor;
    // At a fitted headwall the interpolated terrain can be halfway
    // up the vertical face. Follow the measured opening at the cut.
    const clearance = covered.ceiling - covered.floor;
    out.push({
      x, y, floor,
      ceiling: floor + (!covered.mouth && cover >= minCover - .001 ? Math.min(clearance, cover - .5) : clearance),
      along: lerp('along'),
      across: lerp('across'),
      nx: covered.nx, ny: covered.ny,
      inside: 0,
    });
  }
  return out;
}
const MIDDLE = 1; // m from a tunnel's way within which a wall across it is its way out
export const tunnelClearance = (width: number, across: number) =>
  Math.min(4.95, 3.3 + width * .105) - .14 * (2 * across - 1) ** 2;

// A surveyed roof extends to the headwall. Draped triangles can project
// slightly in front of it. Enclose the same strip we clear for the opening.
export const PORTAL_REVEAL = 1.6;
export const DECK_REVEAL = 3;
export const PORTAL_RIM = .55; // Leave room for the ceiling and the ground depth offset.

// At a tunnel exit a side of the covered road can be above ground.
// The finish is lit from inside the bore. Enclose it in an outward-facing
// concrete shell with a solid return around the mouth, following the same
// grade through any changes of level or tile inside the cut.
type Panel = (a: number[], b: number[], c: number[], d: number[], normal: number[]) => void;
export function portalFrame(
  cap: { start: Point2; end: Point2; half: number; deck?: number; crest?: number[]; floor?: [number, number] },
  box: Bounds, panel: Panel, dark: Panel, roofClearance?: number, underDeck = false,
) {
  const { start: [x, y], end, half, floor } = cap;
  if (!floor || x < box[0] || x >= box[2] || y < box[1] || y >= box[3]) return;
  const length = Math.hypot(end[0] - x, end[1] - y);
  if (length < .1) return;
  const dx = (end[0] - x) / length, dy = (end[1] - y) / length;
  // Where a separate deck crosses the mouth, the earth is cut farther
  // back. The lip must precede that cut, including its invisible depth pass.
  const reach = cap.deck ? 0 : underDeck ? DECK_REVEAL + .05 : roofClearance === undefined ? .35 : PORTAL_REVEAL + .05;
  const point = (t: number, side: number, h: number) => {
    const d = t * (length + reach) - reach;
    return [x + d * dx + side * dy, floor[0] + d * (floor[1] - floor[0]) / length + h, -y - d * dy + side * dx];
  };
  // Leave the road-facing concrete behind the finish. From high angles
  // the lining is hidden and the backs of the outside panels write only
  // depth, so both faces of the shell have to meet at the mouth.
  const inner = half - .025, outer = half + .2;
  const ceiling = tunnelClearance(half * 2, .5) + .13;
  const top = Math.max(ceiling + .45, Math.min(ceiling + 2.2, roofClearance ?? 0));
  const grade = (floor[1] - floor[0]) / length;
  const up = [-grade * dx, 1, grade * dy].map(c => c / Math.hypot(1, grade));
  const face = [-dx, 0, dy];
  for (const sign of [-1, 1]) {
    const b = sign * outer, a = sign * inner;
    panel(point(0, b, -.3), point(1, b, -.3), point(1, b, top), point(0, b, top), [sign * dy, 0, sign * dx]);
    panel(point(0, a, -.3), point(1, a, -.3), point(1, a, ceiling), point(0, a, ceiling), [-sign * dy, 0, -sign * dx]);
    panel(point(0, b, -.3), point(0, a, -.3), point(0, a, ceiling), point(0, b, ceiling), face);
  }
  panel(point(0, -outer, ceiling), point(0, outer, ceiling), point(0, outer, top), point(0, -outer, top), face);
  panel(point(0, -inner, ceiling), point(0, inner, ceiling), point(1, inner, ceiling), point(1, -inner, ceiling), up.map(c => -c));
  panel(point(0, -outer, top), point(0, outer, top), point(1, outer, top), point(1, -outer, top), up);
  // A steep bank behind a high entrance has a separate crest. Close
  // its front, sides and back against the roof, with metre-wide returns
  // set back from the mouth. The floor grid still serves the link below.
  const crest = cap.crest;
  if (crest?.length && crest.length <= length) {
    const rim = (d: number, side: number, h: number) => point((d+reach)/(length+reach), side, h);
    let z = top;
    for (let d = 0; d < crest.length; d++) {
      const next = Math.max(z, crest[d]);
      if (next > z) panel(rim(d, -outer, z), rim(d, outer, z), rim(d, outer, next), rim(d, -outer, next), face);
      if (next > top) {
        for (const sign of [-1, 1]) {
          const side = sign * outer;
          panel(rim(d, side, top), rim(d, side, next), rim(d+1, side, next), rim(d+1, side, top), [sign*dy, 0, sign*dx]);
        }
        panel(rim(d, -outer, next), rim(d, outer, next), rim(d+1, outer, next), rim(d+1, -outer, next), up);
      }
      z = next;
    }
    const last = crest.length;
    if (z > top) panel(rim(last, -outer, top), rim(last, outer, top), rim(last, outer, z), rim(last, -outer, z), [dx, 0, -dy]);
  }
  // From above, the coarse ground hides the tunnel floor even when
  // looking in through its open end. Continue the shadow into the bore.
  // These faces disappear with the coarse depth in the street camera.
  dark(point(0, -inner, -.04), point(0, inner, -.04), point(1, inner, -.04), point(1, -inner, -.04), up);
  dark(point(1, -inner, -.04), point(1, inner, -.04), point(1, inner, ceiling), point(1, -inner, ceiling), face);
}
// Semmering's railway portals spring from upright jambs. Keep the
// existing profile in broad galleries and pinch points. A normal single
// bore is 5 m wide, a pair sharing a floor roughly 9–10 m.
export const RAIL_SPRING = 3.2;
export function railClearance(width: number, across: number) {
  if (width < 4 || width > 12) return tunnelClearance(width, across);
  const x = 2 * across - 1;
  return RAIL_SPRING + Math.min(5.1, width / 2) * Math.sqrt(Math.max(0, 1 - x * x));
}
const buffers = (): Buffers => ({ position: [], normal: [], index: [], uv: [] });
const result = (g: Buffers): Geometry => ({
  position: Float32Array.from(g.position),
  normal: Float32Array.from(g.normal),
  index: Uint32Array.from(g.index),
  uv: Float32Array.from(g.uv),
});

export function tunnelInterior(
  polys: Polygons,
  floorMesh: Geometry,
  lines: Point2[][],
  box: Bounds,
  ground: Height,
  floorAt: Height,
  // Where another tunnel level runs at this one's height: no wall there (ground.ts).
  shared?: (x: number, y: number) => boolean,
  railway: Point2[][] = [],
  pedestrian = false,
  caps?: { start: Point2; end: Point2; half: number; tram?: boolean; backing?: boolean; merged?: boolean; floor?: [number, number] }[],
) {
  const roof = buffers(), walls = buffers(), axes = frames(lines, box);
  const tracks = new Set(frames(railway, box));
  axes.push(...tracks);
  // Older maps can have a tunnel floor but no named network level for its paint.
  const fallback = frames(polys.flatMap((poly) => poly.map((r) => [...r, r[0]]))).sort((a, b) => b.length - a.length)[0];
  if (!fallback) return { roof: result(roof), walls: result(walls) };
  function nearest(x: number, y: number) {
    let guide = fallback, best = Infinity;
    for (const a of axes) {
      const t = Math.max(0, Math.min(a.length, (x - a.x) * a.dx + (y - a.y) * a.dy));
      const d = (x - a.x - t * a.dx) ** 2 + (y - a.y - t * a.dy) ** 2;
      if (d < best) {
        best = d;
        guide = a;
      }
    }
    return guide;
  }
  // A shallow foot subway can have 2.2 m headroom below a 50 cm slab.
  const minCover = pedestrian ? 2.7 : axes.length ? 2.9 : 3.18;
  function slice(x: number, y: number) {
    const a = nearest(x, y), ux = a.dx, uy = a.dy, nx = -uy, ny = ux;
    // Intersect the cross section with the actual tunnel polygon. OSM's road
    // line can lie several metres to one side of the floor in the survey.
    const cuts: number[] = [];
    for (const poly of polys) {
      for (const ring of poly) {
        for (let i = 0; i < ring.length; i++) {
          const p = ring[i], q = ring[(i + 1) % ring.length];
          const u = (p[0] - x) * ux + (p[1] - y) * uy, v = (q[0] - x) * ux + (q[1] - y) * uy;
          if ((u > 0) === (v > 0)) continue;
          const t = u / (u - v);
          cuts.push((p[0] + (q[0] - p[0]) * t - x) * nx + (p[1] + (q[1] - p[1]) * t - y) * ny);
        }
      }
    }
    cuts.sort((p, q) => p - q);
    let offset = 0, across = .5, width = 7, matched = false;
    for (let i = 1; i < cuts.length; i += 2) {
      const lo = cuts[i - 1], hi = cuts[i];
      if (lo <= .08 && hi >= -.08 && hi - lo > .05) {
        matched = true;
        width = hi - lo;
        offset = (lo + hi) / 2;
        across = Math.max(0, Math.min(1, -lo / (hi - lo)));
        break;
      }
    }
    const along = (x - a.x) * ux + (y - a.y) * uy;
    const center = (a.x - x) * nx + (a.y - y) * ny;
    // Adjacent passages may share a level. The guide must run through
    // this section, except where the tile boundary cuts away its axis.
    const seam = Math.min(x - box[0], y - box[1], box[2] - x, box[3] - y) < .1;
    const onTrack = matched && Math.abs(center - offset) <= width / 2 + .08;
    const rail = tracks.has(a) && (onTrack || ((!matched || seam) && Math.abs(center) <= 3.5))
      && along >= -.1 && along <= a.length + .1;
    if (rail) {
      // A section along a tile clip or exactly at a portal can miss
      // one or both walls. Recover the 2.5 m shoulder of each parallel
      // axis from the same track widths used by rail_tunnels.py.
      let lo = Infinity, hi = -Infinity;
      for (const f of tracks) {
        const dot = ux*f.dx + uy*f.dy;
        if (Math.abs(dot)<.97) continue;
        const t = ((x-f.x)*ux+(y-f.y)*uy)/dot;
        if (t<-.1 || t>f.length+.1) continue;
        const side = (f.x+t*f.dx-x)*nx + (f.y+t*f.dy-y)*ny;
        if (Math.abs(side-center)>5.05) continue;
        lo = Math.min(lo,side-2.5);
        hi = Math.max(hi,side+2.5);
      }
      if (hi > lo && (width < hi - lo - .1 || !matched || (seam && width < hi - lo))) {
        width = hi-lo;
        offset = (hi+lo)/2;
        across = Math.max(0,Math.min(1,-lo/width));
      }
    }
    const cx = x + offset * nx, cy = y + offset * ny, h = floorAt(x, y), depth = ground(cx, cy) - floorAt(cx, cy);
    const covered = axes.length ? Math.min(a.before + along, a.after + a.length - along) : Infinity;
    // A fitted roof covers the whole bore, including the outer edge
    // where the terrain sampler can return the foot of the headwall.
    // Use one cross section for the wall tops and ceiling at that edge.
    for (const {start, end, half, tram} of caps ?? []) {
      const dx = end[0]-start[0], dy = end[1]-start[1], length = Math.hypot(dx,dy);
      const d = ((x-start[0])*dx + (y-start[1])*dy)/length;
      const side = ((x-start[0])*dy - (y-start[1])*dx)/length;
      // Fitted rail joints lie three metres out in the open cutting.
      // Keep the entire apron outside the ceiling, including its corners.
      if (d < (tram ? -4 : -2) || d > length+3 || Math.abs(side) > half+.75) continue;
      const ceiling = h + tunnelClearance(half*2, .5 + side/(2*half));
      return { x, y, floor: h, ceiling, along: along + a.x*ux + a.y*uy, across,
        nx: 0, ny: 0, inside: d+.02, mouth: true };
    }
    const clearance = axes.length ? (rail ? railClearance : tunnelClearance)(width, across) :
      Math.max(2.65, Math.min(5.05, depth - .52)) - .14 * (2 * across - 1) ** 2;
    // A mapped centreline can extend into an open ramp. Keep both the crown
    // and its outer panels under the actual surface above this part of the bore.
    const cover = Math.min(depth, ground(x, y) - h);
    return {
      x,
      y,
      floor: h,
      ceiling: h + Math.min(clearance, cover - .5),
      along: along + a.x * ux + a.y * uy,
      across,
      nx: rail ? nx : 0, ny: rail ? ny : 0,
      inside: Math.min(covered, cover - minCover),
    };
  }
  const pos = floorMesh.position, ids = floorMesh.index, samples: Slice[] = [];
  for (let i = 0; i < pos.length; i += 3) samples.push(slice(pos[i], -pos[i + 2]));
  const vertices = new Map<Slice, number>();
  const vertex = (p: Slice) => {
    const known = vertices.get(p);
    if (known !== undefined) return known;
    const id = roof.position.length / 3;
    vertices.set(p, id);
    roof.position.push(p.x, p.ceiling, -p.y);
    roof.normal.push(0, -1, 0);
    roof.uv.push(p.along / 6.4, p.across);
    return id;
  };
  const emit = (a: Slice, b: Slice, c: Slice) => {
    const cut = clip([a, b, c], ground, minCover);
    // Ground triangles face up. The ceiling faces the people underneath it.
    for (let j = 1; j < cut.length - 1; j++) roof.index.push(vertex(cut[0]), vertex(cut[j + 1]), vertex(cut[j]));
  };
  // A floor triangle may span the whole bore. Split long transverse
  // edges before lifting the ceiling, with tighter spacing at the spring.
  // Cache shared midpoints so adjacent panels meet along the same curve.
  const halves = new Map<number, number>();
  const panels = (i: number, j: number, k: number, depth = 0) => {
    const a = samples[i], b = samples[j], c = samples[k];
    if (tracks.size && depth < 8) {
      const length = (p: Slice, q: Slice) => {
        const dx = p.x - q.x, dy = p.y - q.y;
        const d = Math.max(Math.abs(dx*p.nx + dy*p.ny), Math.abs(dx*q.nx + dy*q.ny));
        // Adjacent tracks can run in opposite directions, reversing
        // their UVs. Measure the physical chord, independent of direction.
        const edge = Math.max(Math.abs(p.across-.5), Math.abs(q.across-.5));
        return d / (edge > .39 ? 1.15 : 1.6);
      };
      const ab = length(a,b), bc = length(b,c), ca = length(c,a);
      if (Math.max(ab,bc,ca) > 1) {
        if (bc>ab && bc>=ca) [i,j,k] = [j,k,i];
        else if (ca>ab) [i,j,k] = [k,i,j];
        const key = Math.min(i,j)*0x100000000+Math.max(i,j);
        let m = halves.get(key);
        if (m === undefined) {
          const p = samples[i], q = samples[j];
          m = samples.push(slice((p.x+q.x)/2,(p.y+q.y)/2))-1;
          halves.set(key,m);
        }
        panels(i,m,k,depth+1);
        panels(m,j,k,depth+1);
        return;
      }
    }
    emit(a,b,c);
  };
  for (let i = 0; i < ids.length; i += 3) panels(ids[i], ids[i+1], ids[i+2]);
  for (const poly of polys) {
    for (const ring of poly) {
      for (let i = 0; i < ring.length; i++) {
        const a = ring[i], b = ring[(i + 1) % ring.length], len = Math.hypot(b[0] - a[0], b[1] - a[1]);
        if (len < .05) continue;
        const mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2, guide = nearest(mx, my);
        if (
          Math.min(Math.abs(mx - box[0]), Math.abs(mx - box[2]), Math.abs(my - box[1]), Math.abs(my - box[3])) < .02
        ) continue;
        const dx = (b[0] - a[0]) / len, dy = (b[1] - a[1]) / len;
        // Tile clipping can leave only the outer half of the portal
        // edge here. Test the surveyed opening even if its centreline
        // lives in the neighbouring tile.
        if (caps?.some(({start, end, half, merged}) => {
          const u = end[0] - start[0], v = end[1] - start[1], length = Math.hypot(u, v);
          const x = mx - start[0], y = my - start[1];
          if (length < .1 || Math.abs(x*u + y*v) >= 3*length) return false;
          // A pair of clipped floor polygons can leave short longitudinal
          // returns between lanes. Keep the two outside walls of the bore.
          const across = Math.abs(x*v - y*u) / length;
          return across < half && (Math.abs(dx*u + dy*v) < .42*length || (merged && across < half-.5));
        })) continue;
        // No end wall across the way out: a wall across the passage's middle line. Not the
        // sides of a notch in the floor's outline where a side gallery joins (Žižkovský
        // tunel), which lie off to the side: leaving them out showed the outer wall behind
        // as posts in the passage. (Measured from the way's ends instead, the wall across
        // the mouth was drawn where OSM's way runs on past it, as a curtain in the mouth.)
        const off = (p: Point2) => (p[0] - guide.x) * -guide.dy + (p[1] - guide.y) * guide.dx;
        const centre = off(a) * off(b) <= 0 || Math.min(Math.abs(off(a)), Math.abs(off(b))) < MIDDLE;
        if (Math.abs(dx * guide.dx + dy * guide.dy) < .42 && centre) continue;
        const n = Math.ceil(len / 2), s = slice(mx, my), side = s.across < .5 ? 1 : -1;
        const nx = -guide.dy * side, ny = guide.dx * side;
        let first = slice(a[0], a[1]);
        for (let j = 1; j <= n; j++) {
          const next = slice(a[0] + (b[0] - a[0]) * j / n, a[1] + (b[1] - a[1]) * j / n);
          const ends = clip([first, next], ground, minCover);
          if (ends.length >= 2 && !shared?.((first.x + next.x) / 2, (first.y + next.y) / 2)) {
            // Clipping a two-point segment can produce the same intersection twice.
            const l = ends[0], r = ends.find((q) => Math.hypot(q.x - l.x, q.y - l.y) > .015);
            if (r) {
              const base = walls.position.length / 3;
              for (const [p, top] of [[l, false], [r, false], [r, true], [l, true]] as const) {
                // Extend the footway lining through the floor. A positive
                // offset exposes daylight at a sloping entrance.
                const h = top ? p.ceiling + .025 : p.floor + (pedestrian ? -.05 : .01);
                walls.position.push(p.x + .025 * nx, h, -p.y - .025 * ny);
                walls.normal.push(nx, 0, -ny);
                walls.uv.push(p.along / 4.8, Math.max(0, (h - p.floor) / 5.15));
              }
              walls.index.push(base, base + 1, base + 2, base, base + 2, base + 3);
            }
          }
          first = next;
        }
      }
    }
  }
  // Adjacent road bores can share a single floor polygon. Its perimeter
  // has no inner wall, and the clipped roof can stop at the adjacent
  // headwall. Back the opening with a continuous lining on the cap axis.
  for (const {start, end, half, floor, backing} of caps ?? []) {
    if (backing === false) continue;
    // Every intersected tile cuts its own terrain. Emit the seamless
    // backing only once in the tile containing the mouth.
    if (start[0] < box[0] || start[0] >= box[2] || start[1] < box[1] || start[1] >= box[3]) continue;
    const length = Math.hypot(end[0] - start[0], end[1] - start[1]);
    if (length < .1) continue;
    const dx = (end[0] - start[0]) / length, dy = (end[1] - start[1]) / length;
    const count = Math.ceil(length / 2);
    const top = tunnelClearance(half * 2, .5) + .08;
    // Keep the finish just inside the concrete retaining panels.
    const inset = half - .08;
    for (let i = 0; i <= count; i++) {
      const d = length * i / count, x = start[0] + d * dx, y = start[1] + d * dy;
      const h = floor ? floor[0]+(floor[1]-floor[0])*i/count : floorAt(x, y);
      const a = walls.position.length / 3, b = roof.position.length / 3;
      for (const side of [-1, 1]) {
        const u = x + side * inset * dy, v = y - side * inset * dx;
        for (const z of [-.15, top + .04]) {
          walls.position.push(u, h + z, -v);
          walls.normal.push(-side * dy, 0, -side * dx);
          walls.uv.push(d / 4.8, (z + .15) / 5.15);
        }
        roof.position.push(u, h + top, -v);
        roof.normal.push(0, -1, 0);
        roof.uv.push(d / 6.4, (side + 1) / 2);
      }
      if (!i) continue;
      walls.index.push(a-4,a,a+1, a-4,a+1,a-3, a-2,a-1,a+3, a-2,a+3,a+2);
      roof.index.push(b-2,b,b+1, b-2,b+1,b-1);
    }
  }
  return { roof: result(roof), walls: result(walls) };
}
