import type { Scenario } from '../src/testkit.ts';
import { carHandling, setCarHandling } from '../src/streetView.ts';

// Rollovers (src/rollover.ts): sliding sideways into a wall slowly leaves the car on its
// wheels; fast, it goes over. You climb out of an overturned car and can't get back in.
export default {
  title: 'Arcade keeps the player upright through wall and side impacts',
  async run(t) {
    const slide = async (kmh: number) => {
      await t.go('karlak', { heading: 324 });
      t.time('14:00');
      t.weather('clear');
      t.empty();
      const car = await t.drive('sedan');
      if (!t.wallRun(3.2)) return null;
      t.push(kmh);
      car.h += Math.PI / 2; // facing across: the slide goes sideways into the wall
      let most = 0;
      for (let i = 0; i < 40; i++) { await t.wait(0.1); most = Math.max(most, Math.abs(car.lean)); }
      return { car, most: Math.round(most * 57.3), lying: car.roll?.face ?? 'wheels', settled: !car.roll?.moving };
    };

    const previous = carHandling.overhead;
    try {
      setCarHandling('overhead', 'classic', false);
      const arcade = await slide(100);
      if (!t.check('a wall with a clear run up to it', !!arcade) || !arcade) return;
      t.check('in Arcade a fast wall impact damages the car and leaves it upright',
        arcade.car.damage > 5 && !arcade.car.roll, { damage: arcade.car.damage, face: arcade.lying });
      // The collision solver calls jolted with the velocity change from a side impact.
      arcade.car.jolted(-Math.sin(arcade.car.h) * 30, Math.cos(arcade.car.h) * 30);
      t.check('in Arcade a hard side impact also leaves the car upright', !arcade.car.roll);

    } finally {
      setCarHandling('overhead', previous, false);
    }
  },
} satisfies Scenario;
