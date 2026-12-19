import type { Scenario } from '../src/testkit.ts';

type Point = [number, number];
// Straight probes cover the flight and one metre of each approach.
// The expected rise includes both approaches.
const stairs: [string, Point, Point, number][] = [
  ['Riverside building', [50.081996480, 14.407685223], [50.082014332, 14.407799757], 3.45],
  ['Quay landing', [50.092060849, 14.417102630], [50.092145507, 14.417347624], 6.56],
];

export default {
  title: 'Terrain V2 outdoor stair approaches and intermediate landings',
  async run(t) {
    t.time('11:00');
    t.weather('clear');
    for (const [name, a, b, rise] of stairs) {
      const [x,y] = t.toLocal(a), [u,v] = t.toLocal(b);
      const length = Math.hypot(u-x,v-y);
      const heading = Math.atan2(u-x,v-y)*180/Math.PI;
      await t.go(a, { heading });
      t.empty();
      const n = Math.ceil(length/.25);
      const heights = Array.from({length: n+1}, (_,i) =>
        t.heights([a[0]+(b[0]-a[0])*i/n, a[1]+(b[1]-a[1])*i/n])[0]);
      const change = heights[n]-heights[0];
      const jump = Math.max(...heights.slice(1).map((z,i) => Math.abs(z-heights[i])));
      t.check(name+' grade', Math.abs(change-rise)<.25 && jump<.18, JSON.stringify({change,jump}));
      const { walker } = (globalThis as unknown as {
        __drive: { walker: { x: number; y: number; gz: number } }
      }).__drive;
      const along = () => ((walker.x-x)*(u-x)+(walker.y-y)*(v-y))/length;
      // Teleport clears gz until the first simulation tick. Compare
      // that tick with the loaded terrain under the spawn point.
      let last = heights[0], peak = 0;
      t.eyes = { yaw: 0, pitch: 0 };
      try {
        for (let i=0; i<(length+4)*4 && along()<length-.5; i++) {
          await t.wait(.12, {move:1});
          peak = Math.max(peak,Math.abs(walker.gz-last));
          last = walker.gz;
        }
      } finally { t.eyes = null; }
      t.check(name+' on foot', along()>=length-.5 && peak<.35, JSON.stringify({distance:along(),length,peak}));
    }
  },
} satisfies Scenario;
