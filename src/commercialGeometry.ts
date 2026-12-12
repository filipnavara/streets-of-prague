// Mesh assembly shared by the vehicle pool and the standalone commercial exports.
import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';

export type Point3 = [number, number, number];

// A straight length of tubing between two mounting points, in vehicle coordinates.
export function strut(a: Point3, b: Point3, radius: number, sides = 8, open = false) {
  const start = new THREE.Vector3(...a), end = new THREE.Vector3(...b);
  const axis = end.clone().sub(start);
  const g = new THREE.CylinderGeometry(radius, radius, axis.length(), sides, 1, open);
  g.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), axis.normalize()));
  return g.translate(...start.lerp(end, .5).toArray());
}

export function pane(a: Point3, b: Point3, c: Point3, d: Point3) {
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute([...a, ...b, ...c, ...d], 3));
  g.setIndex([0, 1, 2, 0, 2, 3]);
  g.computeVertexNormals();
  g.userData.cabWindow = true;
  return g;
}

// Every vertex of a lamp's part gets its number: headlamp or tail lamp, left (-z) or right.
export function markLamp(g: THREE.BufferGeometry, head: boolean) {
  const pos = g.getAttribute('position'), painted = g.getAttribute('painted');
  for (let i = 0; i < pos.count; i++) painted.setX(i, 2 * ((head ? 1 : 3) + (pos.getZ(i) > 0 ? 1 : 0)));
}

export const HEADLAMP = '#fff6d8', TAIL_LAMP = '#b3161b'; // (a box in one of these is a lamp)
export type VehicleBuilder = ReturnType<typeof boxBuilder>;
export function boxBuilder(paintColour?: string, serviceAtlas?: 'ambulance' | 'fire', indexed = serviceAtlas === 'fire') {
  const parts: THREE.BufferGeometry[] = [], windows: THREE.BufferGeometry[] = [];
  const c = new THREE.Color();
  const add = (g: THREE.BufferGeometry, colour: string, x: number, y: number, z: number) => {
    if (serviceAtlas && !g.userData.printed) {
      // An unprinted part samples the blank margin of the service livery.
      const uv = new Float32Array(g.attributes.position.count * 2);
      for (let i = 0; i < uv.length; i += 2) { uv[i] = 0.99; uv[i + 1] = 0.03; }
      g.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
    } else if (!serviceAtlas) g.deleteAttribute('uv');
    g.translate(x, y, z);
    c.set(colour === paintColour ? '#ffffff' : colour);
    const col = new Float32Array(g.attributes.position.count * 3);
    for (let i = 0; i < col.length; i += 3) col.set([c.r, c.g, c.b], i);
    g.setAttribute('color', new THREE.BufferAttribute(col, 3));
    g.setAttribute('painted', new THREE.BufferAttribute(new Float32Array(g.attributes.position.count).fill(colour === paintColour ? 1 : 0), 1));
    // A door leaf carries its hinge (x, z) and slot (see the door swing in the car shader).
    const hinge = new Float32Array(g.attributes.position.count * 3), hung = g.userData.hinge as [number, number, number] | undefined;
    if (hung) for (let i = 0; i < hinge.length; i += 3) hinge.set(hung, i);
    g.setAttribute('hinge', new THREE.BufferAttribute(hinge, 3));
    if (colour === HEADLAMP || colour === TAIL_LAMP) markLamp(g, colour === HEADLAMP);
    const target = g.userData.cabWindow ? windows : parts;
    if (indexed) {
      // Keep the curved wheel, lens and tube vertices shared between triangles.
      if (!g.index) g.setIndex(Array.from({ length: g.attributes.position.count }, (_, i) => i));
      target.push(g);
    } else target.push(g.index ? g.toNonIndexed() : g);
  };
  const box = (colour: string, x0: number, x1: number, y0: number, y1: number, w: number, z = 0) =>
    add(new THREE.BoxGeometry(x1 - x0, y1 - y0, w), colour, (x0 + x1) / 2, (y0 + y1) / 2, z);
  // A box with its corners rounded off in plan (radius r, or [front, back]) and, with
  // `bevel`, its top edges too: from above that's what keeps a bus or a lorry from
  // reading as a crate.
  const rounded = (colour: string, x0: number, x1: number, y0: number, y1: number, w: number, r: number | [number, number], bevel = 0, z = 0) => {
    const [rf, rb] = (typeof r === 'number' ? [r, r] : r).map((v) => Math.max(v - bevel, 0.005));
    const h = w / 2 - bevel, a = x0 + bevel, b = x1 - bevel, shape = new THREE.Shape();
    shape.moveTo(a + rb, -h);
    shape.lineTo(b - rf, -h);
    shape.absarc(b - rf, -h + rf, rf, -Math.PI / 2, 0, false);
    shape.lineTo(b, h - rf);
    shape.absarc(b - rf, h - rf, rf, 0, Math.PI / 2, false);
    shape.lineTo(a + rb, h);
    shape.absarc(a + rb, h - rb, rb, Math.PI / 2, Math.PI, false);
    shape.lineTo(a, -h + rb);
    shape.absarc(a + rb, -h + rb, rb, Math.PI, Math.PI * 1.5, false);
    const g = new THREE.ExtrudeGeometry(shape, {
      depth: Math.max(y1 - y0 - 2 * bevel, 0.001), curveSegments: 3,
      bevelEnabled: bevel > 0, bevelThickness: bevel, bevelSize: bevel, bevelSegments: 2,
    });
    g.rotateX(-Math.PI / 2); // the shape's plane flat, its height up
    add(g, colour, 0, y0 + bevel, z);
  };
  const panel = (colour: string, outline: [number, number][], width: number, z = 0) => {
    const shape = new THREE.Shape(outline.map(([x, y]) => new THREE.Vector2(x, y)));
    add(new THREE.ExtrudeGeometry(shape, { depth: width, bevelEnabled: false }), colour, 0, 0, z - width / 2);
  };
  const wheel = (x: number, W: number, twin = false) => {
    for (const z of [-1, 1]) {
      const w = new THREE.CylinderGeometry(0.5, 0.5, twin ? 0.6 : 0.34, 14);
      w.rotateX(Math.PI / 2);
      add(w, '#161616', x, 0.5, z * (W / 2 - 0.22));
      const hub = new THREE.CylinderGeometry(0.24, 0.24, 0.02, 10);
      hub.rotateX(Math.PI / 2);
      add(hub, '#70757b', x, 0.5, z * (W / 2 - 0.04));
    }
  };
  // Exposed steel wheel faces. Twin tyres are inset so the outer shoulder
  // and its hub occupy the same track as a single front tyre.
  const roadWheel = (x: number, width: number, twin = false) => {
    wheel(x, twin ? width - 0.24 : width, twin);
    for (const side of [-1, 1]) {
      const face = side * (width / 2 - 0.035);
      const disc = (r: number, depth: number, offset: number, colour: string) =>
        add(new THREE.CylinderGeometry(r, r, depth, 16).rotateX(Math.PI / 2), colour, x, 0.5, face + side * offset);
      disc(0.29, 0.045, 0, '#a4a7a4');
      disc(0.13, 0.052, 0.024, '#63686a');
      for (let i = 0; i < 6; i++) {
        const angle = i * Math.PI / 3;
        add(new THREE.CircleGeometry(0.039, 6).rotateY(side < 0 ? Math.PI : 0), '#42474a',
          x + Math.cos(angle) * 0.206, 0.5 + Math.sin(angle) * 0.206, face + side * 0.025);
      }
    }
  };
  let driverSeat: number[] | undefined;
  const setSeat = (x: number, pelvis: number, z: number, roof: number) => { driverSeat = [x, pelvis, z, roof]; };
  const done = () => {
    if (!windows.length) return mergeGeometries(parts);
    const body = mergeGeometries(parts.concat(windows));
    body.userData.driverSeat = driverSeat;
    const opaqueCount = parts.reduce((sum, g) => sum + (g.index?.count ?? g.attributes.position.count), 0);
    body.addGroup(0, opaqueCount, 0);
    body.addGroup(opaqueCount, (body.index?.count ?? body.attributes.position.count) - opaqueCount, 1);
    return body;
  };
  return { add, box, rounded, panel, wheel, roadWheel, setSeat, done };
}
