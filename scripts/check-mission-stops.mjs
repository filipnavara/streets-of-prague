// Run against a Vite dev server via the same isolated game as the mission scenarios.
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { mkdirSync, writeFileSync, renameSync } from 'node:fs';
import { dirname } from 'node:path';
import { parseArgs } from 'node:util';

const { values } = parseArgs({ options: {
  url: { type: 'string' }, port: { type: 'string' }, map: { type: 'string' },
  filter: { type: 'string', default: '' },
  out: { type: 'string' },
} });
const cli = fileURLToPath(new URL('./scene.mjs', import.meta.url));
const flags = ['url','port','map'].flatMap(k => values[k] ? ['--' + k, values[k]] : []);
function scene(fn, arg) {
  const cmd = spawnSync(process.execPath, [cli,'eval','--stdin',...flags], {
    input: 'return await (' + fn.toString() + ')(t,' + JSON.stringify(arg) + ')',
    encoding: 'utf8', maxBuffer: 16 * 1024 * 1024,
  });
  if (cmd.stderr) process.stderr.write(cmd.stderr);
  if (cmd.status !== 0) throw cmd.error ?? Error(cmd.stdout || 'Scene command failed');
  return JSON.parse(cmd.stdout);
}

async function inventory(t) {
  t.rest();
  const { world, missions: m, trams, towing } = window.__drive, w = m.w;
  const { HALF } = await import('/src/trams.ts');
  const sites = new Map();
  function add(p, kind, job) {
    if (!p || !Number.isFinite(p.x) || !Number.isFinite(p.y)) throw Error('Missing site for ' + job);
    const { x, y, name } = p;
    const key = [kind, name, x, y].join('|');
    if (!sites.has(key)) sites.set(key, { name, kind, x, y, jobs: [], tile: world.keyAt(x,y) });
    const row = sites.get(key);
    if (!row.jobs.includes(job)) row.jobs.push(job);
  }
  for (const p of w.places()) add(p, 'street', 'shared job pool');
  for (const p of w.hospitals()) add(p, 'hospital', 'ambulance');
  for (const p of w.sights()) add(p, 'sight', 'tour');
  for (const line of trams.lines) for (const halt of line.halts) {
    const p = line.path.at(halt.s - HALF);
    const platform = { name: halt.name, x: p.x + 2.9 * Math.sin(p.ang), y: p.y - 2.9 * Math.cos(p.ang) };
    if (w.inMap(platform)) add(platform, 'platform', 'tram ' + line.ref);
  }
  for (const p of [...towing.yards, ...towing.wrecks]) add({ ...p, name: p.street }, 'tow', 'towing');

  // Ask the scripts for their fixed stops, without starting jobs or spawning actors.
  function plan(id) {
    const def = m.defs.find(d => d.id === id);
    const plan = def.plan(w, m.pick);
    if (!plan) throw Error('Could not plan ' + id);
    return plan.steps;
  }
  for (const step of plan('beer-run')) if (step.at) add(step.at(w, {}), 'pub', 'beer-run');
  const snow = plan('first-snow');
  add(snow[0].at(w, {}), 'lot', 'first-snow');
  add(snow.at(-1).at(w, {}), 'delivery', 'first-snow');
  for (const step of plan('airport-wars').slice(1,3)) add(step.at(w, {}), 'terminal', 'airport-wars');
  const { hotel, meeting } = await import('/src/marathon.ts');
  add(w.location(hotel.name, hotel.lon, hotel.lat), 'lot', 'prague-marathon');
  add(w.location(meeting.name, meeting.lon, meeting.lat), 'foot', 'prague-marathon');
  add(plan('parking-inspector')[0].at(w, {}), 'parking', 'parking-inspector');
  return { base: location.origin, area: world.area, built: world.index.built, sites: [...sites.values()] };
}

async function scan(t, sites) {
  t.rest();
  const { world, missions, dev, taxi } = window.__drive, w = missions.w;
  const { project } = await import('/src/assist.ts');
  const { Car, loadCars } = await import('/src/car.ts');
  // Vite can serve a second copy of the car module after a hot update.
  // Its geometry cache has to be populated before checking a vehicle footprint.
  if (sites.some(s => s.kind === 'tow' || s.kind === 'lot' || s.kind === 'parking') &&
      !(window.__drive.traffic.agents[0]?.car instanceof Car)) await loadCars();
  const { placeCar } = await import('/src/missions.ts');
  const initial = new Set(world.loaded.keys());
  const coords = (x,y) => {
    const [lon,lat] = dev.toLonLat(x,y);
    return [lat,lon].map(n => +n.toFixed(7));
  };
  const rows = [];
  async function load(x,y,r) {
    await world.loadNow(x,y,r,-1);
    const missing = world.around(x,y,r).filter(k => !world.loaded.has(k));
    if (missing.length || !world.loaded.has(world.keyAt(x,y))) throw Error('Missing tiles ' + (missing.join(',') || world.keyAt(x,y)));
  }
  async function check({ x,y,kind,name }) {
    const street = ['street','hospital','platform','terminal'].includes(kind);
    const limit = { hospital:30, terminal:20, platform:18, street:10, sight:90, delivery:20 }[kind];
    await load(x,y,30);
    // Expand only where the nearest lane could lie outside the loaded neighbourhood.
    if (!taxi.stopNear(x,y,19)) await load(x,y,175);
    const point = street ? w.passengerKerb(x,y) : null;
    const [a,b] = point ?? [x,y];
    const distance = Math.hypot(a-x,b-y);
    const errors = [];
    // Sights are drive-by objectives. Their centres can be inside buildings.
    if (kind !== 'sight' && !w.loaded(a,b)) errors.push('blocked target');
    const lane = taxi.stopNear(a,b,165);
    const road = lane && project(lane.edge.path,a,b);
    const metres = road ? +road.d.toFixed(2) : null;
    if (limit && (!road || road.d > limit)) errors.push('outside road radius');
    if (kind === 'street' && road) {
      const [px,py] = w.standAt(a,b);
      if (!w.free(px,py) || project(lane.edge.path,px,py).d >= 10) errors.push('boarding out of reach');
    }
    // A spawn test with the real collision checks, without adding cars to the scene.
    if (kind === 'lot' || kind === 'parking') {
      await load(x,y,55);
      const sandbox = { ...w, rng: () => .5, me: () => ({ x: x+100, y }), addCar() {} };
      const type = kind === 'parking' ? 'hatch' : name === 'Strahov' ? 'coupe' : 'sedan';
      const face = type === 'coupe' ? w.location('Zátopkova',14.385219,50.080446) : undefined;
      if (!placeCar(sandbox,type,x,y,undefined,face)) errors.push('no vehicle spawn');
    }
    if (kind === 'tow') {
      const site = window.__drive.towing.sites.find(s => s.x === x && s.y === y);
      const car = new Car(site.type, () => .5, x, y, site.h, site.paint);
      if (!w.free(x,y) || !car.worldOutline().every(([u,v]) => w.free(u,v))) errors.push('tow spawn blocked');
    }
    const walk = radius => {
      const [u,v] = w.standAt(x,y);
      return w.free(u,v) && Math.hypot(u-x,v-y) < radius;
    };
    if (kind === 'platform' && !walk(5)) errors.push('platform handoff');
    if (kind === 'street' && !walk(15)) errors.push('on-foot handoff');
    if (kind === 'foot' && !walk(9) || kind === 'pub' && !walk(3)) errors.push('pedestrian access');
    return { target: coords(a,b), moved: +distance.toFixed(2), roadMetres: metres, errors };
  }
  try {
    // Fetch nearby tiles in small waves. Keep just this batch and the starting scene.
    const keys = new Set(sites.flatMap(({x,y}) => world.around(x,y,30)));
    const need = [...keys].filter(k => !world.loaded.has(k));
    for (let i=0; i<need.length; i+=6) {
      // load() below retries any failures and records missing data separately.
      await Promise.allSettled(need.slice(i,i+6).map(async k => world.build(k, await world.fetchTile(k))));
    }
    for (const site of sites) {
      const {x,y,...rest} = site;
      const row = { ...rest, origin: coords(x,y) };
      try { Object.assign(row, await check(site)); }
      catch (e) { row.incomplete = String(e); }
      rows.push(row);
    }
  } finally {
    for (const key of world.loaded.keys()) if (!initial.has(key)) world.drop(key);
    world.forget(w.me().x,w.me().y,500);
  }
  return rows;
}

function summarize(report) {
  const { rows, total } = report;
  const flagged = rows.filter(r => r.errors?.length);
  const incomplete = rows.filter(r => r.incomplete);
  const missing = total - rows.length;
  report.summary = { checked: rows.length, flagged: flagged.length, incomplete: incomplete.length + missing };
  return report.summary;
}

function overview(report, base) {
  const { rows, total, area, built } = report;
  const { flagged, incomplete } = summarize(report);
  const lines = [
    '# Mission stop accessibility', '',
    `Map **${area}** built ${built}. Of ${total} checks, **${flagged} need review** and ${incomplete} are incomplete.`, '',
    'Checks are local to each stop. A single address can serve several roles or tram lines. A passing check does not guarantee a route across the city.', '',
    '| Stop type | Checked | Flagged | Incomplete |',
    '|---|---:|---:|---:|',
  ];
  for (const kind of [...new Set(rows.map(r => r.kind))].sort()) {
    const group = rows.filter(r => r.kind === kind);
    lines.push(`| ${kind} | ${group.length} | ${group.filter(r => r.errors?.length).length} | ${group.filter(r => r.incomplete).length} |`);
  }
  const issues = rows.filter(r => r.errors?.length || r.incomplete);
  if (issues.length) lines.push('', '## Stops to inspect', '',
    'Links open the location in the development server. Distances are measured from the vehicle target to the nearest eligible lane. Pedestrian checks use the original location.', '',
    '| Location | Job or pool | Issue | Lane distance | Latitude, longitude |',
    '|---|---|---|---:|---|');
  for (const row of issues) {
    const [lat,lon] = row.origin;
    const url = new URL(base);
    url.search = '?go&start=' + lon + ',' + lat;
    const note = row.incomplete || row.errors.join(', ');
    const jobs = row.kind === 'platform' ? 'Last Tram Home / The Tram Heist · ' + row.jobs.join(', ')
      : row.errors?.includes('on-foot handoff') ? 'The Tram Heist' : row.jobs.join(', ');
    lines.push(`| [${row.name}](${url}) | ${jobs} | ${note.replaceAll('|','/').replaceAll('\n',' ')} | ${row.roadMetres == null ? '—' : row.roadMetres + ' m'} | ${lat}, ${lon} |`);
  }
  return lines.join('\n') + '\n';
}

function run() {
  const { area, built, sites, base } = scene(inventory);
  if (area !== 'praha') throw Error('Expected the Prague map, got ' + area);
  const filter = values.filter.toLowerCase();
  const selected = sites.filter(s => [s.kind, s.name, s.tile, ...s.jobs].some(v => v.toLowerCase().includes(filter)));
  if (!selected.length) throw Error('No matching stops');
  selected.sort((a,b) => a.tile.localeCompare(b.tile));
  const report = { area, built, filter: values.filter, total: selected.length, rows: [] };
  const out = values.out ?? (filter ? 'docs/evidence/mission-stops-filtered.json' : 'docs/evidence/mission-stops.json');
  mkdirSync(dirname(out), { recursive: true });
  console.log(area, built, selected.length, 'stops');
  for (let i=0; i<selected.length; i+=32) {
    const batch = selected.slice(i,i+32);
    const rows = scene(scan, batch);
    if (rows.length !== batch.length) throw Error('Incomplete scene response');
    report.rows.push(...rows);
    const { flagged, checked } = summarize(report);
    writeFileSync(out+'.tmp', JSON.stringify(report,null,2)+'\n');
    renameSync(out+'.tmp',out);
    console.log(checked+'/'+report.total, flagged, 'flagged,', report.summary.incomplete - (report.total - checked), 'incomplete');
  }
  const summary = out.replace(/\.json$/i,'') + '.md';
  writeFileSync(summary, overview(report,base));
  console.log(out, summary);
  process.exitCode = report.summary.incomplete ? 2 : report.summary.flagged ? 1 : 0;
}

try { run(); }
catch (e) { console.error(e); process.exitCode = 2; }
