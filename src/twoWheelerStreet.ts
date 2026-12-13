import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { loftSections, strut, tint, type Point3 } from './vehicleFittings.ts';
import { letteringGeometry } from './vehicleLettering.ts';
import { SCALE } from './figures.ts';
import { PEG } from './ridingFeet.ts';

// Metres, +X forward, +Y up, +Z right. These axles, cranks, seats and grips
// match the overhead figures and the fitted clips in assets/rocketbox/riding.mjs.
export type SharedBike = 'slapeto' | 'pedalek';
export const TWO_WHEEL_SIZE = {
  bike: { rear: -.52, front: .53, radius: .334 },
  moto: { rear: -.7, front: .72, radius: .33 },
};

const paint = '#ffffff', silver = '#bec5c9', steel = '#677079', dark = '#35383d';
const black = '#191b1e', tyre = '#222225', leather = '#29272a', ivory = '#f9f8f2';
const red = '#d31b27', amber = '#ffa228', lens = '#fff6dc';

function builder() {
  const parts: THREE.BufferGeometry[] = [];
  function add(g: THREE.BufferGeometry, colour: string) {
    tint(g, colour);
    if (!g.index) g.setIndex(Array.from({ length: g.attributes.position.count }, (_, i) => i));
    const count = g.attributes.position.count;
    const mask = colour === paint ? 1 : colour === lens ? 2 : colour === red ? 6 : 0;
    g.setAttribute('painted', new THREE.Float32BufferAttribute(new Float32Array(count).fill(mask), 1));
    // The street wheel shader reserves hinge.z above 11 for matte trim.
    if ([black,leather,tyre,'#25262a'].includes(colour)) g.userData.matte = true;
    parts.push(g);
  }
  function rod(a: Point3, b: Point3, r: number, colour: string, sides = 8) {
    add(strut(a, b, r, sides), colour);
  }
  function tube(path: Point3[], r: number, colour: string, steps = 12) {
    const curve = new THREE.CatmullRomCurve3(path.map(p => new THREE.Vector3(...p)));
    add(new THREE.TubeGeometry(curve, steps, r, 8), colour);
  }
  function ring(x: number, y: number, z: number, r: number, t: number, colour: string, steps = 36) {
    add(new THREE.TorusGeometry(r, t, 6, steps).translate(x, y, z), colour);
  }
  function box(x: number, y: number, z: number, l: number, h: number, w: number, colour: string) {
    add(new THREE.BoxGeometry(l, h, w).translate(x, y, z), colour);
  }
  function oval(x: number, y: number, z: number, l: number, h: number, w: number, colour: string) {
    add(new THREE.SphereGeometry(1, 16, 8).scale(l, h, w).translate(x, y, z), colour);
  }
  // An arched mudguard with a rounded crown, swept around the axle.
  function guard(x: number, y: number, radius: number, width: number, start: number, arc: number, colour: string) {
    const g = new THREE.TorusGeometry(radius, .009, 6, 24, arc);
    add(g.scale(1, 1, width / .009).rotateZ(start).translate(x, y, 0), colour);
  }
  return { parts, add, rod, tube, ring, box, oval, guard };
}
type Kit = ReturnType<typeof builder>;

export function twoWheelerStreet(type: 'bike' | 'moto', model?: SharedBike) {
  const kit = builder(), { parts } = kit;
  const { rear, front, radius } = TWO_WHEEL_SIZE[type];
  // The same wheel shader as the street cars. Only rotating parts carry
  // a pivot, so the forks, callipers and guards stay with the frame.
  const pivots: number[] = [];
  for (const x of [rear, front]) {
    const start = parts.length;
    if (type === 'bike') bicycleWheel(kit, x, radius);
    else motorWheel(kit, x, radius);
    for (let i = start; i < parts.length; i++) pivots[i] = x;
  }
  if (type === 'bike') cityBike(kit, model);
  else roadster(kit);
  const g = mergeGeometries(parts);
  g.scale(SCALE, SCALE, SCALE);
  const hinge = new THREE.BufferAttribute(new Float32Array(g.attributes.position.count * 3), 3);
  let vertex = 0;
  parts.forEach((part, i) => {
    const end = vertex + part.attributes.position.count;
    if (pivots[i] !== undefined) {
      for (let j=vertex; j<end; j++) hinge.setXYZ(j, pivots[i]*SCALE, 0, -radius*SCALE);
    } else if (part.userData.plate !== undefined) {
      // As on the cars, one quad per digit selects a cell of the registration atlas.
      for (let j=vertex; j<end; j++) hinge.setXYZ(j, (j-vertex)%2, j-vertex<2 ? 1 : 0, 5+part.userData.plate);
    } else if (part.userData.matte) {
      for (let j=vertex; j<end; j++) hinge.setZ(j,12);
    }
    vertex = end;
  });
  g.setAttribute('hinge', hinge);
  g.userData.twoWheeler = true;
  return g;
}

function bicycleWheel({ add, rod, ring }: Kit, x: number, y: number) {
  ring(x, y, 0, .310, .024, tyre, 48);
  ring(x, y, 0, .285, .012, silver, 48);
  rod([x,y,-.04], [x,y,.04], x > 0 ? .032 : .044, steel, 16);
  for (const s of [-1, 1]) {
    ring(x, y, s*.021, .303, .0024, '#d7d9ce', 48);
    rod([x,y,s*.031], [x,y,s*.041], .035, silver, 16);
  }
  // Crossed lacing alternates between the two hub flanges.
  for (let i=0; i<32; i++) {
    const a = i*Math.PI/16, b = a + (i%4 < 2 ? .93 : -.93);
    add(strut([x+.029*Math.cos(b), y+.029*Math.sin(b), i%2 ? -.031 : .031],
      [x+.284*Math.cos(a), y+.284*Math.sin(a), 0], .00145, 4, true), '#999fa1');
  }
  rod([x,y+.26,0], [x,y+.282,0], .004, black, 5);
}

function cityBike(k: Kit, model?: SharedBike) {
  const { add, rod, tube, ring, oval, box, guard } = k;
  const blue = model === 'pedalek', frame = blue ? silver : paint;
  const { rear, front, radius: y } = TWO_WHEEL_SIZE.bike;
  // A deep step-through. The silver model has one broad oval beam,
  // the painted one two tubes sweeping back to the bottom bracket.
  if (blue) {
    tube([[-.07,.37,0],[.033,.381,0],[.118,.47,0],[.36,.79,0]], .046, frame);
    rod([.244,.639,0],[.284,.691,0], .048, paint, 12);
  } else {
    tube([[-.03,.30,0],[.056,.324,0],[.13,.412,0],[.36,.79,0]], .034, frame);
    tube([[-.07,.418,0],[.026,.404,0],[.127,.454,0],[.178,.505,0]], .019, frame);
  }
  rod([-.03,.3,0],[-.18,.72,0], .027, frame);
  rod([-.18,.72,0],[-.232,.855,0], .018, blue ? silver : black);
  rod([-.174,.703,0],[-.184,.733,0], .032, steel);
  rod([-.232,.833,0],[-.232,.865,0], .032, black);
  add(loftSections([[-.36,.876,.016,.063],[-.335,.877,.03,.096],[-.276,.874,.031,.094],
    [-.195,.87,.022,.045],[-.115,.873,.018,.028],[-.102,.875,.01,.018]], 2.4, 12), leather);
  // Rear skirt guard and a full length chain case, inside the pedal sweep.
  guard(rear,y,.354,.036,.44,2.38,black);
  guard(front,y,.354,.035,1.02,2.28,black);
  const skirt = new THREE.Shape();
  skirt.moveTo(0,.034);
  skirt.lineTo(.336,.034);
  skirt.absarc(0,0,.338,.10,2.38,false);
  skirt.quadraticCurveTo(-.06,.27,0,.034);
  for (const s of [-1,1]) {
    const z=s*.052;
    const panel = new THREE.ShapeGeometry(skirt, 10);
    // Mirror the back of the left panel without flipping the curved cutout.
    if (s < 0) {
      panel.index!.array.reverse();
      panel.computeVertexNormals();
    }
    add(panel.translate(rear,y,s*.039),blue ? paint : '#25262a');
    rod([rear,y,z],[-.161,.668,s*.013], .015, frame);
    if (s < 0) rod([rear,y,z],[-.03,.30,s*.034], .014, frame);
    rod([rear,y,z],[rear-.299,.52,s*.028],.004,steel,5);
    rod([rear,y,z],[rear,y,s*.065],.015,silver);
    const fork=s*.048;
    tube([[.404,.705,s*.018],[.429,.659,fork],[.488,.416,fork],[front,y,fork]],.016,frame,10);
    rod([front,y,fork],[.189,.294,s*.03],.0035,steel,5);
    rod([front,y,fork],[front,y,s*.061],.014,silver);
    if (blue) {
      // Both sides read from the pavement, clear of the diagonal stay.
      add(letteringGeometry(['PEDÁLEK'],.0054).rotateY(s>0?0:Math.PI).translate(-.52,.535,s*.041), ivory);
      box(-.52,.506,s*.041,.193,.009,.002,'#a6d94d');
    }
  }
  rod([-.03,.30,-.077],[-.03,.30,.077],.033,steel,12);
  rod([-.03,.30,.034],[-.03,.30,.06],.096,black,28);
  ring(-.03,.30,.061,.071,.004,steel,24);
  add(loftSections([[-.548,.333,.028,.012],[-.519,.333,.048,.014],[-.05,.311,.082,.014]],3,10)
    .translate(0,0,.046),dark);
  // Bracket for the folding stand, just aft of the crank.
  rod([-.146,.31,-.056],[-.146,.31,.05],.016,black);
  // The wheel lock sits across the stays just behind the seat tube.
  rod([-.226,.626,-.058],[-.226,.626,.058],.039,black);
  box(-.226,.66,0,.048,.012,.077,steel);
  box(-.831,.508,0,.033,.049,.055,dark);
  box(-.851,.508,0,.013,.034,.045,red);
  rod([.411,.686,0],[.34,.882,0], .034,frame,12);
  rod([.34,.878,0],[.32,.94,0],.021,steel);
  rod([.32,.94,0],[.427,.957,0],.017,black);
  for (const s of [-1,1]) {
    tube([[.427,.957,0],[.425,.96,s*.081],[.405,1.02,s*.142],[.37,1.03,s*.191]],.012,blue?silver:black,10);
    rod([.37,1.03,s*.183],[.37,1.03,s*.303],.020,black,12);
    rod([.37,1.03,s*.177],[.37,1.03,s*.195],.024,dark);
    rod([.37,1.03,s*.296],[.37,1.03,s*.303],.021,steel);
    tube([[.38,1.03,s*.177],[.432,1.016,s*.187],[.439,1.009,s*.221],[.432,.994,s*.28]],.006,steel,8);
    tube([[.425,1.016,s*.186],[.442,.947,s*.129],[.418,.832,-s*.058],[.403,.697,-s*.032]],.0033,black);
  }
  oval(.4,1.044,-.15,.023,.02,.023,silver);
  rod([.411,.741,0],[.502,.741,0],.034,black,16);
  rod([.501,.741,0],[.511,.741,0],.029,lens,16);
  carrier(k, model);
}

function carrier({add,rod,box}: Kit, model?: SharedBike) {
  const rack = model === 'pedalek';
  // The deep white basket flares out from a narrower floor. The other
  // fleet uses an open luggage tray with two elastic retaining straps.
  const bottom=.784, top=rack ? .924 : .969;
  const centre=.617, width=rack ? .168 : .19;
  box(centre,bottom,0,.257,.012,.305,black);
  for (const s of [-1,1]) {
    rod([.376,.829,s*.021],[.496,bottom-.008,s*.126],.012,black);
    rod([.366,.826,s*.021],[.47,top-.01,s*.094],.009,black);
    if (rack) {
      rod([.5,bottom,s*.145],[.48,top,s*width],.009,dark);
      rod([.48,top,s*width],[.76,top-.045,s*width],.01,dark);
      rod([.76,top-.045,s*width],[.74,bottom,s*.145],.009,dark);
      rod([.48,top,s*.09],[.757,top-.045,s*.09],.007,'#384a58');
    }
  }
  if (rack) {
    box(.482,.854,0,.014,.14,.338,dark);
    box(.755,.836,0,.019,.106,.34,paint);
    add(letteringGeometry(['PEDÁLEK'],.0063).rotateY(Math.PI/2).translate(.766,.813,0),ivory);
  } else {
    // Open top and inner liner, with rolled black rims.
    for (const inner of [false,true]) {
      const wall = new THREE.CylinderGeometry(inner ? .99 : 1,inner ? .79 : .8,top-bottom,4,1,true,Math.PI/4);
      wall.computeVertexNormals();
      wall.scale(.147*Math.SQRT2,1,width*Math.SQRT2);
      if (inner) {
        wall.index!.array.reverse();
        wall.computeVertexNormals();
      }
      add(wall.translate(centre,(bottom+top)/2,0),inner?'#c5c6c4':ivory);
    }
    for (const s of [-1,1]) {
      rod([.47,top,s*width],[.764,top,s*width],.006,black);
      rod([centre+s*.147,top,-width],[centre+s*.147,top,width],.006,black);
      rod([.499,bottom,s*.152],[.735,bottom,s*.152],.006,black);
      rod([centre+s*.118,bottom,-.152],[centre+s*.118,bottom,.152],.006,black);
      for (const t of [-1,1]) rod([centre+s*.118,bottom,t*.152],[centre+s*.147,top,t*width],.0045,dark);
    }
    box(centre,bottom+.007,0,.235,.005,.292,dark);
    const label=letteringGeometry([model ? 'ŠLAPETO' : 'PRAHA'],.0062);
    add(label.rotateY(Math.PI/2).rotateZ(-.156).translate(.74,.805,0),black);
    // A little bicycle in a circle on the front plate.
    const logo = (g:THREE.BufferGeometry, colour:string) =>
      add(g.rotateY(Math.PI/2).rotateZ(-.156).translate(.757,.905,0),colour);
    logo(new THREE.CircleGeometry(.051,24),paint);
    for (const s of [-1,1]) logo(new THREE.TorusGeometry(.015,.002,4,12).translate(s*.024,-.009,.002),ivory);
    const line = (x:number,y:number,u:number,v:number) =>
      logo(strut([x,y,.002],[u,v,.002],.002,5),ivory);
    line(-.024,-.009,-.008,.012); line(-.008,.012,.016,.012); line(.016,.012,.024,-.009);
    line(-.024,-.009,0,-.009); line(0,-.009,.016,.012); line(0,-.009,-.011,.019);
    line(.016,.012,.013,.022); line(.013,.022,.021,.022); line(-.017,.019,-.005,.019);
  }
}

function motorWheel({add,rod,ring}: Kit, x: number, y: number) {
  const width = x > 0 ? .061 : .083;
  add(new THREE.TorusGeometry(.267,.063,12,48).scale(1,1,width/.063).translate(x,y,0),tyre);
  ring(x,y,0,.219,.023,dark,48);
  rod([x,y,-.066],[x,y,.066],.053,dark,16);
  for (const s of [-1,1]) {
    ring(x,y,s*width*.75,.219,.008,steel,40);
    ring(x,y,s*width*.84,.225,.003,paint,40);
    rod([x,y,s*.042],[x,y,s*.055],.074,dark,16);
  }
  // Five split spokes and a floating front disc. All the gaps are open.
  for (let i=0; i<5; i++) {
    const a=2*Math.PI*i/5;
    for (const s of [-1,1]) {
      const spoke=loftSections([[.035,0,.021,.032],[.085,.009,.014,.025],
        [.17,.028+s*.029,.01,.019],[.216,.026+s*.054,.016,.026]],3,6);
      add(spoke.rotateZ(a).translate(x,y,0),dark);
    }
  }
  const brake = x>0 ? .14 : .111;
  const disc = (r:number, outer:number, z:number, colour:string) =>
    add(new THREE.RingGeometry(r,outer,36).translate(x,y,z),colour);
  disc(brake-.034,brake,-.066,silver);
  disc(brake-.022,brake-.019,-.067,steel);
  disc(brake-.04,brake-.032,-.066,dark);
  for (let i=0;i<10;i++) {
    const a=i*Math.PI/5, c=Math.cos(a), s=Math.sin(a);
    rod([x+.056*c,y+.056*s,-.056],[x+(brake-.035)*c,y+(brake-.035)*s,-.064],.008,steel,5);
    rod([x+.052*c,y+.052*s,-.056],[x+.052*c,y+.052*s,-.069],.006,silver,6);
    for (let j=0;j<3;j++) {
      const b=a+j*.21, r=brake-(j%2 ? .026 : .012);
      add(new THREE.CircleGeometry(.004,6).translate(x+r*Math.cos(b),y+r*Math.sin(b),-.067),dark);
    }
  }
}

function roadster(k: Kit) {
  const {add,rod,ring,tube,box,oval,guard} = k;
  const {front,rear,radius:y} = TWO_WHEEL_SIZE.moto;
  const bronze = '#987454', alloy = '#969ea3';
  // A scalloped tank, tapering into the knee cutouts. A separate saddle
  // steps up over the rear subframe, with a short painted tail beneath.
  add(loftSections([[-.145,.791,.043,.066],[-.079,.832,.083,.109],[.004,.86,.113,.139],
    [.105,.878,.14,.181],[.204,.882,.143,.193],[.289,.885,.132,.179],
    [.365,.885,.094,.12],[.405,.873,.054,.072]],2.45),paint);
  rod([.164,1.017,0],[.164,1.029,0],.052,steel,24);
  rod([.164,1.029,0],[.164,1.031,0],.04,silver,24);
  box(.16,1.032,0,.035,.004,.014,dark);
  add(loftSections([[-.824,.849,.023,.067],[-.733,.86,.041,.117],[-.532,.846,.049,.141],
    [-.461,.816,.046,.138],[-.363,.793,.043,.133],[-.226,.784,.042,.108],[-.138,.803,.037,.089],
    [-.089,.845,.026,.068]],3.4),leather);
  add(loftSections([[-.834,.829,.024,.061],[-.697,.806,.044,.138],[-.51,.776,.058,.141],
    [-.332,.732,.048,.12],[-.152,.729,.053,.092]],2.8),paint);
  guard(front,y,.355,.081,.71,2.18,paint);
  guard(rear,y,.357,.092,.25,1.75,black);
  for (const s of [-1,1]) {
    const z=s*.106, fork=s*.093;
    // A continuous frame from steering head to swingarm pivot.
    tube([[.393,.845,s*.077],[.121,.731,s*.136],[-.135,.65,s*.127],[-.251,.46,z]],.026,dark);
    tube([[.357,.791,z],[.29,.612,s*.121],[.207,.276,z],[.095,.242,z],[-.205,.333,z]],.019,steel);
    rod([-.225,.38,z],[-.58,.778,z],.017,steel);
    rod([-.25,.466,z],[-.76,.81,s*.083],.019,dark);
    rod([rear,y,z],[-.181,.414,z],.039,dark);
    rod([rear,y,s*.077],[rear,y,s*.134],.023,alloy);
    rod([-.68,.344,z],[-.26,.389,z],.013,steel);
    rod([-.741,.857,s*.108],[-.526,.847,s*.137],.013,steel);
    rod([PEG.x,PEG.y,z],[PEG.x,PEG.y,s*(PEG.z+.046)],.015,alloy);
    rod([PEG.x,PEG.y,s*(PEG.z-.041)],[PEG.x,PEG.y,s*(PEG.z+.041)],PEG.radius,black);
    rod([-.218,.465,z],[PEG.x,PEG.y,s*.156],.018,alloy);
    rod([-.23,.46,z],[-.357,.486,s*.185],.011,steel);
    rod([-.357,.486,s*.185],[-.357,.486,s*.228],.014,black);
    // Inverted fork, seals and a cast axle lug.
    rod([front,y,fork],[.453,.988,fork],.021,silver,12);
    rod([.605,.616,fork],[.453,.988,fork],.031,'#b99b63',12);
    rod([.612,.6,fork],[.598,.633,fork],.034,black,12);
    rod([front,y,fork],[.676,.438,fork],.031,dark,12);
    rod([front,y,s*.068],[front,y,s*.123],.02,alloy,12);
    rod([.676,.438,fork],[.58,.644,s*.062],.015,paint);
    tube([[.379,.82,s*.067],[.519,.833,fork],[.492,.905,fork]],.021,steel,8);
    // Tank knee pad, a thin coach line and an enamel badge.
    oval(.044,.845,s*.146,.071,.061,.022,dark);
    tube([[.107,.937,s*.169],[.203,.947,s*.18],[.292,.94,s*.165],[.354,.931,s*.123]],.005,ivory,9);
    rod([.213,.876,s*.184],[.213,.876,s*.196],.034,silver,16);
    rod([.213,.876,s*.196],[.213,.876,s*.198],.028,dark,16);
    add(new THREE.BoxGeometry(.035,.007,.003).rotateZ(.42*s).translate(.213,.876,s*.199),ivory);
    // Bar, controls, levers and mirrors. Leave space around the curled fingers.
    tube([[.416,1.012,0],[.429,1.036,s*.15],[.36,1.024,s*.224],[.33,1.02,s*.269]],.014,steel);
    rod([.33,1.02,s*.26],[.33,1.02,s*.38],.022,black,12);
    rod([.33,1.02,s*.375],[.33,1.02,s*.392],.02,steel,12);
    rod([.33,1.02,s*.236],[.33,1.02,s*.265],.034,dark,10);
    box(.306,1.034,s*.25,.015,.013,.018,s>0?'#ab3027':steel);
    rod([.33,1.02,s*.26],[.395,1.01,s*.27],.009,steel);
    rod([.395,1.01,s*.27],[.388,1.004,s*.375],.007,silver);
    oval(.388,1.004,s*.375,.01,.01,.01,silver);
    tube([[.395,1.01,s*.27],[.408,1.117,s*.293],[.414,1.166,s*.368]],.008,black,8);
    oval(.414,1.166,s*.368,.022,.054,.079,black);
    oval(.401,1.166,s*.368,.011,.046,.069,'#9bafb9');
    // Signal stalks are anchored at the lamp shell and number plate bracket.
    for (const [x,h] of [[.562,.847],[-.81,.744]]) {
      rod([x,h,0],[x,h,s*.172],.01,black);
      oval(x,h,s*.18,.022,.018,.036,black);
      oval(x+Math.sign(x)*.013,h,s*.18,.014,.014,.032,amber);
    }
    // Stainless headers turn under the twin and join the silencer on the right.
    tube([[.177,.563,s*.065],[.266,.493,s*.066],[.265,.28,s*.065],[.182,.209,s*.065],
      [-.11,.196,.096+s*.034],[-.372,.272,.16]],.026,bronze,20);
    rod([.177,.563,s*.065],[.214,.542,s*.065],.035,steel);
  }
  rod([-.217,.389,-.113],[-.22,.31,-.131],.018,dark);
  box(.614,.385,-.078,.063,.078,.05,'#ad8146');
  rod([.614,.385,-.089],[.683,.414,-.093],.014,dark);
  tube([[.614,.409,-.09],[.598,.56,-.119],[.477,.89,-.128],[.33,1.027,-.245]],.005,black);
  rod([.517,.823,-.125],[.517,.823,.125],.031,dark);
  rod([.461,.966,-.124],[.461,.966,.124],.022,dark);
  // Cooling fins, cylinder head, cases and radiator grille.
  add(loftSections([[-.212,.478,.094,.104],[-.115,.458,.152,.126],[.079,.447,.116,.129],
    [.171,.462,.066,.107]],2.4,14),dark);
  for (let i=0; i<8; i++) {
    const x=.044+i*.007;
    box(x,.507+i*.025,0,.201,.023,.207,black);
    box(x,.518+i*.025,0,.218,.008,.247,alloy);
    box(.319-.006*i,.701-.019*i,0,.042,.018,.28,dark);
    box(.343-.006*i,.701-.019*i,0,.006,.005,.258,steel);
  }
  box(.106,.722,0,.201,.059,.255,steel);
  for (const s of [-1,1]) {
    for (const [x,h,r] of [[-.092,.445,.112],[.071,.411,.069]]) {
      rod([x,h,s*.109],[x,h,s*.155],r,steel,20);
      rod([x,h,s*.154],[x,h,s*.164],r*.84,dark,20);
      ring(x,h,s*.163,r*.69,.004,alloy,20);
      for (let i=0;i<6;i++) {
        const a=i*Math.PI/3, u=x+r*.92*Math.cos(a), v=h+r*.92*Math.sin(a);
        rod([u,v,s*.154],[u,v,s*.16],.006,silver,6);
      }
    }
  }
  // Back the grille with a radiator core and feed the heads from the airbox.
  box(.291,.631,0,.038,.157,.259,black);
  box(-.037,.68,0,.181,.118,.212,dark);
  for (const s of [-1,1]) {
    rod([.292,.55,s*.139],[.336,.715,s*.139],.012,steel);
    tube([[.295,.59,s*.123],[.229,.537,s*.142],[.132,.487,s*.114]],.011,black,8);
    tube([[-.146,.733,s*.129],[-.145,.628,s*.145],[-.021,.566,s*.127]],.013,black,8);
  }
  // Rear drive, spring, muffler with a recessed outlet.
  ring(rear,y,-.083,.095,.011,steel,28);
  for (const s of [-1,1]) rod([rear,y+s*.095,-.083],[-.19,.408+s*.048,-.083],.009,black);
  rod([-.465,.422,0],[-.278,.715,0],.034,steel);
  for (let i=0;i<8;i++) add(new THREE.TorusGeometry(.047,.009,5,12).rotateX(Math.PI/2).rotateZ(-.57)
    .translate(-.444+i*.019,.456+i*.03,0),'#cb5135');
  rod([-.326,.248,.16],[-.793,.419,.173],.058,dark,16);
  rod([-.389,.271,.162],[-.761,.407,.172],.066,alloy,16);
  rod([-.779,.414,.173],[-.809,.425,.174],.037,black,16);
  rod([-.538,.758,.119],[-.633,.366,.166],.013,steel);
  // Deep chrome headlamp bezel with a convex lens, speedometer and tail tidy.
  add(loftSections([[.462,.925,.066,.075],[.526,.925,.112,.112],[.606,.925,.113,.113]],2),black);
  rod([.597,.925,0],[.619,.925,0],.111,silver,32);
  rod([.619,.925,0],[.627,.925,0],.099,dark,32);
  oval(.627,.925,0,.024,.092,.092,lens);
  // Lens split and reflector sections follow the convex glass.
  for (const h of [-.034,0,.034]) {
    const r = Math.sqrt(1-(h/.092)**2);
    const arc = Array.from({length:13}, (_,i):Point3 => {
      const a = i*Math.PI/12;
      return [.628+.025*r*Math.sin(a),.925+h,.092*r*Math.cos(a)];
    });
    tube(arc,h===0 ? .004 : .0016,steel);
  }
  rod([.51,.989,0],[.467,1.075,0],.066,dark,20);
  rod([.468,1.073,0],[.464,1.081,0],.059,silver,20);
  rod([.464,1.081,0],[.462,1.085,0],.054,'#182125',20);
  const dial = (g:THREE.BufferGeometry, colour:string) =>
    add(g.rotateX(-Math.PI/2).rotateZ(.464).translate(.461,1.086,0),colour);
  for (let i=0;i<25;i++) {
    const tick = new THREE.BoxGeometry(i%3 ? .0014 : .0028, i%3 ? .004 : .008, .001);
    dial(tick.translate(0,.045,0).rotateZ((12-i)*.192),i<21?ivory:'#fc674a');
  }
  dial(new THREE.BoxGeometry(.003,.044,.002).translate(0,.018,.002).rotateZ(2.26),'#ff6944');
  dial(new THREE.CircleGeometry(.006,12).translate(0,0,.004),silver);
  oval(-.837,.83,0,.018,.022,.079,red);
  rod([-.749,.806,0],[-.847,.68,0],.021,black);
  add(new THREE.BoxGeometry(.015,.114,.163).rotateZ(-.24).translate(-.858,.674,0),dark);
  const plate = (g:THREE.BufferGeometry, colour:string) =>
    add(g.rotateY(-Math.PI/2).rotateZ(-.24).translate(-.868,.679,0),colour);
  plate(new THREE.BoxGeometry(.151,.10,.005),ivory);
  plate(new THREE.PlaneGeometry(.017,.098).translate(-.066,0,.003),'#1c4786');
  for (let i=0;i<7;i++) {
    const glyph = new THREE.PlaneGeometry(.029,.044);
    glyph.userData.plate = i;
    plate(glyph.translate(.009+(i<3?i-1:i-4.5)*.032,i<3?.023:-.023,.003),ivory);
  }
}
