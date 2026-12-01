import { Raycaster, Vector3 } from 'three';
import type { Point2 } from '../src/map/geo.ts';
import type { Walker } from '../src/people.ts';
import type { Scenario } from '../src/testkit.ts';
import type { TileWorld } from '../src/tiles.ts';

export default {
  title: 'Walk from Karlovy lázně to Křižovnické náměstí and drive through both arches',
  async run(t) {
    await t.onFoot();
    await t.go([50.0858,14.41418]);
    const g = window.__drive as { world: TileWorld; walker: Walker; grid: { at(x: number,y: number): number }; dev: { toLonLat(x: number, y: number): Point2 } };
    const m = await g.world.landmarkModels.get('smetanovo');
    if (!t.check('the custom passage and road arches loaded', !!m?.getObjectByName('Smetanovo_passages')) || !m) return;
    const pos = (u: number,v: number) => m.localToWorld(new Vector3(u,0,-v));
    const ll = (u: number,v: number): Point2 => {
      const p=pos(u,v), [lon,lat]=g.dev.toLonLat(p.x,-p.z);
      return [lat,lon];
    };
    const ceiling = (u: number,v: number) => {
      const p=pos(u,v), eye=new Vector3(p.x,g.world.terrainAt(p.x,-p.z)+1.62,p.z);
      return (new Raycaster(eye,new Vector3(0,1,0),0,10).intersectObject(m,true)[0]?.distance ?? Infinity)+1.62;
    };
    const foot = [-45,-28,-12,4,19,24].map(v=>ceiling(-5.1,v));
    t.check('the shopping passage is covered along its full length', foot.every(z=>z>2.5&&z<3.6),foot);
    const arches = [1.70,7.53].map(u=>ceiling(u,21));
    t.check('both carriageways have high independent vaults', arches.every(z=>z>4.6&&z<6.4),arches);
    const pier=pos(4.58,16.9);
    t.check('the central pier is solid', g.grid.at(pier.x,-pier.z)===255);
    // The lines on the two maps cross under different arches. Follow each actual
    // timetable segment at the centre of its vault, including the contact shoe.
    const { trams } = window.__drive as { trams: import('../src/trams.ts').Trams };
    for (const [direction, lane, sign] of [['southbound',1.8,-1],['northbound',7.54,1]] as const) {
      const centre = pos(lane, 21.5), along = pos(lane, 22.5).sub(centre).normalize();
      const line = trams.lines.find(l => l.ref === '17');
      if (!t.check('line 17 serves the ' + direction + ' arch', !!line) || !line) continue;
      let s = 0, crossing: number | undefined;
      for (let i=1; i<line.pts.length; i++) {
        const [ax,ay]=line.pts[i-1], [bx,by]=line.pts[i], dx=bx-ax, dy=by-ay, len=Math.hypot(dx,dy);
        const ds=((centre.x-ax)*dx+(-centre.z-ay)*dy)/len;
        if (sign*(along.x*dx-along.z*dy)>.9*len && ds>=0 && ds<=len
          && Math.hypot(ax+ds*dx/len-centre.x, ay+ds*dy/len+centre.z)<.35) {
          crossing=s+ds; break;
        }
        s+=len;
      }
      if (!t.check('the ' + direction + ' track runs under its own road arch', crossing !== undefined) || crossing === undefined) continue;
      let side=Infinity, body=Infinity, shoe=Infinity;
      for (const ds of [-4,-2,0,2,4]) {
        const q=line.path.at(crossing+ds), ground=g.world.terrainAt(q.x,q.y);
        const lateral=new Vector3(-Math.sin(q.ang),0,-Math.cos(q.ang));
        const eye=new Vector3(q.x,ground+3,-q.y);
        const hit=(p:Vector3,dir:Vector3)=>new Raycaster(p,dir,0,12).intersectObject(m,true)[0]?.distance??Infinity;
        side=Math.min(side,hit(eye,lateral),hit(eye,lateral.clone().negate()));
        for(const half of [-1.25,1.25]) body=Math.min(body,3+hit(eye.clone().addScaledVector(lateral,half),new Vector3(0,1,0)));
        for(const half of [-.75,0,.75]) shoe=Math.min(shoe,3+hit(eye.clone().addScaledVector(lateral,half),new Vector3(0,1,0)));
      }
      t.check(direction+' tram body fits between the piers and beneath the vault',side>1.25&&side<4&&body>3.5&&body<8,{side,body});
      t.check(direction+' pantograph clears the vault at contact-wire height',shoe>5.6&&shoe<8,{shoe});
    }
    t.empty();t.eyes={yaw:0,pitch:0};
    try {
      t.stand(ll(-5.15,-54));
      for(const [u,v] of [[-5.15,-23],[-4.75,9.7],[-5.58,29]]){
        const p=pos(u,v);
        for(let i=0;i<60;i++){
          const dx=p.x-g.walker.x,dy=-p.z-g.walker.y;
          if(Math.hypot(dx,dy)<1.25)break;
          g.walker.h=Math.atan2(dy,dx);
          await t.wait(.28,{move:1});
        }
        t.check('walked to station '+v+' m in the riverside passage',Math.hypot(g.walker.x-p.x,g.walker.y+p.z)<1.3,t.where());
      }
    } finally {t.eyes=null;}
    const car=await t.drive('sedan');
    for(const [lane,u0,v0,u1,v1] of [['west',2.1,36,1.4,6],['east',5.9,6,8.15,38]] as const){
      const start=pos(u0,v0),end=pos(u1,v1);
      t.stand(ll(u0,v0));car.h=Math.atan2(start.z-end.z,end.x-start.x);t.push(13);
      const ride=await t.follow([ll(u0,v0),ll(u1,v1)],16);
      t.check('drove through the '+lane+' arch',ride.arrived&&ride.strayed<1.6,ride);
    }
  },
} satisfies Scenario;
