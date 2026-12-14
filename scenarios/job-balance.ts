import { allowance } from '../src/storySteps.ts';
import { apart, type Missions } from '../src/missions.ts';
import type { Scenario } from '../src/testkit.ts';

export default {
  title: 'Routes respect their clocks and return trips are planned from the yard',
  async run(t) {
    await t.onFoot();
    await t.go('ujezd');
    t.clearJobs();
    const { missions:m } = window.__drive as { missions:Missions };
    t.time('05:59');
    for (const id of ['gone-in-60', 'night-race']) {
      const job = m.defs.find(d => d.id === id)!;
      t.check(id + ' avoids an impossible offer at dawn', !m.start(job,undefined,false));
    }
    t.time('22:00');
    for (const id of ['gone-in-60','chop-shop','thirty-minutes','historical-accident','quiet-on-set','night-race','parking-inspector','film-crew','red-light']) {
      let longestRound = 0, tightest = Infinity;
      for (let n=0; n<12; n++) {
        t.startJob(id);
        const run=m.run!;
        const points = run.steps.flatMap(step => {
          const p=step.at?.(m['w'],run);
          return p ? [{x:p.x,y:p.y,name:''}] : [];
        });
        if (id === 'gone-in-60' || id === 'chop-shop') {
          const targets = points.filter((_,i) => i%2===0);
          const legs = run.steps.filter(step => step.at).filter((_,i) => i%2===0);
          let round = 0;
          targets.forEach((target,i) => {
            const from = i ? points[1] : m['w'].me();
            if (legs[i].limit) tightest = Math.min(tightest, legs[i].limit! - allowance(from,[target],3.5,30));
            round += apart(from,target) + apart(target,points[1]);
          });
          longestRound = Math.max(longestRound,round);
        } else if (id==='thirty-minutes' || id==='historical-accident') {
          const rush = id==='thirty-minutes';
          const origin = rush ? points.shift()! : m['w'].me();
          tightest=Math.min(tightest,(rush?300:360)-allowance(origin,points,12,points.length*6));
        } else if (id === 'night-race' || id === 'parking-inspector') {
          tightest=Math.min(tightest,run.deadline! - allowance(m['w'].me(),points,12,10));
        } else {
          const start = points.shift()!;
          const route = id === 'quiet-on-set' ? points.slice(0,3) : points;
          run.steps[1].begin?.(run,m['w']);
          tightest=Math.min(tightest,run.deadline! - allowance(start,route,12,10));
        }
        t.clearJobs();
      }
      t.check(id + ' has room for a clean run', longestRound <= (id==='chop-shop'?6000:18000) && tightest>=0, {longestRound, tightest});
    }
  },
} satisfies Scenario;
