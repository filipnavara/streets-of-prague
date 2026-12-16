import type { Scenario } from '../src/testkit.ts';

export default {
  title: 'Collect the blue coupé in the Strahov parking lot and start the snowy descent',
  async run(t) {
    t.clearJobs();
    t.navTo();
    await t.onFoot();
    await t.go([50.082325, 14.38521]);
    t.stand([50.082325, 14.38521]);
    t.empty();
    t.weather('clear');
    const [x, y] = t.toLocal([50.082325, 14.385073]);
    try {
      t.startJob('first-snow');
      await t.wait(1);
      const car = t.jobCar();
      if (!car) throw Error('Missing First Snow coupé');
      t.check('blue coupé at the Strahov pin', car.type === 'coupe' && car.paint === '#33539a' && Math.hypot(car.x - x, car.y - y) < 1);
      const [gateX, gateY] = t.toLocal([50.080446, 14.385219]);
      const facing = () => {
        const c = t.jobCar();
        return !!c && Math.cos(c.h - Math.atan2(gateY - c.y, gateX - c.x)) > .9999;
      };
      t.check('faces the stadium walkway', facing());
      t.clearJobs();
      t.startJob('first-snow');
      await t.wait(.5);
      t.check('retry keeps the same downhill-facing coupé', t.jobCar() === car && facing());
      const original = car.spec;
      await t.enter(car);
      await t.wait(.6);
      t.check('pickup starts the slippery drive to the river', car.spec.weather === 1.65 && t.job().objective.includes('Janáčkovo'));
      const index = (lat: number, lon: number) => {
        const [a, b] = t.toLocal([lat, lon]);
        return t.navLine()?.pts.findIndex(([u, v]) => Math.hypot(u - a, v - b) < 6) ?? -1;
      };
      const first = index(50.080446, 14.385219);
      t.check('guidance crosses the walkway then the west gate', first >= 0 && index(50.079044, 14.385322) > first);
      await t.go([50.079108, 14.385428]);
      t.empty();
      await t.frames(55);
      const bridge = index(50.078305, 14.38689);
      t.check('over Motoristická then down Pod Stadiony', bridge >= 0 && index(50.077164, 14.387879) > bridge);
      await t.go([50.074836, 14.391367]);
      t.empty();
      await t.frames(55);
      const bend = index(50.074146, 14.389301);
      t.check('Zapova hairpin to Holečkova', bend >= 0 && index(50.073161, 14.392086) > bend, t.nav());
      // Malátova enters the search radius one tile before the river loads.
      // Keep that provisional route live until its last block is visible.
      await t.go([50.07617, 14.39881], { heading: 48 });
      await t.frames(55);
      await t.go([50.07818, 14.40215], { heading: 48 });
      const [rx, ry] = t.toLocal([50.078146, 14.408148]);
      const atRiver = () => {
        const end = t.navLine()?.pts.at(-1);
        return !!end && Math.hypot(end[0] - rx, end[1] - ry) < 5;
      };
      for (let i = 0; i < 80 && !atRiver(); i++) await t.frames(2);
      t.check('last block reaches the delivery radius', atRiver(), t.nav());
      t.clearJobs();
      t.check('cancellation restores the tyres', car.spec === original);
    } finally {
      t.clearJobs();
      await t.onFoot();
    }
  },
} satisfies Scenario;
