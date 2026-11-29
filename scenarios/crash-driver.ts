import type { Scenario } from '../src/testkit.ts';

export default {
  title: 'A traffic driver stays seated after a crash and leaves when the car is taken',
  async run(t) {
    await t.go('letna');
    t.time('14:00'); t.weather('clear'); t.set({ stars: 0 });
    t.unhurt = true;
    try {
      let c = t.trafficCar(true);
      for (let i = 0; !c && i < 30; i++) { await t.wait(1); c = t.trafficCar(true); }
      if (!t.check('a traffic car with a driver', !!c) || !c) return;
      const car = await t.drive('hatch');
      Object.assign(car, { x: c.x - Math.cos(c.h) * 10, y: c.y - Math.sin(c.h) * 10, h: c.h, gz: c.gz });
      t.push(70, undefined, car);
      await t.wait(2);
      t.check('the collision releases the traffic car', c.mode === 'loose' && !t.driven(c), { mode: c.mode });
      t.check('the driver stays in the seat', c.entryDriver);
      await t.look(c, { name: 'crash-driver', views: ['top', 'front-left', 'front-right'] });
      t.exit();
      // Stop the damaged car to check its ordinary door interaction.
      Object.assign(c, { vx: 0, vy: 0, w: 0 });
      t.toDoor(c, 1, 1.5);
      t.press();
      await t.wait(3.5);
      t.check('the player takes the damaged car', t.where().mode === 'car' && t.probe().car?.type === c.type);
      t.check('the original driver has left the seat', !c.entryDriver);
      t.check('the driver appears outside', t.peopleNear(c.x, c.y, 8).some(p => p.state === 'down' || p.state === 'flee'));
    } finally { t.unhurt = false; }
  },
} satisfies Scenario;
