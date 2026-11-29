import type { Scenario } from '../src/testkit.ts';
import type { Police } from '../src/police.ts';
import type { Car } from '../src/car.ts';

// The user saw (26 Nov) a police car driving along behind them with the driver's door
// open. Shot at or rammed while it was moving, its officer got out at once, and the
// empty car rolled on with the door open. Now it pulls up first and they get out then.
export default {
  title: 'Police stop before officers get out and wait for doors to shut before driving or returning to patrol',
  async run(t) {
    await t.go('karlak', { heading: 0 });
    t.time('14:00');
    t.weather('clear');
    t.set({ stars: 0 });
    t.empty();
    const g = window.__drive as { police: Police; walker: { x: number; y: number }; simulate: (dt: number) => void };
    const P = g.police, w = g.walker;
    const open = (c: Car) => !!c.door && [0, 1, 2, 3].some((i) => c.door![i] > 0.05 || c.door![4 + i] > 0);
    try {
      t.set({ stars: 2 });
      // A police car coming along at 40 km/h, 60 m off.
      const p = P.dispatch(w.x - 60, w.y, 0), c = p.car;
      c.vx = 11;
      t.paused = true;
      for (let i = 0; i < 20; i++) g.simulate(1 / 60);
      const before = P.officers.length, speed = c.speed;
      P.crime('hitCop', c.x, c.y, c);
      const atOnce = P.officers.length - before;
      let rolling = 0, out = -1;
      for (let i = 0; i < 8 * 60; i++) {
        g.simulate(1 / 60);
        if (c.speed > 1.5 && open(c)) rolling = Math.max(rolling, c.speed);
        if (out < 0 && P.officers.length > before) out = i / 60;
      }
      t.paused = false;
      t.check('it was moving when it was hit', speed > 6, `${(speed * 3.6).toFixed(0)} km/h`);
      t.check('nobody jumps out of the moving car', atOnce === 0, `${atOnce} out at once`);
      t.check('it pulls up and the officer gets out', out > 0, out > 0 ? `${out.toFixed(1)} s later` : 'nobody got out');
      t.check('never moving with a door open', rolling === 0, rolling ? `${(rolling * 3.6).toFixed(0)} km/h with a door open` : 'shut while moving');

      // Returning to patrol used to hand an occupied car back to traffic while its
      // door was still open. Step simulation without rendering to cover off-camera cars.
      P.reset();
      t.set({ stars: 0 });
      const returned = P.dispatch(w.x - 60, w.y, 0).car;
      const rejoin = P.rejoin;
      let handedBack = 0, premature = false, movedOpen = false, boardedOpen = false;
      P.rejoin = function (car) {
        handedBack++;
        premature ||= open(car);
        return false; // keep the car under observation instead of handing it away
      };
      try {
        P.getOut(returned);
        returned.swing(0.5); // the door was visibly open before the camera turned away
        t.paused = true;
        for (let i = 0; i < 2 * 60; i++) {
          g.simulate(1 / 60);
          boardedOpen ||= !!returned.crew && open(returned);
          movedOpen ||= open(returned) && returned.speed > 0.1;
        }
        t.check('the officer boards while the door still needs to close', boardedOpen);
        t.check('the door finishes closing without any render calls', !returned.door);
        t.check('the car stays stopped while its door closes', !movedOpen);
        t.check('patrol handoff happens only with closed doors', handedBack > 0 && !premature, { handedBack, premature });
      } finally {
        P.rejoin = rejoin;
      }
    } finally {
      t.paused = false;
      t.set({ stars: 0 });
      t.empty(false);
    }
  },
} satisfies Scenario;
