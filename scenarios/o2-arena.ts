import type { Point2 } from '../src/map/geo.ts';
import type { TileWorld } from '../src/tiles.ts';
import type { Scenario } from '../src/testkit.ts';

export default {
  title: 'The O2 arena dome loads and its north forecourt leads to the ticket doors',
  async run(t) {
    const { world } = window.__drive as { world: TileWorld };
    const site: Point2 = [50.10476503, 14.49361446];
    const [west, south, east, north] = world.index.bbox_wgs84;
    if (site[0] < south || site[0] > north || site[1] < west || site[1] > east) {
      const landmarks = await world.landmarks;
      t.check('the arena is outside this map', !landmarks.some(l => l.name === 'o2-arena'));
      return;
    }
    await t.go([50.10578978, 14.49382767]);
    const arena = await world.landmarkModels.get('o2-arena');
    if (!t.check('authored arena loaded', !!arena?.getObjectByName('O2_arena'))) return;

    const centre = t.toLocal(site);
    const summit = () => world.ref + world.rooftopAt(...centre);
    const until = performance.now() + 15_000;
    while (!Number.isFinite(summit()) && performance.now() < until) await t.frames(2);
    t.check('dome crown at survey height', Math.abs(summit() - 234.74) < 0.4, summit());
    const slope = world.ref + world.rooftopAt(...t.toLocal([50.10440558, 14.49368071]));
    t.check('dome slopes away from the crown', slope > 230 && slope < 232.5, slope);

    const square = t.toLocal([50.10578978, 14.49382767]);
    const landing = t.toLocal([50.10542443, 14.49375165]);
    t.check('clear walk across the square and under the projecting concourse', world.walkAccess(square, landing, 0));
    const floor = world.terrainAt(...landing) + world.ref;
    t.check('the landing meets the ticket door threshold', Math.abs(floor - 202.505) < 0.08, floor);
    const behind = t.toLocal([50.10538879, 14.49374424]);
    t.check('ticket doors close the building', world.cellAt(...behind, 0, world.terrainAt(...behind)) !== 0);
    const universum = world.ref + world.rooftopAt(...t.toLocal([50.10372246, 14.49339756]));
    t.check('the adjoining O2 universum retains its roof', universum > 210 && universum < 224, universum);
  },
} satisfies Scenario;
