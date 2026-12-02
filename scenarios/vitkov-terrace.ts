import { Vector3 } from 'three';
import type { Point2 } from '../src/map/geo.ts';
import type { Walker } from '../src/people.ts';
import type { Scenario } from '../src/testkit.ts';
import type { TileWorld } from '../src/tiles.ts';

export default {
  title: 'Walk up to Jan Žižka on Vítkov and cross beneath the memorial terrace',
  async run(t) {
    await t.go([50.088393375, 14.449131725]);
    const { world, walker, dev } = window.__drive as {
      world: TileWorld; walker: Walker; dev: { toLonLat(x: number, y: number): Point2 };
    };
    const model = await world.landmarkModels.get('vitkov');
    if (!t.check('the memorial loaded at Vítkov', !!model?.getObjectByName('Národní_památník_na_Vítkově')) || !model) return;
    const pos = (u: number, v: number) => model.localToWorld(new Vector3(u, 0, -v));
    const stand = (u: number, v: number) => {
      const p = pos(u, v), [lon, lat] = dev.toLonLat(p.x, -p.z);
      t.stand([lat, lon]);
    };
    const walk = async (u: number, v: number) => {
      const p = pos(u, v);
      for (let i = 0; i < 45; i++) {
        const dx = p.x - walker.x, dy = -p.z - walker.y;
        if (Math.hypot(dx, dy) < .85) return true;
        walker.h = Math.atan2(dy, dx);
        await t.wait(.28, { move: 1 });
      }
      return false;
    };
    const roof = pos(33, 1);
    const top = world.ref + world.rooftopAt(roof.x, -roof.z);
    t.check('the hall rises to its surveyed west parapet', Math.abs(top - 293.43) < .40, top);
    t.empty();
    t.eyes = { yaw: 0, pitch: 0 };
    try {
      stand(-7, -9);
      const up = await walk(12, -9);
      t.check('the south stairs reach the raised landing', up && walker.level === 2 &&
        Math.abs(world.ref + (walker.gz ?? 0) - 267.12) < .15, t.where());
      let around = true;
      for (const [u, v] of [[11,-3.9], [-5.8,-3.9], [-6.6,0], [-5.5,3.8], [12,3.8], [12,9], [-7,9]]) {
        if (!await walk(u, v)) { around = false; break; }
      }
      t.check('the plinth can be circled and the north stairs descended', around && walker.level === 0, t.where());
      stand(17, 16);
      const cross = await walk(17, -16);
      t.check('the cross-passage stays open below the landing', cross && walker.level === 0, t.where());
      stand(75, -23);
      t.check('the south park path continues under the entrance canopy', await walk(95, -23), t.where());
    } finally { t.eyes = null; }
  },
} satisfies Scenario;
