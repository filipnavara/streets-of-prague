// Compare two directories of terrain-stair-audit results for one fixed set of paths.
// The same comparison works for two fitted cities, a raw map and its fit, or a repeat.
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { isDeepStrictEqual } from 'node:util';

const directions = ['up', 'down'];
const stepLimit = .35, changeLimit = .10, tolerance = .05, viaRadius = .60;
const transition = (a, b) => a === b ? (a ? 'kept' : 'failed') : b ? 'gained' : 'lost';
const point = (p, n) => Array.isArray(p) && p.length >= n && p.slice(0, n).every(Number.isFinite);

function expectedLevel(value, side) {
  const level = Number.isInteger(value) ? value : value?.[side];
  if (!Number.isInteger(level)) throw Error('Invalid expected level');
  return level;
}

// An endpoint can be reached over the roof of a passage. Match its interior
// in walking order on the requested level, consuming each sample at most once.
function checkpoints(samples, via, direction, side) {
  if (!Array.isArray(via) || !via.length) throw Error('Expected interior checkpoints');
  let next = 0;
  return (direction === 'up' ? via : [...via].reverse()).map(p => {
    const level = expectedLevel(p?.level, side);
    if (!Number.isFinite(p?.x) || !Number.isFinite(p?.y)) {
      throw Error('Invalid interior checkpoint');
    }
    let state = 'missed';
    for (const [index, [x, y, , actual]] of samples.entries()) {
      if (Math.hypot(x - p.x, y - p.y) > viaRadius) continue;
      if (actual !== level) {
        if (state === 'missed') state = 'wrongLevel';
      } else if (index < next) {
        state = 'outOfOrder';
      } else {
        next = index + 1;
        return { level, state: 'reached' };
      }
    }
    return { level, state };
  });
}

function measure(leg, route, direction, side) {
  const { arrived, peak, trace, origin, spawnHeight } = leg;
  if (typeof arrived !== 'boolean' || !Number.isFinite(peak) || peak < 0 ||
      !Array.isArray(trace) || !trace.length || trace.some(p => !point(p, 3)) ||
      (origin !== undefined && !point(origin, 3))) {
    throw Error('Invalid walk or missing trace');
  }
  // The peak includes the first movement from spawn. Older recordings have
  // no origin. Never infer the sign of a movement which was not recorded.
  let step = null, observed = 0;
  for (let i = origin ? 0 : 1; i < trace.length; i++) {
    const dz = trace[i][2] - (i ? trace[i - 1] : origin)[2];
    observed = Math.max(observed, Math.abs(dz));
    if (!step && Math.abs(Math.abs(dz) - peak) < 1e-6) step = { index: i, dz };
  }
  if (observed > peak + 1e-6 || (origin && peak > observed + 1e-6)) throw Error('Peak and trace disagree');
  // Some paths specifically test staying underneath a bridge. A return to a
  // ground-level endpoint must not hide an excursion onto the deck.
  const samples = origin ? [origin, ...trace] : trace;
  const forbidDeck = route.forbidDeck === true;
  if ((forbidDeck || route.via !== undefined) && samples.some(p => !Number.isInteger(p[3]))) {
    throw Error('Missing tracked level');
  }
  const wrongDeck = forbidDeck && samples.some(p => p[3] > 0);
  // Symptoms can coexist. A missed endpoint alone cannot explain a stop.
  const flags = [];
  if (leg.blockedStart) flags.push('blockedStart');
  if (leg.gap >= .42) flags.push('short');
  if (leg.reachedLevel === false) flags.push('level');
  if (wrongDeck) flags.push('deck');
  if (!arrived && !flags.length) flags.push('missed');
  if (peak > stepLimit) flags.push('step');
  const spawnDelta = origin && Number.isFinite(spawnHeight) ? spawnHeight - origin[2] : null;
  const result = { arrived: arrived && !wrongDeck, wrongDeck, peak, step, flags, spawnDelta, end: trace.at(-1) };
  if (route.via !== undefined) {
    // A walker can spawn in a tunnel and stay there, reaching the right XY
    // coordinates without ever passing either entrance.
    const ends = direction === 'up' ? [route.fromLevel, route.toLevel] : [route.toLevel, route.fromLevel];
    let correctEnds = !leg.blockedStart;
    for (const [i, field] of ['startLevel', 'endLevel'].entries()) {
      if (ends[i] === undefined) continue;
      if (!Number.isInteger(leg[field])) throw Error('Missing ' + field);
      if (leg[field] !== expectedLevel(ends[i], side)) {
        flags.push(field);
        correctEnds = false;
      }
    }
    result.via = checkpoints(samples, route.via, direction, side);
    const through = result.via.every(p => p.state === 'reached');
    if (!through) flags.push('via');
    result.crossed = result.arrived && correctEnds && through;
  }
  return result;
}

function near(a, b) {
  return Number.isInteger(a[3]) && Number.isInteger(b[3]) &&
    Math.hypot(a[0] - b[0], a[1] - b[1]) <= tolerance;
}

function close(a, b) {
  return a[3] === b[3] && near(a, b);
}

// Pair movements in order, at most once in each walk. Each must have
// recorded positions at both ends, including the origin for the first step.
function* pairs(first, last, i, j, endA, endB, matches) {
  for (; i < endA; i++) {
    const from = i ? first.trace[i - 1] : first.origin;
    const to = first.trace[i];
    for (let k = j; k < endB; k++) {
      const other = k ? last.trace[k - 1] : last.origin;
      const end = last.trace[k];
      if (!matches(to, end) || !matches(from, other)) continue;
      yield { i, j: k, from, to, other, end };
      j = k + 1;
      break;
    }
  }
}

function compareStep(result, { i, j, from, to, other, end }) {
  const before = to[2] - from[2], after = end[2] - other[2];
  const delta = Math.abs(after) - Math.abs(before);
  if (Math.max(Math.abs(before), Math.abs(after)) <= stepLimit || Math.abs(delta) <= changeLimit + 1e-9) return;
  const change = { before, after, delta, indices: [i, j], from: other, to: end };
  let bucket = result;
  if (from[3] !== other[3] || to[3] !== end[3]) {
    // Staying on two different floors gives no evidence about a transition.
    if (from[3] === to[3] && other[3] === end[3]) return;
    change.levels = [[from[3], to[3]], [other[3], end[3]]];
    result.levelChange ??= { larger: null, smaller: null };
    bucket = result.levelChange;
  }
  if (delta > (bucket.larger?.delta ?? 0)) bucket.larger = change;
  if (delta < (bucket.smaller?.delta ?? 0)) bucket.smaller = change;
}

// Compare the same stretch even when a bigger step elsewhere dominates the score.
// Preserve the same-level matches. Only look for a changed level in the remaining
// intervals so a delayed walker cannot be compared twice at the same position.
function steps(first, last) {
  const start = first.origin && last.origin ? 0 : 1;
  const a = first.trace.length, b = last.trace.length;
  const result = { matched: 0, larger: null, smaller: null };
  let i = start, j = start;
  function gap(endA, endB) {
    if (i >= endA || j >= endB) return;
    for (const pair of pairs(first, last, i, j, endA, endB, near)) compareStep(result, pair);
  }
  for (const pair of pairs(first, last, start, start, a, b, close)) {
    gap(pair.i, pair.j);
    i = pair.i + 1;
    j = pair.j + 1;
    result.matched++;
    compareStep(result, pair);
  }
  gap(a, b);
  return result;
}

function readWalk(dir, id, route) {
  const row = JSON.parse(readFileSync(join(dir, id + '.json'), 'utf8'));
  if (row.id !== id || row.error || row.pageErrors?.length || row.pageErrors === true) {
    throw Error('Mismatched route ID or replay error');
  }
  if (row.guide !== undefined) {
    const { line, tunnelStart } = row.guide;
    if (!Array.isArray(line) || line.length < 2 || !line.every(p => point(p, 2)) ||
        typeof tunnelStart !== 'boolean') throw Error('Invalid recorded path');
    if (route.line && (!isDeepStrictEqual(line, route.line) || tunnelStart !== !!route.tunnelStart)) {
      throw Error('Recorded path differs from requested route');
    }
  }
  return row;
}

export function compareWalks(routes, before, after) {
  if (!Array.isArray(routes) || !routes.length) throw Error('No routes to compare');
  const ids = new Set(), records = [], incomplete = [];
  const tally = () => ({ kept: 0, failed: 0, gained: 0, lost: 0 });
  const passes = tally(), arrivals = tally(), crossings = tally();
  for (const route of routes) {
    const id = typeof route === 'string' ? route : route?.id;
    if (typeof id !== 'string' || !id || /[/\\]/.test(id) || ids.has(id)) throw Error('Invalid or duplicate route ID ' + id);
    ids.add(id);
    const sides = [];
    for (const [label, dir] of [['before', before], ['after', after]]) {
      try {
        const row = readWalk(dir, id, route);
        const legs = Object.fromEntries(directions.map(d => [d, measure(row[d], route, d, label)]));
        const pass = directions.every(d => (legs[d].crossed ?? legs[d].arrived) && legs[d].peak <= stepLimit);
        sides.push({ row, legs, pass });
      } catch (e) {
        incomplete.push({ id, side: label, reason: e.code ?? e.message });
      }
    }
    if (sides.length !== 2) continue;
    const [a, b] = sides;
    const samePath = !!(a.row.guide && b.row.guide);
    if (samePath && !isDeepStrictEqual(a.row.guide, b.row.guide)) {
      incomplete.push({ id, side: 'pair', reason: 'Different recorded paths' });
      continue;
    }
    const pass = transition(a.pass, b.pass);
    passes[pass]++;
    const record = { id, pass, pathChecked: samePath };
    for (const d of directions) {
      const first = a.legs[d], last = b.legs[d];
      const arrival = transition(first.arrived, last.arrived);
      arrivals[arrival]++;
      record[d] = { arrival, before: first, after: last, ...steps(a.row[d], b.row[d]) };
      if (route.via !== undefined) {
        record[d].crossing = transition(first.crossed, last.crossed);
        crossings[record[d].crossing]++;
      }
    }
    records.push(record);
  }
  const count = key => records.filter(r => directions.some(d => r[d][key])).length;
  const summary = { expected: ids.size, paired: records.length, pathsChecked: records.filter(r => r.pathChecked).length, passes, arrivals,
    larger: count('larger'), smaller: count('smaller') };
  const levelCount = key => records.filter(r => directions.some(d => r[d].levelChange?.[key])).length;
  summary.levelChanges = { larger: levelCount('larger'), smaller: levelCount('smaller') };
  if (records.some(r => r.up.crossing)) summary.crossings = crossings;
  return { summary, limits: { stepLimit, changeLimit, tolerance, viaRadius }, incomplete, records };
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [file, before, after] = process.argv.slice(2);
  if (!after || process.argv.length !== 5) throw Error('Usage: node scripts/compare-terrain-walks.mjs <routes.json> <before> <after>');
  const report = compareWalks(JSON.parse(readFileSync(file, 'utf8')), before, after);
  console.log(JSON.stringify(report));
  if (report.incomplete.length) process.exitCode = 1;
}
