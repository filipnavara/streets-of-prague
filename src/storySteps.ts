import { apart, bringCar, dropOff, goTo, pickUp, takeCar, type Contact, type MissionDef, type MissionWorld,
  type Plan, type Run, type Spot, type Step, type Text } from './missions.ts';
import type { TrafficAgent } from './traffic.ts';
import { t } from './i18n.ts';

export const jarka = { who: 'barmaid', name: 'Jarka' };
export const rank = { who: 'boss', name: 'Mr Kadlec' };
export const fofr = { who: 'hacker', name: 'The Fofr app' };
export const developer = { who: 'boss', name: 'Mr Patra' };
export const film = { who: 'rocker', name: 'The director' };
export const lada = { who: 'mechanic', name: 'Jarka’s cousin Láďa' };

// Keep each plan's coordinates private. A return trip reuses the same
// resolved kerb without changing the map, another offer or a tram platform.
export function streetSteps(places: Spot[], build: (...stops: Spot[]) => Step[]) {
  const stops = places.map(place => ({ ...place }));
  const steps = build(...stops);
  resolveStreetStops(stops, steps);
  return steps;
}

// Consult the same point for guidance and arrival. Only named stops move,
// never a spawned vehicle, walking passenger or fixed set piece.
function resolveStreetStops(stops: Spot[], steps: Step[]) {
  const pending = new Set<{ x: number; y: number }>(stops);
  for (const step of steps) {
    const at = step.at;
    if (!at) continue;
    const resolve = (world: MissionWorld, run: Run) => {
      const point = at(world, run);
      if (point && pending.has(point) && apart(point, world.me()) < 180) {
        const kerb = world.passengerKerb(point.x, point.y);
        if (kerb && world.loaded(...kerb)) {
          [point.x, point.y] = kerb;
          pending.delete(point);
        }
      }
      return point;
    };
    step.at = resolve;
    const tick = step.tick;
    step.tick = (run, world, dt) => {
      if (pending.size) resolve(world, run);
      return tick(run, world, dt);
    };
  }
}

type Script = (w: MissionWorld, stops: Spot[]) => Step[] | Plan | null;
export function chapter(id: string, title: string, from: Contact, offer: string, count: number, pay: number, script: Script, after: string[] = []): MissionDef {
  const faction = from === jarka || from === lada ? 'pubs' : from === rank ? 'taxis' : from === fofr ? 'couriers' : undefined;
  return {
    id, title, from, offer, brief: [offer], faction, rep: 5, once: true, after,
    plan(w, pick) {
      const stops: Spot[] = [];
      for (let i = 0; i < count; i++) {
        // The player returns to the yard after each car, so draw each
        // collection leg from there. A random walk can drift kilometres away.
        const yard = id === 'gone-in-60' || id === 'chop-shop' || (id === 'italian-job' && i <= 4);
        const origin = (yard ? stops[0] : stops.at(-1)) ?? w.me();
        // Keep the advertised five-minute guarantee on the five-drop run.
        const reach = id === 'thirty-minutes' ? 470 : id === 'historical-accident' ? 575 : 750;
        const at = pick.spot(origin, i ? 270 : 110, i ? reach : 420, stops.map(s => s.name));
        if (!at) return null;
        stops.push({ ...at });
      }
      const result = script(w, stops);
      if (!result) return null;
      const plan = Array.isArray(result) ? { pay, bonus: 200, steps: result } : result;
      resolveStreetStops(stops, plan.steps);
      return { filmAt: stops[0], ...plan };
    },
  };
}

export const goal = (line: string, at: Spot, n: number | string = 1): Text => [line, { name: at.name, n }];
export const stop = (at: Spot, line: string, n = 1) => goTo(at, { goal: goal(line, at, n), r: 18 });
export const board = (at: Spot, line: string, n = 1) => pickUp(at, { goal: goal(line, at, n), r: 14 });
export const unload = (at: Spot, line: string, n: number | string = 1) => dropOff(at, { goal: goal(line, at, n), r: 18 });
export const take = (at: Spot, type: string, paint: string, line: string, n = 1) =>
  takeCar(at, { type, paint, goal: goal(line, at, n), near: goal(line, at, n), limit: 420 });
export const deliver = (at: Spot, line: string, n = 1, stopover = false) =>
  bringCar(at, { goal: goal(line, at, n), r: 20, stopover });

export function drive(at: Spot, line: string, n = 1, radius = 30): Step {
  return {
    goal: goal(line, at, n), at: () => at,
    tick: (run, w) => !!w.car() && (!run.cargo || run.cargo === w.car()) && apart(w.me(), at) < radius,
  };
}

// A call while driving must not cover up the road or take the controls.
export function call(line: string): Step {
  return { goal: [line], begin: (_, w) => w.banner(t(line)), tick: () => true };
}

// The mission engine runs end on all visited steps when the job ends, including
// on cancellation. Resources acquired here survive changes of objective.
export function begin(step: Step, start: (run: Run, w: MissionWorld) => void | (() => void)): Step {
  let cleanup: void | (() => void);
  return { ...step,
    begin(run, w) { step.begin?.(run, w); cleanup = start(run, w); },
    end(run, w) { cleanup?.(); step.end?.(run, w); },
  };
}

export function check(step: Step, before: (run: Run, w: MissionWorld, dt: number) => Text | void): Step {
  return { ...step, tick: (run, w, dt) => before(run, w, dt) ?? step.tick(run, w, dt) };
}

// Same 1.3 street detour factor as the service jobs. Add slack for the
// stops, with a tighter pace for the film crew and timed races.
export function allowance(from: { x:number; y:number }, stops: Spot[], speed: number, slack: number) {
  let metres = 0;
  for (const to of stops) { metres += apart(from, to); from = to; }
  return Math.ceil(slack + 1.3 * metres / speed);
}

export function clock(step: Step, seconds: number) {
  return begin(step, run => { run.deadline = seconds; });
}

export function parcel(step: Step): Step {
  return begin(step, (_, w) => { w.parcel(true); return () => w.parcel(false); });
}

// Damage is cumulative, so remember the baseline at the start of this leg.
export function fragile(step: Step, loss: number, failAt = 85): Step {
  let initial = 0, charged = 0;
  const priced = check(step, (run, w) => {
    const car = run.cargo ?? w.car();
    if (!car) return;
    if (car.damage >= failAt) return ['Too much damage'];
    // Round the total once so a scrape spread over many frames costs
    // the same as a single impact with the same damage.
    const total = Math.ceil((car.damage - initial) * loss);
    if (total <= charged) return;
    run.pay = Math.max(100, run.pay - (total - charged));
    charged = total;
    if (car === run.mark) run.pricedDamage = car.damage;
    w.banner(t('Damage. Pay down to {n} Kč', { n: run.pay }), true);
  });
  return begin({ ...priced, liveDamagePay: true }, (run, w) => {
    initial = (run.cargo ?? w.car())?.damage ?? 0;
    charged = 0;
  });
}

// A hired vehicle stays in the normal traffic simulation. Give it a new
// route only every few seconds, then return it to ordinary traffic.
export function guest(type: string, speed = 9, paint?: string) {
  let agent: TrafficAgent | null = null, retry = 0, replan = 0;
  function release(w: MissionWorld) {
    if (agent && w.traffic().includes(agent) && !agent.gone) {
      agent.hired = agent.reckless = false;
      agent.stop = agent.crawl = undefined;
      agent.route.follow(null);
    }
    agent = null;
  }
  function update(w: MissionWorld, dt: number, at: Spot, to?: { x: number; y: number }) {
    if (agent && to && apart(agent.car, to) > 400 && w.offscreen(agent.car.x, agent.car.y)) release(w);
    if (agent && (agent.gone || !w.traffic().includes(agent))) agent = null;
    if (!agent && (retry -= dt) <= 0) {
      retry = 1;
      agent = w.send(type, at);
      if (agent) {
        if (paint) agent.car.paint = paint;
        agent.hired = true;
        agent.reckless = speed > 12;
        agent.crawl = speed;
        replan = 0;
      }
    }
    if (agent && to && (replan -= dt) <= 0) {
      replan = 4;
      w.route(agent, to);
    }
    return agent?.car;
  }
  return { update, release };
}

// Share the same tail across objectives. The player can lose sight of it
// without spawning a second crew at each checkpoint.
export function accompanied(steps: Step[], type: string, colours: (string | undefined)[]): Step[] {
  const rivals = colours.map(colour => guest(type, 20, colour));
  const release = (w: MissionWorld) => rivals.forEach(r => r.release(w));
  return steps.map((step, index) => ({
    ...step,
    tick(run, w, dt) {
      const me = w.me();
      for (const rival of rivals) rival.update(w, dt, { ...me, name: '' }, me);
      const result = step.tick(run, w, dt);
      if (result !== false && index === steps.length - 1) release(w);
      return result;
    },
    end(run, w) { release(w); step.end?.(run, w); },
  }));
}

export function pursued(step: Step, type = 'sedan', count = 1): Step {
  return accompanied([step], type, Array(count).fill(undefined))[0];
}

// A moving target, with a marker on its last known location until the player
// is close enough for the streets and the driver to exist.
export function follow(at: Spot, type: string, line: string, seconds: number, radius = 42, speed = 7): Step {
  const driver = guest(type, speed);
  let target: { x: number; y: number } = at, elapsed = 0;
  return {
    limit: 240, at: () => target,
    goal: () => [line, { name: at.name, n: Math.ceil(seconds - elapsed) }],
    tick: (run, w, dt) => {
      if (apart(w.me(), target) > 250) { elapsed = 0; return false; }
      const car = driver.update(w, dt, { name: at.name, x: target.x, y: target.y });
      if (!car) { elapsed = 0; return false; }
      target = car;
      if (w.car() && (!run.cargo || run.cargo === w.car()) && apart(w.me(), car) < radius) elapsed += dt;
      else elapsed = 0;
      if (elapsed < seconds) return false;
      driver.release(w);
      return true;
    },
    end: (_, w) => driver.release(w),
  };
}

export function choose(stops: Spot[], options: [string, string, number][]): Step {
  let i = 0;
  return {
    begin: run => { run.pay = options[i][2]; run.bonus = 0; },
    cycle: run => { i = (i + 1) % options.length; run.pay = options[i][2]; },
    goal: () => [options[i][1], { name: stops[i].name, pay: options[i][2] }],
    at: () => stops[i],
    tick: (run, w) => {
      if (apart(w.me(), stops[i]) > 18 || (w.car()?.speed ?? 0) > 1.2 || (!w.onFoot() && !w.car())) return false;
      run.choice = options[i][0];
      return true;
    },
  };
}
