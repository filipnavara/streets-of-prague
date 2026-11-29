import type { Scenario } from '../src/testkit.ts';
import type { Police } from '../src/police.ts';

// Until 28 Nov a crime the police didn't see was always phoned in, whether anyone was about
// or not, and for a third of what it was worth, so a carjacking or a shot nobody from the
// police saw never came to a star. Now it takes somebody who saw it (or heard it: a shot, a
// blast) to phone it in, the sooner the more of them; a serious crime counts in full, a
// minor one for a third; and the caller says which way you went.
export default {
  title: 'Police: a crime they didn’t see is phoned in by whoever saw or heard it, in full if it’s serious, with the way you went',
  async run(t) {
    await t.go('karlak', { heading: 0 });
    t.time('14:00');
    t.weather('clear');
    t.set({ stars: 0 });
    t.empty();
    await t.wait(1);
    const g = window.__drive as { police: Police; walker: { x: number; y: number }; grid: { at: (x: number, y: number) => number } };
    const P = g.police, w = g.walker;
    if (!t.check('no police in sight', !P.sees(w.x, w.y))) return;
    const at = { x: w.x, y: w.y };
    // Someone standing by in plain view, and someone round a corner well away.
    const ring = (r: number) => Array.from({ length: 32 }, (_, i) => [at.x + Math.cos(i * 0.2) * r, at.y + Math.sin(i * 0.2) * r] as [number, number]);
    const by = ring(8).find(([x, y]) => !P.blocked(x, y) && P.clear(x, y, at.x, at.y));
    const round = [70, 80, 90].flatMap(ring).find(([x, y]) => !P.blocked(x, y) && !P.clear(x, y, at.x, at.y));
    if (!t.check('someone by, and somewhere out of view', !!by && !!round)) return;
    const onlookers = P.onlookers, spawn = P.spawn;
    P.spawn = () => false;
    const call = (who: [number, number][], kind: Parameters<Police['crime']>[0]) => {
      P.reports = [];
      P.heat = 0;
      P.onlookers = () => who;
      P.crime(kind, at.x, at.y);
      return P.reports[0];
    };
    try {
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
    } finally {
      P.onlookers = onlookers;
      P.spawn = spawn;
      t.set({ stars: 0 });
    }
  },
} satisfies Scenario;
