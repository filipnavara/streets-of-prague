import type { Point2 } from '../src/map/geo.ts';
import type { Scenario } from '../src/testkit.ts';
import type { TileWorld } from '../src/tiles.ts';

export default {
  title: 'The two Ďáblice domes sit above the lecture hall and the north steps meet its entrance',
  async run(t) {
    const { world } = window.__drive as { world: TileWorld };
    const where: Point2 = [50.14088383, 14.47673533];
    const [west, south, east, north] = world.index.bbox_wgs84;
    if (where[0] < south || where[0] > north || where[1] < west || where[1] > east) {
      t.check('the observatory is outside this map', !(await world.landmarks).some(l => l.name === 'dablice-observatory'));
      return;
    }
    await t.go([50.14089152, 14.47652668]);
    const model = await world.landmarkModels.get('dablice-observatory');
    if (!t.check('the authored observatory loaded', !!model?.getObjectByName('Hvězdárna_Ďáblice'))) return;
    const roof = (p: Point2) => world.ref + world.rooftopAt(...p);
    const hall = t.toLocal([50.14090132, 14.47672429]);
    const until = performance.now() + 15000;
    while (!Number.isFinite(roof(hall)) && performance.now() < until) await t.frames(2);
    t.check('the connecting hall follows the surveyed roof', Math.abs(roof(hall) - 330.54) < .15, roof(hall));
    const western = roof(t.toLocal([50.14085517, 14.47662541]));
    const eastern = t.toLocal([50.14091249, 14.47684525]);
    // Sample the raised leaf beside the open eastern slit.
    const shutter = roof([eastern[0] + .23, eastern[1] + .75]);
    t.check('both observing domes reach the survey crowns',
      Math.abs(western - 333.42) < .28 && Math.abs(shutter - 333.43) < .28, { western, shutter });

    const foot = t.toLocal([50.14090777, 14.47659643]);
    const door = t.toLocal([50.14093430, 14.47669819]);
    const steps: Point2[] = Array.from({ length: 41 }, (_, i) =>
      [foot[0] + (door[0] - foot[0]) * i / 40, foot[1] + (door[1] - foot[1]) * i / 40]);
    const heights = steps.map(p => world.terrainAt(...p) + world.ref);
    t.check('a pedestrian can climb both flights to the door',
      steps.slice(1).every((p, i) => world.walkAccess(steps[i], p, 0)) &&
      heights.slice(1).every((h, i) => h >= heights[i] - .07 && h - heights[i] < .35) &&
      Math.abs(heights[40] - 327.85) < .05, { foot: heights[0], landing: heights[40] });
    const rock = t.toLocal([50.14101232, 14.47677046]);
    t.check('the exposed rock north of the building stays open', !Number.isFinite(roof(rock)));
  },
} satisfies Scenario;
