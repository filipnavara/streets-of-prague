#!/usr/bin/env node
// Runtime regression checks for graphics switches, using the same Chrome and map
// loading as the benchmark. Run against a dev server: node scripts/check-graphics.mjs
// --url http://localhost:5201/ (also covers the legacy WebGL renderer).
import { spawnSync } from 'node:child_process';
const arg = process.argv.indexOf('--url');
const url = (arg >= 0 ? process.argv[arg + 1] : null) || 'http://localhost:5201/';
const check = `(async () => {
  const d = window.__drive, r = d.renderer, g = d.graphics;
  // Vite may serve the game's modules with ?t= versions after an edit. Import the
  // copies actually in use, rather than testing a second set of unused switches.
  const resources = performance.getEntriesByType('resource');
  const loaded = path => resources.filter(e => new URL(e.name).pathname === path).at(-1)?.name || path;
  const { DIRT, LEAVES, ROOF_DETAIL, WATER } = await import(loaded('/src/shading.ts'));
  const { LAMP_SHADOWS, LIGHT_FX } = await import(loaded('/src/lamps.ts'));
  const { POST, postTarget } = await import(loaded('/src/post.ts'));
  const { CANOPY_LEAVES } = await import(loaded('/src/trees.ts'));
  const { AutoTier, SlowWatch } = await import(loaded('/src/graphics.ts'));
  const { PEOPLE_SHADOWS } = await import(loaded('/src/figures.ts'));
  const assert = (ok, message) => { if (!ok) throw new Error(message); };
  for (const [tier, size, samples, look, cars, crowd, blur] of [
    ['lowest',512,0,0,0,0.25,1], ['high',2048,4,1,2,1,1], ['ultra',4096,4,1,3,1,2],
    ['low',1024,0,1,1,0.5,1], ['medium',2048,0,1,1,0.75,1], ['lowest',512,0,0,0,0.25,1],
  ]) {
    const resizeOnly = g.tier === 'low' && tier === 'medium', watched = new Set();
    let disposed = 0;
    const onDispose = () => disposed++;
    if (resizeOnly && r.backend) d.scene.traverse(o => {
      for (const material of (Array.isArray(o.material) ? o.material : [o.material])) if (material) watched.add(material);
    });
    for (const material of watched) material.addEventListener('dispose', onDispose);
    g.set(tier);
    for (const material of watched) material.removeEventListener('dispose', onDispose);
    assert(disposed === 0, 'A sun-map resize does not rebuild materials');
    await new Promise(resolve => setTimeout(resolve, 600));
    assert(d.sky.sun.shadow.mapSize.x === size, tier + ': requested shadow size');
    assert(d.sky.sun.shadow.map.width === size, tier + ': actual shadow size');
    assert(d.sky.sun.shadow.radius === blur, tier + ': shadow edge softening');
    assert(DIRT.value === look && LEAVES.value === look && ROOF_DETAIL.value === look, tier + ': detail');
    const waves = tier !== 'lowest';
    assert(g.water === waves && WATER.value === Number(waves), tier + ': default water');
    assert(POST.on === (tier === 'high' || tier === 'ultra'), tier + ': default bloom');
    assert(CANOPY_LEAVES.value === (tier === 'high' || tier === 'ultra'), tier + ': default canopy sprays');
    assert(LAMP_SHADOWS.value === cars && g.crowd === crowd, tier + ': lamps/crowd');
    assert(PEOPLE_SHADOWS.tier === (tier === 'low' || tier === 'lowest' ? 'simple' : 'full'), tier + ": people's shadows");
    assert(LIGHT_FX.value === Number(tier === 'high' || tier === 'ultra'), tier + ': beams and glints');
    assert(r.getPixelRatio() === 1, tier + ': fixed DPR');
    if (r.backend?.isWebGPUBackend) {
      const target = r._frameBufferTargets.get(r._canvasTarget);
      assert(r.samples === samples && target.samples === samples, tier + ': canvas MSAA');
      const sceneTarget = POST.on ? postTarget() : target;
      assert(sceneTarget.samples === samples, tier + ': scene MSAA');
      const data = r.backend.get(sceneTarget.texture);
      const attachment = data.msaaTexture || data.msaaTextures?.[0] || data.texture;
      assert(attachment.sampleCount === (samples || 1), tier + ': actual MSAA colour attachment');
    } else assert(r.getContext().getContextAttributes().antialias, tier + ': WebGL MSAA');
  }
  const auto = new AutoTier('high', () => false);
  let next;
  for(let i=0;i<60;i++) next=auto.record(35, 1000+i*35);
  assert(next === 'medium', 'Auto steps down');
  auto.hold(4000, 4000);
  for(let i=0;i<60;i++) assert(auto.record(35,4000+i) === null,'Auto warmup');
  for(let i=0;i<60;i++) next=auto.record(35,9000+i*35);
  assert(next === 'low', 'Auto can reach the smaller shadow map');
  // Hitches: a quick mean with every sixth frame frozen for 120 ms. One choppy window
  // holds, the second steps down; a frame of a second or more is a pause.
  const choppy = new AutoTier('high', () => false);
  const run = (t0) => { let n = null; for (let i = 0; i < 60; i++) n = choppy.record(i % 6 ? 16 : 120, t0 + i * 34) ?? n; return n; };
  assert(run(1000) === null, 'Auto waits for a second choppy window');
  assert(run(4000) === 'medium', 'Auto steps down when it keeps hitching');
  // A frame rate held at 30 by the browser or the screen: 33 ms between frames, but
  // each frame's work done in 8. Auto holds; with the work taking 30 ms it steps down.
  const capped = new AutoTier('high', () => false);
  for (let w = 0; w < 4; w++) for (let i = 0; i < 60; i++) { const t = 1000 + (w * 60 + i) * 33; capped.work(8, t); assert(capped.record(33, t) === null, 'Auto holds a capped frame rate'); }
  assert(capped.capped === 4 && capped.stuck === 0, 'Capped windows are counted, not stuck');
  const busy = new AutoTier('high', () => false);
  for (let i = 0; i < 60; i++) { busy.work(30, 1000 + i * 33); next = busy.record(33, 1000 + i * 33); }
  assert(next === 'medium' && busy.capped === 0, 'Auto steps down when the frame was working');
  // Under half the frame rate wanted: two tiers down at once.
  const slowest = new AutoTier('high', () => false);
  for (let i = 0; i < 60; i++) next = slowest.record(70, 1000 + i * 70);
  assert(next === 'low', 'Auto drops two tiers when far too slow');
  // A level the player chose is only watched (SlowWatch): five windows in a row under
  // 25 frames a second say so; 30 a second doesn't, nor does a rate capped by the browser.
  const watch = new SlowWatch();
  const windows = (w, ms, work, t0 = 1000) => { let said = false; for (let k = 0; k < w; k++) for (let i = 0; i < 60; i++) { const t = t0 + (k * 60 + i) * ms; if (work) watch.work(work, t); said = watch.record(ms, t) || said; } return said; };
  assert(!windows(4, 50) && windows(1, 50, 0, 20000), 'A chosen level slow for five windows is said');
  watch.hold(0, 0);
  assert(!windows(8, 33), 'A chosen level at 30 frames a second is not slow');
  assert(!windows(8, 50, 10, 60000), 'A chosen level capped by the browser is not slow');
  // Where Auto starts, by the graphics chip (graphics.ts, AUTO_START).
  const { autoStart } = await import('/src/graphics.ts');
  assert(autoStart('intel gen-12lp', false) === 'lowest' && autoStart('qualcomm adreno-6xx', true) === 'lowest', 'Auto starts low chips on Lowest');
  assert(autoStart('arm valhall', true) === 'low' && autoStart('Adreno (TM) 650, or similar', true) === 'low', 'Auto starts weaker phones on Low');
  assert(autoStart('apple', true) === 'high' && autoStart('nvidia ampere', false) === 'high' && autoStart('', true) === 'medium' && autoStart('', false) === 'high', 'Auto starts others as before, or High on phones that hold it');

  // A frame over 100 ms is put down to the part that took longest, if it took enough of it.
  const { blame, scriptCause } = await import(loaded('/src/hitches.ts'));
  const before = (o) => ({ began: 0, ended: 0, work: 10, tiles: 0, joined: false, render: 0, built: false, gpu: 0, ...o });
  assert(blame(150, before({ work: 140, render: 120, built: true }), [], true) === 'shaders', 'A long frame that built a shader is the shaders');
  assert(blame(150, before({ work: 140, render: 120 }), [], true) === 'drawing', 'A long drawing without a build is the drawing');
  assert(blame(150, before({ work: 140, render: 20 }), [], true) === 'game', 'A long frame outside the drawing is the game');
  assert(blame(150, before({ work: 140, render: 120, joined: true }), [], true) === 'tiles', 'Drawing a new tile is the tiles');
  assert(blame(150, before({ work: 140, render: 20, gpu: 150 }), [], true) === 'game', 'The GPU only when the main thread does not explain it');
  assert(blame(150, before({ work: 100, tiles: 90 }), [], true) === 'tiles', 'A long tile update is the tiles');
  assert(blame(150, before({ gpu: 130 }), [], true) === 'gpu', 'A long GPU frame is the GPU');
  assert(blame(150, before(), [{ start: 0, ms: 120, cause: scriptCause({ invoker: 'Worker.onmessage', sourceURL: 'https://x/assets/index-a.js' }) }], true) === 'tiles', 'A worker reply between frames is the tiles');
  assert(blame(150, before(), [{ start: 0, ms: 120, cause: scriptCause({ invoker: 'Promise.then', sourceURL: 'https://x/assets/three.webgpu-b.js' }) }], true) === 'shaders', 'A three.js script between frames is the shaders');
  assert(blame(150, before(), [], true) === 'waiting' && blame(150, before(), [], false) === 'unknown', 'Nothing timed is waiting, or unknown without long animation frames');
  const paused = new AutoTier('high', () => false);
  for (let w = 0; w < 3; w++) for (let i = 0; i < 60; i++) assert(paused.record(i ? 16 : 5000, 1000 + w * 2000 + i * 20) === null, 'A pause is not a hitch');
  g.set('ultra');
  g.set('auto');
  assert(g.tier === (g.auto.top === 'ultra' ? 'ultra' : 'high'), 'Auto respects its device ceiling');
  g.set('high');
  g.setWater(false);
  g.set('low');
  assert(!g.water && WATER.value === 0, 'Water Off overrides Low');
  g.setWater(true);
  assert(g.water && WATER.value === 1, 'Water On restores waves on Low');
  g.set('lowest');
  assert(WATER.value === 0, 'Lowest skips water effects');
  // The normal preset cap also works without the benchmark's fixed-DPR override.
  g.fixedRatio = null;
  g.set('lowest');
  assert(r.getPixelRatio() === Math.min(devicePixelRatio, .75), 'Lowest uses its own resolution cap');
  g.set('low');
  assert(r.getPixelRatio() === Math.min(devicePixelRatio, 1), 'Low restores its resolution cap');
  g.set('lowest');
  g.custom = null;
  g.set('custom');
  const { t } = await import(loaded('/src/i18n.ts'));
  const settings = [...document.querySelectorAll('.corner-btn')].find(b => b.ariaLabel === t('Settings'));
  assert(settings, 'Settings button exists');
  settings.click();
  const selected = label => document.querySelector('select[data-custom="' + label + '"]').selectedOptions[0].textContent;
  assert(selected('Sharpness') === t('Up to 0.75×'), 'Custom represents Lowest sharpness correctly');
  assert(selected('Sun shadows') === t('Very coarse (512)'), 'Custom represents Lowest shadows correctly');
  document.querySelector('dialog.settings').close();
  g.set('low');
  return 'Graphics checks passed: ' + (r.backend ? 'WebGPU' : 'WebGL');
})()`;
for (const extra of ['', '&renderer=webgl&dev']) {
  const run = spawnSync(process.execPath, ['scripts/bench.mjs', '--url', url,
    '--scenes','stand','--dpr','1','--seconds','1','--extra',extra,'--eval',check,'--stack', ...(extra ? [] : ['--require-webgpu'])],
  {encoding:'utf8'});
  process.stdout.write(run.stdout || '');
  process.stderr.write(run.stderr || '');
  if (run.status !== 0 || /console:|page error:/.test(run.stderr || '')) process.exit(run.status || 1);
}
