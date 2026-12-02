import type { Scenario } from '../src/testkit.ts';
import type { Crowd } from '../src/people.ts';

export default {
  title: 'Bicycles do not make pedestrians flee or jump, including at contact',
  async run(t) {
    const crowd = (window.__drive as { crowd: Crowd }).crowd, was = t.paused;
    let restore = () => {};
    try {
      t.paused = true;
      await t.go('staromak');
      t.empty();
      const bike = await t.drive('bike');
      const all = crowd.people, p = all.find((p) => p.state === 'walk');
      t.check('a pedestrian to stage', !!p);
      if (!p) return;
      const saved = { ...p };
      restore = () => { crowd.people = all; Object.assign(p, saved); };
      crowd.people = [p];
      const put = (x: number, y: number) => {
        Object.assign(p, { x, y, state: 'hold', hold: undefined, t: 10, vx: 0, vy: 0 });
        p.anim.play('idle', true, 0);
      };
      for (const two of ['bike', 'moto', undefined] as const) {
        put(bike.x + 3, bike.y);
        crowd.update(0, [{ x: bike.x, y: bike.y, vx: 10, vy: 0, spec: { two } }]);
        const panicked = p.state === 'flee' && p.anim.name === 'jump';
        t.check(two === 'bike' ? 'a fast bicycle causes no panic' : `${two ?? 'car'} still makes pedestrians leap clear`,
          two === 'bike' ? p.state === 'walk' && p.anim.name !== 'jump' : panicked,
          { state: p.state, animation: p.anim.name });
      }
      // The collision pass has its own leap response, separate from threat scanning.
      const fx = Math.cos(bike.h), fy = Math.sin(bike.h);
      put(bike.x + fx * 0.8 - fy * 0.45, bike.y + fy * 0.8 + fx * 0.45);
      const before = { x: p.x, y: p.y };
      t.push(25);
      await t.wait(1 / 60, { move: 1 });
      t.check('the bicycle contact actually pushes the pedestrian aside', Math.hypot(p.x - before.x, p.y - before.y) > 0.05);
      t.check('touching a ridden bicycle does not trigger a leap', p.state !== 'flee' && p.anim.name !== 'jump',
        { state: p.state, animation: p.anim.name });
    } finally {
      restore();
      t.paused = was;
    }
  },
} satisfies Scenario;
