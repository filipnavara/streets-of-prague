import type { Point2 } from '../src/map/geo.ts';
import type { Scenario } from '../src/testkit.ts';
import type { TileWorld } from '../src/tiles.ts';

export default {
  title: 'Eden’s canopy covers the stands and leaves the football pitch open',
  async run(t) {
    const { world } = window.__drive as { world: TileWorld };
    const [lon, lat] = [14.471536135, 50.067446735];
    const [west, south, east, north] = world.index.bbox_wgs84;
    const sites = (await world.landmarks).filter(site => site.name === 'eden-arena');
    if (lon < west || lon > east || lat < south || lat > north) {
      t.check('Eden lies outside this map', sites.length === 0);
      return;
    }
    await t.go([50.06832, 14.47066]); // approach from Vladivostocká
    const arena = await world.landmarkModels.get('eden-arena');
    if (!t.check('the stadium loads once from the city landmark registry',
      sites.length === 1 && !!arena?.getObjectByName('Stadion_Eden')) || !arena) return;

    const c = Math.cos(arena.rotation.y), s = Math.sin(arena.rotation.y);
    const point = (u: number, v: number): Point2 =>
      [arena.position.x + c * u - s * v, -arena.position.z + s * u + c * v];
    const height = (u: number, v: number) => world.ref + world.rooftopAt(...point(u, v));
    const deadline = performance.now() + 15000;
    while (!Number.isFinite(height(-60, 0)) && performance.now() < deadline) await t.frames(2);
    const main = height(-60, 0), opposite = height(56, 0);
    t.check('the higher west canopy follows the city survey', Math.abs(main - 236.2) < .6, main);
    t.check('the east stand is covered at its lower surveyed height', Math.abs(opposite - 231.0) < .6, opposite);
    t.check('the centre circle and both penalty spots are open to the sky',
      [0, -41.5, 41.5].every(v => !Number.isFinite(height(0, v))));
    const hotel = height(24, 95);
    t.check('the north hotel wing meets the stadium', Math.abs(hotel - 226.6) < .4, hotel);
  },
} satisfies Scenario;
