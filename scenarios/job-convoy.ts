import type { Scenario } from '../src/testkit.ts';
import type { Traffic } from '../src/traffic.ts';

export default {
  title: 'The mini convoy reaches a hired truck that can operate in the city centre',
  async run(t) {
    await t.go('ujezd');
    t.time('14:00');
    t.clearJobs();
    t.set({ stars: 0 });
    t.startJob('italian-job');
    const { traffic } = window.__drive as { traffic: Traffic };
    for (const [i, colour] of ['#c92929', '#f5f1ed', '#1459d4'].entries()) {
      await t.toJob(45);
      for (let n = 0; n < 8 && !t.jobCar(); n++) await t.wait(.5);
      const car = t.jobCar();
      if (!t.check('mini ' + (i + 1), car?.type === 'mini' && car.paint === colour, t.job())) return;
      await t.enter(car!);
      await t.wait(.25);
      await t.toJob(5);
      await t.wait(.4);
      if (!t.check('staged ' + (i + 1), t.job().step === 2 * i + 2, t.job())) return;
    }
    await t.toJob(5);
    await t.wait(.3);
    await t.toJob(55);
    await t.wait(3);
    const truck = traffic.agents.find(a => a.hired && a.car.type === 'truck');
    if (!t.check('a truck is in city traffic', !!truck, t.job())) return;
    await t.wait(2);
    t.check('the same truck stays in service', traffic.agents.includes(truck!));
    t.pressJ(); t.pressJ();
    t.check('the crew is released', !truck!.hired);
    t.clearJobs();
  },
} satisfies Scenario;
