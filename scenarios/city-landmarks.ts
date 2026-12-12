import type { Group, Mesh } from 'three';
import type { Scenario } from '../src/testkit.ts';

export default {
  title: 'Custom city landmarks load at their surveyed locations and supply their rooftops',
  async run(t) {
    const { world } = window.__drive as {
      world: { ref: number; landmarkModels: Map<string, Promise<Group | null>>; rooftopAt(x: number, y: number): number; terrainAt(x: number, y: number): number;
        heightAt(x: number, y: number): number; cellAt(x: number, y: number, level: number, z: number): number };
    };
    const sites = [
      { id: 'jindrisska-vez', mesh: 'Jindřišská_věž', at: [50.085117801, 14.4300686], offset: [-.374, -.39], top: 260.48 },
      { id: 'muzeum', mesh: 'Národní_muzeum', at: [50.078947082, 14.430868794], offset: [-13.43, 16.03], top: 281.1 },
      { id: 'zizkov', mesh: 'Žižkov_Television_Tower', at: [50.081035, 14.451140], offset: [-5.62, -1.89], top: 475.4 },
      { id: 'prumyslovy-palac', mesh: 'Průmyslový_palác', at: [50.106573, 14.429849], offset: [12.6, -29], top: 240 },
      { id: 'podolska-vodarna', mesh: 'Podolská_vodárna', at: [50.056498, 14.419838], offset: [-4.1, -26.1], top: 237.2 },
      { id: 'hotel-international', mesh: 'Hotel_International', at: [50.109365869, 14.393432865], offset: [-.355, 3.142], top: 264.45 },
      { id: 'sacred-heart', mesh: 'Church_of_the_Most_Sacred_Heart', at: [50.078017403, 14.450683054], offset: [18.1, 1.64], top: 313.06 },
      { id: 'ludmila', mesh: 'Bazilika_svaté_Ludmily', at: [50.075421226, 14.436857145], offset: [-1.83, 7.60], top: 306.1 },
    ] as const;
    for (const site of sites) {
      const where: [number, number] = [...site.at];
      await t.go(where);
      const model = await world.landmarkModels.get(site.id);
      t.check(site.id, !!model?.getObjectByName(site.mesh));
      const [x, y] = t.toLocal(where);
      const summit = () => world.ref + world.rooftopAt(x + site.offset[0], y + site.offset[1]);
      const until = performance.now() + 15_000;
      // The base roofs can already provide a finite height while the model is
      // downloaded and the replacement collision is being prepared.
      while (!model?.parent?.parent && performance.now() < until) await t.frames(2);
      t.check(site.id + ' rooftop', Math.abs(summit() - site.top) < 2, { elevation: summit() });
      if (site.id === 'jindrisska-vez' && model) {
        const mesh = model.getObjectByName(site.mesh) as Mesh;
        const positions = mesh.geometry.getAttribute('position');
        const hands = mesh.userData.clockHands;
        t.check('two hands on each of four dials', hands.length === 8);
        for (const [time, minute] of [['17:37', 337], ['00:00', 0]] as const) {
          t.time(time);
          await t.frames(3);
          for (const { first, count, period, pivot: [px, py, pz], right: [dx, dz] } of hands) {
            let radius = 0, angle = 0;
            for (let i = first; i < first + count; i++) {
              const u = (positions.getX(i) * mesh.scale.x - px) * dx + (positions.getZ(i) * mesh.scale.x - pz) * dz;
              const v = positions.getY(i) * mesh.scale.x - py;
              if (Math.hypot(u, v) > radius) { radius = Math.hypot(u, v); angle = Math.atan2(u, v); }
            }
            t.check('clock at ' + time + ' hand ' + first, radius > .9 && Math.cos(angle - 2 * Math.PI * minute / period) > .99999);
          }
        }
        t.time('14:00');
      }
      if (site.id === 'muzeum' && model) {
        // Follow both flights to their shared landing and up to the doors.
        // The middle landing used to drop a metre where the flight ended.
        const c = Math.cos(model.rotation.y), s = Math.sin(model.rotation.y);
        for (const sign of [-1, 1]) {
          let previous = NaN, jump = 0, blocked = 0;
          for (let i = 0; i <= 340; i++) {
            const u = .79 + sign * Math.max(0, 18 - i * .1);
            const v = 51.036 - Math.max(0, i - 180) * .1;
            const px = x + c * u - s * v, py = y + s * u + c * v;
            const z = world.heightAt(px, py);
            if (world.cellAt(px, py, 0, z)) blocked++;
            if (i) jump = Math.max(jump, Math.abs(z - previous));
            previous = z;
          }
          t.check('museum steps ' + sign, !blocked && jump < .25 && Math.abs(previous + world.ref - 218.82) < .15,
            { blocked, jump, landing: previous });
        }
      }
      if (site.id === 'hotel-international') {
        // The exposed entrance steps between the canopy and Koulova's sloping pavement.
        const sx = x + 20.36, sy = y - 4.32;
        const rise = world.rooftopAt(sx, sy) - world.terrainAt(sx, sy);
        t.check('the hotel steps rise above the forecourt', rise > 0.6 && rise < 1.7, { rise });
      }
      if (site.id === 'ludmila') {
        const [sx, sy] = t.toLocal([50.07541151, 14.43679324]); // landing before the west door
        const landing = world.terrainAt(sx, sy);
        const [fx, fy] = t.toLocal([50.07539438, 14.43668040]); // square at the foot of the stairs
        const rise = landing - world.terrainAt(fx, fy);
        t.check('the walking surface climbs to the top tread at St. Ludmila',
          rise > 2.8 && rise < 3.5 && Math.abs(landing - world.rooftopAt(sx, sy)) < .03, { rise, landing });
      }
    }
  },
} satisfies Scenario;
