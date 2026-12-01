import { Raycaster, Vector3 } from 'three';
import type { Point2 } from '../src/map/geo.ts';
import type { Walker } from '../src/people.ts';
import type { Scenario } from '../src/testkit.ts';
import type { TileWorld } from '../src/tiles.ts';

export default {
  title: 'Walk through the two historic gateways at Charles Bridge',
  async run(t) {
    await t.onFoot();
    const { world, walker, dev } = window.__drive as { world: TileWorld; walker: Walker; dev: { toLonLat(x: number,y: number): Point2 } };
    const ray = new Raycaster();
    for (const [site, node, ll, plateX] of [
      ['mostecka','Old_Town_Bridge_Tower',[50.086175153,14.413609164],0],
      ['lesser-town-bridge-towers','Lesser_Town_Bridge_Towers',[50.087227932,14.406849433],4.22],
    ] as const) {
      await t.go([ll[0],ll[1]]);
      const model = await world.landmarkModels.get(site), gate = model?.getObjectByName(node);
      if (!t.check(site+' loaded its authored gateway and floor', !!gate?.userData.walkingFloor)) return;
      if (!gate || !model) return;
      const pos = (x: number,y: number,z: number) => model.localToWorld(new Vector3(x,z,-y));
      const hit = (x: number, y: number, z: number, direction: Vector3, far = 22) => {
        ray.set(pos(x,y,z),direction); ray.far=far;
        return ray.intersectObject(gate,true)[0]?.distance ?? Infinity;
      };
      const eastward=pos(1,0,0).sub(pos(0,0,0)).normalize();
      const clear=[-1.6,0,1.6].map(y => hit(-9,y,1.70,eastward,18));
      const up=new Vector3(0,1,0);
      const crown=1+hit(plateX,0,1,up);
      t.check(site+' has unobstructed walking width and a masonry arch', clear.every(v=>v===Infinity) &&
        crown>6.0 && crown<8.8,{clear,crown});
      if (plateX) {
        const middle=hit(0,0,1,up,46);
        const west=1+hit(-4.52,0,1,up);
        t.check('the two Lesser Town arches are separated by an open-air court',middle===Infinity && west>6 && west<7.6,west);
      } else {
        const heights = [[9.45,4.99],[13.2,5.05]].map(([x,y]) => {
          const p = pos(x,y,4);
          ray.set(p,new Vector3(0,-1,0)); ray.far=5;
          const fixtures=world.tileAt(p.x,-p.z)?.fixtures ?? [];
          const first=ray.intersectObjects([gate,...fixtures],true)[0];
          return first ? 4-first.distance : Infinity;
        });
        t.check('the square-side parapet has two low coping courses and a clear view over them',
          Math.abs(heights[0]-.98)<.07 && Math.abs(heights[1]-.76)<.07,heights);
      }
      t.eyes={yaw:0,pitch:0};
      try {
        for (const sign of [-1,1]) {
          const start=pos(!plateX && sign===1 ? -16 : -sign*12,0,0), end=pos(sign*12,0,0);
          const [lon,lat]=dev.toLonLat(start.x,-start.z);
          t.stand([lat,lon]);
          // stand() moves only in plan. Settle on the existing ground/deck
          // independently before measuring changes during locomotion.
          await t.wait(.10, {});
          let largestStep=0;
          for (let i=0;i<34 && Math.hypot(walker.x-end.x,walker.y+end.z)>1.4;i++) {
            const before=walker.gz;
            walker.h=Math.atan2(-end.z-walker.y,end.x-walker.x);
            await t.wait(.44,{move:1});
            if (before!==undefined && walker.gz!==undefined) largestStep=Math.max(largestStep,Math.abs(walker.gz-before));
          }
          const remaining=Math.hypot(walker.x-end.x,walker.y+end.z);
          t.check(site+' walked '+(sign===1?'eastward':'westward')+' through the complete gateway',
            remaining<1.4 && largestStep<1.6,{remaining,largestStep,level:walker.level});
        }
      } finally { t.eyes=null; }
    }
  },
} satisfies Scenario;
