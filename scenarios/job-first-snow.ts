import type { Scenario } from '../src/testkit.ts';

export default {
  title: 'Collect the blue coupé in the Strahov parking lot and start the snowy descent',
  async run(t) {
    t.clearJobs();
    await t.onFoot();
    await t.go([50.082325, 14.38521]);
    t.stand([50.082325, 14.38521]);
    t.empty();
    t.weather('clear');
    const [x, y] = t.toLocal([50.082325, 14.385073]);
    try {
      t.startJob('first-snow');
      await t.wait(1);
      const car = t.jobCar();
      if (!car) throw Error('Missing First Snow coupé');
      t.check('blue coupé at the Strahov pin', car.type === 'coupe' && car.paint === '#33539a' && Math.hypot(car.x - x, car.y - y) < 1);
      const original = car.spec;
      await t.enter(car);
      await t.wait(.6);
      t.check('pickup starts the slippery drive to the river', car.spec.weather === 1.65 && t.job().objective.includes('Janáčkovo'));
      t.clearJobs();
      t.check('cancellation restores the tyres', car.spec === original);
    } finally {
      t.clearJobs();
      await t.onFoot();
    }
  },
} satisfies Scenario;
