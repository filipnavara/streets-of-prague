import * as THREE from 'three';
import { box, cyl, emitting, merge, part, turned, type Part } from './lampGeometry.ts';

// Close models in metres, with +X pointing over the road. THMP's Prague LED
// standard specifies black-grey (RAL 7021), a separate gear compartment and
// clip access. The mapped points identify the mount, not the make of lamp.
const CASE = '#353a3b', EDGE = '#555c5d', SEAL = '#333b3d';
const ZINC = '#a1aaa9', SLEEVE = '#737d7e', OPAL = '#e6e5d7';

function steelColumn(top: number) {
  const pillar = turned([[.52,.103], [.54,.094], [1.32,.091], [top-.12,.056], [top,.054], [top,0]], 14);
  const out = [part(pillar, ZINC),
    part(turned([[0,.119], [.06,.119], [.09,.108], [.49,.104], [.52,.103]], 14), SLEEVE)];
  // The recessed service door follows the shaft. Its metal ID plate faces
  // the carriageway, at the eye-level height used by Prague's crews.
  const plate = (y: number, height: number, radius: number, arc: number, colour: string) =>
    part(new THREE.CylinderGeometry(radius, radius + .001, height, 8, 1, true,
      (Math.PI - arc) / 2, arc), colour, [0,y,0]);
  out.push(plate(.77,.37,.095,1.27,SEAL), plate(.77,.348,.096,1.16,'#949e9f'));
  out.push(part(box(.009,.015,.022), EDGE, [.098,.903,0]));
  out.push(plate(1.50,.053,.092,1.32,'#c7cdca'));
  for (const z of [-.045,.045]) out.push(part(box(.009,.006,.006), SLEEVE, [.081,1.50,z]));
  return out;
}

// A die-cast shell seen in plan. Stations run from the cable entry at the
// rear towards the nose, giving the equipment bay and optics a single rim.
function shell(stations: [number, number][], height: number, thickness: number, bevel: number, colour: string) {
  const outline = new THREE.Shape();
  outline.moveTo(stations[0][0], -stations[0][1]);
  for (const [x, w] of stations.slice(1)) outline.lineTo(x, -w);
  for (const [x, w] of stations.slice().reverse()) outline.lineTo(x, w);
  outline.closePath();
  const shape = new THREE.ExtrudeGeometry(outline, { depth: thickness, bevelEnabled:true,
    bevelSegments:1, bevelSize:bevel, bevelThickness:bevel, steps:1 });
  return part(shape.rotateX(-Math.PI/2), colour, [0,height,0]);
}

function ledHead(h: number): Part[] {
  const rim: [number,number][] = [[1.20,.045],[1.32,.099],[1.55,.155],[1.90,.173],[2.015,.145],[2.06,.091]];
  const socket = part(cyl(.059,.062,.17,12).rotateZ(-Math.PI/2), CASE, [1.24,h+.238,0]);
  const out = [socket, shell(rim,h+.168,.055,.014,CASE),
    shell([[1.25,.04],[1.34,.075],[1.53,.129],[1.60,.114]],h+.225,.029,.018,EDGE),
    shell([[1.51,.081],[1.60,.134],[1.91,.145],[2.015,.102]],h+.143,.015,.009,SEAL),
    shell([[1.55,.070],[1.61,.111],[1.90,.124],[1.99,.092]],h+.134,.009,.005,'#aab5b4')];
  for (const z of [-.136,.136]) out.push(part(box(.075,.020,.014), '#a4a9a7', [1.50,h+.184,z]));
  // The optical module has individual lenses. Only their
  // faces read the luminous texel, leaving a visible frame between them at dusk.
  for (let i=0; i<5; i++) for (const z of [-.071,0,.071]) {
    const cell = cyl(.024,.022,.010,8);
    out.push(emitting(part(cell, '#e8e4d7', [1.60 + .08*i,h+.124,z], [1.16,1,.89])));
  }
  return out;
}

function sodiumHead(h: number): Part[] {
  const crown = turned([[.169,.151],[.175,.183],[.198,.190],[.264,.177],
    [.303,.132],[.327,.055],[.328,0]], 18);
  const gasket = turned([[.155,.155],[.156,.177],[.166,.186],[.178,.182]], 18);
  // A dropped prismatic bowl on the older sodium lantern. The retaining
  // gasket stays dark even when the bowl catches the lamp's amber light.
  const bowl = turned([[.084,0],[.086,.053],[.103,.105],[.125,.144],[.148,.155],[.158,.155]], 18);
  return [part(cyl(.056,.060,.18,12).rotateZ(-Math.PI/2), SLEEVE, [1.26,h+.23,0]),
    part(crown, '#929c9c', [1.66,h,0], [1.97,1,1]), part(gasket, SEAL, [1.66,h,0], [1.97,1,1]),
    emitting(part(bowl, '#dedbc4', [1.68,h,0], [1.70,1,1]))];
}

export function streetArm(h: number, sodium: boolean): Part {
  const out = steelColumn(h-.24);
  const bend = new THREE.CubicBezierCurve3(new THREE.Vector3(0,h-.27,0),
    new THREE.Vector3(0,h+.25,0), new THREE.Vector3(.55,h+.30,0), new THREE.Vector3(1.27,h+.238,0));
  out.push(part(new THREE.TubeGeometry(bend,12,.042,10,false),ZINC),
    part(cyl(.064,.062,.106,12),SLEEVE,[0,h-.245,0]));
  return merge([...out, ...(sodium ? sodiumHead(h) : ledHead(h))]);
}

export function streetGlobe(h: number): Part {
  const out = steelColumn(h-.34);
  const seat = turned([[-.38,.054],[-.35,.067],[-.33,.071],[-.315,.096],
    [-.274,.109],[-.265,.137],[-.245,.139],[-.218,.133]],16);
  const sphere = new THREE.SphereGeometry(.27, 24, 14, 0, Math.PI*2, .30, 2.34);
  const lid = turned([[.244,.123],[.253,.124],[.267,.087],[.277,.037],[.279,0]],16);
  out.push(part(seat,CASE,[0,h,0]), emitting(part(sphere,OPAL,[0,h,0])),
    part(lid,EDGE,[0,h,0]));
  return merge(out);
}

export function streetPendant(h: number): Part {
  // The clamp grasps the span at h + .1 (gather in lamps.ts). Its compact
  // gear box rests above an enamelled bell, a rolled lip and a glass refractor.
  const hood = turned([[-.068,.235],[-.060,.318],[-.046,.326],[-.032,.316],
    [-.012,.259],[.022,.19],[.048,.116],[.058,.083],[.062,.081]],18);
  const lens = turned([[-.112,0],[-.107,.11],[-.092,.166],[-.072,.207],[-.055,.221]],18);
  const clamp = part(box(.118,.054,.084),EDGE,[0,h+.106,0]);
  const neck = part(turned([[.045,.092],[.054,.093],[.061,.066],[.084,.057],[.098,.041]],12), CASE, [0,h,0]);
  return merge([part(hood,CASE,[0,h,0]), part(turned([[-.070,.223],[-.068,.304],[-.060,.320]],18),'#c3c6b8',[0,h,0]),
    emitting(part(lens,'#dbdecf',[0,h,0])), clamp, neck]);
}
