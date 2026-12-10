import type { Scenario } from '../src/testkit.ts';
import type { Police } from '../src/police.ts';

// Until 8 Dec a police car after you on foot drove to the kerb where you'd been and
// crawled along behind you, and its officer, once out, couldn't keep up with you running
// (6.4 m/s against your 7.5) while the empty car stood waiting. Now the car makes for
// where you'll be, passes you if you're running off along its street and lets the officer
// out in your way; an officer you outrun goes back to the car, which comes after you again.
export default {
  title: 'Police after you on foot: the car gets ahead of you and the officer cuts you off',
  async run(t) {
    const g = window.__drive as { police: Police; walker: { x: number; y: number; h: number }; simulate: (dt: number, ctl?: object) => void };
    const P = g.police, w = g.walker;
    const kit = t as unknown as { unarrested: boolean };
    // (Each run is checked as done; the test is two of the three ending in a tackle or a
    // hold. A run where the police never get sight of you is a fair escape.)
    let catches = 0;
    const runs: string[] = [];
    for (const [place, head] of [['karlak', 0], ['vodickova', 180], ['vodickova', 0]] as const) {
      for (let i = 0; i < 30 && t.arrested(); i++) await t.wait(1);
      await t.settled();
      await t.go(place, { heading: head });
      t.time('14:00');
      t.weather('clear');
      t.set({ stars: 0 });
      await t.wait(1);
      // A way 400 m off along the streets, roughly the way you face.
      // (The first of a few points that is near a street.)
      let way: ReturnType<Police['route']> = null;
      for (const [r, off] of [[400, 0], [350, 20], [350, -20], [300, 35], [300, -35]]) {
        const a = ((head + off) * Math.PI) / 180;
        way = P.route(w.x, w.y, w.x + Math.sin(a) * r, w.y + Math.cos(a) * r, true);
        if (way && way.length > 300) break;
      }
      if (!t.check(`${place} ${head}°: a way to run`, !!way && way.length > 300, `${Math.round(way?.length ?? 0)} m`)) continue;
      t.set({ stars: 2 });
      // The game's own dispatch, until its car is about 120 m off.
      for (let i = 0; i < 80 && !(P.cars[0] && Math.hypot(P.cars[0].car.x - w.x, P.cars[0].car.y - w.y) < 120); i++) await t.wait(0.5);
      if (!t.check(`${place} ${head}°: a police car came`, P.cars.length > 0)) continue;
      // Run along the way, steering a few metres ahead, for up to 40 s.
      let s = 0, caught: string | null = null, at = 0;
      const trace: string[] = [];
      t.paused = true;
      kit.unarrested = false;
      try {
        for (let i = 0; i < 60 * 40 && s < way!.length - 5 && !caught; i++) {
          while (s < way!.length - 1 && Math.hypot(way!.at(s).x - w.x, way!.at(s).y - w.y) < 4) s += 1;
          const q = way!.at(s);
          w.h = Math.atan2(q.y - w.y, q.x - w.x);
          g.simulate(1 / 60, { move: 1, run: true });
          caught = t.arrested();
          at = i / 60;
          if (i % 120 === 0) trace.push(`${i / 60}s ${P.seen ? 'seen' : 'unseen'} ${P.cars.map((p) => `car ${Math.round(Math.hypot(p.car.x - w.x, p.car.y - w.y))}m ${p.car.speed.toFixed(0)}m/s${p.car.crew ? '' : ' empty'}${p.calm ? ' calm' : ''}`).join(' ')} ${P.officers.map((o) => `officer ${Math.round(Math.hypot(o.x - w.x, o.y - w.y))}m${o.back ? ' back' : ''}`).join(' ')}`);
        }
      } finally { t.paused = false; }
      if (caught) catches++;
      runs.push(caught ? `${place} ${head}°: ${caught} after ${at.toFixed(1)} s` : `${place} ${head}°: free`);
      t.check(`${place} ${head}°: a run (caught or not)`, true, caught ? `${caught} after ${at.toFixed(1)} s, ${Math.round(s)} m` : `free after ${Math.round(s)} m; ${trace.join(' | ')}`);
    }
    t.check('running along the street, they catch you in two runs of three', catches >= 2, runs.join('; '));
    for (let i = 0; i < 30 && t.arrested(); i++) await t.wait(1);
    await t.settled();
    t.set({ stars: 0 });
  },
} satisfies Scenario;
