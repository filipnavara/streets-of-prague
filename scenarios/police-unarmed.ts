import type { Scenario } from '../src/testkit.ts';
import type { Police, Officer } from '../src/police.ts';
import type { Car } from '../src/car.ts';

// The user wrote (8 Dec) that from three stars officers stood and shot at you on foot,
// which makes no sense when you have no gun, and that they stopped trying to tackle you.
// Now an unarmed player on foot is run down and tackled at any number of stars; the
// shooting is for someone driving (while the car moves) or carrying a pistol, and then
// the officer nearest you still comes in to take you.
export default {
  title: 'Police shoot only at a moving car or an armed player; unarmed on foot they run you down',
  async run(t) {
    await t.go('staromak', { heading: 0 });
    t.time('14:00');
    t.weather('clear');
    t.set({ stars: 0 });
    t.empty();
    const g = window.__drive as { police: Police; walker: { x: number; y: number; h: number }; simulate: (dt: number, ctl?: object) => void };
    const P = g.police, w = g.walker;
    let shots = 0;
    const onShot = P.onShot;
    P.onShot = (...a) => { shots++; onShot(...a); };
    const spawn = P.spawn;
    P.spawn = () => false;
    const kit = t as unknown as { unarrested: boolean };
    const home = { x: w.x, y: w.y };
    // Two officers out of a car beside you, `r` m off and in sight, at three stars.
    const ready = (r: number) => {
      for (const o of [...P.officers]) { o.gone = true; P.dismiss(o); }
      P.officers = [];
      P.reset();
      P.heat = 9.5;
      P.lose = 0;
      const st = P.nearestStreet(w.x, w.y, 80);
      const q = st!.e.mid.at(st!.s);
      const c = P.dispatch(q.x, q.y, q.ang);
      const out: Officer[] = [];
      for (const a of [0.4, -0.4]) {
        P.getOut(c.car);
        const o = P.officers[P.officers.length - 1];
        // In the open, r m off on a clear line.
        let best = 0;
        for (let i = 0; i < 24; i++) {
          const h = a + (i * Math.PI) / 12, x = w.x + Math.cos(h) * r, y = w.y + Math.sin(h) * r;
          if (P.walkable(w.x, w.y, x, y) && P.clear(w.x, w.y, x, y)) { best = h; break; }
        }
        Object.assign(o, { x: w.x + Math.cos(best) * r, y: w.y + Math.sin(best) * r, out: 0 });
        out.push(o);
      }
      return out;
    };
    // `s` seconds standing still (no arrest), counting shots; the nearest officer's least
    // distance from you.
    const stand = (s: number) => {
      shots = 0;
      let near = Infinity;
      t.paused = true;
      kit.unarrested = true;
      try {
        for (let i = 0; i < s * 60; i++) {
          Object.assign(w, home);
          g.simulate(1 / 60, {});
          for (const o of P.officers) near = Math.min(near, Math.hypot(o.x - w.x, o.y - w.y));
        }
      } finally { t.paused = false; kit.unarrested = false; }
      return near;
    };
    try {
      const st = P.nearestStreet(w.x, w.y, 80);
      if (!t.check('a street for the police', !!st)) return;

      // Unarmed on foot, three stars, officers 15 m off: no shots, they come to you.
      t.gun(false);
      ready(15);
      if (!t.check('three stars', P.stars === 3, `${P.stars}`)) return;
      let near = stand(4);
      t.check('unarmed on foot: they don’t shoot', shots === 0, `${shots} shots`);
      t.check('they come up to you instead', near < 2, `${near.toFixed(1)} m`);

      // With a pistol: they shoot, and the nearest still comes in.
      t.gun(true);
      ready(15);
      near = stand(4);
      t.check('armed on foot: they shoot', shots > 0, `${shots} shots`);
      t.check('one of them still comes in to take you', near < 2, `${near.toFixed(1)} m`);
      t.gun(false);

      // In a car you've stopped: they come to your door rather than shoot.
      const car = await t.drive('hatch');
      ready(15);
      const doorNear = (() => {
        shots = 0;
        let d = Infinity;
        t.paused = true;
        kit.unarrested = true;
        try {
          for (let i = 0; i < 4 * 60; i++) {
            g.simulate(1 / 60, { brake: 1 });
            const c = car as unknown as Car;
            for (const o of P.officers) d = Math.min(d, Math.hypot(o.x - c.x, o.y - c.y));
          }
        } finally { t.paused = false; kit.unarrested = false; }
        return d;
      })();
      t.check('stopped in a car: no shots', shots === 0, `${shots} shots`);
      t.check('they come to your car', doorNear < 3.5, `${doorNear.toFixed(1)} m`);
    } finally {
      t.gun(false);
      P.onShot = onShot;
      P.spawn = spawn;
      t.set({ stars: 0 });
    }
  },
} satisfies Scenario;
