import { Raycaster, Vector3 } from 'three';
import type { Walker } from '../src/people.ts';
import type { Scenario } from '../src/testkit.ts';
import type { TileWorld } from '../src/tiles.ts';

export default {
  title: 'Walk between the Dancing House columns and the recessed glass lobby',
  async run(t) {
    const { world, walker, grid } = window.__drive as {
      world: TileWorld; walker: Walker; grid: { at(x: number, y: number): number };
    };
    const start: [number, number] = [50.075544296, 14.414079636];
    await t.go(start, { heading: 90 });
    const model = await world.landmarkModels.get('tancici');
    if (!t.check('the custom Dancing House loaded', !!model?.getObjectByName('Dancing_House')) || !model) return;
    const pos = (east: number, north: number) => model.localToWorld(new Vector3(east, 0, -north));
    const obstacle = (east: number, north: number) => {
      const p = pos(east, north);
      return grid.at(p.x, -p.z) === 255;
    };
    t.check('the concrete corner column blocks movement', obstacle(-9.1, 7.7));
    t.check('there is room on the lobby side of the corner column', !obstacle(-7, 7.6));
    t.check('the middle leg of the glass skirt blocks movement', obstacle(-.35, 18.17));

    t.stand(start); t.empty(); t.eyes = { yaw: 0, pitch: 0 };
    try {
      walker.h = model.rotation.y;
      await t.wait(2.25, { move: 1 });
      const middle = pos(0, 14.2);
      t.check('walked halfway under the glass tower', Math.hypot(walker.x - middle.x, walker.y + middle.z) < 1);
      const eye = new Vector3(walker.x, world.terrainAt(walker.x, walker.y) + 1.65, -walker.y);
      const ceiling = new Raycaster(eye, new Vector3(0, 1, 0), 0, 8).intersectObject(model, true)[0]?.distance;
      t.check('there is an elevated soffit over the walker', ceiling !== undefined && ceiling > 2.4 && ceiling < 5, { ceiling });
      await t.wait(2.55, { move: 1 });
      const exit = pos(8.7, 14.2);
      t.check('walked out on the Resslova side', Math.hypot(walker.x - exit.x, walker.y + exit.z) < 1.2);
    } finally { t.eyes = null; }
  },
} satisfies Scenario;
