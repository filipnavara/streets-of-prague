import { Raycaster, Vector3 } from 'three';
import type { TileWorld } from '../src/tiles.ts';
import type { Scenario } from '../src/testkit.ts';

export default {
  title: 'The Vinohrady water tower stands on Korunní with four clocks and its pump-house roofs',
  async run(t) {
    const { world } = window.__drive as { world: TileWorld };
    const id = 'vinohradska-vodarenska-vez', lat = 50.075210406, lon = 14.449103959;
    const [west, south, east, north] = world.index.bbox_wgs84;
    if (lon < west || lon > east || lat < south || lat > north) {
      t.check('the water tower is outside this map', !(await world.landmarks).some(site => site.name === id));
      return;
    }
    await t.go([50.07534, 14.44910]);
    const model = await world.landmarkModels.get(id);
    if (!t.check('the authored water tower loaded', !!model?.getObjectByName('Vinohradská_vodárenská_věž')) || !model) return;
    const [x, y] = t.toLocal([lat, lon]);
    t.check('the tower is aligned to the surveyed location', Math.hypot(model.position.x - x, model.position.z + y) < 0.1);
    model.updateMatrixWorld(true);
    const point = (u: number, v: number, h = 0) => model.localToWorld(new Vector3(u, h, -v));
    const roof = (u: number, v: number) => {
      const p = point(u, v);
      return world.ref + world.rooftopAt(p.x, -p.z);
    };
    const deadline = performance.now() + 15000;
    while (!Number.isFinite(roof(2, 2)) && performance.now() < deadline) await t.frames(2);
    t.check('the observation deck and both pump-house ridges meet the survey',
      Math.abs(roof(2, 2) - 303.26) < .20 && Math.abs(roof(-15, -7.3) - 279.3) < .25 && Math.abs(roof(22, -7) - 279.24) < .25);
    const caps = [-1, 1].flatMap(a => [-1, 1].map(b => roof(a * 5.98, b * 5.98)));
    t.check('four capped corner pylons rise above the deck', caps.every(h => h > 306.8 && h < 307.3), caps);
    const clocks = [[1, 0], [-1, 0], [0, 1], [0, -1]].map(([u, v]) => {
      const start = point(9*u, 9*v, 30.91), inward = point(0, 0, 30.91).sub(start).normalize();
      return new Raycaster(start, inward, 0, 3).intersectObject(model, true)[0]?.distance ?? NaN;
    });
    t.check('the central clock boss projects from each face', clocks.every(d => Math.abs(d - 2.165) < .03), clocks);
    const pavement = point(0, 9);
    t.check('the Korunní pavement is open to the sky', !Number.isFinite(world.rooftopAt(pavement.x, -pavement.z)));
  },
} satisfies Scenario;
