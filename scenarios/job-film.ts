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
    // Skip during decoding. The cancelled shoot must never take the next one's canvas.
    const { project } = await import('../src/missionFilm.ts');
    const cancel = project('beer-team','Skipped');
    cancel?.();
    for (const id of ['moving-day', 'quiet-on-set', 'tram-heist']) {
      const def = missions.defs.find(d => d.id === id)!;
      const replay = id === 'moving-day';
      if (replay) {
        missions.progress.done[id] = 1;
        t.check('normal repeat skips the briefing', missions.start(def) && !dialog.active);
        missions.stop();
      }
      if (!t.check(id + ' starts', replay ? missions.startLinked(def) : missions.start(def))) continue;
      if (replay) t.check('link preserves completion', missions.progress.done[id] === 1);
      for (let i=0; i<300 && !screen(); i++) await t.frames(1);
      t.check(id + ' projects into the briefing', !!screen() && dialog.active);
      t.check(id + ' uses the Prague map', !!document.querySelector('.job-film[data-location]'));
      t.check('only the current reel can use the screen', document.querySelectorAll('.job-film').length === 1
        && document.querySelector('.job-film span')?.textContent !== 'Skipped');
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
