import * as THREE from 'three';
import { box, finish, join, rod, type Point } from './furnitureParts.ts';
import { KIND } from './map/furniture.ts';

const enamel = '#35383a', edge = '#484b4b', rivet = '#898b87';

// A pressed-steel strap seen edge-on on each side of the folding frame.
function strap(x: number, a: [number,number], b: [number,number], w: number, color = enamel) {
  const dy = b[0]-a[0], dz = b[1]-a[1];
  return box(.014, Math.hypot(dy,dz), w, 0,0,0,color)
    .rotateX(Math.atan2(dz,dy)).translate(x,(a[0]+b[0])/2,(a[1]+b[1])/2);
}

function table(detail: boolean) {
  const parts = [finish(new THREE.CylinderGeometry(.30,.297,.023,detail ? 32 : 12)
    .translate(0,.768,0), enamel)];
  for (const x of [-.16,.16]) {
    parts.push(strap(x,[.041,-.215],[.751,.17],.026), strap(x,[.041,.215],[.751,-.17],.026));
    if (detail) parts.push(rod([x-.011,.419,0],[x+.011,.419,0],.014,8,rivet));
  }
  if (detail) for (const z of [-.20,.20]) parts.push(rod([-.16,.077,z],[.16,.077,z],.007,6,edge));
  return join(parts);
}

function chair(detail: boolean) {
  const parts: THREE.BufferGeometry[] = [];
  for (const x of [-.174,.174]) {
    parts.push(strap(x,[.04,-.211],[.463,.16],.024), strap(x,[.04,.214],[.473,-.169],.023),
      strap(x,[.449,.145],[.855,.223],.021));
    if (detail) {
      parts.push(rod([x-.010,.267,-.014],[x+.010,.267,-.014],.013,8,rivet));
      for (const z of [-.211,.214]) parts.push(box(.024,.024,.036,x,.048,z,'#292929'));
    }
  }
  if (detail) {
    for (let i=0; i<5; i++) {
      const z = -.153 + i*.075;
      parts.push(box(.375,.017,.065,0,.489+.010*Math.abs(z)/.15,z,enamel));
    }
    parts.push(rod([-.175,.136,.128],[.175,.136,.128],.007,6,edge));
  } else parts.push(box(.375,.022,.365,0,.49,0,enamel));
  for (const y of [.739,.839]) {
    // Both ends of the slat come forward to cradle the sitter's back.
    for (const [x,turn] of [[-.127,-.12],[0,0],[.127,.12]]) {
      const z = .167 + (y-.60)*.19 + (x ? -.008 : 0);
      parts.push(box(.129,.074,.013,0,0,0,enamel).rotateY(turn).rotateX(.13).translate(x,y,z));
    }
  }
  if (detail) {
    parts.push(box(.050,.050,.003,0,0,0,'#bf302f').rotateX(.13).translate(-.122,.841,.210));
    // Four white lines of the Prague wordmark on the red backrest sticker.
    for (let i=0; i<4; i++) parts.push(box(.021+(i%2)*.005,.003,.001,-.127,.825+i*.009,.207+i*.0012,'#efe6cb'));
  }
  return parts;
}

// A reader facing local -Z. The curved torso, bent limbs, shoes and an open paperback
// are one static, vertex-coloured mesh, instanced together with the occupied chair.
function reader(detail: boolean) {
  const parts: THREE.BufferGeometry[] = [];
  const coat = '#506c70', sleeve = '#537174', denim = '#45576a', boot = '#634d41', skin = '#be896e';
  const bulb = (color: string, centre: Point, size: Point, rot = 0) => {
    const g = new THREE.SphereGeometry(1,detail ? 12 : 7,detail ? 8 : 5);
    parts.push(finish(g.scale(...size).rotateX(rot).translate(...centre),color));
  };
  const limb = (a: Point, b: Point, thick: number, end: number, color: string) =>
    parts.push(rod(a,b,thick,detail ? 9 : 6,color,end));
  if (!detail) {
    bulb(coat,[0,.843,.010],[.183,.305,.114],-.13);
    bulb(skin,[0,1.211,-.054],[.092,.116,.087],-.16);
    bulb('#524437',[0,1.262,-.043],[.094,.080,.090],-.16);
    for (const side of [-1,1]) {
      limb([side*.084,.558,.052],[side*.106,.517,-.26],.088,.071,denim);
      limb([side*.106,.517,-.26],[side*.112,.104,-.219],.070,.043,denim);
    }
    parts.push(box(.216,.014,.134,0,0,0,'#e5d7b6').rotateX(.56).translate(0,.866,-.264));
    return parts;
  }
  bulb(denim,[0,.553,.027],[.158,.085,.133]);
  bulb(coat,[0,.813,.012],[.173,.261,.115],-.13);
  bulb(coat,[0,1.017,-.011],[.189,.109,.106],-.13);
  // One leg tucks back and one ankle sits ahead of the other.
  for (const side of [-1,1]) {
    const knee: Point = [side*.107,.525,-.260], ankle: Point = [side*.115,.117,side > 0 ? -.265 : -.177];
    limb([side*.081,.558,.052],knee,.096,.073,denim);
    bulb(denim,knee,[.074,.070,.075]);
    limb(knee,ankle,.067,.042,denim);
    bulb(boot,[ankle[0],.095,ankle[2]-.047],[.059,.052,.113],-.10);
    const elbow: Point = [side*.200,.85,-.045], wrist: Point = [side*.093,.85,-.250];
    limb([side*.157,1.036,-.006],elbow,.067,.055,sleeve);
    bulb(sleeve,elbow,[.057,.059,.059]); limb(elbow,wrist,.055,.038,sleeve);
    bulb(skin,[wrist[0],.85,-.259],[.038,.029,.045]);
  }
  limb([0,1.068,-.022],[0,1.15,-.032],.061,.052,skin);
  bulb(skin,[0,1.217,-.058],[.090,.116,.088],-.16);
  bulb('#524437',[0,1.259,-.047],[.093,.082,.09],-.16);
  bulb(skin,[0,1.212,-.141],[.020,.023,.024],-.13);
  for (const side of [-1,1]) {
    bulb(skin,[side*.084,1.217,-.051],[.015,.026,.015]);
    bulb('#453c37',[side*.034,1.224,-.134],[.010,.0035,.005]);
  }
  for (const side of [-1,1]) {
    parts.push(box(.113,.012,.148,0,0,0,'#976648').rotateZ(side*.18).rotateX(.58).translate(side*.056,.865,-.263),
      box(.107,.008,.141,0,0,0,'#e5d7b6').rotateZ(side*.18).rotateX(.58).translate(side*.055,.873,-.262));
  }
  return parts;
}

export function publicSeatingModel(kind: number, detail: boolean) {
  if (kind === KIND.publicTable) return table(detail);
  return join(kind === KIND.occupiedPublicChair ? [...chair(detail), ...reader(detail)] : chair(detail));
}
