import { t as translate } from '../src/i18n.ts';
import type { Missions } from '../src/missions.ts';
import type { Scenario } from '../src/testkit.ts';

export default {
  title: 'The director calls retakes and judges both turns and a real braking distance',
  async run(t) {
    const {missions:m}=window.__drive as {missions:Missions};
    const at:[number,number]=[50.098545,14.419302];
    t.clearJobs();
    await t.onFoot();
    await t.go(at,{heading:90});
    t.empty();
    t.time('14:00');
    t.weather('clear');
    const c=await t.drive('coupe');
    const meter=()=>m.run?.steps[m.run.i].meter?.();
    const reset=(right=false)=>{
      t.stand(at);
      if(right)c.x+=60;
      t.push(39,right?270:90);
    };
    try {
      t.startJob('film-crew');
      reset();
      await t.wait(1);
      t.check('straight tracking builds progress without a waypoint',!m.target() && (meter()?.fill ?? 0)>.4);
      t.pressK();
      t.check('retake clears the film',!meter());
      await t.wait(.5);
      c.damage+=1;
      await t.wait(.1);
      t.check('a new dent cuts the shot without failing the job',!meter() && !!m.run);
      for(const attempt of ['short','long','left','right']) {
        t.pressK();
        const right=attempt==='right';
        reset(right);
        await t.wait(2.2);
        await t.wait(1.18,{turn:right?-1:1});
        t.check(attempt+' reaches the stopping cue',!!meter()?.target,t.job());
        if(attempt==='long') await t.wait(2.8);
        if(attempt==='left' || right) {
          const cue=m.objective();
          // Wait for the director, then give the driver a reaction time.
          for(let n=0;n<36 && m.objective()!==translate('Brake! Hold still on the mark');n++)await t.wait(.05);
          t.check('brake signal before the target',m.objective()!==cue && !!meter()?.target);
          await t.wait(.24);
        }
        await t.wait(3.2,{brake:true});
        if(attempt==='short' || attempt==='long') {
          t.check('missing '+attempt+' allows another try',!!m.run && !meter() && !t.job().earned);
        } else {
          t.check(attempt+' earns precision bonus',t.job().earned===1000 && !m.run,t.job());
          if(!right) {t.clearJobs();t.startJob('film-crew');}
        }
      }
    } finally {
      t.clearJobs();
      await t.onFoot();
      m['w'].removeCar(c);
      t.empty(false);
    }
  },
} satisfies Scenario;
