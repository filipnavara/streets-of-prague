import { pickUp, apart, lose, type MissionDef, type Spot, type Step } from './missions.ts';
import { accompanied, begin, board, call, chapter, check, choose, clock, deliver, developer, drive, fofr, follow, goal,
  fragile, jarka, lada, parcel, pursued, rank, stop, take, unload } from './storySteps.ts';

const escape = (stars = 2) => lose(stars, { goal: ['Lose the police'] });
const taxi = (at: Spot) => take(at, 'taxi', '#e9c62f', 'Collect the yellow cab at {name}');
const cabRide = (at: Spot, line: string, n = 1, meeting?: () => Spot) => check(
  pickUp(at, { goal: goal(line, at, n), r: 14, meeting }), (run, w) => {
  if (w.car() && run.mark !== w.car()) return ['Use the assigned taxi'];
});
const van = (at: Spot) => take(at, 'van', '#cae0eb', 'Take the blue van at {name}');
const packageAt = (at: Spot) => stop(at, 'Collect the package at {name}');
const sendTo = (at: Spot) => stop(at, 'Deliver to {name}');
const terminal = (n: number) => n === 1 ? 'Terminál 1' : 'Terminál 2';

export const regulars = [
  chapter('just-one-beer', 'Just One Beer', jarka,
    'Five pubs. Five friends who promised to have just one. Keep the van in one piece.',
    7, 1250, (_, [start, ...pubs]) => [
      van(start),
      ...pubs.slice(0, 5).flatMap((p, i) => [
        board(p, 'Pick up friend {n}/5 at {name}', i + 1),
        call([
          'One more stop. I left my coat there.',
          'My wife thinks we’re bowling. We need a trophy.',
          'Wait, I know a place that’s still open.',
          'Who’s got the keys to the pub?',
          'Back to Jarka’s. We forgot to pay.',
        ][i]),
      ]),
      fragile(unload(pubs[5], 'Bring everyone to Jarka at {name}'), 12),
    ]),
  chapter('wheres-my-skoda', 'Where’s My Škoda?', jarka,
    'Venca remembers the kebab, the tram and very little else. Find his car.',
    4, 850, (_, [a, b, c, d]) => [
      stop(a, 'Check the receipt from {name}'),
      call('That was Tuesday. Try the stop on the back of the ticket.'),
      stop(b, 'Ask the night driver at {name}'),
      call('Silver? He says you arrived in a red hatchback.'),
      take(c, 'hatch', '#be2824', 'Try the red car at {name}'),
      deliver(d, 'Return Venca’s car to {name}'),
    ], ['just-one-beer']),
  chapter('keg-almighty', 'Keg Almighty', jarka,
    'Borrow the brewery truck. Beat the rival distributor to three pubs. Spilled beer comes out of your pay.',
    4, 1900, (_, [a, ...pubs]) => [
      take(a, 'truck', '#2f5140', 'Take the green beer truck at {name}'),
      ...accompanied(pubs.map((p, i) => fragile(deliver(p, 'Unload kegs {n}/3 at {name}', i + 1, true), 20)), 'van', ['#ecd28f']),
    ], ['wrong-skoda']),
  chapter('pub-robbery', 'The Great Pub Robbery', jarka,
    'Wait outside with a small car. Venca says the loot fits in a pocket.',
    4, 2300, (_, [a, b, c, d]) => [
      take(a, 'mini', '#fa9942', 'Take the little orange car at {name}'),
      deliver(b, 'Wait outside the pub at {name}'),
      call('It’s the entire slot machine. Get a van!'),
      van(c), board(b, 'Load Venca and the machine at {name}'),
      escape(3), unload(d, 'Hide the loot at {name}'),
    ], ['keg-almighty']),
];

export const taxis = [
  chapter('welcome-to-prague', 'Welcome to Prague', rank,
    'Airport fare. Make the meter sing. Two detours, no dents, no complaints.',
    5, 2800, (w, [a, b, c, d, e]) => {
      const airport = w.location(terminal(1), 14.2697852, 50.1084705) ?? b;
      let kerb: Spot | undefined;
      const meeting = () => {
        if (!kerb && apart(w.me(), airport) < 175) {
          const at = w.passengerKerb(airport.x, airport.y);
          if (at && w.loaded(...at)) kerb = { ...airport, x: at[0], y: at[1] };
        }
        return kerb ?? airport;
      };
      let metres = 0;
      const meter = (s: Step) => check(s, (run, world, dt) => {
        if (world.car() !== run.cargo || !run.cargo) return;
        metres += dt * run.cargo.speed;
        run.pay = 2800 + Math.min(1800, Math.floor(metres / 10));
        if (run.cargo.damage > 15 || metres > (apart(airport, c) + apart(c, d) + apart(d, e)) * 2.5 + 1500) return ['The tourist called dispatch'];
      });
      return [taxi(a), cabRide(airport, 'Collect the tourist at {name}', 1, meeting),
        meter(drive(c, 'Scenic detour via {name}')),
        meter(drive(d, 'One more detour via {name}')),
        meter(unload(e, 'Drop the tourist at {name}'))];
    }),
  chapter('five-stars', 'Five Stars', rank,
    'Five fares in a spotless taxi. The app drivers would love to leave a scratch.',
    11, 2600, (_, [a, ...route]) => [
      taxi(a), ...Array.from({ length: 5 }, (_, i) => [
        cabRide(route[2 * i], 'Fare {n}/5 at {name}', i + 1),
        pursued(fragile(unload(route[2 * i + 1], 'A perfect ride to {name}'), 40, 10), 'taxi'),
      ]).flat(),
    ], ['welcome-to-prague']),
  chapter('surge-pricing', 'Surge Pricing', rank,
    'The concert ends in minutes. Block the lane until two drivers behind you stop moving.',
    3, 1350, (_, [a, b, c]) => {
      let queue = 0;
      const jam: Step = {
        at: () => b, limit: 240,
        goal: () => ['Block traffic near {name} ({n}/2)', { name: b.name, n: queue }],
        tick(run, w) {
          const car = w.car();
          if (!car || car !== run.cargo || apart(car, b) > 110 || car.speed > 1) { queue = 0; return false; }
          queue = w.traffic().filter(a => a.speed < 1.5 && apart(car, a.car) < 55 &&
            (a.car.x - car.x) * Math.cos(car.h) + (a.car.y - car.y) * Math.sin(car.h) < 0).length;
          return queue >= 2;
        },
      };
      return [taxi(a), pursued(jam, 'sedan', 3), deliver(c, 'Cash out at {name}')];
    }, ['five-stars']),
  chapter('the-passenger', 'The Passenger', rank,
    'The customer changes his mind every block. That black car never does.',
    5, 1900, (_, [a, b, c, d, e]) => [
      taxi(a), cabRide(b, 'Collect the quiet man at {name}'),
      ...accompanied([
        drive(c, 'He says {name}'),
        call('Change of plan. Keep driving.'),
        drive(d, 'Now he wants {name}'),
      ], 'sedan', ['#131313']),
      escape(), unload(e, 'Let him out at {name}'),
    ], ['surge-pricing']),
  chapter('airport-wars', 'Airport Wars', rank,
    'Claim both terminal ranks before the app drivers. Bring the dispatch ledger home.',
    4, 5800, (w, [a, b, c, d]) => [
      taxi(a), deliver(w.location(terminal(1), 14.2697852, 50.1084705) ?? b, 'Claim the rank at {name}', 1, true),
      clock(pursued(deliver(w.location(terminal(2), 14.2674362, 50.10564) ?? c, 'Beat the apps to {name}', 1, true), 'taxi', 3), 240),
      begin(parcel(deliver(d, 'Return the ledger to {name}')), run => { run.deadline = undefined; }),
    ], ['the-passenger']),
];

export const couriers = [
  chapter('do-not-open', 'Do Not Open', fofr,
    'Deliver a silent parcel. If it stops being silent, do not answer it.',
    3, 1050, (_, [a, b, c]) => [packageAt(a), parcel(stop(b, 'Check the address at {name}')),
      call('Rrrrring! Your own number is calling from inside the box.'),
      clock(sendTo(c), 160)]),
  chapter('cash-on-delivery', 'Cash on Delivery', fofr,
    'Three customers owe us cash. The third one has just started his engine.',
    3, 1450, (_, [a, b, c]) => [stop(a, 'Collect cash at {name}'), parcel(stop(b, 'Collect cash at {name}')),
      follow(c, 'hatch', 'Catch the debtor near {name}. Stay within 15 m for {n} s', 4, 15), sendTo(a)], ['do-not-open']),
  chapter('thirty-minutes', 'Thirty Minutes or Free', fofr,
    'Rush order. Five deliveries, one half-hour guarantee. The client already spent 25 minutes choosing a dip.',
    6, 1750, (_, [a, ...route]) => [packageAt(a), ...route.map((p, i) => {
      const leg = stop(p, 'Express delivery {n}/5 at {name}', i + 1);
      return i ? leg : clock(parcel(leg), 300);
    })], ['cash-on-delivery']),
  chapter('return-to-sender', 'Return to Sender', fofr,
    'Two parcels. Two original owners. They’re reporting a burglary as we speak.',
    3, 1800, (_, [a, b, c]) => [packageAt(a), parcel(sendTo(b)), call('That’s my television. Why am I paying postage?'),
      escape(1), sendTo(c), stop(a, 'Return the stolen receipts to {name}')], ['thirty-minutes']),
  chapter('last-delivery', 'The Last Delivery', fofr,
    'One briefcase, three bids. Preview the offers and stop at the buyer you trust.',
    4, 2200, (_, [a, ...buyers]) => [packageAt(a), parcel(choose(buyers, [
      ['pubs', 'Jarka offers {pay} Kč at {name}', 2200],
      ['taxis', 'The Rank offers {pay} Kč at {name}', 2500],
      ['couriers', 'Fofr offers {pay} Kč at {name}', 2800],
    ]))], ['return-to-sender']),
];

const followups: MissionDef[] = [
  chapter('keep-the-change', 'Keep the Change', jarka, 'Jarka found an eviction notice in the case. Warn the tenants.',
    2, 1500, (_, [a, b]) => [board(a, 'Get Jarka at {name}'), unload(b, 'Warn the tenants at {name}')]),
  chapter('off-the-meter', 'Off the Meter', rank, 'The passenger list names a developer. Follow his car.',
    2, 1650, (_, [a, b]) => [follow(a, 'sedan', 'Follow the developer near {name} for {n} s', 18), stop(b, 'Report back at {name}')]),
  chapter('paper-trail', 'Paper Trail', fofr, 'The case held every invoice we ever buried. Move them before the audit.',
    2, 1750, (_, [a, b]) => [packageAt(a), clock(parcel(sendTo(b)), 150)]),
];
followups.forEach((job, i) => { job.requiresChoice = ['last-delivery', ['pubs', 'taxis', 'couriers'][i]]; });

export const developers = [
  ...followups,
  chapter('affordable-housing', 'Affordable Housing', developer,
    'My tenants are following me. Drive me to the launch of our new affordable penthouses.',
    3, 1850, (_, [a, b, c]) => [board(a, 'Pick up Mr Patra at {name}'),
      ...accompanied([drive(b, 'Lead the convoy via {name}'), unload(c, 'Deliver Patra to {name}')], 'estate', ['#5b402c', '#224f68'])], ['last-delivery']),
  chapter('historical-accident', 'Historical Accident', developer,
    'Inspection in six minutes. Collect three files before the buildings become protected monuments.',
    4, 2100, (_, [a, b, c, d]) => [clock(packageAt(a), 360), parcel(packageAt(b)), packageAt(c), sendTo(d)], ['affordable-housing']),
  chapter('public-consultation', 'Public Consultation', developer,
    'Three hearings at once. The same enthusiastic supporters must attend all three.',
    4, 2200, (_, [a, ...halls]) => [clock(board(a, 'Collect the supporters at {name}'), 420),
      ...halls.flatMap((p, i) => [unload(p, 'Hearing {n}/3 at {name}', i + 1), ...(i < 2 ? [board(p, 'Applause over. Pick them up at {name}')] : [])])], ['historical-accident']),
  chapter('missing-billion', 'The Missing Billion', developer,
    'Follow a city official from a budget meeting to a sauna and then to a meeting about the sauna.',
    3, 2350, (_, route) => route.flatMap((p, i) => [
      follow(p, 'sedan', 'Shadow the official near {name} for {n} s', 12),
      call(['The budget is balanced. The sauna is not.', 'A billion for towels?', 'The next address is Jarka’s pub.'][i]),
    ]), ['public-consultation']),
  chapter('luxury-living', 'Luxury Living', developer,
    'Jarka’s pub is next. Take the deeds and decide who gets Prague.',
    4, 5000, (_, [a, ...ends]) => [packageAt(a), parcel(escape(3)), choose(ends, [
      ['friends', 'Save the pub. Give Jarka the deeds at {name}', 5000],
      ['boss', 'Take over. Register the deeds at {name}', 7500],
      ['cash', 'Sell everyone out for {pay} Kč at {name}', 10000],
    ])], ['missing-billion']),
];
