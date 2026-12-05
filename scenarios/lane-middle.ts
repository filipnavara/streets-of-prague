import type { Scenario } from '../src/testkit.ts';
import type { DriveGraph } from '../src/network.ts';
import type { Traffic } from '../src/traffic.ts';
import type { Point2 } from '../src/map/geo.ts';

// Na Petynce: OSM's line runs 2.3 m north of the middle between the surveyed kerbs, and the
// westbound cars drove with their wheels on the north pavement. The lanes now lie round the
// middle (src/laneMiddle.ts), and the traffic keeps off both kerbs.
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
  title: 'Na Petynce: the traffic keeps to the middle between the kerbs, off the pavement',
  async run(t) {
    await t.go([50.08883, 14.37703], { heading: 91 });
    t.time('13:26');
    t.weather('clear');
    const g = window.__drive as { drive: DriveGraph; traffic: Traffic };
    const east = g.drive.byId.get(EAST), west = g.drive.byId.get(WEST);
    if (!t.check('Na Petynce is loaded', !!east && !!west && !!east.kerb && !!west.kerb)) return;
    const e = east!, w = west!;
    t.check('both directions share one middle', Math.abs(e.middle + w.middle) < 1e-9, `${e.middle.toFixed(2)} / ${w.middle.toFixed(2)}`);
    t.check("the middle is about 2.3 m south of OSM's line", e.middle > 2 && e.middle < 2.5, `${e.middle.toFixed(2)} m`);
    // The lanes' middles from the kerbs on their right.
    const eastRoom = e.kerb![0]! - e.laneOffset, westRoom = w.kerb![0]! - w.laneOffset;
    t.check("each lane's middle is 2.5 m or more from its kerb", eastRoom >= 2.5 && westRoom >= 2.5, `east ${eastRoom.toFixed(2)} m, west ${westRoom.toFixed(2)} m`);

    // The traffic for a while: how near any car's side comes to either kerb.
    let nearest = Infinity, seen = 0;
    const south = e.kerb![0]!, north = e.kerb![1]!;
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
          const side = across(e.pts, x, y).side;
          nearest = Math.min(nearest, south - (side + c.r), north - (c.r - side));
        }
      }
    }
    t.check('the cars keep their sides off both kerbs', seen > 0 && nearest > 0.3, seen ? `nearest ${nearest.toFixed(2)} m, ${seen} car-seconds seen` : 'no cars came by');
  },
} satisfies Scenario;
