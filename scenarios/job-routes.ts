import { Car } from '../src/car.ts';
import { regulars, taxis, couriers, developers } from '../src/campaign.ts';
import { Missions, type MissionWorld } from '../src/missions.ts';
import { Wallet } from '../src/money.ts';
import { activities, encounters } from '../src/sideJobs.ts';
import { setPieces } from '../src/setPieces.ts';
import type { TrafficAgent } from '../src/traffic.ts';
import type { Scenario } from '../src/testkit.ts';
import type { Trams } from '../src/trams.ts';

// Absolute damage readings by step, with expected pay before the clock bonus.
const dents: Record<string, { damage: Record<number, number>; pay: number }[]> = {
  'presidential-treatment': [
    { damage: { 1: 10, 3: 15 }, pay: 2325 },
    { damage: { 1: 9.75, 5: 9.76 }, pay: 2456 },
    { damage: { 1: 10, 5: 22 }, pay: 2210 },
  ],
  contraband: [{ damage: { 1: 10 }, pay: 1050 }],
  'keg-almighty': [{ damage: { 1: 3, 2: 5, 3: 10 }, pay: 1700 }],
  repo: [{ damage: { 0: 20 }, pay: 1300 }, { damage: { 0: 20, 1: 32 }, pay: 1170 }],
  'airport-wars': [{ damage: { 1: 12 }, pay: 5220 }],
  'chop-shop': [{ damage: { 0: 20, 1: 32, 3: 12 }, pay: 1940 }],
};

// Walk the actual scripts and mission engine on a deterministic street grid.
// Stand in for traffic and pedestrians. Live boarding, police and the phone
// are exercised separately in job-tram-heist, job-wrong-skoda and job-campaign.
export default {
  title: 'Every campaign route reaches its payout and releases passengers, hired drivers and parcels',
  async run(t) {
    const { trams } = window.__drive as { trams: Trams };
    const defs = [...regulars, ...taxis, ...couriers, ...developers, ...setPieces, ...activities, ...encounters];
    const stops = Array.from({ length: 64 }, (_, i) => ({ x: (i % 8) * 275, y: (i >> 3) * 275, name: String(i) }));
    for (const def of defs) for (const test of [undefined, ...(dents[def.id] ?? [])]) {
      const agents: TrafficAgent[] = [], parked: Car[] = [];
      const wallet = new Wallet(new URLSearchParams());
      const before = wallet.balance;
      const credits: number[] = [];
      wallet.onEarn = (_, amount) => credits.push(amount);
      let stars = 0, parcel = false, snow = false;
      const foot = { x: 0, y: 0, h: 0 };
      let car: Car | null = def.id === 'mind-the-gap' ? null : new Car('sedan', () => .5);
      const people: { x: number; y: number; kept?: boolean }[] = [];
      const crowd = {
        people, walk:{edges:[{}]},
        spawnAt(x: number, y: number) { const p = { x, y, i:people.length }; people.push(p); return p; },
        retire(person: typeof people[number]) { people.splice(people.indexOf(person), 1); },
      };
      const world = {
        rng: () => .5, me: () => car ?? foot, car: () => car,
        wallet, crowd: () => crowd, standAt: (x: number, y: number) => [x, y],
        passengerKerb: () => null, parkAtKerb: () => true, free: () => true, offscreen: () => false, loaded: () => true, inMap: () => true,
        location: () => null, places: () => stops, sights: () => stops,
        parked: (x:number,y:number,r:number) => def.id==='parking-inspector' && r>100
          ? [30,42].map(offset=>new Car('sedan',()=>.5,x+offset,y,0)) : [], addCar: (c: Car) => parked.push(c), removeCar() {},
        trams: () => trams.list, tram: () => null, riding: () => null, railMetres: () => 0, transit: () => true,
        onFoot: () => !car, traffic: () => agents, route() {},
        send(type: string) {
          const a = { car: new Car(type, () => .5), speed: 0, route: { follow() {} } } as unknown as TrafficAgent;
          agents.push(a);
          return a;
        },
        untilDawn: () => 3000, night: () => true, snow() { snow = true; return () => { snow = false; }; },
        stars: () => stars, wanted: (n: number) => { stars = n; },
        parcel: (on: boolean) => { parcel = on; }, banner() {},
      } as unknown as MissionWorld;
      const m = new Missions(world, [def]);
      m.auto = false;
      if (!t.check(def.id + ' plans', m.start(def, undefined, false))) continue;
      const job = m.run!;
      let quote: number | undefined;
      for (let n = 0; m.run && n < 300; n++) {
        const run = m.run;
        stars = 0;
        if (run.mark && !run.cargo && run.mark !== car) car = run.mark;
        const damage = test?.damage[run.i];
        if (run.mark && damage !== undefined) run.mark.damage = damage;
        if (test && run.i === run.steps.length - 1 && quote === undefined) {
          // Wait away from delivery to check the price shown before arrival.
          world.me().x += 200;
          m.update(.5);
          quote = m.probe().pay;
          continue;
        }
        if (def.id === 'garage' && parked[0]) car = parked[0];
        if (def.id === 'derby') for (const c of parked) c.damage = 20;
        if (def.id === 'film-crew' && car) {
          // A continuous take, with no destination. Drive a quarter turn.
          car.h = Math.min(Math.PI/2, Math.max(0,n-4)*Math.PI/6);
          const speed = n<11 ? 10 : 0;
          car.vx = speed*Math.cos(car.h);
          car.vy = speed*Math.sin(car.h);
          car.x += car.vx*.5; car.y += car.vy*.5;
        }
        const to = m.target();
        const me = world.me();
        if (to) { me.x = to.x; me.y = to.y; }
        else if (def.id === 'mind-the-gap') me.x += 100;
        for (const a of agents) { a.car.x = me.x - 6 * Math.cos(me.h); a.car.y = me.y - 6 * Math.sin(me.h); }
        m.update(.5);
      }
      if (test) {
        const bonus = job.spare.reduce((sum, share) => sum + share * 200 / job.spare.length, 0);
        const expected = Math.round(test.pay + bonus);
        t.check(def.id + ' bills only new damage once', quote === test.pay && job.pay === quote &&
          m.progress.earned === expected && wallet.balance - before === expected, { test, quote, expected, credits });
      }
      t.check(def.id + ' pays exactly once and cleans up', m.progress.done[def.id] === 1 &&
        wallet.balance === before + m.progress.earned && (def.id === 'garage' ? !credits.length : credits.length === 1 && credits[0] === m.progress.earned)
        && !snow && !parcel && !people.some(p => p.kept) && !agents.some(a => a.hired), m.probe());
    }
  },
} satisfies Scenario;
