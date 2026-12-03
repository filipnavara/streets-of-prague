import type { Point2 } from '../src/map/geo.ts';
import type { Scenario } from '../src/testkit.ts';
import type { TileWorld } from '../src/tiles.ts';

export default {
  title: 'The Hvězda rink roof rises behind the walk-through entrance on Za Lány',
  async run(t) {
    const { world } = window.__drive as { world: TileWorld };
    const [west, south, east, north] = world.index.bbox_wgs84;
    const site: Point2 = [50.095665349, 14.363508386];
    if (site[1] < west || site[1] > east || site[0] < south || site[0] > north) {
      t.check('Vokovice lies outside this map', !(await world.landmarks).some(l => l.name === 'hvezda-rink'));
      return;
    }

    await t.go([50.09578, 14.36435]);
    const rink = await world.landmarkModels.get('hvezda-rink');
    if (!t.check('the authored Vokovice rink loaded', !!rink?.getObjectByName('Zimní_stadion_Hvězda')) || !rink) return;

    const c = Math.cos(rink.rotation.y), s = Math.sin(rink.rotation.y);
    const point = (u: number, v: number): Point2 =>
      [rink.position.x + c*u - s*v, -rink.position.z + s*u + c*v];
    const roof = (u: number, v: number) => world.ref + world.rooftopAt(...point(u, v));
    const deadline = performance.now() + 15000;
    while (!Number.isFinite(roof(0, 0)) && performance.now() < deadline) await t.frames(2);
    const crown = roof(0, 0), end = roof(-30, 0), eave = roof(0, -23.8);
    t.check('the surveyed crown falls towards the ends and eaves', Math.abs(crown - 290.4) < 0.35 &&
      Math.abs(end - 284.3) < 0.65 && Math.abs(eave - 280.7) < 0.55, { crown, end, eave });

    const under = point(58.1, -3.5);
    t.check('Za Lány passes under the first floor from both approaches',
      world.walkAccess(point(58.1, -22.5), under, 0) && world.walkAccess(under, point(58.1, 8), 0));
    const doors = point(50.0, -3.5);
    t.check('the public path reaches the recessed doors and the lobby stays closed',
      world.walkAccess(under, doors, 0) && !world.walkAccess(doors, point(47.8, -3.5), 0));
    const apron = world.ref + world.terrainAt(...under);
    t.check('the covered landing meets the door threshold', Math.abs(apron - 275.52) < 0.08, apron);
  },
} satisfies Scenario;
