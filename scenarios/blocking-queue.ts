import type { Scenario } from '../src/testkit.ts';
import type { Car } from '../src/car.ts';
import type { Traffic } from '../src/traffic.ts';

// You stand in the lane in Resslova at night and a queue builds up behind you
// (the user's "drivers are too polite" report, 13 Nov 2026).
export default {
  title: 'Drivers held up behind you in a queue honk too, and go round you after a while',
  async run(t) {
    await t.go([50.07581, 14.41882], { heading: 98 });
    t.time('20:54');
    t.weather('clear');
    t.season('07-15');
    t.set({ health: 100 });
    const traffic = (window.__drive as { traffic: Traffic }).traffic, random = traffic.r;
    const me0 = t.where();
    const edge = traffic.g.edges.filter(e => e.path.length > 70 && Math.cos(e.path.at(0).ang + .14) > .9)
      .sort((a, b) => Math.hypot(a.path.at(a.path.length / 2).x - me0.x, a.path.at(a.path.length / 2).y - me0.y)
        - Math.hypot(b.path.at(b.path.length / 2).x - me0.x, b.path.at(b.path.length / 2).y - me0.y))[0];
    if (!t.check('a long eastbound lane nearby', !!edge && Math.hypot(edge.path.at(0).x - me0.x, edge.path.at(0).y - me0.y) < 180)) return;
    try {
      t.empty();
      // Two known drivers, separated on the same real lane. Hold the leader long
      // enough for a follower's normal horn delay; the random policy also permits
      // quiet drivers, which a test requiring two horns must not select by chance.
      traffic.r = () => .7;
      const lead = traffic.spawn(null, [edge], 'sedan');
      traffic.r = () => .4;
      const follower = traffic.spawn(null, [edge], 'taxi');
      if (!t.check('two drivers staged in one lane', !!lead && !!follower) || !lead || !follower) return;
      lead.cruise = follower.cruise = 1.25;
      traffic.r = () => .5;
      const c = lead.car;
      // Far enough ahead for the leader to stop normally.
      t.standAhead(c, c.spec.L / 2 + 18);
      const me = t.where(), hx = Math.cos(c.h), hy = Math.sin(c.h);
      const honks = t.watchHonks(), drivers = t.trafficAgents();
      // Who stood queued in your lane behind you, and who of them then got past you.
      const behind = new Set<Car>(), past = new Set<Car>();
      let shot = false;
      for (let i = 0; i < 500; i++) {
        await t.wait(0.1);
        t.stand([me.lat, me.lon]);
        for (const a of drivers) {
          const k = a.car, along = (k.x - me.x) * hx + (k.y - me.y) * hy, across = (k.x - me.x) * hy - (k.y - me.y) * hx;
          if (Math.cos(k.h - c.h) < 0.7 || Math.abs(across) > 6) continue;
          if (along < -2 && along > -40 && Math.abs(across) < 1.8 && k.speed < 0.5) behind.add(k);
          else if (along > k.spec.L / 2 + 2 && behind.has(k)) past.add(k);
        }
        if (i === 120) await t.shot('blocking-queue-wait');
        if (past.size && !shot) { shot = true; await t.shot('blocking-queue-round'); }
      }
      const honkers = new Map<Car, number>();
      for (const k of honks.cars) honkers.set(k, (honkers.get(k) ?? 0) + 1);
      const said = { honkers: [...honkers].map(([k, n]) => `${k.type}×${n}`), past: [...past].map((k) => k.type), queued: behind.size };
      t.check('both drivers queue up behind you', behind.has(c) && behind.has(follower.car), said);
      t.check('the drivers queued behind you honk, not only the first', honkers.has(c) && honkers.has(follower.car), said);
      t.check('and they go round you', past.has(c) && past.has(follower.car), said);
      t.check('and nobody runs you over', t.probe().health === 100, { health: t.probe().health });
    } finally {
      traffic.r = random;
      t.empty();
      t.empty(false);
    }
  },
} satisfies Scenario;
