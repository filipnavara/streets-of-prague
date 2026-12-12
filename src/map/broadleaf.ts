// Branch centre lines in the crown's coordinate system (Y up, radius one).
// Lower stem rings have a fractional height between the pavement and the first
// fork. A terminal attachment refers to the same point at every wood detail.
import { rng } from './geo.ts';

export const CROWN_FOOT = -1.3, TREE_FROM = .2;
type Point = [number, number, number];
type Ring = [point: Point, radius: number, rise: number];
type Shoot = { rings: Ring[]; sides: number; terminal?: boolean };
type Spray = { root: Point; direction: Point; scale: number; fork?: Point };

export function broadleaf(seed: number, count: number) {
  const rand = rng(seed), mature = count > 10;
  const wood: Shoot[] = [], tips: Spray[] = [];
  const bend = rand() * Math.PI * 2, lean = (rand() - .5) * .112;
  const dx = Math.cos(bend), dz = Math.sin(bend);
  // A shallow S over the lower trunk continues into the leader. Fix the base to
  // the centre of the tree pit, including on a leaning, mature tree.
  const axis = (y: number): Point => {
    const k = (y - CROWN_FOOT) / 1.9;
    const curve = (.039 + (mature ? .036 : .009)) * Math.sin(5.3*k);
    return [dx*(lean-.064*k) + dz*curve, y, dz*(lean-.064*k) - dx*curve];
  };
  const fork = axis(CROWN_FOOT);
  const low = (rise: number): Point => {
    const bow = Math.sin(Math.PI*rise) * (mature ? .026 : .016);
    return [fork[0]*rise + dz*bow, CROWN_FOOT-1+rise, fork[2]*rise - dx*bow];
  };
  const trunk: Ring[] = [
    [low(0), .077, 0], [low(.046), .054, .046], [low(.159), .044, .159],
    [low(.37), .039, .37], [low(.592), .038, .592], [low(.804), .037, .804], [fork, .039, 1],
    [axis(-.91), .032, -1], [axis(-.49), .025, -1], [axis(-.06), .019, -1],
    [axis(.33), .012, -1], [axis(.585), .0018, -1],
  ];
  wood.push({ rings: trunk, sides: 9 });

  const shoot = (a: Point, b: Point, radius: number, terminal: boolean) => {
    const x = b[0]-a[0], y = b[1]-a[1], z = b[2]-a[2];
    const span = Math.hypot(x, y, z), across = Math.hypot(x, z) || 1;
    const bow = span * (rand()-.5) * .274, lift = span * (.063 + rand()*.116);
    const rings: Ring[] = [];
    // The branch rises from its collar, sweeps out, then turns back towards
    // the light. The two slopes meet smoothly rather than kinking mid-span.
    for (const t of terminal ? [0, .35, .675, 1] : [0, .21, .5, .76, 1]) {
      const curve = Math.sin(Math.PI*t), drift = curve*bow;
      const p: Point = [a[0]+x*t-z*drift/across,
        a[1]+y*t + lift*curve*(1.15 - 1.6*t), a[2]+z*t+x*drift/across];
      const width = radius * (.082 + .918 * (1-t)**.89 + .125*Math.max(0,1-t/.21));
      rings.push([t === 0 ? a : t === 1 ? b : p, width, -1]);
    }
    wood.push({ rings, sides: terminal ? 3 : 5, terminal });
    const tail = rings[rings.length-2][0];
    const direction: Point = [b[0]-tail[0], b[1]-tail[1], b[2]-tail[2]];
    tips.push({ root: b, direction, scale: terminal ? .91 : 1, fork: rings[2][0] });
    return rings;
  };

  const spin = rand()*Math.PI*2;
  for (let i=0; i<count; i++) {
    const k=i/Math.max(1,count-1), angle=spin+i*2.39996+(rand()-.5)*.51;
    const leader=mature && (i===3 || i===6);
    const radius=leader ? .476 : .377 + .409*Math.sin(Math.PI*(.107+.84*k)) + (rand()-.5)*.171;
    const y=CROWN_FOOT+.057+k*1.39 + .074*Math.sin(2.81*i);
    // Interpolate on the actual trunk segment. A curved centre line sampled
    // afresh at a junction can miss the chord between its two wooden rings.
    let j=6;
    while (trunk[j+1][0][1]<y) j++;
    const a=trunk[j][0], b=trunk[j+1][0], t=(y-a[1])/(b[1]-a[1]);
    const root: Point=[a[0]+t*(b[0]-a[0]),y,a[2]+t*(b[2]-a[2])];
    const rise=(mature ? .284 : .329) + .162*rand() + .113*Math.sin(angle*2.6);
    const end: Point=[Math.cos(angle)*radius,leader ? (i===3 ? .291 : .46) : Math.min(.532,y+rise),Math.sin(angle)*radius];
    const main=shoot(root,end,leader ? .031 : .026-.014*k,false);
    tips.push({root:main[2][0],direction:[.44*Math.cos(angle),.673,.44*Math.sin(angle)],scale:.877});
    // Alternate long forks, with shorter laterals set deeper in the crown.
    const extra = i%2 === (mature ? 1 : 0);
    for (let f=0;f<(extra ? 3 : 2);f++) {
      const sign = f === 0 ? 1 : -1;
      const heading = angle + (f===2 ? .145 : sign*(.53+rand()*.45));
      const reach=radius*(leader ? 1.27 : f===2 ? .882 : .753+rand()*.327);
      const tip: Point=[Math.cos(heading)*reach,
        Math.min(.555,end[1]+(f===2 ? .212 : (rand()-.47)*.525)),Math.sin(heading)*reach];
      const join=f===2 ? 2 : 1+((i+f)%3);
      shoot(main[join][0],tip,.0097-.0034*k,true);
    }
  }
  for (const [j,direction] of [[11,[.02,1,0]],[10,[.75,.7,.25]],[10,[-.57,.69,-.61]]] as [number,Point][]) {
    tips.push({root:trunk[j][0], direction, scale:.892});
  }
  return { wood, tips };
}
