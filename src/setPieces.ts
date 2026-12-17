import { movingDay, vanFailure } from './movingDay.ts';
import { snowRoute } from './snowRoute.ts';
import { apart, lose, takeCar, type MissionDef, type Spot, type Step } from './missions.ts';
import { allowance, accompanied, begin, call, chapter, check, clock, deliver, developer, drive, film, follow, fragile, goal, guest, jarka, lada, parcel, stop, take } from './storySteps.ts';

const escape = (n: number) => lose(n, { goal: ['Lose the police'] });
const list = [
  ['mini', '#8e2447'], ['estate', '#184976'], ['van', '#fdfbf4'], ['suv', '#395036'],
  ['hatch', '#fac800'], ['coupe', '#c4141e'], ['pickup', '#403940'], ['sedan', '#b8bec4'],
  ['mini', '#7da237'], ['coupe', '#191929'],
];

// This one already has a driver. A slow stolen hatchback is still an
// ordinary traffic car, so the player must wait for it to stop and get in.
function stolen(at: Spot): Step {
  const thief = guest('hatch', 4);
  return {
    goal: ['Steal car 5 back from the thief near {name}', { name: at.name }],
    at: (_, run) => run.mark ?? at,
    begin: run => { run.mark = null; },
    tick(run, w, dt) {
      if (run.mark && w.car() === run.mark) {
        run.cargo = run.mark;
        run.pricedDamage = run.mark.damage;
        return true;
      }
      if (run.mark?.burnt) return ['The car is a wreck'];
      if (run.mark?.mode === 'loose') return false;
      if (apart(w.me(), run.mark ?? at) < 225) {
        run.mark = thief.update(w, dt, at, at) ?? null;
        if (run.mark) run.owned.add(run.mark);
      }
      return false;
    },
    end: (_, w) => thief.release(w),
  };
}

export function shoppingList(stops: Spot[], count: number): Step[] {
  const [yard, ...targets] = stops, steps: Step[] = [];
  for (let i = 0; i < count; i++) {
    const [type, paint] = list[i];
    const request = i === 7 ? 'Officer’s silver sedan at {name}'
      : i === 9 ? 'The boss’s black coupé at {name}'
      : 'Take car {n} at {name}';
    const collect = i === 4 ? stolen(targets[i]) : take(targets[i], type, paint, request, i + 1);
    // Some districts have fewer than ten named stops within the ring.
    // Leave enough time to reach an outlying fallback on foot.
    if (i && collect.limit) collect.limit = Math.max(collect.limit, allowance(yard, [targets[i]], 3.5, 65));
    steps.push(collect);
    if (i === 7 || i === 9) steps.push(escape(i === 7 ? 2 : 3));
    steps.push(deliver(yard, 'Park car {n} in the yard at {name}', i + 1));
  }
  return steps;
}

export const setPieces: MissionDef[] = [
  chapter('gone-in-60', 'Gone in 60 Czech Seconds', lada,
    'Ten cars for one yard. Finish before six in the morning. The chief and the boss will both be furious.',
    11, 8000, (w, stops) => {
      const [yard, ...targets] = stops;
      const minimum = targets.reduce((n, to) => n + allowance(yard, [to, yard], 10, 15), 90);
      if (w.untilDawn() && w.untilDawn() < minimum + 20) return null;
      const steps = shoppingList(stops, 10);
      steps[0] = begin(steps[0], run => { run.deadline = w.untilDawn() || 86400; });
      return steps;
    }, ['wrong-skoda']),
  chapter('quiet-on-set', 'Quiet on Set!', film,
    'We need a stunt driver. Hit three camera marks in the red coupé. The police are extras.',
    5, 2450, (_, [a, b, c, d, e]) => [
      take(a, 'coupe', '#cb271f', 'Collect the stunt car at {name}'),
      clock(drive(b, 'Camera {n}/3 at {name}'), allowance(a, [b, c, d], 9, 60)),
      drive(c, 'Camera {n}/3 at {name}', 2),
      drive(d, 'Camera {n}/3 at {name}', 3),
      begin(call('Cut! Those police cars aren’t ours!'), run => {
        run.cargo = null;
        run.deadline = undefined;
      }),
      escape(3), stop(e, 'Collect your stunt fee at {name}'),
    ]),
  chapter('italian-job', 'The Italian Job, Czech Edition', film,
    'Three tiny cars. Stage them at the yard, lead the convoy through the side streets and catch the truck.',
    6, 3700, (_, [yard, a, b, c, d, e]) => [
      ...[a, b, c].flatMap((p, i) => [
        take(p, 'mini', ['#c92929', '#f5f1ed', '#1459d4'][i], 'Take mini {n}/3 at {name}', i + 1),
        deliver(yard, 'Stage mini {n}/3 at {name}', i + 1, i === 2),
      ]),
      ...accompanied([
        begin(drive(d, 'Lead the minis through {name}'), (run, w) => {
          // Hand the red and white cars over to the traffic drivers.
          for (const c of run.owned) if (c !== run.cargo) w.removeCar(c);
        }),
        follow(e, 'truck', 'Rendezvous near {name}. Stay within 18 m for {n} s', 4, 18),
      ], 'mini', ['#c92929', '#f5f1ed']),
    ], ['quiet-on-set']),
  chapter('mind-the-gap', 'Mind the Gap', jarka,
    'Three stars, one suitcase. Take public transport for at least 600 metres. No private vehicles.',
    2, 2200, (_, [a, b]) => {
      let start: { x: number; y: number } | null = null, metres = 0;
      let rail = 0;
      const travel: Step = {
        begin: (_, world) => { rail = world.railMetres(); },
        goal: () => ['Ride public transport for another {n} m', { n: Math.ceil(600 - metres) }],
        tick: (_, w) => {
          if (w.car()) return ['Private vehicles are off limits'];
          const now = w.railMetres();
          metres += now - rail;
          rail = now;
          if (w.transit()) {
            const p = w.me();
            if (start) metres += apart(start, p);
            start = { x: p.x, y: p.y };
          } else start = null;
          return metres >= 600;
        },
      };
      return [{ goal: ['Collect the suitcase on foot at {name}', { name: a.name }], at: () => a,
          tick: (_, world) => world.onFoot() && apart(world.me(), a) < 18 },
        clock(parcel(begin(travel, (_, w) => w.wanted(3))), 900),
        { goal: ['Meet the contact on foot at {name}', { name: b.name }], at: () => b,
          tick: (_, w) => w.car() ? ['Private vehicles are off limits'] : w.onFoot() && apart(w.me(), b) < 18 }];
    }, ['tram-heist']),
  chapter('first-snow', 'The First Snow', lada,
    'Summer tyres. Rear-wheel drive. First snow. Get the coupé downhill from Strahov without a scratch.',
    2, 2300, (w, [a, b]) => {
      const lot = w.location('Strahov', 14.385073, 50.082325) ?? a;
      const pickup = goal('Take the blue coupé at {name}', lot);
      const guide = snowRoute(w);
      const walkway = w.location('Zátopkova', 14.385219, 50.080446);
      return [
        takeCar(lot, { type: 'coupe', paint: '#33539a', goal: pickup, near: pickup, face: walkway }),
        { guide, ...begin(fragile(deliver(w.location('Janáčkovo nábřeží', 14.408148, 50.078146) ?? b, 'Reach the river at {name}'), 30, 45), run => {
          const car = run.cargo!, original = car.spec, thaw = w.snow(guide?.clear);
          car.spec = { ...original, weather: 1.65 };
          return () => { car.spec = original; thaw(); };
        }) },
      ];
    }),
  chapter('presidential-treatment', 'The Presidential Treatment', developer,
    'Stand in for a missing chauffeur. Stay close to the escort. Ignore your friends.',
    4, 2700, (_, [a, b, c, d]) => [
      take(a, 'sedan', '#101820', 'Collect the official car at {name}'),
      fragile(follow(b, 'suv', 'Stay within 35 m of the escort near {name} for {n} s', 18, 35), 25),
      call('Can the president pick up a keg on the way?'),
      fragile(follow(c, 'suv', 'Stay within 35 m of the escort near {name} for {n} s', 18, 35), 25),
      call('Fine. Just ask him about my parking fine.'),
      deliver(d, 'Stop for the ceremony at {name}'),
    ], ['affordable-housing']),
  chapter('moving-day', 'Moving Day', jarka,
    'The back latch sticks. Take corners gently or those three chairs will end up in the street. I’m docking 250 Kč for each one you lose.',
    2, 1600, (_, [a, b]) => {
      const pickup = goal('Take the removal van at {name}', a);
      return [
        check(takeCar(a, { type: 'van', paint: '#f8f6ee', kerb: true, goal: pickup, near: pickup, limit: 420 }), vanFailure),
        movingDay(b,a.name),
      ];
    }),
];
