import type { Scenario } from '../src/testkit.ts';
import { carHandling, setCarHandling } from '../src/streetView.ts';

export default {
  title: 'Arcade and Physical can be selected independently for each camera',
  async run(t) {
    const previous = { ...carHandling };
    try {
      await t.go('staromak', { heading: 90 });
      t.empty(); t.unhurt = true; t.weather('clear'); t.time('14:00');
      const car = await t.drive('sedan');
      if (!t.check('clear ground to change handling', !!t.clearing(18, 120))) return;
      setCarHandling('overhead', 'classic', false);
      setCarHandling('third', 'physical', false);
      t.eyes = null;
      await t.wait(.1);
      t.check('overhead uses Arcade', !car.physics && !car.suspension);
      t.eyes = { yaw: 0, pitch: 0, third: true };
      await t.wait(.1);
      t.check('third person uses Physical', !!car.physics);
      setCarHandling('third', 'classic', false);
      await t.wait(.1);
      t.check('switching to Arcade releases the physical body', !car.physics);
      setCarHandling('third', 'physical', false);
      await t.wait(.1);
      t.check('switching back restores the physical body', !!car.physics);
    } finally {
      t.eyes = null;
      for (const view of ['overhead', 'first', 'third', 'vr'] as const) setCarHandling(view, previous[view], false);
    }
  },
} satisfies Scenario;
