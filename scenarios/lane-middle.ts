import type { Scenario } from '../src/testkit.ts';
import type { DriveGraph } from '../src/network.ts';
import type { Traffic } from '../src/traffic.ts';
import type { Point2 } from '../src/map/geo.ts';

// Na Petynce: OSM's line drifts from 3.2 m north of the street's middle at its west end to
// the middle at its east end, and the westbound cars drove with their wheels on the north
// pavement, later beside the parked cars. The street is measured along its length now
// (src/laneMiddle.ts): the lanes follow its middle between the parking bays, and the
// traffic keeps off the parked cars.
const EAST = '8303754567>478226251>0', WEST = '478226251>8303754567>0';

// How far (x, y) is right of the line `pts` (negative: left of it), and the point's place along it.
function across(pts: Point2[], x: number, y: number) {
  let best = { d: Infinity, side: 0, s: 0 }, s = 0;
  for (let i = 1; i < pts.length; i++) {
    const [ax, ay] = pts[i - 1], [bx, by] = pts[i], dx = bx - ax, dy = by - ay, len = Math.hypot(dx, dy);
    const u = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / (len * len)));
    const px = ax + dx * u, py = ay + dy * u, d = Math.hypot(x - px, y - py);
    if (d < best.d) best = { d, side: ((x - ax) * dy - (y - ay) * dx) / len, s: s + u * len };
    s += len;
  }
  return best;
}

export default {
  title: 'Na Petynce: the traffic follows the street between the parking bays, off the parked cars',
  async run(t) {
    await t.go([50.08883, 14.37703], { heading: 91 });
    t.time('13:26');
    t.weather('clear');
    const g = window.__drive as { drive: DriveGraph; traffic: Traffic };
    const east = g.drive.byId.get(EAST), west = g.drive.byId.get(WEST);
    if (!t.check('Na Petynce is loaded', !!east && !!west && !!east.kerb && !!west.kerb)) return;
    const e = east!, w = west!;
    if (!t.check('the street is measured along its length', !!e.carriageway?.pts && !!w.carriageway?.pts)) return;
    t.check('both directions share one middle', Math.abs(e.middle + w.middle) < 1e-9, `${e.middle.toFixed(2)} / ${w.middle.toFixed(2)}`);
    // The middle line's offset from OSM's line near either end.
    const mids = e.carriageway!.pts!.map(([x, y]) => across(e.pts, x, y)).filter((a) => a.s > 15 && a.s < e.path.length - 15);
    const atWest = mids[0].side, atEast = mids[mids.length - 1].side;
    t.check("the middle follows the street: about 3 m south of OSM's line in the west, near it in the east",
      atWest > 2.6 && atWest < 3.6 && Math.abs(atEast) < 1, `${atWest.toFixed(2)} m, ${atEast.toFixed(2)} m`);
    t.check('the carriageway between the bays is about 5 m wide', e.carriageway!.width > 4.6 && e.carriageway!.width < 5.4, `${e.carriageway!.width.toFixed(2)} m`);
    const parked = (window.__drive as { world: { loaded: Map<string, { cars?: { x: number; y: number; r: number; circles(): number[][] }[] }> } }).world;
    const standing = [...parked.loaded.values()].flatMap((tile) => tile.cars ?? []).filter((c) => across(e.pts, c.x, c.y).d < 9);
    t.check('cars are parked along it', standing.length >= 10, `${standing.length}`);

    // The traffic for a while: how near any car's side comes to a parked car's, or to
    // the kerbs where there's none.
    let nearest = Infinity, kerbside = Infinity, seen = 0;
    const south = e.kerb![0]!, north = e.kerb![1]!;
    const bodies = standing.flatMap((c) => c.circles().map(([x, y]) => [x, y, c.r]));
    for (let k = 0; k < 40; k++) {
      await t.wait(1);
      for (const a of g.traffic.agents) {
        const c = a.car, at = across(e.pts, c.x, c.y);
        // On the street, away from the junctions at its ends.
        if (at.d > 9 || at.s < 15 || at.s > e.path.length - 15) continue;
        const edge = a.route.leg.edge;
        if (edge !== e && edge !== w) continue;
        seen++;
        for (const [x, y] of c.circles()) {
          for (const [px, py, r] of bodies) nearest = Math.min(nearest, Math.hypot(x - px, y - py) - r - c.r);
          const side = across(e.pts, x, y).side;
          kerbside = Math.min(kerbside, south - (side + c.r), north - (c.r - side));
        }
      }
    }
    t.check('the cars keep their sides off the parked cars and the kerbs', seen > 0 && nearest > 0.1 && kerbside > 0.3,
      seen ? `parked cars ${nearest.toFixed(2)} m, kerbs ${kerbside.toFixed(2)} m, ${seen} car-seconds seen` : 'no cars came by');
  },
} satisfies Scenario;
