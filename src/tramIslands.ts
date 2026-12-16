// Tram stop islands: the raised platform between the tracks and the cars' lane. Where the
// cars come up to one, Prague marks its nose with a red-and-white keep-right board (Z 4a)
// on the island, and often paints a tapered hatched wedge (V 13a) on the asphalt in front
// of it, from the line along the tracks out to the island's kerb (Újezd, platform B).
//
// An island is a surveyed pavement long and narrow enough, with tram tracks along one
// side and carriageway free of tracks along the other. The cars pass it on their right
// side of it and run the same way as the trams beside it, so the end they come up to is
// the one where the carriageway is on the island's right.
import { onPolygons, type Bounds, type Point2, type Polygons } from './map/geo.ts';
import { segDist } from './network.ts';

export interface IslandNose {
  x: number; y: number; // the board's foot, on the island just in from its nose
  ang: number; // the way the cars run past it (radians, anticlockwise from east)
  hatch: Polygons; // the wedge's lines and bars as paint
  area: Polygons; // the wedge itself, for other paint to keep out of
}

const LONG = [12, 140], WIDE = [1.2, 5]; // m: an island's length and width
const SLIM = 5; // length at least this many times the width
const TRAM_OUT = 1.3, TRAM_NEAR = 1.6; // m: a track's middle this near a point this far out
const ROAD_OUT = 1.5, ROAD_CLEAR = 2.6; // m: carriageway this far out, no track this near it
const TAPER = [4, 15]; // m: the hatched wedge's length, at least and at most
const LANE = 3; // m: room for the cars between the wedge and the kerb (or as much as beside the island)
// m: the wedge's edge lines, its bars (across them; they run at 45°, the kerb side's end
// nearer the island) and their spacing along the street.
const LINE = .15, BAR = .4, BAR_STEP = 1.1;
const BAR_ROOM = .3; // m: no bars where the wedge is narrower than this, only its lines
const BOARD_IN = .5; // m: the board this far in from the nose
const EDGE = 1; // m: an end this near the tile's edge may be where the tile cut the island

export function tramIslandNoses(pavements: Polygons, roads: Polygons, trams: Point2[][], crossings: Point2[][] = [], box?: Bounds): IslandNose[] {
  if (!pavements.length || !roads.length || !trams.length) return [];
  const onRoad = onPolygons(roads), onPavement = onPolygons(pavements);
  // (Each line's bounding box first: most tracks and crossings are nowhere near.)
  const boxed = (lines: Point2[][]) => lines.map(l => ({ l, b: l.reduce((b, [x, y]) => [Math.min(b[0], x), Math.min(b[1], y), Math.max(b[2], x), Math.max(b[3], y)], [Infinity, Infinity, -Infinity, -Infinity]) }));
  const tramBoxes = boxed(trams), crossingBoxes = boxed(crossings);
  const near = (x: number, y: number, r: number, lines: typeof tramBoxes) => lines.some(({ l, b }) => x > b[0] - r && y > b[1] - r && x < b[2] + r && y < b[3] + r &&
    l.some((p, i) => i + 1 < l.length && segDist(x, y, p, l[i + 1]) < r));
  const out: IslandNose[] = [];
  for (const rings of pavements) {
    const ring = rings[0];
    if (!ring || ring.length < 4) continue;
    // Its long axis, and its extent along and across it.
    let mx = 0, my = 0;
    for (const [x, y] of ring) { mx += x; my += y; }
    mx /= ring.length; my /= ring.length;
    let sxx = 0, syy = 0, sxy = 0;
    for (const [x, y] of ring) { sxx += (x - mx) ** 2; syy += (y - my) ** 2; sxy += (x - mx) * (y - my); }
    const phi = Math.atan2(2 * sxy, sxx - syy) / 2, ax = Math.cos(phi), ay = Math.sin(phi);
    let u0 = Infinity, u1 = -Infinity, v0 = Infinity, v1 = -Infinity;
    for (const [x, y] of ring) {
      const u = (x - mx) * ax + (y - my) * ay, v = -(x - mx) * ay + (y - my) * ax;
      u0 = Math.min(u0, u); u1 = Math.max(u1, u); v0 = Math.min(v0, v); v1 = Math.max(v1, v);
    }
    const L = u1 - u0, W = v1 - v0;
    if (L < LONG[0] || L > LONG[1] || W < WIDE[0] || W > WIDE[1] || L < SLIM * W) continue;
    const at = (u: number, v: number): Point2 => [mx + ax * u - ay * v, my + ay * u + ax * v];
    // Across the island at u: where its sides are (v), or null.
    const across = (u: number): [number, number] | null => {
      const vs: number[] = [];
      for (let i = 0; i < ring.length; i++) {
        const [px, py] = ring[i], [qx, qy] = ring[(i + 1) % ring.length];
        const pu = (px - mx) * ax + (py - my) * ay, qu = (qx - mx) * ax + (qy - my) * ay;
        if ((pu > u) === (qu > u) || pu === qu) continue;
        const f = (u - pu) / (qu - pu);
        const pv = -(px - mx) * ay + (py - my) * ax, qv = -(qx - mx) * ay + (qy - my) * ax;
        vs.push(pv + (qv - pv) * f);
      }
      return vs.length >= 2 ? [Math.min(...vs), Math.max(...vs)] : null;
    };
    // Which side the tracks are on, and the carriageway on the other, along its middle.
    let votes = 0, count = 0;
    for (const f of [.2, .35, .5, .65, .8]) {
      const u = u0 + f * L, side = across(u);
      if (!side) continue;
      count++;
      const tram = (v: number) => near(...at(u, v), TRAM_NEAR, tramBoxes);
      const road = (v: number) => onRoad(...at(u, v)) && !onPavement(...at(u, v)) && !near(...at(u, v), ROAD_CLEAR, tramBoxes);
      if (tram(side[0] - TRAM_OUT) && road(side[1] + ROAD_OUT) && !tram(side[1] + TRAM_OUT)) votes--;
      else if (tram(side[1] + TRAM_OUT) && road(side[0] - ROAD_OUT) && !tram(side[0] - TRAM_OUT)) votes++;
    }
    if (count < 3 || Math.abs(votes) < 3) continue;
    // The carriageway on the +v side (votes > 0 means the tracks are on +v, the road on -v).
    const roadSide = votes > 0 ? -1 : 1;
    // The cars run with the carriageway on the island's right: +u when it's on -v.
    const dir = roadSide < 0 ? 1 : -1;
    const tip = dir > 0 ? u0 : u1;
    const tipPoint = at(tip, (v0 + v1) / 2);
    if (box && Math.min(tipPoint[0] - box[0], tipPoint[1] - box[1], box[2] - tipPoint[0], box[3] - tipPoint[1]) < EDGE) continue;
    const side = across(tip + dir * 1);
    if (!side) continue;
    const vTram = roadSide < 0 ? side[1] : side[0], vRoad = roadSide < 0 ? side[0] : side[1];
    const ang = Math.atan2(ay * dir, ax * dir);
    const [bx, by] = at(tip + dir * BOARD_IN, (vTram + vRoad) / 2);
    // The wedge: back from the nose, the tram side's line straight on, the kerb side's
    // line in to meet it. As long as the carriageway is clear for it.
    const inWedge = (s: number, k: number) => at(tip - dir * s, vTram + (vRoad - vTram) * k * (1 - s / taperLen));
    let taperLen = TAPER[1];
    // How much carriageway there is beyond the wedge's kerb-side line, s back from the nose.
    const out1 = Math.sign(vRoad - vTram) || 1;
    const room = (s: number) => {
      const u = tip - dir * s, v = vTram + (vRoad - vTram) * (1 - s / taperLen);
      let d = 0;
      while (d < LANE + .25) { const p = at(u, v + out1 * (d + .25)); if (!onRoad(...p) || onPavement(...p)) break; d += .25; }
      return d;
    };
    // (Where the lane beside the island is narrower than LANE itself, no narrower than that.)
    const lane = Math.min(LANE, room(0) - .25);
    const clear = (len: number) => {
      taperLen = len;
      for (let s = .5; s <= len; s += 1) if (room(s) < lane) return false;
      for (let s = .3; s <= len; s += .5) for (const k of [0, .5, 1]) {
        const p = inWedge(s, k);
        if (!onRoad(...p) || onPavement(...p) || near(...p, 1.5, crossingBoxes)) return false;
        if (box && (p[0] < box[0] || p[1] < box[1] || p[0] > box[2] || p[1] > box[3])) return false;
      }
      return true;
    };
    let len = TAPER[1];
    while (len >= TAPER[0] && !clear(len)) len -= 1;
    const nose: IslandNose = { x: bx, y: by, ang, hatch: [], area: [] };
    if (len >= TAPER[0]) {
      taperLen = len;
      const quad = (a: Point2, b: Point2, w: number): Point2[][] => {
        const dx = b[0] - a[0], dy = b[1] - a[1], l = Math.hypot(dx, dy) || 1, nx = -dy / l * w / 2, ny = dx / l * w / 2;
        return [[[a[0] + nx, a[1] + ny], [b[0] + nx, b[1] + ny], [b[0] - nx, b[1] - ny], [a[0] - nx, a[1] - ny]]];
      };
      nose.hatch.push(quad(inWedge(0, 0), inWedge(len, 0), LINE), quad(inWedge(0, 1), inWedge(len, 1), LINE));
      // A bar from s back on the tracks' line, at 45° forward to the kerb side's line: `a`
      // across from the tracks' line, (s - a) along. It meets the kerb side's line where
      // a = W(1 - (s - a)/len).
      const W = Math.abs(vRoad - vTram), sign = Math.sign(vRoad - vTram) || 1, h = LINE / 2 * Math.SQRT2, b = BAR * Math.SQRT2;
      const P = (s: number, a: number) => at(tip - dir * s, vTram + sign * a);
      const reach = (s: number) => W * (1 - s / len) / (1 - W / len);
      for (let s = .3 + reach(.3); s + b < len; s += BAR_STEP) {
        const a0 = reach(s), a1 = reach(s + b);
        if (a1 < BAR_ROOM || s - a0 < .3) { if (a1 < BAR_ROOM) break; continue; }
        nose.hatch.push([[P(s - h, h), P(s + b - h, h), P(s + b - a1 + h, a1 - h), P(s - a0 + h, a0 - h)]]);
      }
      // A little wider than the wedge, so lines running into it stop at its edges.
      const pad = Math.sign(vRoad - vTram) * .3;
      nose.area.push([[at(tip + dir * .2, vTram - pad), at(tip + dir * .2, vRoad + pad), at(tip - dir * (len + .3), vTram - pad)]]);
    }
    out.push(nose);
  }
  return out;
}
