import { Raycaster, Vector3 } from 'three';
import type { Point2 } from '../src/map/geo.ts';
import type { Walker } from '../src/people.ts';
import type { Scenario } from '../src/testkit.ts';
import type { TileWorld } from '../src/tiles.ts';
import type { TramLine, Trams } from '../src/trams.ts';

// Survey coordinates in the palace frame (east, north). The foot arcade opens into
// a courtyard. The street is covered throughout; the tram goes under the east wing.
const footY = -5.8;
const roadY = (x: number) => .60 + .043 * x;

export default {
  title: 'Walk, drive and check tram clearance in the three Letenská passages',
  async run(t) {
    await t.onFoot();
    await t.go([50.08853854, 14.40579339]);
    const g = window.__drive as { world: TileWorld; walker: Walker; trams: Trams; dev: { toLonLat(x: number, y: number): Point2 } };
    const model = await g.world.landmarkModels.get('letenska');
    const house = model?.getObjectByName('Letenska_passages');
    if (!t.check('the Oettingenský Palace model loaded', !!house) || !house || !model) return;
    const pos = (x: number, y: number) => model.localToWorld(new Vector3(x, 0, -y));
    const ll = (x: number, y: number): Point2 => {
      const p = pos(x, y), [lon, lat] = g.dev.toLonLat(p.x, -p.z);
      return [lat, lon];
    };
    const ground = (p: Vector3) => g.world.terrainAt(p.x, -p.z);
    const ray = new Raycaster();
    const hit = (p: Vector3, dir: Vector3) => {
      ray.set(p, dir); ray.far = 18;
      return ray.intersectObject(house, true)[0]?.distance ?? Infinity;
    };
    const up = new Vector3(0, 1, 0);
    const ceiling = (x: number, y: number) => {
      const p = pos(x, y); p.y = ground(p) + 1;
      return 1 + hit(p, up);
    };

    const footRoof = [-10, 2, 12].map(x => ceiling(x, footY));
    t.check('the foot arcade has two vaults with open sky in the courtyard',
      footRoof[0] > 2.1 && footRoof[0] < 8 && footRoof[1] === Infinity && footRoof[2] > 2.1 && footRoof[2] < 8, footRoof);
    const roadRoof = [-12, 0, 12].map(x => ceiling(x, roadY(x)));
    t.check('the centre carriageway stays under its low street vault', roadRoof.every(h => h > 3.2 && h < 4.6), roadRoof);

    t.empty();
    t.eyes = { yaw: 0, pitch: 0 };
    try {
      for (const sign of [1, -1]) {
        const direction = sign === 1 ? 'east' : 'west';
        t.stand(ll(-sign * 21, footY));
        const start = pos(-sign * 21, footY), end = pos(sign * 21, footY);
        g.walker.h = Math.atan2(start.z - end.z, end.x - start.x);
        let walked = false;
        for (let step = 0; step < 32; step++) {
          await t.wait(.75, { move: 1 });
          if (Math.hypot(g.walker.x - end.x, g.walker.y + end.z) < 2) { walked = true; break; }
        }
        t.check('walked ' + direction + ' through both pedestrian openings', walked, t.where());
      }
    } finally { t.eyes = null; }

    const car = await t.drive('sedan');
    for (const sign of [1, -1]) {
      const x0 = -sign * 25, x1 = sign * 26, start = pos(x0, roadY(x0)), end = pos(x1, roadY(x1));
      const line = [ll(x0, roadY(x0)), ll(x1, roadY(x1))];
      t.stand(line[0]);
      car.h = Math.atan2(start.z - end.z, end.x - start.x);
      t.push(12);
      const ride = await t.follow(line, 18);
      t.check('drove ' + (sign === 1 ? 'east' : 'west') + ' clear of the street portal',
        ride.arrived && ride.strayed < 1.4 && Math.hypot(car.x - end.x, car.y + end.z) < 6.1, ride);
    }

    // Find the two timetable paths in the north opening, allowing different line
    // numbers on different map builds. Check the real swept track in each direction.
    const middle = pos(10, 7.93);
    const paths = new Map<number, { line: TramLine; s: number }>();
    for (const line of g.trams.lines) {
      let s = 0;
      for (let i = 1; i < line.pts.length; i++) {
        const [ax, ay] = line.pts[i - 1], [bx, by] = line.pts[i];
        const dx = bx - ax, dy = by - ay, len = Math.hypot(dx, dy);
        const along = ((middle.x - ax) * dx + (-middle.z - ay) * dy) / len;
        if (along >= 0 && along <= len && Math.abs(dx) > .9 * len
          && Math.hypot(ax + dx * along / len - middle.x, ay + dy * along / len + middle.z) < .6)
          paths.set(Math.sign(dx), { line, s: s + along });
        s += len;
      }
      if (paths.size === 2) break;
    }
    if (!t.check('eastbound and westbound tram paths use the north opening', paths.size === 2)) return;
    for (const [sign, { line, s }] of paths) {
      let crown = Infinity, highest = 0, side = Infinity;
      for (const ds of [-5, -2.5, 0, 2.5, 5]) {
        const p = line.path.at(s + ds), h = g.world.terrainAt(p.x, p.y);
        const across = new Vector3(-Math.sin(p.ang), 0, -Math.cos(p.ang));
        for (const edge of [-1.25, 0, 1.25]) {
          const eye = new Vector3(p.x, h + 1.5, -p.y).addScaledVector(across, edge);
          const clearance = 1.5 + hit(eye, up);
          crown = Math.min(crown, clearance);
          highest = Math.max(highest, clearance);
        }
        const high = new Vector3(p.x, h + 3, -p.y);
        side = Math.min(side, hit(high, across), hit(high, across.clone().negate()));
      }
      t.check('the ' + (sign === 1 ? 'eastbound' : 'westbound') + ' tram body clears the vault on line ' + line.ref,
        crown > 3.5 && highest < 6.5 && side > 1.25 && side < 4, { crown, highest, side });
    }
  },
} satisfies Scenario;
