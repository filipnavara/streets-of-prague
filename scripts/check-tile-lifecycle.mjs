#!/usr/bin/env node
// CPU checks of overlapping mesh work, recovered builds and abandoned photo loads.
//   node scripts/check-tile-lifecycle.mjs
import assert from 'node:assert/strict';
import { registerHooks } from 'node:module';
import { readFileSync } from 'node:fs';
import ts from 'typescript';
registerHooks({ load(url, context, next) {
  if (url.endsWith('.json') && url.startsWith(new URL('../src/', import.meta.url).href))
    return { format: 'json', shortCircuit: true, source: readFileSync(new URL(url), 'utf8') };
  if (!url.endsWith('.ts')) return next(url, context);
  return { format: 'module', shortCircuit: true, source: ts.transpileModule(
    readFileSync(new URL(url), 'utf8').replaceAll('import.meta.env', '({})'),
    { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext } },
  ).outputText };
} });
globalThis.location = { search: '?go' };
globalThis.self = globalThis;
Object.defineProperty(globalThis, 'localStorage', { value: { getItem: () => null, setItem() {} }, configurable: true });
const { TileWorld } = await import('../src/tiles.ts');

function fixture() {
  const jobs = [];
  const world = Object.assign(Object.create(TileWorld.prototype), {
    passageRooms: new Map(),
    turns: [], reveal: [],
    loaded: new Map(), byIndex: new Map(), sky: new Map(), photos: new Map(), pending: new Map(),
    builds: new Map(), retry: new Map(), jsons: new Map(), buildTimes: [],
    dressing: new Set(), inFlight: new Set(), drawTimes: [], last: { i: NaN },
    jobs: [], urgent: 0,
    onDrop() {}, assemble: () => new Promise((resolve, reject) => jobs.push({ resolve, reject })),
  });
  const tile = () => ({ k: '0_0', i: 0, j: 0, shown: false, drawn: null, dressing: null,
    drawAfter: 0, furniture: [], fixtures: [], poles: [], fences: [] });
  const place = (t) => { world.loaded.set(t.k, t); world.byIndex.set(0, t); };
  return { world, jobs, tile, place };
}

// A successful rebuilt tile clears its earlier failure cooldown. A failed attempt
// retains the cooldown and evicts files so an explicit retry fetches fresh data.
{
  const { world, tile, place } = fixture();
  const recovered = tile();
  world.make = async () => { throw new Error('land job failed'); };
  await assert.rejects(world.build(recovered.k, {}), /land job failed/);
  assert.ok(world.retry.get(recovered.k) > performance.now());
  world.make = async () => { place(recovered); return recovered; };
  await world.build(recovered.k, {});
  assert.equal(world.retry.has(recovered.k), false, 'successful recovery removes obsolete retry state');
}

// Prefetched orthophotos may finish after their files were abandoned, without any
// loaded tile for drop() to visit. Keep photos only for the camera or live work.
{
  const { world } = fixture();
  Object.assign(world, { workers: { size: 0 }, building: 0, T: 250, ox: 0, oy: 0,
    jsonRange: null, trimmed: performance.now(), driveBy: new Map(), walkBy: new Map(),
    around: () => ['near', 'loaded'], fetchTile: () => Promise.resolve({}), shown: new Set(), anchors: () => [] });
  const disposed = [];
  let resolveLate;
  const protectedKeys = ['near', 'loaded', 'in-flight', 'building'];
  world.loaded.set('loaded', {}); world.inFlight.add('in-flight'); world.builds.set('building', Promise.resolve({}));
  for (const key of protectedKeys) world.photos.set(key, Promise.resolve({ dispose: () => disposed.push(key) }));
  for (let n = 0; n < 100; n++) {
    const key = `old${n}`;
    world.photos.set(key, Promise.resolve({ dispose: () => disposed.push(key) }));
    world.pending.set(key, Promise.resolve({}));
  }
  world.photos.set('late', new Promise((resolve) => { resolveLate = resolve; }));
  world.update(0, 0, 300);
  await Promise.resolve();
  assert.deepEqual([...world.photos.keys()].sort(), protectedKeys.sort(), 'photo cache keeps camera and live build work only');
  assert.equal(disposed.length, 100, 'already decoded abandoned photos are disposed');
  const replacement = Promise.resolve({ dispose: () => disposed.push('replacement') });
  world.photos.set('late', replacement); // the camera returned before the old image finished
  resolveLate({ dispose: () => disposed.push('late') });
  await Promise.resolve();
  assert.ok(disposed.includes('late'), 'late photo response is disposed after cache retirement');
  assert.equal(world.photos.get('late'), replacement, 'retired response cannot evict a replacement photo');
  assert.ok(!disposed.includes('replacement'), 'replacement texture is not disposed with the old response');
  assert.equal(world.pending.size, 0);
}
for (const failed of [false, true]) {
  const { world, jobs, tile, place } = fixture();
  const old = tile(); place(old);
  const oldDraw = world.dress(old, Promise.resolve([]));
  world.drop(old.k);
  assert.equal(old.shown, false, 'dropping cancels visibility of the old tile');
  const replacement = tile(); place(replacement);
  const newDraw = world.dress(replacement, Promise.resolve([]));
  assert.equal(world.dressing.size, 2, 'both generations still have outstanding mesh work');
  assert.equal(world.busy, true);
  const warn = console.warn;
  try {
    console.warn = () => {};
    if (failed) jobs[0].reject(new Error('old worker failed')); else jobs[0].resolve();
    await oldDraw;
  } finally { console.warn = warn; }
  assert.ok(replacement.dressing, 'replacement still awaits its own worker');
  assert.equal(world.dressing.size, 1, 'old completion does not remove the replacement from scheduling');
  assert.equal(world.busy, true, 'auto graphics still sees streaming in progress');
  assert.equal(replacement.drawAfter, 0, 'old failure does not impose replacement cooldown');
  jobs[1].resolve(); await newDraw;
  assert.equal(world.dressing.size, 0); assert.equal(world.busy, false);
}
// Landmark downloads do not hold up the base build. Two visible tiles that share
// a landmark both keep their base until both replacements can be published.
{
  const { world, tile } = fixture();
  const keys = ['0_0', '1_0'];
  const marks = [{ name: 'landmark', tiles: keys }];
  const files = {};
  const published = [];
  let releaseModel, releaseSecond;
  const model = new Promise(resolve => { releaseModel = resolve; });
  const second = new Promise(resolve => { releaseSecond = resolve; });
  Object.assign(world, {
    landmarks: Promise.resolve(marks), landmarkResults: new Map(), shown: new Set(keys),
    loadLandmark: () => model,
    async make(k, input, sliced, candidates, base, replacing) {
      assert.equal(input, files);
      if (base) {
        assert.deepEqual(candidates, []);
        const preview = { ...tile(), k, base, shown: true, drawn: {} };
        this.loaded.set(k, preview);
        return preview;
      }
      assert.deepEqual(candidates, marks);
      if (k === keys[1]) await second;
      if (await replacing.prepare()) published.push(k);
    },
  });
  const previews = await Promise.all(keys.map(k => world.build(k, files)));
  assert.ok(previews.every(t => !t.base.ready && t.drawn));
  world.upgradeVisible(keys, performance.now());
  assert.deepEqual(published, []);
  releaseModel();
  await new Promise(setImmediate);
  world.upgradeVisible(keys, performance.now());
  await new Promise(setImmediate);
  assert.deepEqual(published, [], 'the completed tile waits for the adjoining one');
  releaseSecond();
  await new Promise(setImmediate);
  assert.deepEqual(published, keys);
}
// Main-thread jobs (a tile's parked cars) run a slice a frame, oldest first, and give
// the same result as run at once; one that fails rejects only its own promise; while
// loadNow runs, a job runs to its end as soon as it is queued.
{
  const { world } = fixture();
  let clock = 0;
  const now = performance.now;
  performance.now = () => clock;
  try {
    function* count(n, out) { for (let i = 0; i < n; i++) { out.push(i); clock += 1; yield; } return out.length; }
    const a = [], b = [];
    const first = world.sliced(count(5, a)), second = world.sliced(count(3, b));
    world.runJobs(2);
    assert.deepEqual([a.length, b.length], [2, 0], 'a slice stops at its budget, oldest job first');
    world.runJobs(10);
    assert.deepEqual([a, b], [[0, 1, 2, 3, 4], [0, 1, 2]], 'every step runs once, in order');
    assert.deepEqual([(await first).value, (await second).value], [5, 3]);
    assert.ok((await first).busy >= 5, 'busy time is the steps\' own');
    function* broken() { yield; throw new Error('parking failed'); }
    const failing = world.sliced(broken()), after = world.sliced(count(1, []));
    world.runJobs(10);
    await assert.rejects(failing, /parking failed/);
    assert.equal((await after).value, 1, 'a failed job does not hold up the next');
    world.urgent = 1;
    const urgent = [];
    const done = world.sliced(count(4, urgent));
    assert.equal(urgent.length, 4, 'during loadNow a job finishes as soon as it is queued');
    assert.equal((await done).value, 4);
  } finally { performance.now = now; }
}
console.log('Tile lifecycle: recovery clears old retry state; abandoned photos dispose on completion; overlapping same-key mesh work retains correct busy/scheduler counts; main-thread jobs run in slices, in order, and at once during loadNow.');
