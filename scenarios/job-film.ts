import type { Missions } from '../src/missions.ts';
import type { Dialog } from '../src/portraits.ts';
import type { Scenario } from '../src/testkit.ts';
import type { Scene } from 'three';

export default {
  title: 'The briefing, skippable film, rack and crew leave with the job',
  async run(t) {
    await t.onFoot();
    await t.go('ujezd');
    t.time('14:00');
    t.clearJobs();
    const { missions, dialog, scene } = window.__drive as { missions: Missions; dialog: Dialog; scene: Scene };
    const screen = () => document.querySelector('.job-film canvas');
    const rack = () => scene.getObjectByName('mission-rack');
    for (const id of ['moving-day', 'quiet-on-set', 'tram-heist']) {
      const def = missions.defs.find(d => d.id === id)!;
      if (!t.check(id + ' starts', missions.start(def))) continue;
      for (let i=0; i<120 && !screen(); i++) await t.frames(1);
      t.check(id + ' projects into the briefing', !!screen() && dialog.active);
      if (id === 'tram-heist') {
        dialog.next();
        t.check('second line keeps the reel', !!screen());
        t.clearJobs();
        t.check('cancelling ends the reel', !screen() && !dialog.active);
        continue;
      }
      while (dialog.active) dialog.next();
      await t.wait(.2);
      t.check('skip releases the screen', !screen());
      await t.toJob(45);
      for (let i=0; i<12 && !t.jobCar(); i++) await t.wait(.25);
      await t.frames(2);
      t.check(id + ' has a fitted vehicle', !!t.jobCar() && !!rack());
      t.clearJobs();
      await t.frames(2);
      t.check('the rack is gone', !rack());
    }
  },
} satisfies Scenario;
