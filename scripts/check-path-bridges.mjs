// node scripts/check-path-bridges.mjs [--data public/data] [--save report.json]
// Test the clear opening and the height change onto every mapped walking/cycling
// deck. Each row represents a terminal way end, not a whole named bridge.
import { readFileSync, existsSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { gunzipSync } from 'node:zlib';
import { parseArgs } from 'node:util';
import proj4 from 'proj4';
import { meshGround } from './tin-ground.mjs';
import { withStreetProfile, withMagistrala } from '../src/magistrala.ts';
import { heightSampler, decodeHeights, pointLabels, terraceAt, flatTerraces, stepLineIndex, lineReach, decodeLevels, withRamps } from '../src/terrain.ts';
import { stepEdges, shortenInto, INTO_TUNNEL } from '../src/stepEdges.ts';
import { clipLine, onPolygons } from '../src/map/geo.ts';
import { segDist } from '../src/network.ts';
import { bridgeApproaches, byLevel } from '../src/roadLevels.ts';
import { pathLandings, landingCrossers, withLandings } from '../src/map/pathBridges.ts';
import { fitCycleBridge } from '../src/map/rokytkaBridge.ts';
import { bridgeWalk, withBridgeWalk } from '../src/map/bridgeWalk.ts';

const { values: opts } = parseArgs({ options: { data: { type: 'string', default: 'public/data' }, banks: { type: 'string' }, save: { type: 'string' }, baseline: { type: 'boolean' }, overlay: { type: 'string' }, against: { type: 'string' } } });
const dir = join(opts.data, 'praha_now'), tiles = join(dir, 'tiles');
const index = JSON.parse(readFileSync(join(dir, 'index.json')));
const { terrain: { n, step, unit }, bbox_wgs84: [w, s, e, north] } = index;
const ll = proj4('+proj=tmerc +lat_0=' + (s + north) / 2 + ' +lon_0=' + (w + e) / 2 + ' +ellps=WGS84 +units=m', 'EPSG:4326');
const overlay = opts.overlay && join(opts.overlay, 'praha_now');
const mesh = meshGround(dir, index, { ...opts, overlay });
const rows = [], ids = new Set(), ends = new Set();
const round = v => Math.round(v * 100) / 100;
if (overlay && existsSync(join(overlay, 'index.json')) &&
    JSON.parse(readFileSync(join(overlay, 'index.json'))).built !== index.built) throw new Error('Overlay build differs from the base map');
for (const k of index.terrain.structures) {
  const file = k + '.json', replacement = overlay && join(overlay, 'tiles', file);
  const t = JSON.parse(readFileSync(replacement && existsSync(replacement) ? replacement : join(tiles, file)));
  if (!t.pathBridges?.length) continue;
  const [x0, y0, x1, y1] = t.box;
  const bin = name => {
    const file = k + '.' + name + '.bin.gz';
    const updated = overlay && join(overlay, 'tiles', file);
    const b = gunzipSync(readFileSync(updated && existsSync(updated) ? updated : join(tiles, file)));
    return b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength);
  };
  const raw = bin('height'), labels = pointLabels(raw, n);
  const heights = decodeLevels(bin('levels'), n, t.structures.length, 0);
  let stairs;
  const base = mesh(k, t, heightSampler(decodeHeights(raw, n, 0, unit), t.box, n, step, labels, terraceAt(t.terraces),
    flatTerraces(t.terraces, 0), stepLineIndex(t.stepLines, 0, lineReach(step), unit)), 0, heights, m => { stairs = m.fit?.stairs; });
  const cycle = fitCycleBridge(t.structures, t.box);
  const special = cycle?.walk ?? bridgeWalk(t.walk);
  const rawGround = withBridgeWalk(withStreetProfile(base, t.magistrala, 0, 0, stairs), special, 0, stairs);
  const structures = cycle?.fitted ?? t.structures;
  const decks = structures.map((l, i) => {
    const deck = withRamps(heightSampler(heights[i], t.box, n, step), l.ramps, 0);
    return { ...l, on: onPolygons(l.polys), height: t.roadGrades ? withMagistrala(deck, t.magistrala, l.level, 0) : deck };
  });
  const landings = opts.baseline || special ? [] : pathLandings(t.pathBridges, decks, t.terraces ?? [], rawGround, t.box, 0);
  const ground = withLandings(rawGround, landings, stairs);
  const drive = t.drive ?? [], walk = t.walk ?? [];
  const tunnels = [...drive, ...walk].filter(e => e.tunnel).flatMap(e => [e.pts[0], e.pts.at(-1)]);
  const short = pts => tunnels.length ? shortenInto(pts, tunnels, INTO_TUNNEL) : [pts];
  const ways = [
    ...landingCrossers(landings), ...(cycle?.crossers ?? []),
    ...drive.filter(e => !e.bridge && !e.tunnel).flatMap(e => byLevel(e).flatMap(p => clipLine(p.pts, t.box).flatMap(short).map(pts => ({ pts, half: e.width / 2 + 2.5 })))),
    ...drive.flatMap(e => bridgeApproaches(e).map(pts => ({ pts, half: e.width / 2 + 2.5 }))),
    ...walk.filter(e => !e.bridge && !e.tunnel).flatMap(e => clipLine(e.pts, t.box).flatMap(short).map(pts => ({ pts, half: Math.max(1.5, e.width / 2 + .5) }))),
  ];
  const paved = onPolygons(['road', 'sett', 'pavement', 'pavement_asphalt', 'dirt', 'path'].flatMap(key => t.roads[key] ?? [])
    .concat(t.areas.square ?? [], t.areas.square_asphalt ?? [], t.areas.square_setts ?? []));
  const edges = stepEdges(labels || t.terraces?.length ? t.terraces ?? [] : null, t.areas.water ?? [], ground, t.box, ways);
  for (const path of t.pathBridges) {
    ids.add(path.id);
    const deck = decks.find(l => l.level === path.level);
    for (const i of path.ends) {
      const id = path.id + '/' + i;
      ends.add(id);
      const [x, y] = path.pts[i], [u, v] = path.pts[i ? i - 1 : 1];
      if (x < x0 || x >= x1 || y < y0 || y >= y1) continue;
      const len = Math.hypot(u - x, v - y) || 1, dx = (u - x) / len, dy = (v - y) / len;
      const at = (d, l = 0) => [x + dx * d - dy * l, y + dy * d + dx * l];
      const inside = Math.min(1.5, len / 2);
      const z = deck.height(...at(.05));
      const [lon, lat] = ll.forward([x, y]);
      const fit = landings.find(l => l.level === path.level && l.x === x && l.y === y);
      const row = { id, fit: !!fit, graded: !!fit?.length, tile: k, hw: path.hw, x, y, lat, lon, heading: Math.atan2(dx, dy) * 180 / Math.PI, z: round(z) };
      rows.push(row);
      if (!deck.on(...at(inside)) || !Number.isFinite(z)) { row.missing = true; continue; }
      const width = sign => { let d = .1; while (d < 5 && deck.on(...at(inside, d * sign))) d += .1; return d - .05; };
      const half = Math.min(width(1), width(-1));
      row.half = round(half);
      const local = ([x, y]) => x >= x0 && x < x1 && y >= y0 && y < y1;
      const approach = [.1, .5, 1, 2, 3, 4, 5].map(d => at(-d)).filter(local).map(p => ground(...p));
      // A bend can meet the end even when there's no pavement straight
      // ahead. Look for an incoming walk edge before flagging a gap.
      if (local(at(-2))) row.noApproach = ![.5, 1, 2].some(d => paved(...at(-d))) &&
        !walk.some(e => !e.bridge && !e.tunnel && e.pts.some((p, i) => i && segDist(x, y, e.pts[i - 1], p) < 1));
      if (!approach.length) { row.seam = true; continue; }
      row.profile = approach.map(round);
      row.join = round(Math.abs(z - approach[0]));
      row.step = round(Math.max(0, ...approach.slice(1).map((h, i) => Math.abs(h - approach[i]))));
      row.seam = approach.length < 7;
      row.pad = t.terraces?.some(p => p.h != null && onPolygons(p.polys)(...at(-.1))) ?? false;
      const blocks = edges.filter(({ a, b, ha, hb }) => {
        const sx = b[0] - a[0], sy = b[1] - a[1], across = Math.abs(sx * dy - sy * dx);
        if (across < .4 * Math.hypot(sx, sy) || Math.abs((ha + hb) / 2 - z) > 1.5) return false;
        const along = ((a[0] + b[0]) / 2 - x) * dx + ((a[1] + b[1]) / 2 - y) * dy;
        const lateral = ((a[1] + b[1]) / 2 - y) * dx - ((a[0] + b[0]) / 2 - x) * dy;
        return along >= -4 && along <= 3 && Math.abs(lateral) < Math.min(half, 3) - .2 + across / 2;
      });
      row.blocks = blocks.length;
      row.walls = blocks.filter(e=>e.parapet).length;
    }
  }
}
if (!ids.size) throw new Error('No pathBridges metadata. Assemble tiles with the updated pipeline first.');
const flagged = {
  obstructed: r => r.blocks > 0,
  walls: r => r.walls > 0,
  joins: r => r.join > .5,
  steps: r => r.step > .5,
  noApproach: r => r.noApproach,
  missing: r => r.missing,
  truncated: r => r.seam,
};
const unlocated = [...ends].filter(id => !rows.some(r => r.id === id));
const summary = {
  built: index.built, ways: ids.size, ends: ends.size, checked: rows.length,
  fitted: rows.filter(r => r.fit).length, graded: rows.filter(r => r.graded).length,
  ...Object.fromEntries(Object.entries(flagged).map(([k, test]) => [k, rows.filter(test).length]))
};
console.log(summary);
const changes = {};
if (opts.against) {
  const before = JSON.parse(readFileSync(opts.against));
  const prev = new Map(before.rows.map(r => [r.id, r]));
  if (before.summary.built !== index.built || prev.size !== rows.length || rows.some(r => !prev.has(r.id))) throw new Error('Map or bridge identities differ');
  for (const [key, test] of Object.entries(flagged)) {
    const added = rows.filter(r => test(r) && !test(prev.get(r.id))).map(r => r.id);
    const cleared = rows.filter(r => !test(r) && test(prev.get(r.id))).map(r => r.id);
    changes[key] = { added, cleared };
    console.log(key, 'cleared', cleared.length, 'new', added.length);
  }
}
if (opts.save) writeFileSync(opts.save, JSON.stringify({ summary, unlocated, changes, rows }, null, 2));
