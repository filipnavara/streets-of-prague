import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import { summarizeRide, traceRide } from './terrain-ride-trace.mjs';

function road(ticks = 30) {
  return Array.from({ length: ticks + 1 }, (_, x) => ({
    x, y: 1, occupied: true, loaded: true, support: 5, ground: 5, body: 5, level: 0,
  }));
}

test('a tunnel roof moves the base probe but leaves the ride alone', () => {
  const samples = road();
  for (const p of samples.slice(14)) Object.assign(p, { level: -1, ground: 16 });
  const r = summarizeRide(samples);
  assert.deepEqual(r.jump, { tick: 20, ground: 11, support: 0 });
  assert.deepEqual(r.changes, [{ tick: 14, from: 0, to: -1, dz: 0 }]);
  assert.equal(r.stop, null);
  assert.equal(r.step.dz, 0);
  assert.equal(r.kink.difference, 0);
  assert.equal(r.lift.height, 0);
});

test('keep the drop before a crash, discard later readings after losing the car or terrain', () => {
  for (const [invalid, reason] of [[{ occupied: false }, 'unoccupied'], [{ loaded: false }, 'missingTerrain'], [{ support: null }, 'missingHeight']]) {
    const samples = road(50);
    for (const p of samples.slice(17)) Object.assign(p, { level: 2, support: 3.5, body: 3.5 });
    samples[18].body = 4;
    Object.assign(samples[32], invalid);
    Object.assign(samples[40], { ground: 0, support: -80, level: 0 });
    const r = summarizeRide(samples);
    assert.deepEqual(r.stop, { tick: 32, reason });
    assert.deepEqual(r.step, { tick: 17, dz: -1.5 });
    assert.deepEqual(r.lift, { tick: 18, height: .5 });
    assert.deepEqual(r.kink, { tick: 20, difference: 1.5 });
    assert.deepEqual(r.changes, [{ tick: 17, from: 0, to: 2, dz: -1.5 }]);
  }
});

test('do not fill missing measurements with zero or include spawn in the ride samples', () => {
  const samples = road(29);
  samples[0].body = 50;
  for (const p of samples.slice(1)) p.body = null;
  samples[0].support = 7;
  const r = summarizeRide(samples);
  assert.deepEqual(r.step, { tick: 1, dz: -2 });
  assert.equal(r.kink, null);
  assert.equal(r.lift, null);
  assert.equal(summarizeRide(samples.slice(0, 10)).jump, null);
});

test('trace only the occupied car during the drive and restore the update hook even on error', async t => {
  const log = [];
  let stops = 0;
  log.stop = () => { stops++; };
  const proto = { update(n) { this.x += n; return this.x; } };
  const car = Object.assign(Object.create(proto), { x: 0, y: 3, gz: 2 });
  const world = { tileAt: x => x < 2 ? { sample: true } : undefined, terrainAt: () => 6 };
  t.after(() => { delete globalThis.__drive; });
  globalThis.__drive = { car, world };
  const trace = {}, score = { arrived: false, jump: 6 };
  const kit = {
    watchCrashes: () => log,
    async follow(distance) {
      assert.equal(car.update(distance), 1);
      log.push({ mine: false, kind: 'wall', kmh: 50 });
      assert.equal(car.update(distance), 2);
      log.push({ mine: true, kind: 'car', kmh: 31 });
      return score;
    },
  };
  assert.equal(await traceRide(kit, trace, 1), score);
  assert.deepEqual(trace.samples.map(p => p.x), [0, 1, 2]);
  assert.deepEqual(trace.contacts, [{ tick: 2, kind: 'car', kmh: 31 }]);
  assert.equal(trace.samples[2].ground, null);
  assert.equal(trace.summary.stop.reason, 'missingTerrain');
  assert.equal(Object.hasOwn(car, 'update'), false);
  assert.equal(stops, 1);
  const own = car.update = () => {};
  kit.follow = async () => { throw Error('interrupted'); };
  await assert.rejects(traceRide(kit, {}), /interrupted/);
  assert.equal(car.update, own);
  assert.equal(stops, 2);
});

test('a cached audit must have traces for both drives when requested', t => {
  const dir = mkdtempSync(join(tmpdir(), 'terrain-rides-'));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  mkdirSync(join(dir, 'control'));
  writeFileSync(join(dir, 'routes.json'), JSON.stringify([{ id: 'a', driveLine: [[0, 0], [1, 0]] }]));
  const audit = (...flags) => spawnSync(process.execPath, [join(import.meta.dirname, 'terrain-audit.mjs'), dir, ...flags], { encoding: 'utf8' });
  const save = fields => writeFileSync(join(dir, 'control', 'a.json'), JSON.stringify([{ id: 'a', mappedDrive: {}, ...fields }]));
  save({});
  assert.equal(audit().status, 0);
  assert.match(audit('--ride-trace').stderr, /fresh output directory to record ride traces/);
  const trace = { summary: summarizeRide(road()) };
  save({ rideTrace: trace });
  assert.match(audit('--ride-trace').stderr, /fresh output directory to record ride traces/);
  save({ rideTrace: trace, mappedRideTrace: trace });
  assert.equal(audit('--ride-trace').status, 0);
  assert.match(audit('--ride-trace', '--widths').stderr, /Cannot record a drive/);
});
