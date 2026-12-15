import { apart, type MissionWorld, type Spot, type Step, type Text } from './missions.ts';
import { allowance, clock, take } from './storySteps.ts';
import type { Car } from './car.ts';
import { costume } from './missionCast.ts';
import type { Pedestrian } from './people.ts';

export interface Bay {
  x:number; y:number; h:number; length:number; width:number;
}

// Find consecutive bumpers on a common axis. Discard very long gaps at
// junctions, occupied gaps, and stretches without space for the whole car.
function spaces(w:MissionWorld, car:Car) {
  const cars=w.parked(car.x,car.y,155).filter(c=>c!==car && !c.level);
  const bays:Bay[]=[];
  for(const [i,p] of cars.entries()) {
    if(p.two || p.speed>.2) continue;
    for(let j=i+1;j<cars.length;j++) {
      const q=cars[j];
      if(q.two || q.speed>.2 || Math.abs(q.x-p.x)>17 || Math.abs(q.y-p.y)>17) continue;
      const d=apart(p,q), length=d-(p.spec.L+q.spec.L)/2;
      if(length<5.6 || length>10) continue;
      const ux=(q.x-p.x)/d, uy=(q.y-p.y)/d;
      const h=Math.atan2(uy,ux);
      if(Math.abs(Math.cos(p.h-h))<.998 || Math.abs(Math.cos(q.h-h))<.998) continue;
      const x=p.x+ux*(p.spec.L+length)/2, y=p.y+uy*(p.spec.L+length)/2;
      if(Math.hypot(x-car.x,y-car.y)<18 || cars.some(c=>c!==p && c!==q && c.gap(x,y)<length/2)) continue;
      let clear=true;
      for(let u=-2;u<=2;u++) for(const v of [-1,0,1]) {
        if(!w.free(x+u*ux-v*uy,y+u*uy+v*ux)) clear=false;
      }
      if(clear) bays.push({x,y,h,length,width:2.65});
    }
  }
  return bays.sort((a,b)=>apart(a,car)-apart(b,car));
}

// Project all four corners into the bay. Either orientation works.
export function fit(c:Car, bay:Bay) {
  const dx=c.x-bay.x, dy=c.y-bay.y, co=Math.cos(bay.h), si=Math.sin(bay.h);
  const cosine=Math.abs(Math.cos(c.h-bay.h)), sine=Math.abs(Math.sin(c.h-bay.h));
  const half=(c.spec.L*cosine+c.spec.W*sine)/2;
  const side=Math.abs(dy*co-dx*si)+(c.spec.W*cosine+c.spec.L*sine)/2;
  const along=(dx*co+dy*si)*Math.sign(Math.cos(c.h-bay.h));
  return { angle:Math.acos(cosine)*180/Math.PI, outside:side>bay.width/2,
    front:bay.length/2-half-along, back:bay.length/2-half+along };
}

export function parkingJob(w:MissionWorld, fallback:Spot): Step[] {
  const start=w.location('Na Bělidle',14.40586,50.07166) ?? fallback;
  const pickup=take(start,'hatch','#334468','Move the blue car at {name}');
  const approach=clock({...pickup,limit:undefined},allowance(w.me(),[start],4,70));
  let inspector:Pedestrian | undefined;
  function release() {
    if(inspector && w.crowd().people[inspector.i]===inspector && inspector.group===pickup) w.crowd().retire(inspector);
    inspector=undefined;
  }
  let bays:Bay[]=[], index=0, settled=0, wear=0;
  let hint:Text=['Choose a parking space'];
  const selected=()=>bays[index];
  const park:Step={
    goal:()=>hint, at:()=>selected() ?? start, bay:selected,
    cycleLabel:'Next space',
    cycle:()=>{ if(bays.length) index=(index+1)%bays.length; settled=0; },
    meter:()=>settled>0 ? {fill:settled} : null,
    begin(run) {
      release();
      const c=run.cargo!;
      wear=c.damage;
      bays=spaces(w,c);
      run.deadline=100;
    },
    tick(run,world,dt) {
      const c=run.cargo!, bay=selected();
      if(!bay) return ['No space left on this block'];
      const size=bay.length.toFixed(1), tight=bay.length<7.8;
      if(world.car()!==c) { settled=0; hint=['Get back in the blue car']; return false; }
      if(apart(c,bay)>6) {
        hint=[tight ? 'Tight space {n}/{count} · {m} m · +250 Kč' : 'Space {n}/{count} · {m} m',
          {n:index+1,count:bays.length,m:size}];
        settled=0;
        return false;
      }
      const {angle,outside,front,back}=fit(c,bay);
      const gaps={front:Math.max(0,front).toFixed(1),back:Math.max(0,back).toFixed(1)};
      if(angle>10) hint=['Straighten up · {angle}° out',{angle:Math.ceil(angle)}];
      else if(outside) hint=['Tuck all four corners inside the lines'];
      else if(front<.35) hint=['Reverse a little · Front {front} m · Rear {back} m',gaps];
      else if(back<.35) hint=['Pull forward · Front {front} m · Rear {back} m',gaps];
      else {
        hint=['Hold still · Front {front} m · Rear {back} m',gaps];
        settled=c.speed<.25 ? settled+dt : 0;
        if(settled<1) return false;
        run.pay+=(tight?250:0)+(c.damage<=wear?150:0);
        run.finishLine='No ticket today.';
        return true;
      }
      settled=0;
      return false;
    },
  };
  return [{
    ...approach,
    tick(run,world,dt) {
      const gotIn=approach.tick(run,world,dt);
      if(gotIn!==false) return gotIn;
      const car=run.mark;
      if(!car || apart(car,world.me())>60) return false;
      if(!inspector && world.crowd().walk.edges.length) {
        const [x,y]=world.standAt(car.x-34,car.y-5);
        inspector=world.crowd().spawnAt(x,y,costume('inspector'));
        Object.assign(inspector,{state:'hold',group:pickup,kept:true,speed:1,hold:{x:car.x,y:car.y,h:0}});
        run.deadline=Math.min(run.deadline!,45);
      }
      if(inspector && world.crowd().people[inspector.i]===inspector && inspector.group===pickup && apart(inspector,car)<3) return ['The inspector got there first'];
      return false;
    },
    end(run,world) {
      release();
      approach.end?.(run,world);
      if(run.mark && run.mark!==world.car()) world.removeCar(run.mark);
    },
  },park];
}
