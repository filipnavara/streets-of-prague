import type { Scenario } from '../src/testkit.ts';
import type { Traffic } from '../src/traffic.ts';

export default {
  title: 'The film chase allows a vehicle switch and a hired rival goes back to traffic on cancellation',
  async run(t) {
    await t.go('ujezd');
    t.clearJobs();
    t.set({ stars: 0 });
    t.startJob('quiet-on-set');
    await t.toJob(45);
    await t.wait(.5);
    const car = t.jobCar();
    if (!t.check('red coupé waiting', car?.type === 'coupe')) return;
    await t.enter(car!);
    await t.wait(.25);
    for (let n = 0; n < 3; n++) {
      await t.toJob(6);
      await t.wait(.25);
    }
    t.check('the cameras give way to a police chase', t.probe().stars >= 3 && !t.job().at, t.job());
    t.exit();
    t.set({ stars: 0 });
    await t.wait(.5);
    await t.toJob(5);
    await t.wait(.25);
    t.check('paid on foot after the getaway', t.job().done['quiet-on-set'] === 1, t.job());
    const { traffic } = window.__drive as { traffic: Traffic };
    t.startJob('repo');
    await t.toJob(40);
    await t.wait(.25);
    const truck = t.jobCar();
    if (!t.check('pickup is there', truck?.type === 'pickup')) return;
    await t.enter(truck!);
    await t.wait(5);
    const rival = traffic.agents.find(a => a.hired && a.car.type === 'suv');
    t.check('a hired SUV is in the actual traffic', !!rival);
    t.pressJ(); t.pressJ();
    t.check('cancelling releases the rival', !!rival && !rival.hired);
    t.clearJobs();
  },
} satisfies Scenario;
