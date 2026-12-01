import * as THREE from 'three';
import { ball, box, cyl, emitting, merge, part, turned, type Part } from './lampGeometry.ts';

// Prague's street lamps as small models, drawn instanced (lamps.ts). Each is built
// facing +X, that being the way its arm points, towards the street; y is up, metres.
// Colours are in the vertices, so one material serves them all.
//
// From photographs: the Old Town's gas lamps stand in dark green cast iron, a fluted
// post with an acorn knob and, at the top, one or two hexagonal glass lanterns with a
// pointed cap and a finial, the pair on arms with scrolled brackets. Smaller single
// lanterns sit on shorter posts and on wall brackets. The everyday street lamp is a
// tapering grey steel pole with a curved arm reaching over the road and a flat "cobra"
// head; parks and squares have a round opal globe on a slim post.

const IRON = '#1f342b', IRON_LIGHT = '#2b4438', GLASS = '#a9bbb2', STEEL = '#9a9f9e', STEEL_DARK = '#6a6e6e'; // galvanised masts, a darker sleeve at the foot
const HEAD_GREY = '#8a8e8f', LENS = '#d9d6c8', OPAL = '#e8e4d6';

// A hexagonal glass lantern standing on `y`, its middle over (x, z): a base, six corner
// bars round glass, a cap and a finial. `s` scales the whole.
function lantern(x: number, y: number, z: number, s = 1, detailed = false): Part[] {
  if (detailed) return streetLantern(x,y,z,s);
  const out: Part[] = [];
  const h = 0.5 * s, rb = 0.115 * s, rt = 0.165 * s;
  out.push(part(cyl(rb * 1.1, rb * 0.8, 0.05 * s, 6), IRON, [x, y + 0.025 * s, z]));
  out.push(part(cyl(rt, rb, h, 6), GLASS, [x, y + 0.05 * s + h / 2, z]));
  for (let i = 0; i < 6; i++) {
    const a = (i / 6) * Math.PI * 2, f = 0.98;
    const bx = Math.cos(a), bz = Math.sin(a);
    // The corner bar leans from the narrow base to the wide top.
    const bar = box(0.014 * s, h, 0.014 * s);
    bar.rotateZ(Math.atan2(rt - rb, h) * -Math.sign(bx));
    out.push(part(bar, IRON, [x + bx * (rb + rt) / 2 * f, y + 0.05 * s + h / 2, z + bz * (rb + rt) / 2 * f]));
  }
  out.push(part(cyl(rt * 1.25, rt * 1.05, 0.04 * s, 6), IRON, [x, y + 0.07 * s + h, z]));
  out.push(part(new THREE.ConeGeometry(rt * 1.2, 0.17 * s, 6), IRON, [x, y + 0.175 * s + h, z]));
  out.push(part(cyl(0.02 * s, 0.03 * s, 0.05 * s, 6), IRON, [x, y + 0.29 * s + h, z]));
  out.push(part(ball(0.022 * s), IRON, [x, y + 0.33 * s + h, z]));
  return out;
}

// A clear lantern at pedestrian height. The six small mantles share the
// ironwork draw; only the six panes need a transparent pass.
function streetLantern(x: number, y: number, z: number, scale: number) {
  const pieces: Part[] = [];
  const ring = (rt: number, rb: number, h: number, y: number, colour = IRON, sides = 6) =>
    pieces.push(part(cyl(rt,rb,h,sides),colour,[0,y,0]));
  const rod = (a: THREE.Vector3, b: THREE.Vector3, r: number, colour: string) => {
    const axis = b.clone().sub(a), length = axis.length();
    const shape = cyl(r,r,length,5).applyQuaternion(new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0,1,0),axis.normalize()));
    pieces.push(part(shape,colour,a.clone().lerp(b,.5).toArray()));
  };
  ring(.128,.095,.043,.0215);
  ring(.127,.132,.018,.052,IRON_LIGHT);
  const glass=part(new THREE.CylinderGeometry(.164,.112,.49,6,1,true), '#d3e0df',[0,.305,0]);
  glass.userData.pane=true; pieces.push(glass);
  for (let j=0;j<6;j++) {
    const angle=j*Math.PI/3, dx=Math.sin(angle), dz=Math.cos(angle);
    rod(new THREE.Vector3(dx*.117,.058,dz*.117),new THREE.Vector3(dx*.169,.557,dz*.169),.0074,IRON_LIGHT);
  }
  ring(.181,.170,.026,.557);
  ring(.194,.181,.016,.577,IRON_LIGHT);
  ring(.087,.192,.104,.637);
  ring(.071,.087,.025,.701,IRON_LIGHT);
  ring(.055,.058,.065,.739);
  ring(.077,.069,.021,.777,IRON_LIGHT);
  ring(.014,.074,.060,.817);
  pieces.push(part(ball(.018),IRON,[0,.859,0]));
  // ELTODO HL 052-G: six burner socks under a white enamel reflector.
  pieces.push(part(turned([[.542,.025],[.534,.151]], 6),'#dcdcd1'));
  const brass='#83754e';
  ring(.018,.043,.072,.100,brass,8);
  ring(.013,.016,.252,.257,brass,8);
  ring(.042,.038,.043,.374,'#595d4f',8);
  const mantle = [[0,0],[.017,.007],[.025,.028],[.024,.064],[.015,.081],[.012,.090]].map(([r,h])=>new THREE.Vector2(r,h));
  for (let j=0;j<6;j++) {
    const angle=.29+j*Math.PI/3, dx=.066*Math.cos(angle), dz=.066*Math.sin(angle);
    rod(new THREE.Vector3(0,.385,0),new THREE.Vector3(dx,.385,dz),.009,brass);
    pieces.push(part(cyl(.015,.014,.026,6),'#766d53',[dx,.371,dz]));
    const sock=part(new THREE.LatheGeometry(mantle,7),'#e9ddbb',[dx,.272,dz]);
    pieces.push(emitting(sock));
  }
  const hook = part(new THREE.TorusGeometry(.027,.005,4,10),brass,[.112,.094,0]);
  pieces.push(hook);
  return pieces.map(p=>p.scale(scale,scale,scale).translate(x,y,z));
}

// A strut under an arm, from the post out to the arm's end (the arm along +z).
function strut(top: number, reach: number, flip: number): Part {
  const drop = 0.32, len = Math.hypot(reach, drop), g = box(0.03, 0.03, len);
  g.rotateX(flip * Math.atan2(drop, reach));
  return part(g, IRON_LIGHT, [0, top - drop / 2, flip * reach / 2]);
}

// Curved cast-iron stays under a horizontal arm. The lower stem sweeps up to
// the lamp socket and the returning curl leaves an opening above the stem.
function scrollBracket(reach: number, drop: number): Part[] {
  const stay = new THREE.CubicBezierCurve3(new THREE.Vector3(0, -drop, 0),
    new THREE.Vector3(.18 * reach, -drop, 0), new THREE.Vector3(.74 * reach, -.03, 0), new THREE.Vector3(reach, 0, 0));
  const curl = new THREE.CurvePath<THREE.Vector3>();
  const p = (x: number, y: number) => new THREE.Vector3(x * reach, y * drop, 0);
  curl.add(new THREE.CubicBezierCurve3(stay.getPoint(.74), p(.46, -.19), p(.24, -.06), p(.25, -.36)));
  curl.add(new THREE.CubicBezierCurve3(p(.25, -.36), p(.26, -.57), p(.48, -.51), p(.41, -.32)));
  return [part(new THREE.TubeGeometry(stay, 10, .020, 6, false), IRON),
    part(new THREE.TubeGeometry(curl, 16, .014, 5, false), IRON_LIGHT)];
}

function castColumn(top: number, r: number, bridge = false): Part[] {
  const foot = bridge ? .15 : .22;
  const base = turned([[0, foot], [.06, foot], [.09, foot * .85], [.13, foot * .84],
    [.145, foot * .92], [.17, foot * .92], [.20, foot * .78], [.45, foot * .72],
    [.52, foot * .64], [.55, foot * .71], [.58, foot * .72], [.62, r * 1.45]], 12);
  // Ten concave channels end inside the round collars at either end.
  const shaft = turned([[.60, r * 1.48], [.69, r * 1.31], [.74, r * 1.31],
    [top - .28, r * .82], [top - .21, r * .87]], 40);
  const pos = shaft.getAttribute('position');
  for (let i = 0; i < pos.count; i++) {
    const theta = Math.atan2(pos.getX(i), pos.getZ(i));
    const groove = .89 + .11 * Math.cos(theta * 10);
    pos.setXYZ(i, pos.getX(i) * groove, pos.getY(i), pos.getZ(i) * groove);
  }
  shaft.computeVertexNormals();
  const capital = turned([[top - .26, r * .82], [top - .24, r * 1.22], [top - .22, r * 1.22],
    [top - .19, r * .87], [top - .14, r * .87], [top - .08, r * 1.43],
    [top - .055, r * 1.56], [top - .035, r * 1.56], [top, r * 1.02], [top, 0]], 12);
  return [part(base, IRON), part(shaft, IRON), part(capital, IRON_LIGHT)];
}

// The post of a cast-iron gas lamp up to `top`: plinth, fluted shaft with collars,
// and the acorn knob.
function ironPost(top: number, r = 0.075): Part[] {
  const out: Part[] = [];
  out.push(part(cyl(0.2, 0.24, 0.16, 8), IRON, [0, 0.08, 0]));
  out.push(part(cyl(0.15, 0.2, 0.42, 8), IRON, [0, 0.37, 0]));
  out.push(part(cyl(0.1, 0.13, 0.08, 8), IRON_LIGHT, [0, 0.62, 0]));
  out.push(part(cyl(r * 0.9, r * 1.2, top - 0.6, 12), IRON, [0, (top + 0.6) / 2, 0]));
  out.push(part(cyl(0.1, 0.1, 0.05, 8), IRON_LIGHT, [0, top - 0.55, 0]));
  out.push(part(cyl(0.085, 0.085, 0.04, 8), IRON_LIGHT, [0, top - 0.1, 0]));
  return out;
}

// Two lanterns on arms across the top of an iron post (the arms lie along z, over the
// street's edge). Light at the lanterns' middles.
export function gasPair(detailed = false): Part {
  const top = 3.3, out = detailed ? castColumn(top, .075) : ironPost(top);
  out.push(part(new THREE.CapsuleGeometry(0.05, 0.06, 2, 6), IRON, [0, top + 0.06, 0]));
  out.push(part(ball(0.07), IRON, [0, top + 0.19, 0], [0.85, 1.25, 0.85]));
  out.push(part(box(0.13, 0.18, 0.1), IRON_LIGHT, [0, top - 0.02, 0]));
  out.push(part(box(0.04, 0.05, 1.3), IRON, [0, top + 0.03, 0]));
  for (const f of [-1, 1]) {
    if (detailed) out.push(...scrollBracket(.6, .41).map(g => g.rotateY(-f * Math.PI / 2).translate(0, top + .03, 0)));
    else out.push(strut(top, 0.6, f));
    out.push(...lantern(0, top + 0.05, 0.6 * f, 1.2, detailed));
    out.push(part(cyl(0.02, 0.02, 0.1, 6), IRON, [0, top + 0.02, 0.6 * f]));
  }
  return merge(out);
}

// A single lantern on a shorter iron post, the lantern above the post's head.
export function gasSingle(detailed = false): Part {
  const top = 3.0, out = detailed ? castColumn(top, .065) : ironPost(top, 0.06);
  out.push(part(ball(0.06), IRON_LIGHT, [0, top + 0.02, 0], [1.2, 0.9, 1.2]));
  out.push(part(cyl(0.05, 0.08, 0.09, 8), IRON, [0, top + 0.09, 0]));
  out.push(...lantern(0, top + 0.13, 0, 1.3, detailed));
  return merge(out);
}

// A lantern on a slim iron post standing on a bridge's parapet (its top `lift` m up), as
// on Charles Bridge. Light at the lantern's middle, `lift` + 3.1 m up.
export function parapetLantern(lift: number, detailed = false): Part {
  const top = 2.6, out: Part[] = [];
  if (detailed) out.push(...castColumn(top, .052, true));
  else {
    out.push(part(cyl(0.13, 0.15, 0.12, 8), IRON, [0, 0.06, 0]));
    out.push(part(cyl(0.08, 0.11, 0.5, 8), IRON, [0, 0.37, 0]));
    out.push(part(cyl(0.05, 0.065, top - 0.6, 10), IRON, [0, (top + 0.6) / 2, 0]));
    out.push(part(cyl(0.085, 0.085, 0.04, 8), IRON_LIGHT, [0, top - 0.1, 0]));
  }
  out.push(part(cyl(0.05, 0.08, 0.09, 8), IRON, [0, top + 0.04, 0]));
  out.push(...lantern(0, top + 0.08, 0, 1.4, detailed));
  out.forEach((p) => p.translate(0, lift, 0));
  return merge(out);
}

// A lantern on a scrolled bracket sticking out of a wall (the wall at x = 0), 4.5 m up.
export function wallLantern(detailed = false): Part {
  const out: Part[] = [];
  out.push(part(box(0.05, 0.4, 0.12), IRON, [0.025, 0, 0]));
  out.push(part(box(0.55, 0.035, 0.035), IRON, [0.3, 0.06, 0]));
  if (detailed) {
    out.push(...scrollBracket(.52, .31).map(g => g.translate(.03, .06, 0)));
    out.push(part(box(.045, .54, .09), IRON_LIGHT, [.023, -.04, 0]));
  } else {
    const brace = box(0.4, 0.03, 0.03);
    brace.rotateZ(Math.PI / 4);
    out.push(part(brace, IRON_LIGHT, [0.2, -0.12, 0]));
  }
  out.push(part(cyl(0.02, 0.02, 0.12, 6), IRON, [0.55, 0.12, 0]));
  out.push(...lantern(0.55, 0.18, 0, 1.2, detailed));
  out.forEach((p) => p.translate(0, 4.2, 0));
  return merge(out);
}

// The everyday street lamp: a tapering steel pole, a curved arm and a flat lamp head
// over the road (the head near x = 1.6). `h` is the pole's height.
export function armLamp(h: number): Part {
  const out: Part[] = [];
  out.push(part(cyl(0.075, 0.11, 0.55, 8), STEEL_DARK, [0, 0.275, 0]));
  out.push(part(cyl(0.055, 0.095, h - 0.5, 8), STEEL, [0, 0.5 + (h - 0.5) / 2, 0]));
  // The arm: up and over in three pieces.
  const seg = (ax: number, ay: number, bx: number, by: number) => {
    const len = Math.hypot(bx - ax, by - ay), g = cyl(0.035, 0.04, len, 6);
    g.rotateZ(-Math.atan2(bx - ax, by - ay));
    return part(g, STEEL, [(ax + bx) / 2, (ay + by) / 2, 0]);
  };
  out.push(seg(0, h - 0.15, 0.35, h + 0.2), seg(0.35, h + 0.2, 0.95, h + 0.32), seg(0.95, h + 0.32, 1.45, h + 0.28));
  // The head: a shallow shell (a squashed ball) with its lens beneath, fitted to the arm.
  out.push(part(ball(0.5), HEAD_GREY, [1.65, h + 0.26, 0], [0.7, 0.2, 0.34]));
  out.push(part(cyl(0.3, 0.3, 0.04, 10), LENS, [1.68, h + 0.16, 0], [1, 1, 0.75]));
  return merge(out);
}

// A slim post ending in a round opal globe (what parks and squares have), the globe's
// middle at `h`.
export function globeLamp(h: number): Part {
  const out: Part[] = [];
  out.push(part(cyl(0.11, 0.14, 0.4, 8), STEEL_DARK, [0, 0.2, 0]));
  out.push(part(cyl(0.05, 0.08, h - 0.5, 8), STEEL, [0, 0.4 + (h - 0.5) / 2, 0]));
  out.push(part(cyl(0.11, 0.05, 0.1, 8), STEEL_DARK, [0, h - 0.27, 0]));
  out.push(part(ball(0.27), OPAL, [0, h, 0]));
  out.push(part(cyl(0.12, 0.2, 0.05, 8), STEEL_DARK, [0, h + 0.25, 0]));
  return merge(out);
}

// What hangs from the cables over a side street (its top at `h` + 0.1): a shade over
// a lens.
export function hungLamp(h: number): Part {
  const out: Part[] = [];
  out.push(part(cyl(0.012, 0.012, 0.3, 4), STEEL_DARK, [0, h + 0.2, 0]));
  out.push(part(new THREE.ConeGeometry(0.34, 0.16, 10), HEAD_GREY, [0, h + 0.03, 0]));
  out.push(part(cyl(0.2, 0.2, 0.03, 10), LENS, [0, h - 0.06, 0]));
  return merge(out);
}
