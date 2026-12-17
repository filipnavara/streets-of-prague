import { parkingJob } from './parkingJob.ts';
import { filmTake } from './filmTake.ts';
import { apart, lose, placeCar, type MissionDef, type Spot, type Step } from './missions.ts';
import { allowance, begin, board, call, chapter, check, choose, clock, deliver, drive, film, follow, fofr, fragile, jarka, lada, parcel, pursued, rank, stop, take, unload } from './storySteps.ts';
import { shoppingList } from './setPieces.ts';
import { findTram } from './tramHeist.ts';
import type { Car } from './car.ts';

function repeat(job: MissionDef): MissionDef {
  return { ...job, once: false, brief: undefined };
}

const escape = (n: number) => lose(n, { goal: ['Lose the police'] });
const race = (p: Spot, i: number) => drive(p, 'Race gate {n} at {name}', i + 1, 45);

function derby(yard: Spot): Step {
  const targets: Car[] = [];
  return {
    limit: 300,
    goal: () => ['Dent three scrap cars at {name} ({n}/3)', { name: yard.name, n: targets.filter(c => c.damage >= 15).length }],
    at: () => targets.find(c => c.damage < 15) ?? yard,
    tick(run, w) {
      if (apart(w.me(), yard) < 120 && w.loaded(yard.x, yard.y) && targets.length < 3) {
        const c = placeCar(w, 'mini', yard.x, yard.y, '#cb741e');
        if (c) { targets.push(c); run.owned.add(c); }
      }
      return !!w.car() && targets.length === 3 && targets.every(c => c.damage >= 15);
    },
  };
}

function garage(at: Spot): Step {
  const display: Car[] = [];
  return {
    goal: ['Choose a car from your garage at {name}', { name: at.name }],
    at: () => display[0] ?? at,
    tick(run, w) {
      if (apart(at, w.me()) < 150 && w.loaded(at.x, at.y) && display.length < 3) {
        const i = display.length;
        const car = placeCar(w, ['coupe', 'pickup', 'mini'][i], at.x, at.y, ['#c4141e', '#403940', '#7da237'][i]);
        if (car) { display.push(car); run.owned.add(car); }
      }
      return display.some(car => car === w.car());
    },
    end: (_, w) => { for (const c of display) if (c !== w.car()) w.removeCar(c); },
  };
}

export const activities: MissionDef[] = [
  chapter('chop-shop', 'Chop Shop', lada, 'Three cars, one yard. Every dent comes off the price.',
    4, 2400, (_, stops) => shoppingList(stops, 3)),
  chapter('garage', 'The Collection', lada, 'Your reward for the ten-car job. Pick one of your three keepers.',
    1, 0, (_, [at]) => ({ pay: 0, steps: [garage(at)] }), ['gone-in-60']),
  chapter('hill-climb', 'Hill Climb', film, 'Race from the river to Strahov. The stopwatch starts at the river.',
    3, 1250, (w, [a, b, c]) => [race(w.location('Újezd', 14.4049, 50.081) ?? a, 0),
      clock(race(w.location('Pohořelec', 14.3902, 50.0882) ?? b, 1), 230), race(w.location('Strahov', 14.3873, 50.0805) ?? c, 2)]),
  chapter('night-race', 'Night Race', film, 'Four gates. Beat the clock and the rival crew before daybreak.',
    4, 1700, (w, route) => {
      const seconds = allowance(w.me(), route, 10, 55);
      if (!w.night() || w.untilDawn() < seconds + 20) return null;
      return route.map((p, i) => i ? pursued(race(p, i), 'coupe') : clock(race(p, i), seconds));
    }),
  chapter('contraband', 'Handle with Care', lada, 'Move a fragile load in a van. No sudden impacts.',
    2, 1400, (_, [a, b]) => [take(a, 'van', '#836bb3', 'Take the loaded van at {name}'), fragile(deliver(b, 'Deliver the fragile load to {name}'), 35, 25)]),
  chapter('repo', 'Repo Run', lada, 'Recover an unpaid pickup. The owner is giving chase.',
    2, 1300, (_, [a, b]) => [take(a, 'pickup', '#1d5698', 'Recover the pickup at {name}'), pursued(deliver(b, 'Return the pickup to {name}'), 'suv')]),
  chapter('shortcuts', 'Shortcut Tour', rank, 'Show a visitor three sights in record time. Pick your own shortcuts.',
    4, 1500, (w, [a, ...route]) => {
      const sights = w.sights().slice().sort((x, y) => apart(a, x) - apart(a, y)).slice(0, 3);
      return [board(a, 'Collect the visitor at {name}'),
        ...(sights.length === 3 ? sights : route).map((p, i) => {
          const s = drive(p, 'Sight {n}/3 at {name}', i + 1, 100);
          return i ? s : clock(s, allowance(a, [...(sights.length === 3 ? sights : route), a], 8, 95));
        }), unload(a, 'Return to {name}')];
    }),
  chapter('derby', 'Scrapyard Derby', lada, 'Bring a car to the yard. Dent three marked wrecks before time runs out.',
    1, 1400, (_, [a]) => [derby(a)]),
  chapter('hot-parcel', 'Hot Parcel', fofr, 'Double rates if you can shake the police and still deliver on time.',
    2, 1900, (_, [a, b]) => [stop(a, 'Collect the package at {name}'), clock(parcel(escape(2)), 300), stop(b, 'Deliver to {name}')]),
  chapter('business-defence', 'Closing Time', jarka, 'A rival crew is collecting protection money. Get the owners home.',
    3, 1700, (_, [a, b, c]) => [board(a, 'Collect the owners at {name}'), pursued(drive(b, 'Lose the crew via {name}'), 'suv', 2), unload(c, 'Get them home at {name}')]),
  chapter('rival-delivery', 'Special Delivery', fofr, 'Intercept a rival courier, then beat them to the destination.',
    2, 1400, (_, [a, b]) => [follow(a, 'van', 'Follow the courier near {name} for {n} s', 5), clock(parcel(pursued(stop(b, 'Deliver to {name}'), 'van')), 150)]),
].map(repeat);

const stranger = { who: 'student', name: 'A passer-by' };
export const encounters: MissionDef[] = [
  chapter('runaway-bride', 'Runaway Bride', stranger, 'Quick! Get me away from the wedding.',
    2, 800, (_, [a, b]) => [board(a, 'Collect the bride at {name}'), pursued(unload(b, 'Get her to {name}'), 'estate')]),
  chapter('suitcase', 'Unattended Luggage', stranger, 'A suitcase at the stop. Return it, sell it or find out what’s inside.',
    4, 500, (_, [a, ...ends]) => [stop(a, 'Check the suitcase at {name}'), parcel(choose(ends, [
      ['return', 'Return it at {name} for {pay} Kč', 500],
      ['sell', 'Fence it at {name} for {pay} Kč', 950],
      ['open', 'Have Láďa open it at {name} for a cut', 700],
    ]))]),
  chapter('red-light', 'Red Light Rival', stranger, 'Hear that engine? First to the next two gates wins.',
    2, 650, (_, [a, b]) => [race(a, 0), clock(pursued(race(b, 1), 'coupe'), allowance(a, [b], 10, 33))]),
  chapter('last-tram', 'Last Tram Home', stranger, 'My last tram is coming. Catch it and the cash is yours.',
    1, 850, (w, stops) => {
      const tip = findTram(w);
      if (!tip) return null;
      const [a] = stops;
      const p = { ...tip.stops[tip.first] };
      stops.push(p); // Only the cab pulls over. Keep the actual platform fixed.
      return [{ ...board(a, 'Collect the passenger at {name}'), filmAt: { ...p, ref: tip.tram.line.ref, direction: tip.direction } },
        check(unload(p, 'Catch tram {n} at {name}', tip.tram.line.ref), () =>
          !tip.tram.line.trams.includes(tip.tram) || !tip.stops.slice(0, tip.first + 1).some(x => x.halt === tip.tram.halt) ? ['The tram left'] : undefined)];
    }),
  chapter('parking-inspector', 'Parking Inspector', stranger, 'Beat the inspector to my blue hatchback. Find a gap and leave both neighbours room to get out.',
    1, 600, (w,[a]) => parkingJob(w,a)),
  chapter('imposter', 'The Double', stranger, 'Someone in a matching car is running up your wanted level. Catch up.',
    2, 1100, (_, [a, b]) => [take(a, 'taxi', '#e9c62f', 'Collect the yellow cab at {name}'),
      begin(follow(b, 'taxi', 'Identify the double near {name} for {n} s', 6, 20), (_, w) => w.wanted(1)), escape(2)]),
  chapter('billionaire', 'The Drunk Billionaire', stranger, 'Two thousand crowns if you take me across the street for a sausage.',
    2, 2000, (w, [a, b]) => {
      const nearby = w.places().filter(p => apart(a, p) > 45).sort((x, y) => apart(a, x) - apart(a, y))[0] ?? b;
      return [board(a, 'Collect the billionaire at {name}'), unload(Object.assign(b, nearby), 'Find the sausage stand at {name}')];
    }),
  chapter('film-crew', 'Accidental Extra', film, 'One take. Hold 25–45 km/h, swing round a corner and stop on my cue. You pick the street.',
    0, 700, () => [filmTake()]),
  chapter('lost-tourist', 'Lost Tourist', stranger, 'Do you know the way? My phone just died.',
    2, 500, (_, [a, b]) => [board(a, 'Collect the visitor at {name}'), unload(b, 'Drop the tourist at {name}')]),
  chapter('old-acquaintance', 'Small World', stranger, 'Remember that briefcase? We remember you.',
    2, 1200, (_, [a, b]) => [drive(a, 'Pass the old meeting place at {name}'), call('You picked the wrong buyer.'), pursued(drive(b, 'Escape through {name}'), 'suv', 2)], ['last-delivery']),
].map(job => ({ ...repeat(job), brief: job.brief, unprompted: 360, encounter: true }));
