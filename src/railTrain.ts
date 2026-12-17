import { HEAD } from './map/railway.ts';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import * as THREE from 'three';
import type { Track } from './underground.ts';

// The train you ride on the inner ring (see metro.ts), out in the open: a three-car
// double-deck unit (about 79 m, like PID's CityElefants) in white with a blue band and
// a grey roof, seen from the ride's camera high above. Boxes, as the metro's cars are:
// the detail for eye height comes with trains running in the streets' view.

export const RAIL_CAR = 26.4, RAIL_CARS = 3; // m each, and how many
const BOGIE = 9.5; // m from a car's middle to each bogie, where its height is taken

const box = (l: number, h: number, w: number, y: number, x = 0) => new THREE.BoxGeometry(l, h, w).translate(x, y, 0);
type Paint = 'body' | 'band' | 'glass' | 'roof' | 'kit';
// One car along x (its front towards +x), its floor at y = 0 (the rail head), and what
// each part is painted: from above, a grey roof with the air conditioning on it (and
// the pantograph on the middle car), white edges, and the cabs' dark windscreens at
// the train's two ends.
function carParts(cab: -1 | 0 | 1, pantograph: boolean): [THREE.BufferGeometry, Paint][] {
  const parts: [THREE.BufferGeometry, Paint][] = [
    [box(RAIL_CAR - 0.8, 4.1, 2.82, 2.45), 'body'],
    [box(RAIL_CAR - 0.76, 0.5, 2.86, 0.95), 'band'],
    [box(RAIL_CAR - 4.4, 0.7, 2.86, 1.85), 'glass'], // the lower deck's windows
    [box(RAIL_CAR - 4.4, 0.7, 2.86, 3.35), 'glass'], // and the upper deck's
    [box(RAIL_CAR - 1.6, 0.2, 2.6, 4.58), 'roof'],
    [box(3.2, 0.45, 1.7, 4.85, RAIL_CAR / 4), 'kit'], // air conditioning
    [box(3.2, 0.45, 1.7, 4.85, -RAIL_CAR / 4), 'kit'],
  ];
  const runningGear: THREE.BufferGeometry[] = [];
  for (const x of [-BOGIE, BOGIE]) {
    runningGear.push(box(3.3, .32, 1.35, .39, x));
    for (const axle of [x-1.25, x+1.25]) for (const side of [-1,1]) {
      runningGear.push(new THREE.CylinderGeometry(.42,.42,.14,16).rotateX(Math.PI/2).translate(axle,.42,side*.755));
    }
  }
  parts.push([mergeGeometries(runningGear)!, 'glass']);
  if (pantograph) parts.push([box(2.6, 0.35, 1.5, 4.85), 'glass']);
  if (cab) {
    const end = cab * (RAIL_CAR / 2 - 0.55);
    parts.push([box(0.5, 1.5, 2.6, 3.4, end), 'glass']); // the windscreen, wrapping onto the roof's end
    parts.push([box(1.6, 0.22, 2.4, 4.6, cab * (RAIL_CAR / 2 - 1.3)), 'glass']);
  }
  return parts;
}
export const RAIL_COLOURS = { body: '#e9ecee', band: '#1f4f9c', glass: '#22282e', roof: '#7b8186', kit: '#a9aeb2' } as const;

// Where each car is and how it sits: its middle, heading and pitch, and whether it's
// in the open (else in a tunnel, for underground.ts to draw).
export interface CarPose { x: number; y: number; z: number; ang: number; pitch: number; open: boolean }

// The cars of a train with its middle `d` m along the track, going `dir` (+1 or -1);
// `height(x, y, k, d)`: the rail's height there, `d` m along, for bogie k (each keeps
// track of the bridge it's on); `open(d)`: whether that point is out of any tunnel.
export function railPoses(track: Track, d: number, dir: number, height: (x: number, y: number, k: number, d: number) => number, open: (d: number) => boolean): CarPose[] {
  const out: CarPose[] = [];
  for (let i = 0; i < RAIL_CARS; i++) {
    const mid = d + dir * RAIL_CAR * ((RAIL_CARS - 1) / 2 - i);
    const f = track.point(mid + dir * BOGIE), b = track.point(mid - dir * BOGIE), c = track.point(mid);
    const hf = height(f.x, f.y, 2 * i, mid + dir * BOGIE), hb = height(b.x, b.y, 2 * i + 1, mid - dir * BOGIE);
    out.push({ x: c.x, y: c.y, z: (hf + hb) / 2, ang: Math.atan2(f.y - b.y, f.x - b.x), pitch: Math.atan2(hf - hb, 2 * BOGIE), open: open(mid) });
  }
  return out;
}

// Car i of the train (0 at the front, which has a cab, and so has the last one).
export function railCar(material: (part: keyof typeof RAIL_COLOURS) => THREE.Material, order = 0, i = 1) {
  const car = new THREE.Group();
  for (const [g, part] of carParts(i === 0 ? 1 : i === RAIL_CARS - 1 ? -1 : 0, i === (RAIL_CARS - 1) / 2)) {
    const o = new THREE.Mesh(g, material(part));
    o.castShadow = o.receiveShadow = true;
    o.renderOrder = order;
    car.add(o);
  }
  return car;
}

export function poseCar(car: THREE.Object3D, p: CarPose, visible: boolean) {
  car.visible = visible;
  if (!visible) return;
  car.position.set(p.x, p.z + HEAD, -p.y);
  car.rotation.set(0, p.ang, p.pitch, 'YZX');
}

const plain = Object.fromEntries(Object.entries(RAIL_COLOURS).map(([k, c]) => [k, new THREE.MeshLambertMaterial({ color: c })])) as Record<keyof typeof RAIL_COLOURS, THREE.MeshLambertMaterial>;

export class SurfaceTrain {
  scene: THREE.Scene;
  group = new THREE.Group();
  cars = Array.from({ length: RAIL_CARS }, (_, i) => railCar((part) => plain[part], 0, i));

  constructor(scene: THREE.Scene) {
    this.scene = scene;
    this.group.add(...this.cars);
  }

  // The cars that are in the open (and whose track's height is known: not NaN); null
  // hides the train.
  place(poses: CarPose[] | null) {
    if (!poses) { this.scene.remove(this.group); return; }
    if (!this.group.parent) this.scene.add(this.group);
    poses.forEach((p, i) => poseCar(this.cars[i], p, p.open && !Number.isNaN(p.z)));
  }
}

// A train's front, `s` px across with its middle at (x, y), in `colour` with its
// windows and lamps in `back` (the sign's colour behind): the pictogram on a railway
// station's sign.
export function trainPictogram(g: CanvasRenderingContext2D, x: number, y: number, s: number, colour: string, back: string) {
  g.save();
  g.translate(x - s / 2, y - s / 2);
  g.scale(s / 64, s / 64);
  g.fillStyle = colour;
  g.beginPath();
  g.roundRect(14, 6, 36, 42, 9);
  g.fill();
  g.lineWidth = 5;
  g.strokeStyle = colour;
  g.beginPath();
  g.moveTo(22, 50); g.lineTo(14, 60);
  g.moveTo(42, 50); g.lineTo(50, 60);
  g.stroke();
  g.fillStyle = back;
  g.fillRect(19, 13, 26, 13);
  g.beginPath();
  g.arc(23, 38, 3.6, 0, Math.PI * 2);
  g.arc(41, 38, 3.6, 0, Math.PI * 2);
  g.fill();
  g.restore();
}
