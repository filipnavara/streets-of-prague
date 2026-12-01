import { Raycaster, Vector3, type Group } from 'three';
import type { Point2 } from '../src/map/geo.ts';
import type { Walker } from '../src/people.ts';
import type { Scenario } from '../src/testkit.ts';
import type { TileWorld } from '../src/tiles.ts';

export default {
  title: 'The Rudolfinum stairs and the Faculty of Arts arcade face Jan Palach Square',
  async run(t) {
    await t.onFoot();
    await t.go([50.08942, 14.41514]);
    const g = window.__drive as {
      world: TileWorld; walker: Walker; grid: { at(x: number, y: number): number };
      dev: { toLonLat(x: number, y: number): Point2 };
    };
    const [rud, faculty] = await Promise.all(['rudolfinum', 'faculty-of-arts'].map(k => g.world.landmarkModels.get(k)));
    if (!t.check('both custom buildings load at the square', !!rud?.getObjectByName('Rudolfinum')
      && !!faculty?.getObjectByName('Faculty_of_Arts')) || !rud || !faculty) return;
    const pos = (m: Group, x: number, y: number, z = 0) => m.localToWorld(new Vector3(x, z, -y));
    const ray = new Raycaster();
    const roof = (m: Group, x: number, y: number, from = 40) => {
      ray.set(pos(m,x,y,from), new Vector3(0,-1,0)); ray.far=45;
      const hit = ray.intersectObject(m,true)[0];
      return hit ? hit.point.y-m.position.y : -Infinity;
    };
    const bottom=roof(rud,.1,-53.35,4.2), landing=roof(rud,.1,-48.1,4.2);
    t.check('the sixteen-step flight rises to the concert doors', landing>3 && landing<3.3 && landing-bottom>2, {bottom,landing});
    t.check('the northern gallery skylight and southern concert roof rise above their terraces',
      roof(rud,0,21)>30 && roof(rud,0,-24)>31 && roof(rud,23,-25)<21);
    const roofs=[-11.8,12.25].map(x=>roof(faculty,x,6.0));
    t.check('the Faculty’s two surveyed courtyard openings remain clear', roofs.every(h=>h<2), roofs);
    t.check('the street beside the square is outside the portico', roof(faculty,.4,-39)===-Infinity);
    const pier=pos(faculty,3.47,-29.47), middle=pos(faculty,.4,-27.9);
    t.check('the masonry pier is solid and the gallery behind it is accessible',
      g.grid.at(pier.x,-pier.z)===255 && g.grid.at(middle.x,-middle.z)===0);
    const start=pos(faculty,.4,-34), [lon,lat]=g.dev.toLonLat(start.x,-start.z);
    t.stand([lat,lon]);t.empty();t.eyes={yaw:0,pitch:0};
    try {
      for (const [where,x,y] of [['through the central entrance',.4,-27.9],['along the recessed arcade',6.5,-27.9]] as const) {
        const to=pos(faculty,x,y);
        for(let i=0;i<20;i++) {
          const dx=to.x-g.walker.x,dy=-to.z-g.walker.y;
          if(Math.hypot(dx,dy)<.48)break;
          g.walker.h=Math.atan2(dy,dx);
          await t.wait(.17,{move:1});
        }
        t.check('walked '+where,Math.hypot(to.x-g.walker.x,to.z+g.walker.y)<.8,t.where());
      }
      const eye=g.walker.mesh.position.clone();eye.y+=1.75;
      ray.set(eye,new Vector3(0,1,0));ray.far=12;
      const vault=ray.intersectObject(faculty,true)[0]?.distance??Infinity;
      t.check('the arcade ceiling is directly above the walker',vault>2 && vault<4.8,vault);
    } finally {t.eyes=null;}
  },
} satisfies Scenario;
