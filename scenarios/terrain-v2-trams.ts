import type { Scenario } from '../src/testkit.ts';
import type { TramLine, Trams, TramVehicle } from '../src/trams.ts';

// Find both tracks in the actual timetable. A vehicle first sees the street, then
// the tunnel floor, then the street again, with part of it still below the road.
function tracks(lines: TramLine[], x: number, y: number) {
  const found = new Map<number, { line: TramLine; at: number; distance: number }>();
  for (const line of lines) {
    let s = 0;
    for (let i = 1; i < line.pts.length; i++) {
      const [a,b] = line.pts[i - 1], [c,d] = line.pts[i];
      const length = Math.hypot(c - a, d - b);
      if (!length) continue;
      const sign = Math.sign(d - b), distance = Math.hypot(x - a, y - b);
      if (distance < 10 && Math.abs(d - b) > length / 2 && distance < (found.get(sign)?.distance ?? Infinity))
        found.set(sign, { line, at: s, distance });
      s += length;
    }
  }
  return found;
}

export default {
  title: 'Těšnov tram sections follow the tracks under the road in both directions',
  async run(t) {
    const { trams } = window.__drive as { trams: Trams };
    const spot = [50.0924, 14.4373] as const;
    await t.go([...spot]);
    const routes = tracks(trams.lines, ...t.toLocal([...spot]));
    if (!t.check('both scheduled tracks pass through the bore', routes.size === 2)) return;
    const paused = t.paused;
    const runs: { v: TramVehicle; start: number; heights: number[]; peak: number; levels: number[] }[] = [];
    t.paused = true;
    try {
      for (const [sign, { line, at }] of routes) {
        const start = at - (sign === 1 ? 55 : 151);
        for (const kind of ['T3', '15T', '14T', 'KT8', '52T']) {
          const v = trams.add(line, start);
          v.kind = kind;
          runs.push({ v, start, heights: [], peak: 0, levels: [] });
        }
      }
      // Move just the vehicles. The usual rendering step samples the bogies, picks
      // the level and positions each section, including the two short end sections.
      for (let d = 0; d <= 206; d++) {
        for (const { v, start } of runs) { v.s = start + d; trams.place(v); }
        await t.frames(1);
        for (const run of runs) {
          const { v, heights, levels } = run;
          if (!v.look) throw new Error('Out of view on the tram approach');
          const level = v.sectionLevels?.[0].level;
          if (level !== undefined && levels.at(-1) !== level) levels.push(level);
          v.look.sections.forEach(({ position: { y } }, k) => {
            run.peak = Math.max(run.peak, Math.abs(y - (heights[k] ?? y)));
            heights[k] = y;
          });
        }
      }
      for (const { v, peak, levels } of runs) {
        const id = v.kind + ' ' + (v.line.path.at(v.s - 103).ang > 0 ? 'north' : 'south');
        t.check(id + ' passes under the road', levels.join() === '0,-1,0', levels.join());
        t.check(id + ' all sections stay on the rails', peak < .15, peak.toFixed(3) + ' m per metre');
      }
    } finally {
      for (const { v } of runs) trams.remove(v);
      t.paused = paused;
    }
  },
} satisfies Scenario;
