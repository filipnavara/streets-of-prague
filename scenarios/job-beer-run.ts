import type { Missions } from '../src/missions.ts';
import type { Scenario } from '../src/testkit.ts';

export default {
  title:'Six pub encounters, walking friends, quiz answers and cancellation',
  async run(t) {
    const {missions:m}=window.__drive as {missions:Missions};
    const w=m['w'], id='beer-run';
    const group=()=>w.crowd().people.filter(p=>p.group && 'trail' in p.group && 'people' in p.group);
    const skip=async()=>{while(w.dialog.active) w.dialog.next(); await t.wait(.2);};
    async function round(i:number) {
      await t.toJob();
      await t.wait(.35);
      const at=m.target()!;
      Object.assign(w.me(),{x:at.x-.65,y:at.y,h:0});
      await t.wait(.2);
      t.check('pub '+i+' waits for a toast',!!m.handoffLabel() && group().length===i,t.job());
      t.press();
      await t.wait(.2);
      t.check('round '+i+' starts a conversation',w.dialog.active);
      await skip();
    }
    await t.onFoot();
    try {
      t.clearJobs();
      t.startJob(id);
      await round(1);
      t.pressJ(); t.pressJ();
      t.check('cancel releases the team',!group().length && t.job().earned===0);
      for(const correct of [false,true]) {
        t.clearJobs();
        t.startJob(id);
        const stops=new Set<string>();
        for(let i=1;i<=6;i++) {
          stops.add(JSON.stringify(t.job().at));
          await round(i);
        }
        t.check('six distinct stops',stops.size===6);
        if(correct) t.pressK();
        t.press();
        await t.wait(.25);
        await skip();
        const j=t.job();
        t.check(correct?'memory bonus':'still friends after a miss',
          j.done[id]===1 && j.earned===(correct?1200:900) && j.rep.pubs===6 && !group().length && !t.offerJob(id),j);
      }
    } finally {t.clearJobs();}
  },
} satisfies Scenario;
