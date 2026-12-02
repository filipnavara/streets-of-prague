import type { TileWorld } from '../src/tiles.ts';
import type { Scenario } from '../src/testkit.ts';

export default {
  title: 'Walk from the Hvězda park avenue through the pavilion gate',
  async run(t) {
    const { grid, world } = window.__drive as { grid: { at(x: number, y: number): number }; world: TileWorld };
    if (world.index.bbox_wgs84[0] > 14.3262) {
      t.check('Hvězda lies outside this map', true);
      return;
    }
    const start: [number, number] = [50.083327427, 14.326646844];
    await t.go(start, { heading: 282.7 });
    const pavilion = await world.landmarkModels.get('hvezda');
    if (!t.check('the custom pavilion loaded', !!pavilion?.getObjectByName('Letohrádek_Hvězda'))) return;
    const [x, y] = t.toLocal([50.083390721, 14.326198438]);
    const roof = world.rooftopAt(x + .5, y + .5) + world.ref;
    t.check('the star roof reaches the surveyed summit', Math.abs(roof - 398) < 1.5, { roof });

    const [gx, gy] = t.toLocal([50.083337235, 14.326578632]);
    t.check('the arch is open and the adjacent wall is solid',
      grid.at(gx, gy) === 0 && grid.at(gx + .88, gy + 3.90) === 255);
    t.stand(start);
    t.eyes = { yaw: 0, pitch: 0 };
    try {
      await t.wait(4.5, { move: 1 });
      const end = t.where();
      t.check('walked into the courtyard through the arch', end.x < gx - 2 && end.x > x + 15, end);
    } finally {
      t.eyes = null;
    }
  },
} satisfies Scenario;
