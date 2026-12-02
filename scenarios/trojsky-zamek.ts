import type { Point2 } from '../src/map/geo.ts';
import type { Scenario } from '../src/testkit.ts';
import type { TileWorld } from '../src/tiles.ts';

export default {
  title: 'The Troja palace stairs meet the great hall and the garden paths stay open',
  async run(t) {
    const { world } = window.__drive as { world: TileWorld };
    const front: Point2 = [50.116364857, 14.412846388];
    const [west, south, east, north] = world.index.bbox_wgs84;
    if (front[0] < south || front[0] > north || front[1] < west || front[1] > east) {
      t.check('Troja lies outside this map', !world.landmarkModels.has('trojsky-zamek'));
      return;
    }
    await t.go([50.1162259, 14.41278857]);
    const palace = await world.landmarkModels.get('trojsky-zamek');
    if (!t.check('the authored palace loaded', !!palace?.getObjectByName('Trojský_zámek'))) return;
    const summit = t.toLocal([50.11644215, 14.41287855]);
    const ridge = () => world.ref + world.rooftopAt(...summit);
    const until = performance.now() + 15000;
    while (!Number.isFinite(ridge()) && performance.now() < until) await t.frames(2);
    t.check('the hall roof meets the surveyed ridge', Math.abs(ridge()-213.14) < .35, ridge());

    const [x, y] = t.toLocal(front);
    const [ax, ay] = t.toLocal([50.116132508, 14.414197044]);
    const a = Math.atan2(ay-y, ax-x), c = Math.cos(a), s = Math.sin(a);
    const point = (u: number, v: number): Point2 => [x+c*u-s*v, y+s*u+c*v];
    const accessible = (path: Point2[]) => path.slice(1).every((p, i) => world.walkAccess(path[i], p, 0));
    // The paths mapped on either side of the well join at the garden and the door.
    for (const sign of [-1, 1]) {
      const arm = Array.from({ length: 25 }, (_, i) => {
        const angle = Math.PI*i/24;
        return point(sign*6.55*Math.sin(angle), -5.72-4.64*Math.cos(angle));
      });
      const heights = arm.map(p => world.terrainAt(...p) + world.ref);
      t.check(`${sign < 0 ? 'west' : 'east'} flight climbs continuously to the hall`,
        accessible([point(0,-14), ...arm]) && heights.every((z,i) => !i || (z >= heights[i-1]-.02 && z-heights[i-1] < .6))
        && Math.abs(heights[24]-193.15) < .08, { foot: heights[0], landing: heights[24] });
    }
    const garden = [point(-38.7,-13.9), point(-15.2,-13.6), point(.1,-17.2), point(17,-14.4), point(39.1,-14.3)];
    t.check('the paths across the garden front are walkable and open to the sky',
      accessible(garden) && garden.every(p => !Number.isFinite(world.rooftopAt(...p))));
  },
} satisfies Scenario;
