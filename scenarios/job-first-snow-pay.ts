import type { Scenario } from '../src/testkit.ts';

export default {
  title: 'The First Snow pays the displayed amount once, including after a scrape',
  async run(t) {
    const lot: [number, number] = [50.082325, 14.38521];
    try {
      for (const damage of [0, 37.75, 45]) {
        t.clearJobs();
        await t.onFoot();
        await t.go(lot);
        t.stand(lot);
        t.empty();
        t.startJob('first-snow');
        await t.wait(.7);
        const car = t.jobCar();
        if (!car) throw Error('Missing First Snow coupé');
        await t.enter(car);
        await t.wait(.5);
        // Leave the pickup bay free even when the car fails the damage check.
        await t.go([50.0809, 14.38518], { heading: 178 });
        t.empty();
        const balance = t.probe().money;
        if (damage) {
          car.damage = .01;
          await t.wait(.1);
          car.damage = damage;
          await t.wait(.3);
        }
        if (damage === 45) {
          t.check('too much damage fails without a payment', t.job().failed === 1 && t.probe().money === balance, t.job());
          continue;
        }
        const shown = t.job().pay;
        t.check('price reflects total damage', shown === (damage ? 1167 : 2300), { damage, shown });
        await t.toJob(4);
        await t.wait(1);
        const result = t.job(), received = t.probe().money - balance;
        t.check('wallet and earnings match the last displayed reward',
          result.done['first-snow'] === 1 && result.earned === shown && received === shown, { damage, shown, received, result });
      }
    } finally {
      t.clearJobs();
      await t.onFoot();
    }
  },
} satisfies Scenario;
