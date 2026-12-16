// Every tram stop island and every stop lane the game paints, across the built map: what
// src/tramIslands.ts and src/tramStopPaint.ts find in each tile, as the game finds it.
//
//   node scripts/survey-tram-stops.mjs [area] [out.json]   # area: praha (default)
//
// Prints the counts and writes each find with where it is (lat, lon), which way the cars
// run (compass degrees), the wedge's or the lane's length, and a Google Maps link to check
// it against the aerial photo.
import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import proj4 from 'proj4';
import { tramIslandNoses } from '../src/tramIslands.ts';
import { tramHalts, tramStopPaint } from '../src/tramStopPaint.ts';

const area = process.argv[2] ?? 'praha', out = process.argv[3];
const dir = `public/data/${area}_now`;
const index = JSON.parse(readFileSync(`${dir}/index.json`, 'utf8'));
const [w, s, e, n] = index.bbox_wgs84;
const local = `+proj=tmerc +lat_0=${(s + n) / 2} +lon_0=${(w + e) / 2} +k=1 +x_0=0 +y_0=0 +ellps=WGS84 +units=m`;
const lonLat = (x, y) => proj4(local, 'EPSG:4326', [x, y]);
const compass = (ang) => Math.round(((90 - ang * 180 / Math.PI) % 360 + 360) % 360);
const where = (x, y) => { const [lon, lat] = lonLat(x, y); return { lat: +lat.toFixed(6), lon: +lon.toFixed(6), map: `https://www.google.com/maps/@${lat.toFixed(6)},${lon.toFixed(6)},40m/data=!3m1!1e3` }; };

// A tile's streets, as much of it as these need.
const cache = new Map();
function tile(i, j) {
  const k = `${i}_${j}`;
  if (cache.has(k)) return cache.get(k);
  const path = `${dir}/tiles/${k}.json`;
  let t = null;
  if (existsSync(path)) {
    const d = JSON.parse(readFileSync(path, 'utf8'));
    t = { i: d.i, j: d.j, box: d.box, pav: [...(d.roads?.pavement ?? []), ...(d.roads?.pavement_asphalt ?? [])],
      roads: [...(d.roads?.road ?? []), ...(d.roads?.sett ?? [])], trams: (d.rails ?? []).filter(r => r.kind === 'tram').map(r => r.pts), crossings: d.crossings ?? [], bays: d.areas?.parking ?? [] };
  }
  cache.set(k, t);
  return t;
}

const islands = [], lanes = [];
const halts = tramHalts(JSON.parse(readFileSync(`${dir}/lines.json`, 'utf8')).lines);
const T = index.tile, ox = index.origin[0], oy = index.origin[1];
const keyOf = (x, y) => [Math.floor((x + ox) / T), Math.floor((y + oy) / T)];
const started = Date.now();
let tiles = 0;
for (const [i, j] of index.tiles) {
  const t = tile(i, j);
  if (!t?.trams.length) continue;
  tiles++;
  for (const nose of tramIslandNoses(t.pav, t.roads, t.trams, t.crossings, t.box)) {
    const ring = nose.area[0]?.[0];
    const wedge = ring ? Math.round(Math.max(Math.hypot(ring[0][0] - ring[2][0], ring[0][1] - ring[2][1]), Math.hypot(ring[1][0] - ring[2][0], ring[1][1] - ring[2][1]))) : 0;
    islands.push({ tile: `${i}_${j}`, x: Math.round(nose.x), y: Math.round(nose.y), heading: compass(nose.ang), wedge, ...where(nose.x, nose.y) });
  }
}
// Each halt once, with the streets of its tile and those round it.
for (const h of halts) {
  const [i, j] = keyOf(h.x, h.y), near = [];
  for (let di = -1; di <= 1; di++) for (let dj = -1; dj <= 1; dj++) { const t = tile(i + di, j + dj); if (t) near.push(t); }
  if (!near.length) continue;
  const r = tramStopPaint([h], near.flatMap(t => t.pav), near.flatMap(t => t.roads), near.flatMap(t => t.trams), near.flatMap(t => t.crossings), undefined, near.flatMap(t => t.bays));
  if (!r.area.length) continue;
  const [a, b] = r.area[0][0];
  lanes.push({ x: Math.round(h.x), y: Math.round(h.y), heading: compass(h.ang), lane: Math.round(Math.hypot(b[0] - a[0], b[1] - a[1])), ...where(h.x, h.y) });
}
console.log(`${tiles} tiles with tram tracks, ${halts.length} halts: ${islands.length} island noses (${islands.filter(i => i.wedge).length} with a wedge), ${lanes.length} stop lanes, in ${((Date.now() - started) / 1000).toFixed(0)} s`);
if (out) writeFileSync(out, JSON.stringify({ islands, lanes }, null, 1));
