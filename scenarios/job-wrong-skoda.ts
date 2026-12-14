import type { Scenario } from '../src/testkit.ts';

export default {
  title: 'The Wrong Škoda can be retried, then retires after the car comes back',
  async run(t) {
    await t.go('staromak');
    t.clearJobs();
    t.set({ money: 1000, stars: 0 });
    const id = 'wrong-skoda';
    const { dialog } = window.__drive as { dialog: { active: boolean; next(): void } };
    const advance = async () => {
      while (dialog.active) dialog.next();
      await t.wait(0.25);
    };
    t.startJob(id);
    t.jobTime(0.01);
    await t.wait(0.25);
    if (!t.check('failure leaves the chapter on offer', t.job().failed === 1 && t.offerJob(id), t.job())) return;
    t.pressJ();
    t.check('Jarka briefs you', dialog.active);
    await advance();
    await t.toJob(40);
    for (let i = 0; i < 10 && !t.jobCar(); i++) await t.wait(0.5);
    const car = t.jobCar();
    if (!t.check('the marked car is a silver sedan', car?.type === 'sedan' && car.paint === '#b8bec4', t.job())) return;
    t.enter(car!);
    await t.wait(0.25);
    await t.toJob(4);
    await t.wait(0.25);
    if (!t.check('the pub brings a conversation, no money yet', dialog.active && t.probe().money === 1000, t.job())) return;
    await advance();
    t.check('the police arrive before the return marker', t.probe().stars >= 2 && !t.job().at, t.job());
    t.set({ stars: 0 });
    await t.wait(0.25);
    await t.toJob(4);
    await t.wait(0.25);
    const j = t.job();
    t.check('returning the car pays and earns standing', j.done[id] === 1 && j.rep.pubs === 4 && t.probe().money === 1000 + j.earned && j.earned > 0, j);
    t.check('only the story offer retires', !t.offerJob(id) && t.offerJob('fetch'), t.job());
    t.clearJobs();
  },
} satisfies Scenario;
