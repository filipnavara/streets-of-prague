import type { Point2 } from '../src/map/geo.ts';
import type { Scenario } from '../src/testkit.ts';
import type { TileWorld } from '../src/tiles.ts';

export default {
  title: 'Rangherka’s terrace stairs meet the square and the entrance promenade',
  async run(t) {
    const { world } = window.__drive as { world: TileWorld };
    const [west, south, east, north] = world.index.bbox_wgs84;
    const lat = 50.06977, lon = 14.45243665;
    if (lon < west || lon > east || lat < south || lat > north) {
      t.check('Rangherka lies outside this map', !world.landmarkModels.has('rangherka'));
      return;
    }
    await t.go([50.06950, lon]);
    const chateau = await world.landmarkModels.get('rangherka');
    if (!t.check('the authored château loaded', !!chateau?.getObjectByName('Rangherka')) || !chateau) return;
    const c = Math.cos(chateau.rotation.y), s = Math.sin(chateau.rotation.y);
    const point = (u: number, v: number): Point2 =>
      [chateau.position.x + c*u - s*v, -chateau.position.z + s*u + c*v];
    const elevation = (v: number) => world.ref + world.terrainAt(...point(0, v));
    const ridge = () => world.ref + world.rooftopAt(...point(-11, 6.9));
    const deadline = performance.now() + 15000;
    while (!Number.isFinite(ridge()) && performance.now() < deadline) await t.frames(2);
    t.check('the west roof meets the surveyed ridge', Math.abs(ridge()-242.96) < 0.4, ridge());
    t.check('the lantern rises above the central gable',
      world.ref + world.rooftopAt(...point(0.01, 7.04)) > 251.9);
    const foot = elevation(-28.5), crest = elevation(-14.65);
    const sampled = Array.from({ length: 41 }, (_, i) => elevation(-28.26 + (i+.5)*13.38/41));
    t.check('the steps rise from street level to the lookout', Math.abs(foot-218.2) < .35
      && Math.abs(crest-225.67) < .08 && sampled.every((z,i) => !i || (z >= sampled[i-1] && z-sampled[i-1] < .24)),
    { foot, crest });
    t.check('the player can walk from the square up to the entrance', world.walkAccess(point(0,-29), point(0,-1.3), 0));
    t.check('the promenade stays open across the front', world.walkAccess(point(-24,-5.5), point(24,-5.5), 0));
  },
} satisfies Scenario;
