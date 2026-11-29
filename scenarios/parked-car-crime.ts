import type { Scenario } from '../src/testkit.ts';
import type { Police } from '../src/police.ts';

export default {
  title: 'Crashing into a parked car is a crime; light contact and being hit while stopped are not',
  async run(t) {
    await t.go('staromak', { heading: 0 });
    t.empty();
    const c = await t.drive('sedan'), other = t.car('hatch', { ahead: 14 });
    const { police: P } = window.__drive as { police: Police };
    const sees = P.sees, crime = P.crime;
    const origin = { x: c.x, y: c.y, h: c.h };
    const dx = Math.cos(c.h), dy = Math.sin(c.h);
    let crashes = 0;
    const stage = (distance: number) => {
      t.set({ stars: 0 }); P.cool = {}; P.reports = [];
      crashes = 0;
      c.x = origin.x; c.y = origin.y; c.h = origin.h; c.vx = c.vy = c.w = 0;
      other.x = c.x + dx * distance; other.y = c.y + dy * distance;
      other.h = origin.h; other.vx = other.vy = other.w = 0;
      other.mode = 'parked';
    };
    P.sees = () => true;
    P.crime = function (...args) { if (args[0] === 'wreck') crashes++; return crime.apply(this, args); };
    try {
      stage((c.spec.L + other.spec.L) / 2 + 0.3);
      t.push(5);
      await t.wait(0.8);
      t.check('light parking contact does not raise a crime', crashes === 0 && P.stars === 0, { crashes, stars: P.stars });

      stage(6);
      t.push(30);
      await t.wait(1);
      t.check('a hard parked-car impact raises one crash crime', crashes === 1, crashes);
      t.check('police witnessing the parked-car crash give a star', P.stars >= 1, P.heat);

      stage(6);
      t.push(0);
      other.mode = 'loose';
      other.vx = -dx * 9; other.vy = -dy * 9;
      await t.wait(1, { brake: true });
      t.check('another car hitting the stopped player does not blame the player', crashes === 0 && P.stars === 0, { crashes, stars: P.stars });
    } finally {
      P.sees = sees; P.crime = crime;
      t.set({ stars: 0 });
    }
  },
} satisfies Scenario;
