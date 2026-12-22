// Evaluate the exact same sampled routes and thresholds on both versions.
import { readFileSync, writeFileSync, mkdirSync, existsSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { resolve } from 'node:path';
import { stations } from '../scenarios/terrain-v2-lanes.ts';
import { scan } from '../scenarios/terrain-v2-crossings.ts';
import { driveApproach } from '../scenarios/terrain-v2.ts';
import { heading } from '../scenarios/reported-road-rides.ts';
import { summarizeRide, traceRide } from './terrain-ride-trace.mjs';

async function measure(t, sites, widthsOnly, recordGrid, recordRide) {
  const rows = [];
  for (const { id, line, level, half, driveLine, centre } of sites) {
    const row = { id };
    rows.push(row);
    const check = (name, pass, detail) => {
      row[name.endsWith(' surface') ? 'scan' : 'drive'] = { pass, ...JSON.parse(detail) };
    };
    try {
      t.time('11:00');
      t.weather('clear');
      await t.go(line[0], { heading: heading(line[0], line[1]) });
      t.empty();
      row.strips = [];
      for (let width = 1; width < half; width += 0.5) {
        scan({ heights: t.heights, check }, id, line, level, width);
        row.strips.push({ half: width, ...row.scan });
      }
      // Record the exact fixed-width samples for independent kerb analysis.
      // Keep the requested level separate from the ground fallback at landings.
      if (recordGrid) row.grid = [];
      scan({ heights: p => {
        const h = t.heights(p);
        if (recordGrid) row.grid.push([...p, h[level] ?? h[0], h[level] != null]);
        return h;
      }, check }, id, line, level, half);
      row.strips.push({ half, ...row.scan });
      if (widthsOnly) continue;
      row.profile = line.map(p => t.heights(p));
      const mid = Math.floor(line.length/2);
      const [x,y] = t.toLocal(line[mid]);
      const h = row.profile[mid];
      const shot = await t.look({x,y,gz:h[level] ?? h[0]}, {
        name:id, heading: heading(line[mid-1],line[mid+1]), columns:2, width:640,
        views:['top',{from:180,dist:13,eye:1.6}],
      });
      row.views = shot.views;
      // All routes start on the approach. Record the actual initial pose.
      const kit = Object.create(t, {
        check: { value: check },
        eyes: { set(value) { t.eyes = value; } },
        drive: { value: async type => {
          const car = await t.drive(type);
          row.start = [car.x,car.y,car.h,car.level];
          return car;
        } },
      });
      if (recordRide) {
        kit.follow = (...args) => traceRide(t, row.rideTrace = {}, ...args);
      }
      await driveApproach(kit, id, 0, line);
      if (driveLine) {
        row.mappedDrive = row.drive;
        row.mappedStart = row.start;
        if (recordRide) {
          row.mappedRideTrace = row.rideTrace;
          delete row.rideTrace;
        }
        row.centre = centre;
        await driveApproach(kit, id, 0, driveLine);
      }
    } catch (error) {
      row.error = String(error);
      t.eyes = null;
      try { t.exit(); } catch {}
    }
  }
  return rows;
}

const widthsOnly = process.argv.includes('--widths');
const recordGrid = process.argv.includes('--grid');
const recordRide = process.argv.includes('--ride-trace');
if (widthsOnly && recordRide) throw Error('Cannot record a drive with --widths');
const [root, overlay] = process.argv.slice(2).filter(arg => !['--widths','--grid','--ride-trace'].includes(arg));
const sites = JSON.parse(readFileSync(resolve(root,'routes.json')));
const out = resolve(root, overlay ? 'fitted' : 'control');
mkdirSync(out, {recursive:true});
const batchSize = widthsOnly ? sites.length || 1 : 5;
const funcs = [stations,scan,driveApproach,heading,summarizeRide,traceRide,measure].map(f => 'const '+f.name+' = '+f.toString()+';').join('\n');
for (let i=0; i<sites.length; i+=batchSize) {
  const group = sites.slice(i,i+batchSize);
  const file = resolve(out,widthsOnly ? 'widths.json' : group[0].id+'.json');
  if (existsSync(file)) {
    const saved = JSON.parse(readFileSync(file));
    if (saved.length !== group.length || saved.some((r,i) =>
      r.id !== group[i].id || (!widthsOnly && !!r.mappedDrive !== !!group[i].driveLine)))
      throw Error('Use a fresh output directory when changing drive routes');
    if (recordGrid && saved.some(r => !r.grid))
      throw Error('Use a fresh output directory to record grids');
    if (recordRide && saved.some(r => !r.rideTrace?.summary || (r.mappedDrive && !r.mappedRideTrace?.summary)))
      throw Error('Use a fresh output directory to record ride traces');
    continue;
  }
  const code = funcs+'\nreturn await measure(t,'+JSON.stringify(group)+','+widthsOnly+','+recordGrid+','+recordRide+');';
  const args = ['scripts/scene.mjs','eval','--stdin','--fresh','--size','1024x640','--out',out];
  if (overlay) args.push('--map',resolve(overlay));
  if (process.env.SCENE_URL) args.push('--url',process.env.SCENE_URL);
  const result = spawnSync(process.execPath,args,{input:code,maxBuffer:64*1024*1024,encoding:'utf8',stdio:['pipe','pipe','inherit']});
  if (result.status !== 0) throw result.error || Error(result.stdout);
  const rows = JSON.parse(result.stdout.split('\n  screenshot:')[0]);
  for (const r of rows) console.log(r.id, r.error ?? (widthsOnly ? r.strips.map(s => s.pass) : [r.scan.pass,r.drive.pass,r.drive.lift]));
  if (rows.every(r => r.error)) throw Error('All cases failed to execute');
  writeFileSync(file, JSON.stringify(rows,null,2));
}
