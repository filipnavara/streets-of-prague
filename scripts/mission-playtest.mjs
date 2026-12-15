#!/usr/bin/env node
// Run from the checkout with a dev server. Pass chapter IDs or no arguments
// for the campaign. One scene command per job keeps a useful partial report.
// These are accelerated objective playthroughs. Long drives, police evasion,
// sustained steering beside moving targets and collision damage are staged.
// job-tram-heist and job-* cover platform boarding and the service jobs.
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const cli = fileURLToPath(new URL('./scene.mjs', import.meta.url));
function scene(code) {
  const result = spawnSync(process.execPath, [cli,'eval','--stdin'], { input: code, encoding:'utf8' });
  if (result.stderr) process.stderr.write(result.stderr);
  if (result.status !== 0) throw new Error(result.stdout || 'Scene command failed');
  return JSON.parse(result.stdout);
}

async function play(t, id) {
  const { missions, dialog, empire } = window.__drive;
  const w = missions.w;
  const report = { id, legs: [], paid: 0 };
  const old = structuredClone(empire.data), money = w.wallet.balance;
  try {
    t.clearJobs();
    t.set({ stars: 0 });
    t.time(id === 'night-race' ? '22:00' : '14:00');
    await t.onFoot();
    await t.go(id === 'mind-the-gap' ? 'mustek' : 'ujezd');
    if (id !== 'mind-the-gap') await t.drive('sedan');
    t.startJob(id);
    let step = -1, tries = 0;
    for (let i=0; missions.run && i<240; i++) {
      const run = missions.run, at = missions.target(), me = w.me();
      if (dialog.active) { dialog.next(); await t.frames(2); continue; }
      if (step !== run.i) {
        step = run.i;
        tries = 0;
        const nav = t.nav();
        const metres = at ? Math.round(Math.hypot(me.x-at.x,me.y-at.y)) : 0;
        const routed = at && nav.to?.job && nav.reached && Math.hypot(nav.to.x-at.x,nav.to.y-at.y)<5;
        report.legs.push({ goal:missions.objective(), metres, road:routed ? nav.length-nav.along : null, seconds:t.job().left });
      }
      if (++tries>45) break;
      if (id === 'mind-the-gap' && step === 1) {
        if (!t.metroRide('Můstek','Florenc')?.legs) throw new Error('No metro service');
        t.metroSkip();
        await t.settled();
        for (let n=0; n<400 && t.metroState().phase; n++) await t.frames(3);
      } else if (w.stars()) {
        t.set({ stars:0 });
      } else if (id === 'garage' && run.owned.size) {
        await t.enter([...run.owned][0]);
      } else if (id === 'derby' && run.owned.size) {
        for (const c of run.owned) c.damage = 20;
      } else if (run.mark && at === run.mark && w.car() !== at) {
        await t.enter(at);
      } else if (id === 'surge-pricing' && step === 1 && tries>1 && tries%8===2) {
        // Find an approaching driver on a real road within the objective.
        // Pull the cab into the lane ahead of them and let the traffic react.
        const driver = t.trafficAgents().filter(a => !a.car.two && Math.hypot(a.car.x-at.x,a.car.y-at.y)<85)
          .sort((a,b) => b.speed-a.speed)[0]?.car;
        if (driver) {
          const cab = w.car();
          cab.h = driver.h;
          cab.x = driver.x + 12*Math.cos(driver.h);
          cab.y = driver.y + 12*Math.sin(driver.h);
          cab.vx = cab.vy = 0;
        }
      } else if (id === 'surge-pricing' && step === 1 && tries>1) {
        // Stay in the lane until a second driver stops.
      } else if (at?.spec && w.car()) {
        const c = w.car();
        c.x = at.x - 8*Math.cos(at.h);
        c.y = at.y - 8*Math.sin(at.h);
        c.h = at.h;
        c.vx = at.vx;
        c.vy = at.vy;
      } else if (at && Math.hypot(me.x-at.x,me.y-at.y)>7 && (tries===1 || tries===3 || Math.hypot(me.x-at.x,me.y-at.y)>100)) {
        // A jump resets traffic. Allow one correction after the kerb resolves,
        // then let the local drivers and boarding passengers keep moving.
        await t.toJob();
      }
      await t.wait(tries>2 ? .72 : .25);
    }
    const job = t.job();
    if (job.done[id] !== 1 || (id!=='garage' && job.earned<=0)) report.error = job.objective || job.note || 'Unpaid';
    report.paid = job.earned;
    return report;
  } finally {
    t.clearJobs();
    empire.restore(old);
    t.set({stars:0,money});
  }
}

const args = process.argv.slice(2);
const dedicated = {
  'parking-inspector': 'job-parking',
  'film-crew': 'job-film-take',
  'beer-run': 'job-beer-run',
  'prague-marathon': 'job-marathon', 'tram-heist': 'job-tram-heist', 'wrong-skoda': 'job-wrong-skoda',
  taxi: 'job-taxi', courier: 'job-courier', fire: 'job-fire', ambulance: 'job-ambulance',
  tram: 'job-tram', tour: 'job-regulars', fetch: 'job-regulars', wreck: 'job-regulars', getaway: 'job-regulars',
};
const ids = args.length ? args : scene('return window.__drive.missions.defs.map(d => d.id);');
const checked = new Set();
for (const id of ids) {
  try {
    const scenario = Object.hasOwn(dedicated,id) && dedicated[id];
    if (scenario) {
      if (checked.has(scenario)) continue;
      checked.add(scenario);
      const run = spawnSync(process.execPath,[cli,'run',scenario],{stdio:'inherit'});
      if (run.status !== 0) process.exitCode = 1;
      continue;
    }
    const row = scene('return (' + play.toString() + ')(t, ' + JSON.stringify(id) + ');');
    console.log(JSON.stringify(row));
    if (row.error) process.exitCode = 1;
  } catch (error) {
    console.error(id, error.message);
    process.exitCode = 1;
  }
}
