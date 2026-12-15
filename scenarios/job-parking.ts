import type { Missions } from '../src/missions.ts';
import { fit } from '../src/parkingJob.ts';
import type { Scenario } from '../src/testkit.ts';
import type { Scene } from 'three';

export default {
  title:'An inspector on foot and a parallel park between two real cars',
  async run(t) {
    const {missions:m,scene}=window.__drive as {missions:Missions;scene:Scene};
    const w=m['w'], id='parking-inspector';
    t.clearJobs(); await t.onFoot();
    await t.go([50.07166,14.40586]);
    t.empty(); t.time('14:00'); t.weather('clear');
    const line=()=>scene.getObjectByName('parking-bay');
    try {
      t.startJob(id);
      await t.wait(.5);
      const inspector=w.crowd().people.find(p=>p.group && 'goal' in p.group);
      const first=t.jobCar()!;
      if(!first || !inspector) throw Error('Missing inspector or hatchback');
      Object.assign(inspector,{x:first.x+2,y:first.y});
      m.update(.1);
      t.check('inspector reaches the car and leaves',t.job().failed===1 && !w.crowd().people.includes(inspector));
      t.startJob(id);
      await t.wait(.5);
      const car=t.jobCar()!;
      await t.enter(car);
      await t.wait(.3);
      const space=()=>m.run?.steps[m.run.i].bay?.();
      const bay=space();
      if(!bay) throw Error('No gap found on Na Bělidle');
      t.pressK();
      t.check('another gap is available',space()!==bay);
      for(let i=0;i<100 && space()!==bay;i++) t.pressK();
      const {x,y,h}=bay, co=Math.cos(h),si=Math.sin(h);
      const place=(along:number,side:number,yaw:number)=>{
        Object.assign(car,{x:x+along*co-side*si,y:y+along*si+side*co,h:h+yaw,vx:0,vy:0,w:0});
      };
      place(0,0,.4);
      m.update(1.2);
      t.check('a crooked car cannot finish',!!m.run && fit(car,bay).angle>10);
      place(0,1,0);
      m.update(1.2);
      t.check('the whole car must fit',!!m.run && fit(car,bay).outside);
      place(0,0,Math.PI);
      m.update(.4);
      t.check('either orientation, with a settling time',!!m.run && !!m.run.steps[m.run.i].meter?.());
      // Start beside the car ahead, back into the gap, countersteer
      // and pull forward. No pose edits during the actual manoeuvre.
      const side=Math.sin(h)>0 && Math.cos(h)>0 ? 1 : -1;
      place(6.1,2.8*side,0);
      await t.wait(.85,{move:-1,turn:-side});
      await t.wait(.42,{turn:-side});
      await t.wait(.99,{turn:side});
      await t.wait(1,{brake:true});
      await t.wait(.4,{move:1});
      await t.wait(2.2,{brake:true});
      const result=t.job();
      t.check('parking pays once',result.done[id]===1 && result.earned===750+(bay.length<7.8?250:0),result);
      await t.frames(2);
      t.check('marking removed',!line());
    } finally {t.clearJobs();t.empty(false);}
  },
} satisfies Scenario;
