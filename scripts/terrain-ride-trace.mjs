// Diagnostics only. Keep the score from t.follow even when part of a trace is
// unusable. These functions are sent to the browser by terrain-audit.mjs.
export function summarizeRide(samples) {
  const changes = [];
  let step = null, jump = null, kink = null, lift = null, stop = null;
  for (const [tick, p] of samples.entries()) {
    const reason = !p.occupied ? 'unoccupied' : !p.loaded ? 'missingTerrain' :
      ![p.x, p.y, p.support, p.ground].every(Number.isFinite) ? 'missingHeight' : null;
    if (reason) {
      stop = { tick, reason };
      break;
    }
    if (!tick) continue;
    const prev = samples[tick - 1], dz = p.support - prev.support;
    if (p.level !== prev.level) changes.push({ tick, from: prev.level, to: p.level, dz });
    if (!step || Math.abs(dz) > Math.abs(step.dz)) step = { tick, dz };
    if (Number.isFinite(p.body)) {
      const height = Math.max(0, p.body - p.support);
      if (!lift || height > lift.height) lift = { tick, height };
    }
    // t.follow compares the ground every ten ticks, starting at spawn.
    // Pair each ground change with support over that very same interval.
    if (tick % 10) continue;
    const a = samples[tick - 10], ground = p.ground - a.ground;
    if (!jump || Math.abs(ground) > Math.abs(jump.ground)) {
      jump = { tick, ground, support: p.support - a.support };
    }
    // The first three ride samples are ticks 10, 20 and 30.
    if (tick >= 30) {
      const difference = Math.abs(p.support - 2 * a.support + samples[tick - 20].support);
      if (!kink || difference > kink.difference) kink = { tick: tick - 10, difference };
    }
  }
  return { stop, step, jump, lift, kink, changes };
}

export async function traceRide(t, trace, ...args) {
  const game = globalThis.__drive, { car, world } = game;
  const original = car.update;
  const own = Object.getOwnPropertyDescriptor(car, 'update');
  const samples = trace.samples = [], contacts = trace.contacts = [];
  const log = t.watchCrashes();
  let cursor = 0;
  function sample() {
    const { x, y, gz, level, physics } = car;
    const loaded = !!world.tileAt(x, y)?.sample;
    while (cursor < log.length) {
      const { mine, kind, kmh } = log[cursor++];
      if (mine) contacts.push({ tick: samples.length, kind, kmh });
    }
    samples.push({
      x, y, level: level ?? 0, support: gz ?? null, body: physics?.origin?.[2] ?? null,
      occupied: game.car === car, loaded, ground: loaded ? world.terrainAt(x, y) : null,
    });
  }
  // Sample immediately before the update and once more after the last tick.
  // This includes contacts resolved after the vehicle's own update.
  try {
    car.update = function (...inputs) {
      sample();
      return original.apply(this, inputs);
    };
    const result = await t.follow(...args);
    sample();
    trace.summary = summarizeRide(samples);
    return result;
  } finally {
    if (own) Object.defineProperty(car, 'update', own);
    else delete car.update;
    log.stop();
  }
}
