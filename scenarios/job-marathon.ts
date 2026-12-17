import type { Missions } from '../src/missions.ts';
import type { Scenario } from '../src/testkit.ts';

export default {
  title: 'Sunday pickup, marathon detours, escort, clock and settlement',
  async run(t) {
    const { missions:m } = window.__drive as {missions:Missions};
    const w=m['w'], {event,clock}=w.race, id='prague-marathon';
    const old = clock.t;
    const skip = async () => { while(w.dialog.active) w.dialog.next(); await t.wait(.3); };
    const pickup = async () => {
      await t.wait(.5);
      for(let i=0;i<20 && !t.jobCar();i++) await t.wait(.25);
      const car = t.jobCar()!;
      t.check('opening drive has no closures', !!car && !event.active);
      await t.enter(car);
      await t.wait(3);
      t.check('race starts at pickup',event.active && w.dialog.active && !m.run?.deadline);
      await skip();
      t.check('18 minutes after the reveal', t.job().left===1080);
    };
    try {
      await t.onFoot();
      await t.go([50.10465,14.43462]);
      t.clearJobs();
      clock.t=36000;
      t.check('Monday is closed',!t.offerJob(id) && !m.start(m.defs.find(d=>d.id===id)!));
      await t.frames(2);
      const button = document.querySelector<HTMLButtonElement>('#hotel-wait')!;
      const cash=t.probe().money;
      button.click();
      t.check('free wait, Sunday offer',clock.day===6 && clock.hour===8 && t.job().id===id && t.probe().money===cash);
      clock.setTime(43200);
      t.pressJ();
      t.check('noon invalidates the offer',!m.run && !m.start(m.defs.find(d=>d.id===id)!));
      clock.setTime(32400);
      for(const action of ['cancel','restore']) {
        t.startJob(id);
        await pickup();
        const c=w.car()!, street=event.course[0];
        const [u,v]=street.point(10,6);
        [c.x,c.y]=street.point(10,3);
        t.check('car stops at the barrier',event.block(c,u,v) && c.x===u && c.y===v);
        if(action==='cancel') { t.pressJ(); t.pressJ(); }
        else m.restore(structuredClone(m.progress));
        t.check(action+' clears closures and companion',!event.active && !w.race.guest && !m.run);
        await t.onFoot();
        await t.go([50.10465,14.43462]);
      }
      t.startJob(id);
      await pickup();
      await t.onFoot();
      await t.wait(.5);
      const me=w.me();
      me.x+=45;
      await t.wait(3);
      t.check('recover the passenger',m.target()===w.race.guest);
      me.x=w.race.guest!.x+1;
      await t.wait(.3);
      t.check('back together',m.target()!==w.race.guest);
      const left=t.job().left!;
      const trip=t.metroRide('Můstek','Florenc');
      t.metroSkip();
      for(let i=0;i<400 && t.metroState().phase;i++) await t.frames(1);
      await t.settled();
      await t.wait(.5);
      t.check('metro charges travel time once',!!trip?.minutes && Math.abs(left-t.job().left!-trip.minutes*60)<35,t.job());
      m.run!.deadline=.1;
      await t.wait(.3);
      t.check('timeout restores normal streets',!event.active && !w.race.guest && t.job().failed===1);
      await t.go([50.10465,14.43462]);
      t.startJob(id);
      await pickup();
      await t.toJob(10);
      await t.wait(.3);
      t.check('still in car outside the finish',!!w.car() && !w.race.guest);
      await t.onFoot();
      await t.wait(.5);
      const walker=w.me(), x=walker.x,y=walker.y;
      const [a,b]=event.course[2].point(86,3);
      for(let i=1;i<=480 && !w.dialog.active;i++) {
        walker.x=x+(a-x)*i/480; walker.y=y+(b-y)*i/480;
        m.update(1/30);
      }
      t.check('meeting stops clock',w.dialog.active && m.run?.deadline===undefined);
      await skip();
      t.check('clean, early and calm',t.job().earned===7500 && !event.active && !t.offerJob(id),t.job());
      t.check('completed Sunday link replays the briefing', m.startLinked(m.defs.find(d=>d.id===id)!) && w.dialog.active);
    } finally { t.clearJobs(); clock.t=old; }
  },
} satisfies Scenario;
