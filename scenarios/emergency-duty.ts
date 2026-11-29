import type { Scenario } from '../src/testkit.ts';
import type { Police } from '../src/police.ts';

// A player wrote (19 Nov) that in an ambulance or a fire engine the police should leave
// you be, and that the blue lights should go on and off. Now X goes lights, lights and
// siren, off; and in a fire engine or an ambulance higher stars go faster, and
// while you're not wanted speeding is let go and a crash counts for less.
export default {
  title: 'Ambulance and fire engine: blue lights on X; the police go easier on you',
  async run(t) {
    t.time('14:00');
    t.weather('clear');
    const g = window.__drive as { police: Police; car: import('../src/car.ts').Car | null };
    const P = g.police;
    const sees = P.sees;
    // Exercise speeding checks without driving 120 m through parked cars: crashes
    // now correctly earn a star even when speeding itself is exempt.
    const speeding = (c: NonNullable<typeof g.car>, duty: boolean) => {
      for (let i = 0; i < 8; i++) P.update(0.5, {
        x: c.x, y: c.y, z: P.height(c.x, c.y, c), level: c.level ?? 0,
        vx: Math.cos(c.h) * 110 / 3.6, vy: Math.sin(c.h) * 110 / 3.6,
        speed: 110 / 3.6, car: c, air: false, riding: false, duty,
      });
    };
    const unhurt = t.unhurt;
    t.unhurt = true;
    try {
      for (const type of ['ambulance', 'fire'] as const) {
        t.exit();
        await t.go('staromak', { heading: 0 });
        t.empty();
        await t.drive(type);
        const c = g.car!;
        t.set({ stars: 0 });
        P.heat = 0;
        t.check(`${type}: lights on when you take it`, t.policeLights(c));
        t.check(`${type}: X adds the siren`, t.beacon() === 'siren' && t.policeLights(c));
        t.check(`${type}: X again turns them off`, t.beacon() === 'off' && !t.policeLights(c));
        t.check(`${type}: and on again`, t.beacon() === 'lights' && t.policeLights(c));

        // Speeding past the police, who see everything for this.
        P.sees = () => true;
        speeding(c, true);
        t.check(`${type}: speeding is let go while not wanted`, P.heat === 0, P.heat);
        t.push(0);

        // A witnessed crash always gets a response, even in an emergency vehicle.
        P.crime('wreck', c.x, c.y);
        t.check(`${type}: a witnessed crash gets a star`, t.probe().stars === 1, P.heat);
        P.heat = 0;
        P.crime('knock', c.x, c.y);
        t.check(`${type}: knocking someone over still counts for less`, P.heat > 0 && P.heat < 1 && t.probe().stars === 0, P.heat);
        const was = P.heat;
        await t.wait(2);
        t.check(`${type}: and drains away`, P.heat < was, { was, now: P.heat });

        // Above the first star, emergency vehicles still lose stars three times faster.
        P.heat = 0;
        P.crime('carjack', c.x, c.y);
        t.check(`${type}: the carjack still gets a star`, t.probe().stars === 1);
        P.sees = () => false;
        P.heat = 4;
        P.lose = 0;
        let s = 0;
        while (t.probe().stars > 1 && s < 6) { await t.wait(0.5); s += 0.5; }
        t.check(`${type}: two stars fall to one within 5 s out of sight`, t.probe().stars === 1 && s <= 5, s);
        await t.wait(6);
        t.check(`${type}: the first star allows time for a response`, t.probe().stars === 1, P.lose);
        P.sees = sees;
        t.exit();
      }

      // An ordinary car gets none of it.
      await t.go('staromak', { heading: 0 });
      t.empty();
      await t.drive('hatch');
      t.set({ stars: 0 });
      P.heat = 0;
      P.sees = () => true;
      speeding(g.car!, false);
      t.check('hatch: speeding still gets a star', t.probe().stars === 1, P.heat);
    } finally {
      P.sees = sees;
      t.unhurt = unhurt;
      t.set({ stars: 0 });
    }
  },
} satisfies Scenario;
