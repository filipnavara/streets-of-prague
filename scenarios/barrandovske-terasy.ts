import { Vector3 } from 'three';
import type { Point2 } from '../src/map/geo.ts';
import type { Scenario } from '../src/testkit.ts';
import type { TileWorld } from '../src/tiles.ts';

export default {
  title: 'The Barrandov lookout and garden terraces stand on the cliff above the Vltava',
  async run(t) {
    const { world } = window.__drive as { world: TileWorld };
    const entrance: Point2 = [50.03760, 14.40208];
    const [west, south, east, north] = world.index.bbox_wgs84;
    if (entrance[1] < west || entrance[1] > east || entrance[0] < south || entrance[0] > north) {
      t.check('Barrandov is outside this map', !world.landmarkModels.has('barrandovske-terasy'));
      return;
    }
    await t.go(entrance);
    const restaurant = await world.landmarkModels.get('barrandovske-terasy');
    if (!t.check('the restaurant model loaded', !!restaurant?.getObjectByName('Barrandovské_terasy')) || !restaurant) return;
    const point = (u: number, v: number) => restaurant.localToWorld(new Vector3(u, 0, -v));
    const lookout = point(-7.0, -15.1);
    const summit = () => world.ref + world.rooftopAt(lookout.x, -lookout.z);
    const deadline = performance.now() + 15000;
    while (!Number.isFinite(summit()) && performance.now() < deadline) await t.frames(2);
    t.check('the lookout roof is at its surveyed height', Math.abs(summit() - 253.34) < 0.1, summit());
    const hall = point(13, 5);
    const roomRoof = world.ref + world.rooftopAt(hall.x, -hall.z);
    t.check('the dining room sits below the lookout', Math.abs(roomRoof - 243.43) < 0.15, roomRoof);
    // Across the three seating levels, away from tables, planting beds and railings.
    for (const [u, elevation] of [[-29, 234.27], [-24.3, 233.63], [-20.1, 233.31]]) {
      const p = point(u, -55);
      const h = world.terrainAt(p.x, -p.z);
      t.check('walkable deck at ' + elevation + ' m', Math.abs(world.ref + h - elevation) < 0.04
        && !world.cellAt(p.x, -p.z, 0, h), world.ref + h);
    }
  },
} satisfies Scenario;
