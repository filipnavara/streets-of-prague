import { Raycaster, Vector3 } from 'three';
import type { Point2 } from '../src/map/geo.ts';
import type { Scenario } from '../src/testkit.ts';
import type { TileWorld } from '../src/tiles.ts';

export default {
  title: 'The Braník brewhouse has recessed doors and an open lane beneath the malt bridge',
  async run(t) {
    const { world } = window.__drive as { world: TileWorld };
    const entrance: Point2 = [50.02936, 14.40912];
    const [west, south, east, north] = world.index.bbox_wgs84;
    if (entrance[1] < west || entrance[1] > east || entrance[0] < south || entrance[0] > north) {
      t.check('Braník lies outside this map', !world.landmarkModels.has('branicky-pivovar'));
      return;
    }
    await t.go(entrance);
    const brewery = await world.landmarkModels.get('branicky-pivovar');
    if (!t.check('the brewery exterior loaded', !!brewery?.getObjectByName('Branický_pivovar')) || !brewery) return;
    brewery.updateWorldMatrix(true, true);
    const point = (u: number, v: number, z = 0) => brewery.localToWorld(new Vector3(u, z, -v));
    const roof = (u: number, v: number) => {
      const p = point(u, v);
      return world.ref + world.rooftopAt(p.x, -p.z);
    };
    const deadline = performance.now() + 15000;
    while (!Number.isFinite(roof(32.20, -31.97)) && performance.now() < deadline) await t.frames(2);
    const elevations = [roof(32.20, -31.97), roof(-23, -35), roof(3.9, 11.1)];
    t.check('boiler chimney, malt store and timber bridge meet their roof heights',
      elevations.every((z, i) => Math.abs(z - [250.31, 220.8, 214.86][i]) < 0.2), elevations);
    const lane = point(3.9, 11.1);
    t.check('the player fits under the enclosed bridge', !world.cellAt(lane.x, -lane.z, 0,
      world.terrainAt(lane.x, -lane.z)));

    // Compare the door leaf and the brick pier beside it from the same exterior plane.
    const inset = (u: number) => {
      const origin = point(u, 17.0, 2.45);
      const ray = new Raycaster(origin, point(u, 14, 2.45).sub(origin).normalize(), 0, 5);
      return ray.intersectObject(brewery, true)[0]?.distance ?? NaN;
    };
    const depth = inset(20.60) - inset(19.05);
    t.check('the brewhouse door is set back into its jambs', depth > 0.54 && depth < 0.80, depth);
  },
} satisfies Scenario;
