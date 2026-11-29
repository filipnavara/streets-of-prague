import type { Scenario } from '../src/testkit.ts';
import type { Police } from '../src/police.ts';
import type { Car } from '../src/car.ts';

// Until 28 Nov every car after you drove at you, or along the way you'd gone, so a chase was
// a line of police cars on your tail. Now, with two or more after you while you drive, the
// nearest stays on your tail and the others race to places ahead on the way you're driving,
// ones they'd get to first, and wait for you there (Police.cutOff).
//
// Staged: one car behind you, and one off to the side (level with you or ahead) whose way to you as you are would
// bring it onto your road behind you, but which has a way round to your road ahead. You
// drive on at a steady 29 km/h (moved along the street rather than driven, so that a police
// car meeting you doesn't stop you there and then).
export default {
  title: 'Police: with two cars after you, one stays on your tail and the other goes round to cut you off ahead',
  async run(t) {
    const g = window.__drive as { police: Police; car: Car | null; loose: Car[]; simulate: (dt: number, ctl?: object) => void };
    const P = g.police;
    const kit = t as unknown as { unhurt: boolean; paused: boolean };
    // Long straights in grids of streets.
    const places: [number, number, number, number][] = [
      [50.07560, 14.44150, 50.07700, 14.45600], // Korunní, eastwards from Náměstí Míru
      [50.07850, 14.44000, 50.07700, 14.45500], // Vinohradská
      [50.07900, 14.44000, 50.07800, 14.45200], // Mánesova
      [50.07700, 14.43300, 50.07570, 14.44200], // Římská
      [50.07700, 14.41900, 50.07520, 14.43000], // Žitná
      [50.07550, 14.41900, 50.07450, 14.42900], // Ječná
    ];
    const V = 8, spawn = P.spawn;
    P.spawn = () => false;
    kit.unhurt = true;
    try {
      let c: Car | null = null, tail = null, side = null, fx = 1, fy = 0;
      const ahead = (q: { x: number; y: number }) => (q.x - c!.x) * fx + (q.y - c!.y) * fy;
      const across = (q: { x: number; y: number }) => Math.abs(-(q.x - c!.x) * fy + (q.y - c!.y) * fx);
      let where = '';
      for (const [la, lo, lb, ln] of places) {
        kit.paused = false;
        await t.go([la, lo], { heading: 90 - (Math.atan2(lb - la, (ln - lo) * 0.64) * 180) / Math.PI });
        t.time('14:00');
        t.weather('clear');
        t.empty();
        try { await t.drive('sedan'); } catch { continue; }
        kit.paused = true;
        P.blockT = 999; // (no roadblocks: only the two cars)
        c = g.car!;
        const [ex, ey] = t.toLocal([lb, ln]);
        // On the street you're on, the way of the far end.
        const dx = ex - c.x, dy = ey - c.y, dl = Math.hypot(dx, dy);
        const st0 = P.streetAlong(c.x, c.y, dx / dl, dy / dl, 15);
        if (!st0) continue;
        const q0 = st0.e.mid.at(st0.s), fw = Math.cos(q0.ang - Math.atan2(dy, dx)) > 0;
        [c.x, c.y, c.h] = [q0.x, q0.y, fw ? q0.ang : q0.ang + Math.PI];
        fx = Math.cos(c.h); fy = Math.sin(c.h);
        c.vx = fx * V; c.vy = fy * V;
        t.set({ stars: 3 });
        P.reset();
        tail = P.dispatch(c.x - fx * 25, c.y - fy * 25, c.h);
        const me = { x: c.x, y: c.y, z: 0, level: 0, vx: fx * V, vy: fy * V, speed: V, car: c, air: false, riding: false };
        P.seen = true;
        for (let k = 0; k < 600 && !side; k++) {
          const a = -40 + (k % 20) * 10, s = (k % 2 ? 1 : -1) * (40 + Math.floor(k / 40) * 8);
          const st = P.nearestStreet(c.x + fx * a - fy * s, c.y + fy * a + fx * s, 12);
          if (!st) continue;
          const q = st.e.mid.at(st.s);
          if (across(q) < 40 || ahead(q) < -40 || ahead(q) > 150 || P.cars.some((p) => Math.hypot(p.car.x - q.x, p.car.y - q.y) < 30)) continue;
          // (In the clear: not in among the parked cars.)
          if (g.loose.some((o) => Math.hypot(o.x - q.x, o.y - q.y) < 6) || Array.from({ length: 12 }, (_, j) => j).some((j) => P.blocked(q.x + Math.cos(j * 0.52) * 2.6, q.y + Math.sin(j * 0.52) * 2.6))) continue;
          // (Its way to you as you are now comes onto your road behind you.)
          const to = P.route(q.x, q.y, c.x, c.y, true, [0, 0]);
          if (!to) continue;
          let d = 0;
          while (d < to.length && across(to.at(d)) > 8) d += 4;
          if (ahead(to.at(d)) > -10) continue;
          const p = P.dispatch(q.x, q.y, q.ang);
          P.cutOff(me);
          // (A place on the straight ahead, so you get there by driving straight on.)
          if (p.cut && across({ x: p.cut[0], y: p.cut[1] }) < 6) { side = p; p.cut = undefined; } else P.cars.splice(P.cars.indexOf(p), 1);
        }
        if (side) { where = `${la}, ${lo}`; break; }
      }
      if (!t.check('a car off to the side, with a way round to your road ahead of you', !!side)) return;
      // Which goes where.
      const me = { x: c!.x, y: c!.y, z: 0, level: 0, vx: fx * V, vy: fy * V, speed: V, car: c!, air: false, riding: false };
      P.cutOff(me);
      const cut = side!.cut, way = side!.path;
      t.check('the nearer stays on your tail', !tail!.cut);
      if (!t.check('the other goes ahead to cut you off', !!cut && !!way)) return;
      const place = { x: cut![0], y: cut![1] };
      t.check('to a place on your road ahead of you', ahead(place) > 40 && across(place) < 10, { ahead: Math.round(ahead(place)), across: Math.round(across(place)) });
      // Where its way there first comes onto your road (its way to you came on behind you).
      let d = 0;
      while (d < way!.length && across(way!.at(d)) > 8) d += 4;
      t.check('by a way that comes onto your road in front of you, not behind', ahead(way!.at(d)) > 20, { where, comesOn: Math.round(ahead(way!.at(d))), way: Math.round(way!.length) });

      // And it gets there first. (You moved along the street at a steady speed.)
      P.cutT = 1.5; // (cutOff looks again in a moment, as in the game)
      const aim = { h: c!.h };
      let px = c!.x, py = c!.y, first = false, secs = 0, nearest = Infinity;
      const start = Math.hypot(side!.car.x - place.x, side!.car.y - place.y);
      for (let i = 0; i < 20 * 60; i++, secs += 1 / 60) {
        // (Along the street, straight on over the crossings.)
        const st = P.streetAlong(px, py, Math.cos(aim.h), Math.sin(aim.h), 6);
        if (st && Math.abs(Math.cos(st.e.mid.at(st.s).ang - aim.h)) > 0.95) { const a = st.e.mid.at(st.s).ang; aim.h = Math.cos(a - aim.h) > 0 ? a : a + Math.PI; }
        px += Math.cos(aim.h) * V / 60; py += Math.sin(aim.h) * V / 60;
        g.simulate(1 / 60);
        const cc = c!;
        cc.x = px; cc.y = py; cc.h = aim.h; cc.vx = Math.cos(aim.h) * V; cc.vy = Math.sin(aim.h) * V;
        const car = Math.hypot(side!.car.x - place.x, side!.car.y - place.y), you = Math.hypot(px - place.x, py - place.y);
        nearest = Math.min(nearest, car);
        // There, or somewhere else on your road ahead of you (it may find a better place as
        // you come on).
        if (car < 16 || (ahead(side!.car) > 15 && across(side!.car) < 6)) { first = true; break; }
        if (you < 15) break;
      }
      t.check('and gets onto your road ahead of you before you get there', first,
        { secs: +secs.toFixed(1), from: Math.round(start), nearest: Math.round(nearest), you: Math.round(Math.hypot(px - place.x, py - place.y)), ahead: Math.round(ahead(side!.car)), across: Math.round(across(side!.car)) });
    } finally {
      kit.paused = false;
      P.spawn = spawn;
      t.set({ stars: 0 });
    }
  },
} satisfies Scenario;
