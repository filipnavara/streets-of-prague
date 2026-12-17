import type { Scene } from 'three';
import { BURNING } from '../src/fire.ts';
import { Rollover } from '../src/rollover.ts';
import type { Scenario } from '../src/testkit.ts';

export default {
  title: 'Moving Day fails for an unusable van at pickup, during recovery or at delivery',
  async run(t) {
    const { scene } = window.__drive as { scene: Scene };
    for (const stage of ['pickup', 'recovery', 'delivery']) {
      t.clearJobs();
      await t.onFoot();
      await t.go('ujezd');
      t.startJob('moving-day');
      await t.toJob(42);
      for (let i=0; i<12 && !t.jobCar(); i++) await t.wait(.25);
      const van = t.jobCar()!;
      const balance = t.probe().money;
      if (stage === 'pickup') {
        van.roll = Rollover.lying(van.spec,Math.PI);
      } else {
        await t.enter(van);
        await t.wait(.4);
        if (stage === 'recovery') {
          van.damage += 4;
          await t.wait(1.3);
          await t.onFoot();
          await t.wait(.5);
          t.check('chair on the street before tipping', scene.getObjectByName('moving-chair-0')?.parent === scene);
          van.roll = Rollover.lying(van.spec,Math.PI/2);
        } else {
          await t.toJob(4);
          van.damage = BURNING;
        }
      }
      await t.wait(.5);
      const j = t.job();
      t.check(stage + ' fails once without payment', j.failed === 1 && j.state === 'idle' &&
        !j.done['moving-day'] && !j.earned && t.probe().money === balance, j);
      t.check(stage + ' clears furniture and doors', !scene.getObjectByName('moving-chair-0') &&
        !scene.getObjectByName('moving-door-1'));
    }
  },
} satisfies Scenario;
