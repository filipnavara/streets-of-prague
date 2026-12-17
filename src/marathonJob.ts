import { t } from './i18n.ts';
import { apart, placeCar, talk, type MissionDef, type Step } from './missions.ts';
import { hotel, marathonId, meeting, sundayMorning } from './marathon.ts';
import type { Car } from './car.ts';

const client = { who: 'boss', name: 'Mr Vorel' };
export const marathonJob: MissionDef = {
  id: marathonId, title: 'The Prague Marathon', from: client, once: true,
  offer: 'Hotel Orion to Smíchov. My car, your driving. I pay extra for punctuality.',
  brief: ['Black sedan outside the Orion. My meeting is on Na Bělidle.', 'On a Sunday morning? Eighteen minutes should be plenty.'],
  available: w => w.race.open() && sundayMorning(w.race.clock),
  plan(w) {
    const start = w.location(hotel.name,hotel.lon,hotel.lat);
    const finish = w.location(meeting.name,meeting.lon,meeting.lat);
    if (!start || !finish) return null;
    const race = w.race, street = race.event.course[2];
    const [x,y] = street.point(-14);
    const gate = {x,y};
    const shortcut = w.location('Palackého most',14.4093,50.0725);
    const guest = { x:0,y:0,h:0,walking:false };
    let calm = 100, clean = true, cut = false, metres = 0, rail = 0;
    let last: Car | null = null, speed = 0, wear = 0, late = false;
    let previous = { x:0,y:0 }, separated = 0, walked = 0, warned = false;
    const rewards: string[] = [];
    const pickup: Step = {
      goal: ['Collect Mr Vorel in the black sedan at Hotel Orion'],
      at: () => start,
      begin: () => race.clearRoute(),
      tick(run,w,dt) {
        if (!run.mark && apart(w.me(),start)<145 && w.loaded(start.x,start.y)) {
          const sedan = placeCar(w,'sedan',start.x,start.y,'#101820');
          if (!sedan) return ['No room for the car'];
          run.mark = sedan;
          run.owned.add(sedan);
          const [x,y] = w.standAt(sedan.x-3,sedan.y+2);
          Object.assign(guest,{x,y,h:Math.atan2(sedan.y-y,sedan.x-x)});
          race.guest = guest;
        }
        const car = run.mark;
        if (!car) return false;
        if (car.burnt) return ['The car is a wreck'];
        Object.assign(start,{x:car.x,y:car.y});
        if (w.car()!==car) return false;
        if (apart(guest,car)>16) return ['You left Mr Vorel behind'];
        if (apart(guest,car)>2) {
          guest.h = Math.atan2(car.y-guest.y,car.x-guest.x);
          guest.walking = true;
          guest.x += Math.cos(guest.h)*dt*2.7;
          guest.y += Math.sin(guest.h)*dt*2.7;
          return false;
        }
        race.guest = null;
        race.set(true);
        last = car;
        clean = car.damage === 0;
        wear = car.damage;
        return true;
      },
      end(run,w) {
        race.set(false);
        race.guest = null;
        if (run.mark && run.mark !== w.car()) w.removeCar(run.mark);
      },
    };
    const line = (text:string) => ({who:client.who,name:t(client.name),text:t(text)});
    const lines = [line('How do I look? Good. Send me the invoice.')];
    const arrival = talk(lines,['The Meeting'],'marathon-arrival',finish);
    const ride: Step = {
      goal: () => [separated>2 ? 'Go back for Mr Vorel · {n}% calm'
        : apart(w.me(),finish)<155 ? 'Finish together on foot · {n}% calm'
        : 'Reach Na Bělidle by any route · {n}% calm', {n:Math.round(calm)}],
      at: () => separated>2 ? guest : w.onFoot() || apart(w.me(),finish)<110 ? finish : gate,
      begin(run) {
        run.deadline = 1080;
        rail = w.railMetres();
        previous = {x:w.me().x,y:w.me().y};
      },
      tick(run,w,dt) {
        const car = w.car(), me = w.me(), delta = apart(previous,me);
        previous.x = me.x; previous.y = me.y;
        const train = w.railMetres()-rail;
        rail += train;
        if (train>0 && !separated) { metres += train; race.guest = null; }
        if (w.transit() && !separated && delta<60*dt+1) metres += delta;
        if (car && car === last) {
          const damage = Math.max(0,car.damage-wear);
          if (damage) { clean = false; calm -= Math.min(20,damage*2); }
          if (speed-car.speed>9*dt || car.speed*Math.abs(car.w)>8) calm -= 6*dt;
        }
        last = car; speed = car?.speed ?? 0; wear = car?.damage ?? 0;
        if (!late && run.deadline!<180) { late = true; calm -= 15; w.banner(t('Three minutes. They won’t wait.')); }
        if (!cut && shortcut && apart(me,shortcut)<65) { cut = true; w.banner(t('Shortcut · Palackého most')); }
        if (race.guest && apart(me,guest)>12) {
          separated += dt;
          calm -= 2*dt;
          if (separated>20) return ['You left Mr Vorel behind'];
        } else {
          separated = 0;
          if (race.riding()) { race.guest = null; walked = 0; }
          else if (w.onFoot() && !race.guest) {
            const [x,y] = w.standAt(me.x-1.6*Math.cos(me.h),me.y-1.6*Math.sin(me.h));
            Object.assign(guest,{x,y,walking:false});
            race.guest = guest;
          }
        }
        calm = Math.max(0,calm);
        if (!warned && calm<=75) { warned = true; w.banner(t('Easy! I need to look presentable.')); }
        if (!race.guest || !w.onFoot()) return false;
        const gap = apart(guest,me);
        guest.h = Math.atan2(me.y-guest.y,me.x-guest.x);
        guest.walking = gap>1.45 && gap<30;
        if (guest.walking) {
          const stride = Math.min(gap-1.4,dt*Math.min(9,1.9+gap));
          guest.x += Math.cos(guest.h)*stride;
          guest.y += Math.sin(guest.h)*stride;
        }
        if (apart(me,finish)>155) walked = 0;
        else if (delta<12*dt+.15 && gap<8) walked += delta;
        if (apart(me,finish)>9 || gap>4) return false;
        if (walked<75) {
          if (!warnedWalk) { warnedWalk = true; w.banner(t('Walk the last 75 metres together')); }
          return false;
        }
        if (clean) rewards.push(t('No damage'));
        if (metres>=600) rewards.push(t('Public transport'));
        if (run.deadline!>180) rewards.push(t('Early arrival'));
        if (calm>75) rewards.push(t('Composure'));
        if (cut) rewards.push(t('Shortcut'));
        if (rewards.length) lines.push({...line('Bonuses'),text:rewards.join(' · ')+'  +'+rewards.length*500+' Kč'});
        run.pay += rewards.length*500;
        run.deadline = undefined;
        race.guest = null;
        return true;
      },
    };
    let warnedWalk = false;
    return { pay:6000, filmAt:start, steps:[pickup,talk([
      line('I paid for the best driver in Prague.'),
      {who:'marek',name:'Marek',text:t('You should have paid for a helicopter.')},
      line('Tram, metro, boat. Whatever it takes. Just stay close.'),
    ],['The Starting Gun'],'marathon-start',{x:street.a[0],y:street.a[1],name:street.road,heading:street.angle}),ride,arrival] };
  },
};
