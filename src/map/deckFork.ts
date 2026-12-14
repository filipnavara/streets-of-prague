import type { GroundRoadEdge } from '../ground.ts';
import type { Point2 } from './geo.ts';

const distance = (a: Point2, b: Point2) => Math.hypot(a[0]-b[0], a[1]-b[1]);

// On a lane drop the map joins all three centre lines at one node.
// Keep the through lanes straight and start the slip road in the outside
// lane. Work in metres along the through road, facing away from the node.
export function deckForks(edges: GroundRoadEdge[], inside: (x:number,y:number)=>boolean) {
  const changes = new Map<GroundRoadEdge,GroundRoadEdge>();
  const asphalt: Point2[][] = [], bars: Point2[][] = [];
  const eligible = edges.filter(e => e.oneway && !e.divided && !e.deck && !e.tunnel && e.pts.length >= 2);
  for (const ramp of eligible) {
    if (!ramp.hw.endsWith('_link') || ramp.lanes !== 1) continue;
    for (const exit of [true,false]) {
      const node = exit ? ramp.u : ramp.v;
      const arms = edges.filter(e => e.u === node || e.v === node);
      if (arms.some(e => !eligible.includes(e))) continue;
      if (arms.length !== 3 || arms.some(e => e.level !== ramp.level || changes.has(e))) continue;
      const main = arms.find(e => e !== ramp && (exit ? e.u : e.v) === node);
      const wide = arms.find(e => (exit ? e.v : e.u) === node);
      if (!main || !wide || !main.lanes || main.lanes < 2 || wide.lanes !== main.lanes+1 ||
          main.hw !== wide.hw || main.hw+'_link' !== ramp.hw) continue;
      const lane = main.width/main.lanes;
      if (lane < 3 || lane > 4 || Math.abs(wide.width-main.width-lane) > .85) continue;
      const outward = (e:GroundRoadEdge) => e.u === node ? e.pts : [...e.pts].reverse();
      const a = outward(main), b = outward(ramp), c = outward(wide);
      const p = a[0], len = distance(p,a[1]);
      if (len < .5 || distance(b[0],p) > .1 || distance(c[0],p) > .1) continue;
      const dx = (a[1][0]-p[0])/len, dy = (a[1][1]-p[1])/len;
      const sign = exit ? 1 : -1;
      const along = ([x,y]:Point2) => (x-p[0])*dx+(y-p[1])*dy;
      const across = ([x,y]:Point2) => sign*((x-p[0])*dy-(y-p[1])*dx);
      const at = (s:number,t:number):Point2 => [p[0]+s*dx+sign*t*dy,p[1]+s*dy-sign*t*dx];
      const end = along(b.at(-1)!);
      const length = Math.min(42,along(a.at(-1)!),end);
      if (length < 25 || along(c.at(-1)!) > -25 || along(c[1]) >= 0 ||
          Math.abs(across(c[1])) > -.12*along(c[1])) continue;
      // Interpolate lateral positions on each branch. Reject hairpins.
      if ([a,b].some(line => line.some((q,i) => i && along(line[i-1]) < length && along(q) <= along(line[i-1])))) continue;
      const offset = (line:Point2[],s:number) => {
        const i = line.findIndex(q => along(q) >= s);
        if (i <= 0) return 0;
        const u = line[i-1], v = line[i];
        return across(u)+(across(v)-across(u))*(s-along(u))/(along(v)-along(u));
      };
      const half = main.width/2, gap = offset(b,length)-offset(a,length)-half-lane/2;
      if (gap < .8 || gap > 5 || across(b[1]) <= 0 || !inside(...at(0,half+lane-.4))) continue;
      const continuation = edges.filter(e => e !== ramp && e.hw === ramp.hw && e.oneway &&
        e.level === ramp.level && (exit ? e.u === ramp.v : e.v === ramp.u) &&
        distance(b.at(-1)!,exit ? e.pts[0] : e.pts.at(-1)!) < .1);
      const next = continuation.length === 1 ? continuation[0] : undefined;
      const widening = next?.lanes === 2 && next.width >= 6 && next.width <= 8 && end-length < 10;
      const centres:Point2[] = [], widths:number[] = [], wedge:Point2[] = [], paint:Point2[][] = [];
      let fits = true;
      const steps = Math.ceil(length/2);
      for (let i=0;i<=steps;i++) {
        const f = i/steps, s = f*length, left = offset(a,s)+half, right = left+gap*f*f;
        if (![left,right,right+lane*.8].every(t => inside(...at(s,t)))) { fits = false; break; }
        centres.push(at(s,right+lane/2));
        widths.push(lane);
        wedge.push(at(s,left-.08),at(s,right+.08));
        if (right-left > .6 && i < steps)
          paint.push([at(s,left-.2),at(s-.4*(right-left),(right+left)/2),at(s,right+.2)]);
      }
      if (!fits) continue;
      for (const q of b) if (along(q)>length+.01) {
        centres.push(q);
        widths.push(lane);
      }
      // A slip lane can fan out into two lanes before leaving the deck.
      // Widen the asphalt and its edge stripes together, without a kerb
      // or white line across the extra lane.
      if (widening) {
        // Make the last cross section perpendicular to the next arm.
        // Independent segment normals leave a triangular slit at the join.
        const q = exit ? next.pts[1] : next.pts.at(-2)!;
        const tip = b.at(-1)!, advance = along(q)-end;
        if (advance <= 0 || advance < .9*distance(q,tip)) continue;
        const slope = (across(q)-across(tip))/advance;
        for (let i=0;i<centres.length;i++) {
          const s = along(centres[i]), t = Math.max(0,1-(end-s)/19);
          widths[i] += (next.width-lane)*t*t*(3-2*t);
          const blend = Math.min(1,Math.max(0,1-(end-s-2)/9));
          const target = across(tip)+(s-end)*slope;
          centres[i] = at(s,across(centres[i])+(target-across(centres[i]))*blend*blend*(3-2*blend));
        }
        if (centres.some((q,i) => along(q)>end-19 &&
            !inside(...at(along(q),across(q)+widths[i]/2-.4)))) continue;
        changes.set(next,{...next,kerb:undefined});
      }
      const replace = (e:GroundRoadEdge,pts:Point2[],width:number,profile?:number[]) =>
        changes.set(e,{...e,pts:e.u===node ? pts : pts.reverse(),width,kerb:undefined,centre:undefined,
          carriageway:undefined,deckWidths:e.u===node ? profile : profile?.reverse()});
      replace(ramp,centres,lane,widening ? widths : undefined);
      const run = Math.min(50,-along(c.at(-1)!));
      const approach:Point2[] = [], back = c.map(q => at(-along(q),across(q)));
      for (let i=0;i<=10;i++) {
        const f=i/10, s=-run*f;
        approach.push(at(s,offset(back,-s)+lane/2*(1-f*f*(3-2*f))));
      }
      replace(wide,[...approach,...c.filter(q=>along(q)<-run-.01)],main.width+lane);
      replace(main,[...a],main.width);
      asphalt.push(wedge);
      bars.push(...paint);
    }
  }
  return {edges:edges.map(e=>changes.get(e) ?? e),asphalt,bars,changed:new Set(changes.values())};
}
