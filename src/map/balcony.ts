import { Color } from 'three';
import openings from './facadeOpenings.json' with { type: 'json' };

// All distances in the wall frame, with positive z towards the street.
export const isLoggia = (layer: number) => layer === 28 || layer === 122 || layer === 123 || layer === 125;
export function balconyLayout(layer: number, bay: number, h: number, mw: number) {
  const [x0, , x1, y1] = openings[layer][0], start = (bay - mw) / 2;
  const left = start + x0 / 256 * mw, right = start + x1 / 256 * mw;
  if (layer === 113) return {
    left: bay / 2 - mw * .47, right: bay / 2 + mw * .47, deck: h * 28/512,
    guard: h * 176/512, front: .82, back: 0, doorEnd: right,
  };
  return { left, right, deck: (1 - y1 / 512) * h, guard: h * (1 - 319 / 512),
    front: .012, back: -.92, doorEnd: left + (right-left) * .38 };
}

type Point = [number, number, number];
type Face = { points: Point[]; paint: Color; seasonal?: boolean };
type Balcony = ReturnType<typeof balconyLayout>;
const colors = (hex: string[]) => hex.map(value => new Color(value));
const [clay, zinc, enamel, wood, leaf, shade, crimson, pink, linen, blue, stripe] =
  colors(['#a15e46','#78837e','#657668','#9e7456','#567143','#3f5b39','#c14454','#df8692','#e1dacc','#7399a0','#b3c5bf']);
const [sage, moss, deepRed, scarlet, blush, indigo] = colors(['#718757','#485f35','#a3314b','#df5960','#e8a4ab','#536e80']);

// A single item or group per household. Bake its visible surfaces into the same mesh as
// the guard. Rails and deck feet use the dimensions that built this particular balcony.
export function balconyFurniture(space: Balcony, layer: number, choice: number, variation: number): Face[] {
  const faces: Face[] = [];
  const {left, right, deck, guard, front, back, doorEnd} = space;
  const sideRoom = right - doorEnd, span = right - left;
  const face = (points: Point[], paint: Color, seasonal = false) => faces.push({points, paint, seasonal});
  // The tapered sides and both ends of a pot, table or planter. From the pavement
  // its underside can be more visible than its top. Winding is in the x/z plane.
  const vessel = (x: number, z: number, y: number, top: number, radiusX: number, radiusZ: number,
    taper: number, sides: number, paint: Color) => {
    const ring = (h: number, scale: number): Point[] => Array.from({length: sides}, (_,i) => {
      const angle = -(i+.5) * 2*Math.PI/sides;
      const k = sides === 4 ? Math.SQRT2 : 1;
      return [x+radiusX*scale*k*Math.cos(angle), h, z+radiusZ*scale*k*Math.sin(angle)];
    });
    const lower = ring(y, taper), upper = ring(top, 1);
    for (let i=0; i<sides; i++) {
      const j = (i+1)%sides;
      face([lower[i],lower[j],upper[j],upper[i]],paint);
    }
    face(upper,paint);
    face(lower.reverse(),paint);
  };
  // Two staggered pentagons form a rounded volume with a shoulder above and below its
  // widest part. A flower head has many small florets, lighter on its upper surface.
  const crown = (x: number, y: number, z: number, rx: number, ry: number, rz: number,
    turn: number, paint: Color, tips: Color) => {
    const ring = (tilt: number, height: number): Point[] => Array.from({length:5}, (_,i) => {
      const a = turn + tilt - i*Math.PI*2/5;
      return [x+rx*.92*Math.cos(a),y+height*ry,z+rz*.92*Math.sin(a)];
    });
    const low = ring(0,-.45), high = ring(-Math.PI/5,.45);
    for (let i=0; i<5; i++) {
      const j=(i+1)%5;
      face([low[j],low[i],[x,y-ry,z]],paint,true);
      face([low[i],low[j],high[i]],i%3 ? paint : tips,true);
      face([high[i],low[j],high[j]],i%2 ? tips : paint,true);
      face([high[i],high[j],[x+.09*rx,y+ry,z]],tips,true);
    }
  };
  if (choice < .20 && layer !== 125 && span > 1.65) {
    // A saddle planter straddles the open guard. Keep clear of the curved corners.
    const x = left + span*(.35+.30*variation), z = front-.045, y = guard+(layer === 113 ? 0 : .022);
    vessel(x,z,y,y+.16,.39,.105,.87,4,variation < .55 ? clay : enamel);
    let state = Math.floor(variation * 0xffffffff) >>> 0;
    const random = () => (state = (Math.imul(state,1664525)+1013904223) >>> 0) / 4294967296;
    // Overlapping leaf cushions vary in spread, depth and height. Broad individual leaves
    // spill over the front lip, with the upper leaves partly covering the ones below.
    for (let i=0; i<3; i++) {
      crown(x+(i-1)*.25+(random()-.5)*.045, y+.211+random()*.045, z+random()*.06,
        .18+random()*.05, .079+random()*.025, .14+random()*.04, random()*6.28, shade, i%2 ? moss : leaf);
    }
    for (let i=0; i<5; i++) {
      const cx=x-.33+i*.16+random()*.048, cy=y+.175+random()*.032, cz=z+.10+random()*.04;
      const rad=.048+random()*.037, tilt=(random()-.5)*.8;
      const edge: Point[] = [];
      for (let j=0; j<5; j++) {
        const a=tilt+j*Math.PI*2/5, dy=rad*Math.sin(a);
        edge.push([cx+rad*Math.cos(a),cy+dy,cz-dy*.91+(j===2 ? .020 : 0)]);
      }
      face(edge,i%3 ? leaf : sage,true);
    }
    const pale = variation > .63;
    for (let i=0; i<4; i++) {
      const cx=x-.29+i*.19+(random()-.5)*.095, cy=y+.31+random()*.105, cz=z+(random()-.28)*.14;
      const r=.040+random()*.035, root: Point=[cx+.019,y+.22,cz-.017];
      face([root,[cx+.010,cy,cz],[cx-.007,cy,cz]],moss,true);
      crown(cx,cy,cz,r,r*.79,r*.86,random()*6.28,pale ? pink : deepRed,
        pale ? blush : i%3 ? crimson : scarlet);
    }
  } else if (choice >= .20 && choice < .35 && layer !== 125 && sideRoom > 1.22) {
    // Folding airer beside the door. Crossed feet support three rails. The towel
    // folds over the front rail and hangs a little lower at one corner.
    const x = right-.66, middle=(front+back)/2, y=deck+1.24, len=.48;
    for (const end of [x-len, x+len]) {
      for (const side of [-1,1]) {
        const toe = middle+side*.24, shoulder = middle-side*.14;
        const p: Point = [end-.015,deck,toe], q: Point=[end+.015,deck,toe];
        const r: Point=[end+.015,y,shoulder], s: Point=[end-.015,y,shoulder];
        face([p,q,r,s],zinc); face([q,p,s,r],zinc);
      }
      vessel(end,middle,y-.022,y+.002,.015,.16,1,4,zinc);
    }
    for (const depth of [middle-.14, middle, middle+.14])
      vessel(x,depth,y-.012,y+.012,len+.025,.011,1,4,zinc);
    const z = middle+.14;
    const l=x-len+.11, r=x+len-.13, crest=y+.017, paint=variation<.53 ? blue : linen;
    const towel = (portion: number, leftH: number, rightH: number, depth: number): Point[] =>
      [[l,leftH,depth],[l+(r-l)*.44, leftH+(rightH-leftH)*.44-.012*portion,depth+.025*portion],[r,rightH,depth-.014*portion]];
    const top=towel(0,crest,crest,z+.008), hem=towel(1,crest-.50,crest-.55,z+.11);
    const above=towel(1,crest-.46,crest-.51,z+.107), below=towel(1,crest-.48,crest-.53,z+.109);
    const far=towel(1,crest-.39,crest-.42,z-.13), bands=[hem,below,above,top];
    for (let i=0;i<2;i++) {
      for (let j=0;j<3;j++) face([bands[j][i],bands[j][i+1],bands[j+1][i+1],bands[j+1][i]], j===1 ? stripe : paint);
      face([far[i+1],far[i],top[i],top[i+1]],paint);
    }
  } else if (choice >= .35 && choice < .49 && sideRoom > .69) {
    // A small pedestal table beside the rear light. A terracotta herb pot is visible
    // over a solid parapet even when the tabletop is hidden from the pavement.
    const x=right-.38, z=(front+back)/2;
    vessel(x,z,deck,deck+.045,.18,.18,1,6,enamel);
    vessel(x,z,deck+.045,deck+.71,.032,.032,1,4,enamel);
    vessel(x,z,deck+.71,deck+.75,.26,.26,1,8,variation < .48 ? enamel : wood);
    vessel(x+.07,z,deck+.75,deck+.94,.096,.096,.70,6,clay);
    crown(x+.07,deck+1.04,z,.14,.13,.11,variation*6.28,shade,leaf);
  } else if (choice >= .49 && choice < .64 && layer !== 125 && span > 1.65) {
    // The top strip lies across the handrail and both tails descend from its edges.
    // Pleats widen towards an uneven hem, with woven bands following those same folds.
    const centre=left+span*(.37+.26*variation), wide=.64+.18*variation;
    const top=guard+(layer===113 ? .009 : .031), reach=.52+.19*variation;
    const offsets=[.0,.047,-.005,.028,.004], lengths=[.92,.98,.94,1.02,1.05];
    const row=(drop:number, outside:boolean):Point[] => offsets.map((offset,i) => {
      const s=i/(offsets.length-1)-.5;
      return [centre+wide*s*(1-.055*drop)+.021*drop, top-drop*lengths[i]*reach,
        front+(outside ? .014+drop*(.064+offset) : -.106-drop*(.064+offset))];
    });
    const weave=variation<.53 ? blue : linen, band=variation<.53 ? linen : indigo;
    const strip=(a:Point[],b:Point[],paint:Color) => {
      for (let i=0;i<a.length-1;i++) face([a[i],a[i+1],b[i+1],b[i]],paint);
    };
    const inner=row(0,false), outer=row(0,true);
    strip(inner,row(.47,false),weave);
    strip(outer,inner,weave);
    let prev=outer;
    for (const [drop,paint] of [[.72,weave],[.78,band],[.83,weave],[.86,band],[1,weave]] as const) {
      const next=row(drop,true);
      strip(next,prev,paint);
      prev=next;
    }
  }
  return faces;
}
