import * as THREE from 'three';
import type { Group, Mesh } from 'three';
import type { Scenario } from '../src/testkit.ts';

// Žižkovský tunel's north portal at the end of Thámova (assets/zizkov-portal). It stands
// on the face the pipeline puts across the tunnel's way, and only where the map has one:
// maps built before that (the deployed map of 19 November 2026) have a paved ramp there.
export default {
  title: 'Žižkovský tunel has its portal at the end of Thámova, on a map with the face',
  async run(t) {
    await t.go([50.09057, 14.45332], { heading: 160 });
    for (let i = 0; i < 40; i++) await t.frames();
    const { world } = window.__drive as { world: { landmarkModels: Map<string, Promise<Group | null>> } };
    const foot = t.heights([50.0904483, 14.4533886]); // 2 m out of the face, on the forecourt
    const top = t.heights([50.0903975, 14.4534164]); // 4 m in, over the tunnel
    const face = top[0] - foot[0] > 5 && Math.abs(foot[0] + 180 - 186.41) < 0.5;
    const pending = world.landmarkModels.get('zizkov-portal');
    if (!face) {
      // (The model may load with the tile's other landmarks; it isn't put in the scene.)
      const portal = pending ? await pending : null;
      t.check('without a face there (an older map), no portal is drawn', !portal?.parent, { foot, top });
      return;
    }
    const portal = await pending;
    t.check('the portal is loaded', !!portal?.getObjectByName('Žižkovský_tunel_north_portal'));
    const meshes: Mesh[] = [];
    portal?.traverse(o => { if ((o as Mesh).isMesh) meshes.push(o as Mesh); });
    // The front before the tiles' coarse depth (else a triangle of sky in the headwall
    // from above and in third person), the tube in the hill and its black end after it.
    t.check('the front is drawn first and the tube with the ground', meshes.length === 3
      && meshes.some(m => m.renderOrder < -3000) && meshes.filter(m => m.renderOrder === 0).length === 2, { orders: meshes.map(m => m.renderOrder) });
    t.check('the tunnel floor runs on in at the forecourt\'s height', Math.abs((top[-2] ?? NaN) - foot[0]) < 0.6, { foot, top });

    // Through the tunnel on foot, along OSM's way, and on a map with its south ramp (a
    // listed floor, terrain_floors.json) out of the south mouth, up the ramp and across
    // the pavement to Hartigova; without it, to 30 m short of the mouth, a wall. A handrail
    // on the hillside over the south end stopped you underground (fences didn't know
    // levels), the tube's black end 40 m in was a wall you walked through, and a railing
    // beside the zebra over Hartigova ran across the top of the ramp.
    const ramp = t.heights([50.0876, 14.45303]); // the ramp's middle
    const out = ramp[0] + 180 < 214.5;
    const way = ([[50.0904483, 14.4533896], [50.0899922, 14.453639], [50.0898892, 14.4536979], [50.0898281, 14.4537191],
      [50.0897459, 14.4537233], [50.0892732, 14.453537], [50.0884984, 14.4532234], [50.0881507, 14.4530935],
      [50.0880692, 14.4530754], ...(out ? [[50.0877826, 14.4530534], [50.0874, 14.45302], [50.08735, 14.45302]] : [])] as [number, number][])
      .map(p => t.toLocal(p));
    await t.go([50.0905, 14.4533625], { heading: 160 });
    for (let i = 0; i < 20; i++) await t.frames();
    const drive = window.__drive as { walker: { x: number; y: number; gz: number; level?: number }; scene: THREE.Scene };
    // Nothing drawn across the passage where the shelter's galleries (their own level) join
    // it, 60 m in: their outline crosses the passage there, and where the tile's galleries
    // came out larger than its passage their walls stood across it, a tan block ahead.
    const across = (w: { x: number; y: number; gz: number }) => {
      const [x, y] = way[2], d = Math.hypot(x - w.x, y - w.y);
      const ray = new THREE.Raycaster(new THREE.Vector3(w.x, w.gz + 2.5, -w.y), new THREE.Vector3((x - w.x) / d, 0, -(y - w.y) / d), 0.5, d + 8);
      return ray.intersectObjects(drive.scene.children, true).filter(h => {
        for (let o: THREE.Object3D | null = h.object; o; o = o.parent) if (!o.visible) return false;
        return h.object.renderOrder === -699 || h.object.name === 'Tunnel wall';
      }).map(h => [+h.point.x.toFixed(1), +(-h.point.z).toFixed(1)]);
    };
    let blocked: number[][] | null = null;
    const [tube, end] = meshes.filter(m => m.renderOrder === 0);
    t.eyes = { yaw: 0, pitch: 0, third: true }; // (from above the tube is drawn: the lining isn't)
    let k = 1, stall = 0, tubeInside = false;
    for (let s = 0; s < 1200 && k < way.length && stall < 12; s++) {
      const w = drive.walker, [x, y] = way[k];
      if (Math.hypot(x - w.x, y - w.y) < 1.5) { k++; continue; }
      const was = [w.x, w.y];
      await t.wait(0.25, { move: 1, aim: { h: Math.atan2(y - w.y, x - w.x), mag: 1 } });
      stall = Math.hypot(w.x - was[0], w.y - was[1]) < 0.05 ? stall + 1 : 0;
      if ((w.level ?? 0) < 0 && k === 2) {
        await t.frames(); tubeInside ||= tube.visible || end.visible;
        if (!blocked && Math.hypot(way[2][0] - w.x, way[2][1] - w.y) < 30) blocked = across(w);
      }
    }
    t.eyes = null;
    t.check(out ? 'you walk through the tunnel and up its ramp to Hartigova' : 'you walk through the tunnel to near its south end',
      k === way.length, { reached: k, of: way.length, at: t.where(), ramp });
    t.check('inside, the tunnel\'s lining is drawn and not the portal\'s tube', !tubeInside);
    t.check('no wall stands across the passage where the galleries join it', !!blocked && !blocked.length, { blocked });
  },
} satisfies Scenario;
