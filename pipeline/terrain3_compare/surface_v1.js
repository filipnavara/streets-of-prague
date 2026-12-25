// The built map's own surface (V1) on a grid, for terrain3_compare.surface_check: plain JSON, for
// `scene.mjs eval --stdin --extra "&nosolved"`. Put `const UNITS=[{key, at:[lat,lon], box:[x0,y0,x1,y1],
// tiles:[...]}], CELL=2;` before it. For each unit, the game goes there, waits for its tiles, and at
// each cell's middle reads what the game itself stands on (tiles.ts):
//   g: world.terrainAt (the ground, level 0), in metres above sea level (ref added);
//   w: on open water (world.waterAt, the map's water with the weirs cleared), the water side's
//      height (terrainAt(x, y, true)), else NaN;
//   levels[l]: world.levelAt(x, y, l, false) for each bridge or tunnel level l (-4..-1, 1..6) the
//      tile has there, NaN elsewhere.
// Arrays are float32, rows north from the box's south edge, base64.
const W = __drive.world, cell = typeof CELL != 'undefined' ? CELL : 2, res = [];
const b64 = a => { const u = new Uint8Array(a.buffer, a.byteOffset, a.byteLength); let s = ''; for (let i = 0; i < u.length; i += 32768) s += String.fromCharCode(...u.subarray(i, i + 32768)); return btoa(s); };
for (const u of UNITS) {
  const t0 = Date.now();
  await t.go(u.at);
  let i = 0;
  for (; i < 200 && !u.tiles.every(k => W.loaded.get(k)?.drawn && W.loaded.get(k)?.sample); i++) await t.wait(.2);
  const missing = u.tiles.filter(k => !(W.loaded.get(k)?.drawn && W.loaded.get(k)?.sample));
  if (missing.length) { res.push({ key: u.key, missing }); continue; }
  const [x0, y0, x1, y1] = u.box, nx = Math.round((x1 - x0) / cell), ny = Math.round((y1 - y0) / cell), n = nx * ny;
  const g = new Float32Array(n), w = new Float32Array(n).fill(NaN), lv = {};
  for (let r = 0; r < ny; r++) for (let c = 0; c < nx; c++) {
    const x = x0 + (c + 0.5) * cell, y = y0 + (r + 0.5) * cell, o = r * nx + c, tl = W.tileAt(x, y);
    g[o] = tl?.sample ? W.terrainAt(x, y) + W.ref : NaN;
    if (W.waterAt(x, y) === true) w[o] = W.terrainAt(x, y, true) + W.ref;
    if (!tl) continue;
    for (const l of tl.levels) {
      if (!l.level || !l.grid.at(x, y)) continue;
      const h = l.sample(x, y);
      if (!Number.isFinite(h)) continue;
      const a = lv[l.level] ??= new Float32Array(n).fill(NaN);
      a[o] = Number.isNaN(a[o]) ? h + W.ref : Math.max(a[o], h + W.ref);
    }
  }
  res.push({ key: u.key, nx, ny, cell, ref: W.ref, ms: Date.now() - t0, g: b64(g), w: b64(w), levels: Object.fromEntries(Object.entries(lv).map(([k, a]) => [k, b64(a)])) });
}
return { res };
