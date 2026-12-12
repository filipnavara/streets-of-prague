import * as THREE from 'three';
import { pane, strut, type Point3 } from './commercialGeometry.ts';

interface Builder {
  setSeat(x: number, pelvis: number, z: number, roof: number): void;
  add(g: THREE.BufferGeometry, colour: string, x: number, y: number, z: number): void;
  box(colour: string, x0: number, x1: number, y0: number, y1: number, width: number, z?: number): void;
}
const rubber = '#303232', upholstery = '#545962', glass = '#25343e', metal = '#929799';

export function drivingPosition({ add, box, setSeat }: Builder, x: number, y: number, z: number, front: number, roof: number) {
  setSeat(x, y + .10, z, roof);
  box('#343738', x - .25, x + .22, y - .23, y, .42, z);
  box(upholstery, x - .26, x + .22, y, y + .10, .47, z);
  add(new THREE.BoxGeometry(.11, .53, .46).rotateZ(.12), upholstery, x - .24, y + .30, z);
  box(upholstery, x - .32, x - .19, y + .54, y + .70, .29, z);
  const hub: Point3 = [x + .4, y + .37, z];
  add(strut([x + .62, y + .14, z], hub, .045), rubber, 0, 0, 0);
  const wheel = new THREE.TorusGeometry(.18, .018, 7, 28).rotateY(Math.PI / 2).rotateZ(-.60);
  add(wheel, rubber, ...hub);
  for (const side of [-1, 1]) add(strut(hub, [hub[0], hub[1], z + side * .17], .014), rubber, 0, 0, 0);
  box(rubber, x + .56, front, y + .14, y + .27, .77, z);
  add(new THREE.BoxGeometry(.075, .16, .39).rotateZ(-.27), '#464a4b', x + .57, y + .31, z);
  for (const side of [-1, 1]) {
    add(new THREE.CircleGeometry(.054, 16).rotateY(-Math.PI / 2), '#1a2023', x + .51, y + .31, z + side * .083);
  }
}

// The cargo bodies, mirrors, lamps and cab pillars come from the ordinary lorry.
// Fit four individual panes between them so the view through the cab has depth.
export function commercialCab(builder: Builder, back: number, nose: number, width: number,
  sill: number, top: number, rake: number) {
  const { add, box } = builder, z = width / 2, front = nose - rake;
  add(pane([nose, sill, -z], [front, top, -z], [front, top, z], [nose, sill, z]), glass, 0, 0, 0);
  for (const side of [-1, 1]) {
    const edge = side * z;
    add(pane([back, sill, edge], [nose, sill, edge], [front, top, edge], [back, top, edge]), glass, 0, 0, 0);
    box('#4a5053', back + .08, nose - .12, sill, sill + .055, .10, edge - side * .04);
    add(strut([nose + .012, sill + .02, side * .79], [nose - .07, sill + .26, side * .27], .014), rubber, 0, 0, 0);
    add(strut([nose - .07, sill + .26, side * .27], [nose - .13, sill + .46, side * .70], .018), rubber, 0, 0, 0);
    if (side > 0) {
      box(upholstery, nose - 1.31, nose - .86, sill, sill + .11, .48, .55);
      box(upholstery, nose - 1.31, nose - 1.19, sill + .07, sill + .61, .46, .55);
    }
  }
  box('#515252', back, back + .08, sill, top, width);
  drivingPosition(builder, nose - 1.03, sill + .035, -width * .25, nose - .06, top);
}
