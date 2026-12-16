import type { Missions } from '../src/missions.ts';
import type { Towing } from '../src/towing.ts';
import type { Scenario } from '../src/testkit.ts';

export default {
  title:'Tow dispatch uses the standard offer, cycle and cancellation controls',
  draws:true,
  async run(t) {
    const {towing,missions}=window.__drive as {towing:Towing;missions:Missions};
    const button=document.getElementById('tow-action') as HTMLButtonElement;
    const job=document.getElementById('job')!;
    const offer=document.getElementById('offer')!;
    t.clearJobs();
    await t.onFoot();
    await t.go([50.11543,14.44780]);
    t.stand([50.11543,14.44780]);
    t.empty();
    await t.wait(.7);
    const truck=towing.yards[1].car!;
    await t.enter(truck);
    await t.frames(3);
    t.check('regular job reminder without a second prompt',button.hidden && !job.hidden);
    const first=t.pressJ();
    await t.frames(3);
    t.check('J opens tow dispatch',first.id==='towing' && first.state==='offer' && offer.offsetHeight>0 && button.hidden);
    const prices=new Set([first.pay]);
    for(let i=1;i<4;i++) prices.add(t.pressK().pay);
    t.check('K visits each wreck once then wraps',prices.size===4 && t.pressK().pay===first.pay);
    const next=t.pressK();
    const chosen=towing.wrecks.find(s=>s.fee===next.pay)!;
    t.pressJ();
    await t.wait(.2);
    t.check('one objective and no offer overlay',t.job().objective.includes(chosen.street) && !job.hidden && !offer.offsetHeight && button.hidden);
    t.check('job directions point at the selected wreck',!!t.nav().to?.job && t.nav().to?.x===Math.round(chosen.x));
    t.pressJ();
    t.check('first J asks for confirmation',t.job().state==='on');
    t.pressJ();
    await t.wait(.1);
    t.check('give up releases dispatch without pay',t.job().state==='idle' && !t.nav().to && !towing.load && !t.job().earned);
    const auto=missions.auto;
    try {
      await t.onFoot();
      await t.wait(.2);
      await t.enter(truck);
      missions.auto=true;
      missions.update(3);
      t.check('automatic vehicle offer uses the same dispatch',t.job().state==='offer' && t.job().id==='towing');
      await t.onFoot();
      await t.wait(.2);
      t.check('leaving the cab withdraws the offer',t.job().state==='idle');
    } finally { missions.auto=auto; t.clearJobs(); }
  },
} satisfies Scenario;
