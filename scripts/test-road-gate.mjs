// The road gate (scripts/road-gate.mjs) on made-up reports: a map like its baseline passes,
// and each kind of new break it is meant to stop makes it fail. No map needed.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { mkdtempSync, readFileSync, writeFileSync, rmSync } from 'node:fs';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import { spawnSync } from 'node:child_process';
import { distinctPeaks } from './road-peaks.mjs';

test('a long increasing lean keeps separate peaks in either sampling direction', () => {
  const samples = [[20, 0, 0], [25, 30, 0], [30, 60, 0], [-35, 100, 0]];
  for (const order of [samples.slice(), samples.slice().reverse()]) {
    assert.deepEqual(distinctPeaks(order, 40), [samples[3], samples[1]]);
  }
});

const gate = new URL('./road-gate.mjs', import.meta.url).pathname;
const street = (id, at, extra = {}) => ({ id, name: 'Test', hw: 'residential', length: 100,
  step: 0.05, stepAt: at, bump: 0.05, bumpAt: at, lean: 2, leanAt: at, crown: 0.05, crownAt: at, twist: 1, twistAt: at,
  off: 0, offAt: null, wave2: 0.02, wave2At: at, wave5: 0.05, wave5At: at, wave12: 0.1, wave12At: at, ...extra });
const deck = (id, ends, joins, extra = {}) => ({ id, name: '', hw: 'trunk_link', level: 1, length: 50, break: 0, breakAt: 10,
  breakPlace: ends[0], joins, ends, ...extra });
function reports({ rows = [], decks = [], tunnels = [], places = [] } = {}) {
  const base = [street('drive:1>2>0', ['50.07000', '14.40000']), street('drive:3>4>0', ['50.08000', '14.41000'])];
  return {
    road: { built: 'test', pipeline: 'x', rows: [...base, ...rows], places },
    bridges: { built: 'test', summary: [], rows: [deck('drive:9>8>0', [['50.09000', '14.42000'], ['50.09040', '14.42000']], [0.1, -0.1]), ...decks], tunnels },
  };
}
function run(dir, name, r, extra = []) {
  writeFileSync(join(dir, `${name}-road.json`), JSON.stringify(r.road));
  writeFileSync(join(dir, `${name}-bridges.json`), JSON.stringify(r.bridges));
  return spawnSync(process.execPath, [gate, 'praha', '--road', join(dir, `${name}-road.json`), '--bridges', join(dir, `${name}-bridges.json`),
    '--allow', join(dir, 'allow.json'), ...extra], { encoding: 'utf8' });
}
function withBaseline(baseline, fn) {
  const dir = mkdtempSync(join(tmpdir(), 'road-gate-test-'));
  try {
    writeFileSync(join(dir, 'allow.json'), JSON.stringify({ places: [] }));
    const w = run(dir, 'base', baseline, ['--baseline', 'off', '--write-baseline', join(dir, 'baseline.json')]);
    assert.equal(w.status, 0, w.stderr);
    return fn((name, r, extra = []) => run(dir, name, r, ['--baseline', join(dir, 'baseline.json'), ...extra]), dir);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
}
const pit = (id, at) => street(id, at, { wave12: -4.8, wave12At: at, wave5: -2, wave5At: at });
const known = reports({ rows: [pit('drive:5>6>0', ['50.06000', '14.42000'])] });

test('the same map passes', () => withBaseline(known, (gate) => {
  const r = gate('same', known);
  assert.equal(r.status, 0, r.stdout + r.stderr);
  assert.match(r.stdout, /Nothing blocks/);
}));

test('a new pit blocks on both measures but appears once in the review queue', () => withBaseline(known, (gate, dir) => {
  const save = join(dir, 'result.json');
  const r = gate('pit', reports({ rows: [pit('drive:5>6>0', ['50.06000', '14.42000']), pit('drive:7>8>0', ['50.06568', '14.42331'])] }), ['--save', save]);
  const result = JSON.parse(readFileSync(save));
  assert.equal(result.blocking, 2);
  assert.equal(result.blockingPlaces, 1);
  assert.equal(result.blockingQueue[0].worst.measure, 'wave5');
  assert.equal(result.blockingQueue[0].findings.length, 2);
  assert.equal(r.status, 1);
  assert.match(r.stdout, /NEW dip or crest \(12 m\) 4\.80 m/);
}));

test('a known pit that gets much worse blocks, one a little worse doesn\'t', () => withBaseline(known, (gate) => {
  const worse = gate('worse', reports({ rows: [street('drive:5>6>0', ['50.06000', '14.42000'], { wave12: -6.1, wave12At: ['50.06010', '14.42000'] })] }));
  assert.equal(worse.status, 1);
  assert.match(worse.stdout, /WORSE dip or crest \(12 m\) 6\.10 m \(was 4\.80 m\)/);
  const same = gate('same', reports({ rows: [street('drive:5>6>0', ['50.06000', '14.42000'], { wave12: -4.9, wave12At: ['50.06010', '14.42000'] })] }));
  assert.equal(same.status, 0, same.stdout);
}));

test('a deck end hanging over its street blocks, on a footway it is only listed', () => withBaseline(known, (gate) => {
  const ends = [['50.07145', '14.39772'], ['50.07180', '14.39800']];
  const car = gate('deck', reports({ rows: known.road.rows.slice(2), decks: [deck('drive:20>21>0', ends, [-13.9, 0])] }));
  assert.equal(car.status, 1);
  assert.match(car.stdout, /NEW join at a deck end 13\.90 m/);
  const foot = gate('foot', reports({ rows: known.road.rows.slice(2), decks: [deck('walk:20>21>0', ends, [-13.9, 0], { hw: 'footway' })] }));
  assert.equal(foot.status, 0, foot.stdout);
  assert.match(foot.stdout, /listed, not blocking/);
}));

test('a steep tunnel street blocks', () => withBaseline(known, (gate) => {
  const r = gate('tunnel', reports({ rows: known.road.rows.slice(2), tunnels: [{ id: 'drive:30>31>0', name: '', hw: 'trunk', level: -1, length: 40, grade: 31, gradeAt: 5, gradePlace: ['50.08', '14.38'], off: 0 }] }));
  assert.equal(r.status, 1);
  assert.match(r.stdout, /NEW tunnel grade 31\.0%/);
}));

test('a check that walks fewer streets blocks', () => withBaseline(known, (gate) => {
  const fewer = reports({ rows: known.road.rows.slice(2) });
  fewer.road.rows = fewer.road.rows.slice(1);
  const r = gate('fewer', fewer);
  assert.equal(r.status, 1);
  assert.match(r.stdout, /coverage: streets: 2 walked, 3 in the baseline/);
}));

test('a reported place that gets worse blocks even under the limit', () => {
  const place = (v) => [{ name: 'Sekaninova', at: [50.06568, 14.42331], worst: { wave5: [v, ['50.06568', '14.42331'], 'tertiary Sekaninova'] } }];
  const base = { ...known, road: { ...known.road, places: place(0.1) } };
  withBaseline(base, (gate) => {
    const r = gate('place', { ...known, road: { ...known.road, places: place(0.45) } });
    assert.equal(r.status, 1);
    assert.match(r.stdout, /reported place: Sekaninova: wave \(5 m\) 0\.10 m → 0\.45 m/);
  });
});

test('--warn reports but passes, and the allow list lets a reviewed place through', () => withBaseline(known, (gate, dir) => {
  const bad = reports({ rows: [pit('drive:5>6>0', ['50.06000', '14.42000']), pit('drive:7>8>0', ['50.06568', '14.42331'])] });
  assert.equal(gate('warn', bad, ['--warn']).status, 0);
  writeFileSync(join(dir, 'allow.json'), JSON.stringify({ places: [{ at: [50.06568, 14.42331], radius: 30, measure: 'wave12', max: 5, reason: 'test' },
    { at: [50.06568, 14.42331], radius: 30, measure: 'wave5', max: 2.5, reason: 'test' }] }));
  const r = gate('allowed', bad);
  assert.equal(r.status, 0, r.stdout);
}));

test('a footbridge\'s join is no excuse for a car street\'s at the same place', () => withBaseline(
  reports({ decks: [deck('walk:40>41>0', [['50.07145', '14.39772'], ['50.07180', '14.39800']], [-3, 0], { hw: 'footway' })] }), (gate) => {
    const r = gate('car', reports({ decks: [deck('drive:42>43>0', [['50.07146', '14.39772'], ['50.07180', '14.39800']], [-3, 0])] }));
    assert.equal(r.status, 1, r.stdout);
    assert.match(r.stdout, /NEW join at a deck end 3\.00 m/);
  }));

test('a walk: edge with a street\'s highway tag is not a car street', () => withBaseline(known, (gate) => {
  const r = gate('walk', reports({ rows: [...known.road.rows.slice(2), pit('walk:50>51>0', ['50.06568', '14.42331'])] }));
  assert.equal(r.status, 0, r.stdout);
}));

test('a twin carriageway\'s finding nearby doesn\'t excuse a street\'s own new one', () => {
  // Průmyslová: the one carriageway's tunnel was 96.7 % in the baseline, the other's 14.7 %;
  // the other going to 95.5 % blocks, though the twin's lies 26 m away.
  const tunnel = (id, grade, place) => ({ id, name: 'Průmyslová', hw: 'secondary', level: -1, length: 60, grade, gradeAt: 5, gradePlace: place, off: 0 });
  const a = ['50.08000', '14.38000'], b = ['50.08020', '14.38025'];
  const base = reports({ tunnels: [tunnel('drive:40>41>0', 96.7, a), tunnel('drive:42>43>0', 14.7, b)] });
  withBaseline(base, (gate) => {
    const r = gate('twin', reports({ tunnels: [tunnel('drive:40>41>0', 96.7, a), tunnel('drive:42>43>0', 95.5, b)] }));
    assert.equal(r.status, 1, r.stdout);
    assert.match(r.stdout, /WORSE tunnel grade 95\.5% \(was 14\.7%\)/);
  });
});

test('a street the baseline didn\'t walk is matched by place', () => withBaseline(known, (gate) => {
  // (drive:5>6>0 split and renumbered: the same pit, a new id.)
  const r = gate('split', reports({ rows: [pit('drive:5>66>0', ['50.06000', '14.42000'])] }));
  assert.equal(r.status, 0, r.stdout);
}));

test('a coverage count the check no longer gives blocks', () => withBaseline(known, (gate) => {
  const r = reports({ rows: known.road.rows.slice(2) });
  r.road.lines = undefined;
  const base = { ...known, road: { ...known.road, lines: { waves: { wave2: { km: 10 } } } } };
  withBaseline(base, (gate2) => {
    const out = gate2('nolines', reports({ rows: [pit('drive:5>6>0', ['50.06000', '14.42000'])] }));
    assert.equal(out.status, 1, out.stdout);
    assert.match(out.stdout, /lineKm: not counted/);
  });
}));

test('game links use the map projection without changing comparison coordinates', () => withBaseline(known, (gate, dir) => {
  const at = [50.12604, 14.27617], save = join(dir, 'result.json');
  const data = reports({ rows: [pit('drive:7>8>0', at)] });
  data.road.bbox_wgs84 = [14.2244, 49.9419, 14.7068, 50.1774];
  const r = gate('projected', data, ['--save', save]);
  const [place] = JSON.parse(readFileSync(save)).blockingQueue;
  assert.deepEqual(place.at, at);
  assert.deepEqual(place.gameAt, [50.1258858, 14.2761705]);
  assert.ok(r.stdout.includes('spot=' + place.gameAt.join(',')));
  assert.equal(r.status, 1);
}));
