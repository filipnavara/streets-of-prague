import type { Scenario } from '../src/testkit.ts';
import { stations } from './terrain-v2-lanes.ts';
import { driveApproach } from './terrain-v2.ts';
import { routes } from './terrain-v2-edges.ts';

// Extend the approach drives all the way through the level changes.
// Route points follow the two Strahovský tunel edges on the December map.
export default {
  title: 'Terrain V2 Strahov tunnel portals and adjoining lanes',
  async run(t) {
    t.time('11:00');
    t.weather('clear');
    for (const [name, lat, lon, heading] of [
      ['North lanes', 50.06993, 14.430883, 356],
      ['Roof end', 50.0821, 14.43419, 24],
      ['Inbound', 50.07288, 14.398215, 330],
      ['Outbound', 50.07286, 14.397964, 148],
      ['Slip road', 50.06239, 14.4307, 0],
    ] as const) {
      const p: [number, number] = [lat, lon];
      await t.go(p, { heading });
      t.empty();
      if (name === 'Inbound' || name === 'Outbound') {
        // Follow the three-lane floor from 10 m in front to 16 m inside.
        // Query the upper ground separately where it covers the bore.
        const [a, b, c, d] = name === 'Inbound'
          ? [50.072858773, 14.398240326, 50.073058753, 14.398052638]
          : [50.072849812, 14.397982053, 50.073049089, 14.397792185];
        let rise = 0, kink = 0, cover = Infinity;
        for (let k = -12; k <= 12; k++) {
          const offset = k/2, z = [];
          for (let j = 0; j <= 52; j++) {
            const h = t.heights([a+(c-a)*j/52-(d-b)*71500*offset/(26*111320),
              b+(d-b)*j/52+(c-a)*111320*offset/(26*71500)]);
            if (j === 44) cover = Math.min(cover, h[0]-h[-1]);
            if (Math.abs(offset) > 4.5) continue;
            const floor = h[-1] ?? h[0];
            if (j) rise = Math.max(rise, Math.abs(floor-z[j-1]));
            if (j >= 2) kink = Math.max(kink, Math.abs(floor-2*z[j-1]+z[j-2]));
            z.push(floor);
          }
        }
        t.check(name+' tunnel', cover > 6 && rise < .06 && kink < .025,
          JSON.stringify({rise, kink, cover}));

        // The mouths are straight but the outer lanes turn away from
        // their tangents. Check both bores past the return to the grid.
        const axis = name === 'Inbound'
          ? t.carriageway('31847212>3842214124>0', 'mapped')
          : [...t.carriageway('60795135>29901184>0', 'mapped').reverse(),
             ...t.carriageway('3126736214>60795135>0', 'mapped').reverse().slice(1)];
        const sections = stations(axis, 74, 3);
        let peak = 0, change = 0;
        for (let k = -9; k <= 9; k++) {
          const heights = sections.map((at, i) => {
            const h = t.heights(at(k/2));
            return i < 6 ? h[-1] ?? h[0] : h[-1];
          });
          for (let i = 1; i < heights.length; i++) {
            peak = Math.max(peak, Math.abs(heights[i]-heights[i-1]));
            if (i > 1) change = Math.max(change, Math.abs(heights[i]-2*heights[i-1]+heights[i-2]));
          }
        }
        t.check(name+' bore', peak < .04 && change < .015,
          JSON.stringify({count: sections.length*19, peak, change}));
      }
      await t.look(p, { name, heading, columns: 2, width: 720,
        views: ['top', 'high', { from: 180, dist: 19, eye: 1.6 }, { from: 0, dist: 21, eye: 1.6 }] });
    }
    const route = (key: string) => routes.find(([name]) => name === key)![2];
    await driveApproach(t, 'Into Strahov', 2, [...route('Merge'),
      [50.073056, 14.39805524], [50.07317227, 14.39793299], [50.07328107, 14.39780572]]);
    await driveApproach(t, 'Out of Strahov', -1, [
      [50.07322150, 14.39756092], [50.07315269, 14.39766062], [50.07309097, 14.39774354],
      [50.07301317, 14.39782635], ...route('Opposite')]);
  },
} satisfies Scenario;
