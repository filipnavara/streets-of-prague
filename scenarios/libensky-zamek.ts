import type { Point2 } from '../src/map/geo.ts';
import type { Scenario } from '../src/testkit.ts';
import type { TileWorld } from '../src/tiles.ts';

export default {
  title: 'Libeňský zámek overlooks the park with two copper lanterns and a clear approach',
  async run(t) {
    const { world } = window.__drive as { world: TileWorld };
    const id = 'libensky-zamek', [west, south, east, north] = world.index.bbox_wgs84;
    const lat = 50.107649, lon = 14.471488;
    if (lon < west || lon > east || lat < south || lat > north) {
      t.check('the château is outside this map', !(await world.landmarks).some(site => site.name === id));
      return;
    }
    await t.go([50.10771, 14.47176]); // on the park path, facing the east wing
    const group = await world.landmarkModels.get(id);
    if (!t.check('the authored château loaded', !!group?.getObjectByName('Libeňský_zámek')) || !group) return;
    const c = Math.cos(group.rotation.y), s = Math.sin(group.rotation.y);
    const point = (u: number, v: number): Point2 =>
      [group.position.x + c*u - s*v, -group.position.z + s*u + c*v];
    const roof = (u: number, v: number) => world.ref + world.rooftopAt(...point(u, v));
    const until = performance.now() + 15000;
    while (!Number.isFinite(roof(.70, 6.20)) && performance.now() < until) await t.frames(2);
    t.check('the east lantern rises above the mansard', Math.abs(roof(.70, 6.20) - 216.66) < .35);
    t.check('the chapel lantern rises above the apse', Math.abs(roof(17.67, 22.89) - 214.76) < .35);
    t.check('the courtyard is open to the sky', !Number.isFinite(roof(0, 22)));
    t.check('the entrance can be reached from the park', world.walkAccess(point(.65, -15), point(.65, -2.16), 0));
    const shrubs = [...world.loaded.values()].flatMap(tile => tile.source.t.trees)
      .filter(([x, y, kind, height, radius]) => kind === 3 && height === 2.8 && radius === 1.65 &&
        Math.hypot(x - group.position.x, y + group.position.z) < 40);
    t.check('both tiles supply the eight clipped shrubs along the path',
      shrubs.length === 8 && new Set(shrubs.map(([x, y]) => x + ',' + y)).size === 8);
  },
} satisfies Scenario;
