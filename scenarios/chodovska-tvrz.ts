import type { Walker } from '../src/people.ts';
import type { Scenario } from '../src/testkit.ts';
import type { TileWorld } from '../src/tiles.ts';

export default {
  title: 'Enter the open courtyard of Chodovská tvrz from the northwest',
  async run(t) {
    await t.onFoot();
    await t.go([50.03482, 14.49891]);
    const { world, walker } = window.__drive as { world: TileWorld; walker: Walker };
    const model = await world.landmarkModels.get('chodovska-tvrz');
    if (!t.check('Chodovská tvrz loaded', !!model?.getObjectByName('Chodovská_tvrz')) || !model) return;
    const { x, z } = model.position, y = -z;
    const ridge = () => world.ref + world.rooftopAt(x + 10.9, y + 1.4);
    const until = performance.now() + 15000;
    while (!Number.isFinite(ridge()) && performance.now() < until) await t.frames(2);
    t.check('the eastern roof ridge follows the survey', Math.abs(ridge() - 298.97) < 0.45, ridge());
    t.check('the courtyard and entrance are open to the sky',
      [[0, 0], [-4, 9], [-5.5, 15]].every(([a, b]) => !Number.isFinite(world.rooftopAt(x + a, y + b))));

    t.empty();
    t.eyes = { yaw: 0, pitch: 0 };
    try {
      walker.h = Math.atan2(y - walker.y, x - walker.x);
      for (let n = 0; n < 30 && Math.hypot(walker.x - x, walker.y - y) > 1; n++) {
        await t.wait(0.35, { move: 1 });
      }
      const distance = Math.hypot(walker.x - x, walker.y - y);
      t.check('walked between the gateposts and into the courtyard', distance < 1, { distance });
    } finally { t.eyes = null; }
  },
} satisfies Scenario;
