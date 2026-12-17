import { apart, lose, type MissionDef, type MissionWorld, type Spot, type Step } from './missions.ts';
import { pursued } from './storySteps.ts';
import { frontOf, HALF, headsignAt, MEAN_SPEED, type TramVehicle } from './trams.ts';

interface Platform extends Spot { halt: number }
interface Tip { tram: TramVehicle; stops: Platform[]; first: number; eta: number; direction: string }

// Pick an intercept, not simply the nearest vehicle. Allow time to read the
// offer and run to the platform. Keep earlier halts so the same tram can move
// while the phone rings. Never follow it round onto the return service.
export function findTram(w: MissionWorld) {
  let best: Tip | null = null, score = Infinity;
  const me = w.me();
  for (const tram of w.trams()) {
    const { line, halt } = tram;
    if (tram.driven || tram.rider || !line.halts.length) continue;
    const front = frontOf(tram), direction = headsignAt(line, line.halts[halt].s);
    const stops: Platform[] = [];
    for (let i = 0; i < Math.min(7, line.halts.length); i++) {
      const index = (halt + i) % line.halts.length, h = line.halts[index];
      if (headsignAt(line, h.s) !== direction) break;
      // Stand beside the middle door, on the right of the track.
      const p = line.path.at(h.s - HALF);
      const stop = { halt: index, name: h.name, x: p.x + 2.9 * Math.sin(p.ang), y: p.y - 2.9 * Math.cos(p.ang) };
      if (!w.inMap(stop)) break;
      stops.push(stop);
      const eta = line.path.ahead(front, h.s) / MEAN_SPEED;
      const distance = apart(me, stop);
      if (eta >= 40 && eta < 360 && !(i === 0 && tram.dwell > 0)) {
        const cost = distance + 4 * Math.abs(eta - (40 + distance / 4)) + (h.to !== undefined ? 300 : 0);
        if (cost < score) {
          score = cost;
          best = { tram, stops, first: i, eta, direction };
        }
      }
      if (h.to !== undefined || h.name === direction) break;
    }
  }
  return best;
}

function intercept(tip: Tip): Step {
  const { tram, stops, first, direction } = tip;
  const line = tram.line, ref = line.ref;
  let index = first, leftBehind = false, taken = false;
  const aboard = (w: MissionWorld) => w.riding() === tram && !tram.driven;
  const here = () => tram.dwell > 0 && tram.halt === stops[index].halt;
  return {
    limit: Math.ceil(tip.eta) + 240,
    goal: w => {
      const name = stops[index].name;
      if (leftBehind) return ['Lost property at {name}! Get the case before the rivals', { name }];
      if (aboard(w)) return ['Take the case from under the seat'];
      if (w.riding()) return ['Wrong tram! Get off and catch {ref} → {direction}', { ref, direction }];
      if (here()) return ['Board tram {ref} now → {direction}', { ref, direction }];
      return ['Catch {ref} → {direction} at {name}', { ref, direction, name }];
    },
    at: w => !leftBehind && aboard(w) ? null : stops[index],
    handoff: {
      label: 'Take the case',
      near: w => !taken && (leftBehind ? w.onFoot() && apart(w.me(), stops[index]) < 5 : aboard(w) && !w.inspecting()),
      take: w => { taken = true; w.parcel(true); },
    },
    tick: (run, w) => {
      if (taken) return true;
      if (leftBehind || aboard(w)) return false;
      const next = line.trams.includes(tram) ? stops.findIndex(s => s.halt === tram.halt) : -1;
      if (next >= 0) index = Math.max(index, next);
      else {
        // The driver handed it in at the last platform. Also covers a
        // timetable change withdrawing the vehicle or a player taking the cab.
        leftBehind = true;
        run.left = Math.min(run.left!, 60);
      }
      return false;
    },
    end: (_run, w) => { if (taken) w.parcel(false); },
  };
}

export const tramHeist: MissionDef = {
  id: 'tram-heist', title: 'The Tram Heist', once: true,
  faction: 'pubs', rep: 6,
  from: { who: 'bouncer', name: 'Venca from the Regulars' },
  offer: 'I left tonight’s takings on tram {ref} → {direction}. Get there before the other lot.',
  brief: [
    'Jarka said to take the money straight to the bank. I did. The tram carried on.',
    'Look under the seat on the {ref} towards {direction}. Try {name}. Miss it and I’ll text you the next stop.',
    'Someone else wants that case. Once you have it, get off, lose the police and bring it to me.',
  ],
  plan(w, pick) {
    const tip = findTram(w);
    if (!tip) return null;
    const at = tip.stops[tip.first], drop = pick.spot(at, 400, 950, [at.name]);
    if (!drop) return null;
    return {
      filmAt: { ...at, ref: tip.tram.line.ref, direction: tip.direction },
      vars: { ref: tip.tram.line.ref, direction: tip.direction, name: at.name },
      pay: 1400, bonus: 350,
      steps: [
        intercept(tip),
        { goal: ['Get off with the case'], tick: (_run, world) => !world.riding() },
        pursued(lose(2, { goal: ['Lose the police'] }), 'estate'),
        {
          goal: world => world.stars() ? ['Lose the police'] : ['Meet Venca on foot at {name}', { name: drop.name }],
          at: world => world.stars() ? null : drop,
          tick: (_run, world) => !world.stars() && world.onFoot() && apart(world.me(), drop) < 15,
        },
      ],
    };
  },
};
