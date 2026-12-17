import type { Scene } from 'three';
import type { Scenario } from '../src/testkit.ts';

export default {
  title: 'Moving Day drops, recovers and charges for the actual chairs on the roof',
  async run(t) {
    await t.onFoot();
    await t.go('ujezd');
    t.time('14:00');
    t.clearJobs();
    const { scene } = window.__drive as { scene: Scene };
    t.startJob('moving-day');
    await t.toJob(42);
    for (let i=0; i<12 && !t.jobCar(); i++) await t.wait(.25);
    const van = t.jobCar()!;
    await t.enter(van);
    await t.wait(.4);
    const rack = scene.getObjectByName('mission-rack')!;
    const chairs = [0,1,2].map(i => rack.getObjectByName('moving-chair-' + i)!);
    t.check('three seats on the roof', chairs.every(c => c?.parent === rack));
    const red = chairs[0], x = red.position.x;
    van.damage += 4;
    await t.wait(.3);
    t.check('slides before falling', red.parent === rack && red.position.x < x - .1);
    await t.wait(.4);
    const height = red.position.y;
    t.check('same chair airborne', red.parent === scene && height > van.gz! + 1);
    await t.wait(.45);
    t.check('tumbles down', red.position.y < height - .5);
    for (let i=0; i<24 && red.parent !== rack; i++) await t.wait(.25);
    t.check('stopping recovers the original seat for free', red.parent === rack && red.position.x === x && t.job().pay === 1600);
    for (const [i, chair] of chairs.entries()) {
      van.damage += 4;
      await t.wait(.72);
      t.check('chair ' + i + ' falls', chair.parent === scene && chair.visible);
      await t.toJob(90);
      await t.wait(.2);
      t.check('one deduction per abandoned chair', !chair.visible && t.job().pay === 1600 - 250*(i+1));
    }
    van.damage += 4;
    await t.wait(.8);
    t.check('no phantom fourth chair', t.job().pay === 850 && !scene.getObjectByName('moving-chair-3'));
    await t.toJob(4);
    await t.wait(.6);
    t.check('delivery clears detached seats', !!t.job().done['moving-day'] && chairs.every(c => !c.parent));
  },
} satisfies Scenario;
