import { Car } from './car.ts';
import { getLang } from './i18n.ts';
import { kc } from './money.ts';
import type { MissionDef, Plan } from './missions.ts';

type Point = { x:number; y:number };
type Site = Point & { length:number; width:number;
  street:string; district?:string; winch:boolean; h:number; fee:number; type:string; paint:string;
  car?:Car; cooldown:number;
};
const distance = (a:Point,b:Point) => Math.hypot(a.x-b.x,a.y-b.y);
const say = (en:string,cs:string) => getLang()==='cs' ? cs : en;
// Roadside municipal lots. Each truck has a home, even when parked elsewhere.
// Wrecks share the normal loose-car collision and damage simulation.
export class Towing {
  yards:Site[]=[];
  wrecks:Site[]=[];
  private sites:Site[]=[];
  private check=0;
  load?:Site;
  truck?:Car;
  constructor(local:(lon:number,lat:number)=>number[], enabled:boolean,
    private loose:Car[], private dirty:()=>void, private free:(x:number,y:number)=>boolean,
    private clearDirections:()=>void) {
    if(!enabled) return;
    const site=(street:string,lon:number,lat:number,h:number,fee=0,type='recovery',paint='#ffd01f',winch=false):Site=>{
      const [x,y]=local(lon,lat);
      return {street,winch,x,y,h,length:17,width:8,fee,type,paint,cooldown:0};
    };
    const rollback=(name:string,lon:number,lat:number,h:number)=>site(name,lon,lat,h,0,'recovery','#f4ac17',true);
    // SSHMP locations and nearby drivable handover bays, see plans/044-city-play.md.
    this.yards=[
      rollback('OP Kundratka',14.4836214,50.1137793,3.589),
      site('OP Pátkova',14.447886,50.115384,0),
      site('OP Jankovcova',14.4431944,50.10925,0),
      rollback('OP Těšnov',14.4355838,50.0937497,2.436),
      site('OP Lublaňská',14.4313417,50.0692421,0.045),
      site('OP Motol',14.3339006,50.0688184,-2.457),
      rollback('OP Jinonice',14.3604786,50.0491433,2.935),
      rollback('OP Dubeč',14.598318,50.065739,0),
      site('OP Chodov',14.5095916,50.0402951,2.983),
      rollback('OP Písnice',14.4665305,50.0030642,4.486),
    ];
    const wreck=(district:string,street:string,lon:number,lat:number,h:number,fee:number,type:string,paint:string)=>
      ({...site(street,lon,lat,h,fee,type,paint),district});
    this.wrecks=[
      wreck('Žižkov','Pitterova',14.469707,50.084841,-2.903,850,'classic','#905442'),
      wreck('Žižkov','U Nákladového nádraží',14.472,50.082788,-3.009,1100,'estate','#697b73'),
      wreck('Libeň','Menclova',14.46534,50.105529,1.659,700,'hatch','#947355'),
      wreck('Libeň','Na Hrázi',14.472981,50.105252,-3.009,1250,'sedan','#7d858b'),
    ];
    this.sites=[...this.yards,...this.wrecks];
  }
  equipment(y:Site) { return y.winch ? say('Winch','Naviják') : say('Crane','Jeřáb'); }
  yardName(y:Site) { return y.street+' · '+this.equipment(y); }
  winch(c:Car) { return this.yards.some(y=>y.car===c && y.winch); }
  isTruck(c:Car|null) { return !!c && this.yards.some(y=>y.car===c); }
  isWreck(c:Car) { return this.wrecks.some(w=>w.car===c); }
  owns(c:Car) { return this.isTruck(c)||this.isWreck(c); }
  // Keep the approach clear of generated parking, including on tile reload.
  reserved(c:Car) {
    return !c.level && this.sites.some(s=>{
      const dx=c.x-s.x,dy=c.y-s.y;
      if(Math.abs(dx)>16||Math.abs(dy)>16) return false;
      const u=dx*Math.cos(s.h)+dy*Math.sin(s.h);
      return u> -6 && u<14 && Math.abs(dy*Math.cos(s.h)-dx*Math.sin(s.h))<(s.fee?5.4:5.2);
    });
  }
  restore(car:Car,home?:string) {
    const yard=this.yards.find(y=>y.street===home);
    if(!yard||car.type!=='recovery') return;
    this.remove(yard);
    yard.car=car;
  }
  private remove(s:Site) {
    if(!s.car) return;
    const i=this.loose.indexOf(s.car);
    if(i>=0) this.loose.splice(i,1);
    s.car=undefined;
    this.dirty();
  }
  private stock(me:Point,driver:Car|null) {
    for(const s of this.sites) {
      if(s===this.load) continue;
      const c=s.car;
      if(c && c!==driver && s!==this.load && (distance(c,me)>450 ||
          (c.burnt||c.overturned) && distance(c,me)>100 || !this.loose.includes(c))) this.remove(s);
      if(s.car || s.cooldown>0 || distance(s,me)>200 || distance(s,me)<(s.fee?3.6:4.6) || !this.free(s.x,s.y)) continue;
      if(this.loose.some(other=>other.gap(s.x,s.y)<(s.fee?2.45:4.1))) continue;
      const car=new Car(s.type,Math.random,s.x,s.y,s.h,s.paint);
      if(!car.worldOutline().every(([x,y])=>this.free(x,y))) continue;
      car.mode='loose';
      if(s.fee) {
        car.damage=46;
        car.broken=13;
        car.dent(-car.spec.L/2,.45,3);
        car.dent(.4,-car.spec.W/2,2);
      }
      this.loose.push(car);
      s.car=car;
      this.dirty();
    }
  }
  available() {
    return this.wrecks.filter(s=>!s.cooldown && !s.car?.burnt && !s.car?.overturned);
  }
  // An offer holds a site, never the temporary car from a streamed tile.
  // Freeze the ordering for one round of K, even while the truck is moving.
  private assigned?:Site;
  readonly job:MissionDef={
    id:'towing', title:'Wreck recovery', needs:'recovery', again:true,
    from:{who:'driver',name:'Tow dispatch'},
    offer:'Collect the wreck on {street} in {district}. {equipment} · {distance} away.',
    plan:w=>this.plan(w.car()),
  };
  plan(c:Car|null, first?:string):Plan|null {
    if(!c || !this.isTruck(c) || this.assigned) return null;
    const sites=this.available().sort((a,b)=>distance(a.car??a,c)-distance(b.car??b,c));
    const offer=(index:number):Plan|null=>{
      const s=sites[index];
      if(!s) return null;
      const metres=distance(s.car??s,c);
      const valid=()=>this.isTruck(c) && !c.burnt && !c.overturned && this.available().includes(s);
      let yard:Site;
      return {
        pay:s.fee,
        vars:{street:s.street,district:s.district!,equipment:this.winch(c)?'Winch':'Crane',
          distance:metres>=1000 ? (metres/1000).toFixed(1)+' km' : Math.round(metres)+' m'},
        nextOffer:()=>{
          const open=this.available();
          for(let n=1;n<=sites.length;n++) {
            const i=(index+n)%sites.length;
            if(open.includes(sites[i])) return offer(i);
          }
          return null;
        },
        valid:w=>w.car()===c && valid(),
        steps:[{
          goal:['Load the wreck on {street}',{street:s.street}],
          at:()=>s.car??s,
          begin:run=>{
            this.clearDirections();
            this.assigned=s;
            run.cargo=c;
          },
          tick:()=>{
            if(!valid()) return ['The wreck can no longer be collected'];
            return this.load===s && this.phase==='loaded';
          },
          end:()=>{
            this.assigned=undefined;
            if(this.load!==s) return;
            if(s.car && (this.phase==='deploy' || this.phase==='ready')) {
              this.loose.push(s.car);
              this.dirty();
            } else this.remove(s);
            this.clearLoad();
          },
        },{
          goal:()=>['Unload at {yard} or another tow yard',{yard:yard.street}],
          begin:()=>{ yard=[...this.yards].sort((a,b)=>distance(a,c)-distance(b,c))[0]; },
          at:()=>yard,
          tick:()=>s.cooldown>0 ? true : this.load===s ? false : ['The wreck can no longer be collected'],
        }],
      };
    };
    return offer(first ? sites.findIndex(s=>s.street===first) : 0);
  }
  // Distances in the carrier's frame. The platform is centred behind the cab.
  private offset(c:Car,w:Car) {
    const dx=w.x-c.x, dy=w.y-c.y, co=Math.cos(c.h), si=Math.sin(c.h);
    const angle=w.h-c.h;
    return {x:dx*co+dy*si,z:dx*si-dy*co,h:Math.atan2(Math.sin(angle),Math.cos(angle))};
  }
  private clearLoad() {
    if(this.truck) this.truck.mass=this.truck.spec.mass;
    this.truck=this.load=undefined;
    this.phase='idle';
    this.progress=0;
  }
  phase:'idle'|'deploy'|'ready'|'lift'|'loaded'|'unload'='idle';
  progress=0;
  from={x:0,z:0,h:0};
  locked(c:Car|null) { return !!c && this.truck===c && this.phase!=='loaded'; }
  private atYard(c:Car) {
    return !c.level && this.yards.some(y=>distance(c,y)<11);
  }
  canAct=false;
  action(c:Car|null,press=false):string {
    this.canAct=false;
    if(!c || !this.isTruck(c) || c.burnt || c.overturned) return '';
    const winch=this.winch(c);
    if(this.load) {
      if(c!==this.truck) return say('Finish the other recovery first','Nejdřív dokonči předchozí odtah');
      if(this.phase==='deploy') return winch ? say('Lowering deck…','Sklápím plošinu…') : say('Deploying wheel lift…','Nasazuji závěsy na kola…');
      if(this.phase==='ready') {
        this.canAct=true;
        if(press) { this.phase='lift'; this.progress=0; }
        return winch ? say('Winch onto deck','Navinout na plošinu') : say('Lift onto deck','Zvednout na plošinu');
      }
      if(this.phase==='lift') return winch ? say('Winching and securing…','Navíjím a zajišťuji…') : say('Lifting and securing…','Zvedám a zajišťuji…');
      if(this.phase==='unload') return say('Unloading…','Vykládám…');
      if(!this.atYard(c)) return '';
      if(c.speed>.35) return say('Stop in the bay','Zastav na vyznačeném místě');
      this.canAct=true;
      if(press) {
        this.from={x:winch ? -10.6 : -1.35,z:winch ? 0 : 3.6,h:Math.cos(this.from.h)<0 ? Math.PI : 0};
        this.phase='unload';
        this.progress=0;
      }
      return say('Unload','Složit vrak')+' · '+kc(this.load.fee);
    }
    const s=this.assigned;
    if(!s) return '';
    const w=s.car;
    const label=s.street+' · '+kc(s.fee);
    if(w && distance(c,w)<15) {
      const o=this.offset(c,w);
      if((c.level??0)!==(w.level??0)) return say('Reach street level','Sjeď na úroveň ulice');
      if(winch) {
        if(Math.abs(Math.cos(o.h))<.985 || Math.abs(o.z)>.65)
          return say('Line up directly ahead of the wreck','Srovnej vůz přímo před vrak');
        if(o.x> -10 || o.x< -12.5) return (o.x> -10 ? say('Pull forward','Popojeď dopředu') : say('Reverse','Couvni'))+' · '+Math.abs(o.x+11).toFixed(1)+' m';
      } else {
        if(Math.abs(Math.cos(o.h))<.96) return say('Park parallel to the wreck','Zaparkuj rovnoběžně s vrakem');
        if(Math.abs(o.z)<2.7 || Math.abs(o.z)>5.6)
          return say('Park alongside · 3–5 m apart','Zaparkuj vedle · odstup 3–5 m')+' · '+Math.abs(o.z).toFixed(1)+' m';
        if(Math.abs(o.x+1.35)>1.3) return (o.x> -1.35 ? say('Pull forward','Popojeď dopředu') : say('Reverse','Couvni'))+' · '+Math.abs(o.x+1.35).toFixed(1)+' m';
      }
      if(c.speed>.35 || w.speed>.35) return say('Stop to load','Zastav pro naložení');
      this.canAct=true;
      if(press) {
        this.load=s;
        this.truck=c;
        this.phase='deploy';
        this.progress=0;
        this.from=o;
        // The lift now supports the car. It cannot collide with the carrier.
        this.remove(s);
        s.car=w;
        w.vx=w.vy=w.w=0;
      }
      return winch ? say('Lower deck and hook cable','Sklopit plošinu a připojit lano')+' · '+label : say('Attach wheel slings','Nasadit závěsy na kola')+' · '+label;
    }
    return '';
  }
  update(dt:number,me:Point,c:Car|null) {
    if(!this.sites.length) return;
    for(const s of this.wrecks) if(s.cooldown>0) s.cooldown=Math.max(0,s.cooldown-dt);
    this.check-=dt;
    if(this.check<=0) { this.check=.5; this.stock(me,c); }
    const s=this.load, truck=this.truck, w=s?.car;
    if(!s || !truck || !w) return;
    if(truck.burnt || truck.overturned || !this.isTruck(truck) || w.burnt) {
      this.remove(s);
      this.clearLoad();
      return;
    }
    if(this.phase==='ready' || this.phase==='deploy') {
      if(c!==truck || distance(w,truck)>(this.winch(truck)?14:7)) {
        this.loose.push(w);
        this.dirty();
        this.clearLoad();
        return;
      }
      if(this.phase==='deploy' && (this.progress+=dt/2.5)>=1) {
        this.phase='ready';
        this.progress=1;
      }
      return;
    }
    w.x=truck.x; w.y=truck.y;
    if(this.phase==='lift' && (this.progress+=dt/5)>=1) {
      this.phase='loaded';
      truck.mass+=w.mass;
    }
    if(this.phase==='unload') {
      if(!this.atYard(truck) || truck.speed>.6 || c!==truck) { this.phase='loaded'; return; }
      if((this.progress+=dt/6)>=1) {
        this.clearLoad();
        this.remove(s);
        s.cooldown=600;
      }
    }
  }
}
