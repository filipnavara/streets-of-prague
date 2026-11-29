import type { Scenario } from '../src/testkit.ts';
import type { Police } from '../src/police.ts';
import type { Crowd } from '../src/people.ts';

// Until 28 Nov a crime the police didn't see was always phoned in, whether anyone was about
// or not, and for a third of what it was worth, so a carjacking or a shot nobody from the
// police saw never came to a star. Now it takes somebody who saw it (or heard it: a shot, a
// blast) to phone it in, including victims on the ground. Every report gets at least
// one star, and the first star lasts long enough for dispatch and arrival.
export default {
  title: 'Police: victims report crimes, every report gets a star, and dispatch has time to respond',
  async run(t) {
    await t.go('karlak', { heading: 0 });
    t.time('14:00');
    t.weather('clear');
    t.set({ stars: 0 });
    t.empty();
    await t.wait(1);
    const g = window.__drive as { police: Police; crowd: Crowd; walker: { x: number; y: number }; grid: { at: (x: number, y: number) => number } };
    const P = g.police, w = g.walker;
    if (!t.check('no police in sight', !P.sees(w.x, w.y))) return;
    const at = { x: w.x, y: w.y };
    // Someone standing by in plain view, and someone round a corner well away.
    const ring = (r: number) => Array.from({ length: 32 }, (_, i) => [at.x + Math.cos(i * 0.2) * r, at.y + Math.sin(i * 0.2) * r] as [number, number]);
    const by = ring(8).find(([x, y]) => !P.blocked(x, y) && P.clear(x, y, at.x, at.y));
    const round = [70, 80, 90].flatMap(ring).find(([x, y]) => !P.blocked(x, y) && !P.clear(x, y, at.x, at.y));
    if (!t.check('someone by, and somewhere out of view', !!by && !!round)) return;
    const onlookers = P.onlookers, spawn = P.spawn, spawnT = P.spawnT;
    P.spawnT = Infinity; // no ambient patrols taking the call before dispatch
    P.spawn = () => false;
    const call = (who: [number, number][], kind: Parameters<Police['crime']>[0]) => {
      P.reports = [];
      P.heat = 0;
      P.onlookers = () => who;
      P.crime(kind, at.x, at.y);
      return P.reports[0];
    };
    try {
      // Exercise main.ts's real witness callback with only the knocked-down victim.
      const victim = g.crowd.spawnAt(by![0], by![1]);
      g.crowd.knock(victim, 0, 0);
      const people = g.crowd.people;
      try {
        g.crowd.people = [victim];
        P.crime('carjack', at.x, at.y);
        t.check('a knocked-down victim can report without other witnesses', P.reports.length === 1 && victim.state === 'down');
      } finally {
        g.crowd.people = people;
      }
      t.check('nobody about, nobody calls', !call([], 'carjack') && P.heat === 0);
      const jack = call([by!], 'carjack'), wreck = call([by!], 'wreck');
      t.check('a carjacking someone saw is phoned in, enough for a star', !!jack && jack.heat >= 1, jack && { heat: jack.heat });
      t.check('a wrecked car only counts a little', !!wreck && wreck.heat < 0.5, wreck && { heat: wreck.heat });
      const one = call([by!], 'knock')?.t ?? 0;
      const crowd = ring(6).filter(([x, y]) => !P.blocked(x, y) && P.clear(x, y, at.x, at.y)).slice(0, 9);
      const many = call(crowd, 'knock')?.t ?? Infinity;
      t.check('more people saw it, it’s phoned in sooner', one >= 10 && many <= 8, { one: +one.toFixed(1), many: +many.toFixed(1), people: crowd.length });
      t.check('round the corner, nobody sees a carjacking', !call([round!], 'carjack'));
      t.check('but they hear a shot', !!call([round!], 'gunfire'));

      // You drive off; the call comes in, and they look the way you went.
      const r = call([by!], 'carjack');
      const away = Array.from({ length: 72 }, (_, i) => [at.x + Math.cos(i * 0.35) * (110 + i), at.y + Math.sin(i * 0.35) * (110 + i)]).find(([x, y]) => g.grid.at(x, y) === 0);
      if (!t.check('somewhere to go', !!r && !!away)) return;
      [w.x, w.y] = away!;
      r!.t = 0.05;
      await t.wait(0.3);
      const s = P.search, ux = (away![0] - at.x) / Math.hypot(away![0] - at.x, away![1] - at.y), uy = (away![1] - at.y) / Math.hypot(away![0] - at.x, away![1] - at.y);
      t.check('wanted once it’s phoned in', t.probe().stars >= 1, t.probe().stars);
      t.check('they search from where it happened, the way you went', !P.seen && !!s && Math.hypot(s.x - at.x, s.y - at.y) < 1 && s.hx * ux + s.hy * uy > 0.9,
        s && { seen: P.seen, off: Math.round(Math.hypot(s.x - at.x, s.y - at.y)), along: +(s.hx * ux + s.hy * uy).toFixed(2) });

      const sees = P.sees;
      P.sees = () => false;
      try {
        // Advance police alone: the staged escape above bypassed normal tile loading.
        // Long whole-world waits there would respawn pedestrians outside the walk graph.
        const wait = (seconds: number) => {
          for (let i = 0; i < Math.round(seconds * 60); i++) P.update(1 / 60, {
            x: w.x, y: w.y, z: P.height(w.x, w.y), level: 0,
            vx: 0, vy: 0, speed: 0, car: null, air: false, riding: false,
          });
        };
        // Keep the real dispatch countdown, replacing only vehicle creation.
        P.reset();
        t.empty();
        P.heat = 1;
        P.lose = 0;
        let sent = 0;
        P.spawn = () => { sent++; return true; };
        P.sendT = null;
        wait(21);
        t.check('dispatch gets its full delay before the first star expires', sent > 0 && P.stars === 1, { sent, stars: P.stars });
        wait(20);
        t.check('the first star still clears after 40 seconds unseen', P.stars === 0, P.stars);
        P.spawn = () => false;
        for (const kind of ['wreck', 'fareDodge', 'knock', 'carjack', 'gunfire'] as const) {
          P.cool = {};
          const report = call([by!], kind);
          if (!t.check(`${kind}: a report is queued`, !!report)) continue;
          report.t = 0.01;
          wait(0.05);
          t.check(`${kind}: one report gives at least one star`, P.stars >= 1, P.heat);
        }
        P.lose = 39;
        P.reports.push({ heat: 0.3, x: at.x, y: at.y, t: 0.01 });
        wait(2);
        t.check('a fresh report restarts the escape timer', P.stars >= 1 && P.lose < 3, { stars: P.stars, lose: P.lose });
      } finally {
        P.sees = sees;
      }
    } finally {
      P.onlookers = onlookers;
      P.spawn = spawn;
      P.spawnT = spawnT;
      t.set({ stars: 0 });
    }
  },
} satisfies Scenario;
