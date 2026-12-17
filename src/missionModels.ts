import * as T from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import type { Car, CarPool } from './car.ts';
import { chairX, chairY, chairZ, slideLength, upholstery } from './movingDay.ts';
import type { Run } from './missions.ts';

const steel = 0xb9c4c6, rubber = 0x191c25, amber = 0xffae33, wood = 0x945232, red = 0xcb3330;
export class Parts {
  private parts: T.BufferGeometry[] = [];
  private add(g: T.BufferGeometry, color: number, x: number, y: number, z: number, roll: number) {
    const c = new T.Color(color);
    const rgb = new Float32Array(g.attributes.position.count * 3);
    for (let i = 0; i < rgb.length; i += 3) c.toArray(rgb, i);
    g.setAttribute('color', new T.BufferAttribute(rgb, 3));
    this.parts.push(g.rotateZ(roll).translate(x, y, z));
  }
  box(c: number, x: number, y: number, z: number, l: number, h: number, w: number, roll = 0) {
    this.add(new T.BoxGeometry(l, h, w), c, x, y, z, roll);
  }
  drum(c: number, x: number, y: number, z: number, r: number, h: number, axis = 'y', top = r) {
    const g = new T.CylinderGeometry(top, r, h, 16);
    if (axis === 'z') g.rotateX(Math.PI / 2);
    this.add(g, c, x, y, z, axis === 'x' ? Math.PI / 2 : 0);
  }
  mesh() {
    const mesh = new T.Mesh(mergeGeometries(this.parts), new T.MeshLambertMaterial({ vertexColors: true }));
    mesh.castShadow = mesh.receiveShadow = true;
    return mesh;
  }
}

export function fittings(id: string) {
  const b = new Parts();
  function rack(span: number) {
    for (const x of [-span, span]) {
      b.box(steel, x, .09, 0, .07, .06, 1.56);
      for (const z of [-.61, .61]) b.box(rubber, x, 0, z, .13, .16, .1);
    }
  }
  switch (id) {
    case 'moving-day':
      // Steel bars and a plywood deck. Only the wardrobe is strapped.
      rack(1);
      for (const z of [-.65,.65]) b.box(steel,-.54,.06,z,3.32,.08,.08);
      b.box(0x86563d,-.52,.11,0,3.28,.05,1.81);
      b.box(wood,-.04,.45,0,2.1,.64,1.29);
      for (const z of [-.32,.32]) {
        b.box(0xb87240,-.04,.78,z,2.04,.05,.62);
        b.box(0xd69660,-.04,.81,z,1.88,.024,.48);
        b.box(0x633521,-.04,.825,z,1.74,.01,.37);
        b.box(0xb87240,-.04,.833,z,1.70,.015,.33);
        b.drum(0xffcf6b,.34,.86,z*.25,.035,.075);
      }
      for (const x of [-.78,.65]) {
        b.box(0x133743,x,.85,0,.107,.03,1.35);
        for (const z of [-.66,.66]) b.box(0x133743,x,.49,z,.107,.74,.03);
        b.box(amber,x,.876,.47,.13,.035,.17);
        b.box(steel,x,.9,.47,.074,.022,.11);
      }
      break;
    case 'just-one-beer': case 'keg-almighty':
      rack(.68);
      for (const z of [-.53, 0, .53]) for (const x of [-.54, 0, .54]) {
        b.drum(steel, x, .42, z, .23, .6);
        for (const y of [.19, .62]) b.drum(0x405266, x, y, z, .243, .047);
        b.drum(0x265445, x, .73, z, .18, .025);
        b.drum(steel, x, .755, z, .055, .045);
      }
      for (const x of [-.87,.87]) b.box(wood,x,.27,0,.055,.32,1.58);
      for (const z of [-.8,.8]) b.box(wood,0,.27,z,1.8,.32,.055);
      break;
    case 'quiet-on-set':
      rack(.35);
      b.drum(rubber, 0, .19, 0, .25, .16);
      b.box(steel, 0, .35, 0, .1, .28, .12);
      b.box(rubber, -.06, .55, 0, .59, .32, .32);
      for (const x of [-.23, .1]) b.drum(0x343b46, x, .78, 0, .16, .18, 'z');
      b.drum(rubber, .35, .55, 0, .19, .29, 'x', .11);
      b.drum(0x498caa, .5, .55, 0, .145, .015, 'x');
      b.drum(red, -.05, .6, .17, .04, .03,'z');
      break;
    case 'first-snow':
      rack(.55);
      for (const z of [-.33,-.12,.12,.33]) {
        b.box(z < 0 ? red : amber, -.14,.15,z,2,.055,.14);
        b.box(z < 0 ? red : amber, .98,.21,z,.29,.055,.14,.45);
        for (const x of [-.28,.12]) b.box(rubber,x,.218,z,.11,.08,.105);
      }
      break;
    case 'italian-job': case 'night-race':
      rack(.29);
      for (const z of [-.57,-.19,.19,.57]) {
        b.drum(rubber,.27,.25,z,.15,.19,'x');
        b.drum(0xffdf8b,.373,.25,z,.125,.02,'x');
      }
      break;
    case 'presidential-treatment':
      for (const z of [-.55,.55]) {
        b.drum(steel,0,.24,z,.016,.59);
        b.box(0xffffff,-.16,.45,z,.32,.1,.02);
        b.box(red,-.16,.35,z,.32,.1,.02);
        b.box(0x214179,-.05,.4,z,.1,.19,.026);
      }
      break;
    case 'airport-wars': case 'welcome-to-prague':
      for (const z of [-.53,.53]) {
        b.box(rubber,-.12,.015,z,1.18,.09,.41);
        b.box(z < 0 ? 0x326980 : 0xa9452b,-.12,.21,z,1.1,.33,.41);
        for (const x of [-.46,.22]) b.box(amber,x,.21,z,.049,.35,.425);
      }
      break;
    case 'pub-robbery': case 'contraband':
      rack(.48);
      for (const z of [-.34,.34]) {
        b.box(0x244450,0,.34,z,1.26,.44,.6);
        for (const x of [-.38,.38]) b.box(steel,x,.34,z,.06,.47,.63);
        b.box(id === 'contraband' ? amber : red,0,.57,z,.36,.025,.36);
      }
      break;
    default: return null;
  }
  const mesh = b.mesh();
  if (id === 'moving-day') {
    upholstery.forEach((fabric, i) => {
      const chair = new Parts();
      for (const z of [-.214,.214]) {
        // Rear legs continue up into the slatted dining chair.
        chair.box(wood,-.21,0,z,.05,.95,.05);
        chair.box(wood,.21,-.255,z,.05,.44,.05);
        chair.box(wood,0,-.31,z,.43,.032,.032);
        chair.box(wood,0,-.075,z,.47,.085,.045);
      }
      chair.box(wood,0,-.064,0,.5,.055,.5);
      chair.box(fabric,0,0,0,.5,.09,.5);
      for (const z of [-.105,0,.105]) chair.box(wood,-.21,.23,z,.031,.41,.035);
      chair.box(0xad6c3e,-.21,.425,0,.057,.12,.52);
      chair.box(fabric,-.175,.424,0,.021,.075,.38);
      const seat = chair.mesh();
      seat.name = 'moving-chair-' + i;
      seat.position.set(chairX,chairY,chairZ(i));
      mesh.add(seat);
    });
  }
  return mesh;
}

// Follow the exact pitched, banked and suspended matrix of the rendered car.
// The chairs can leave the rack and become independent world objects.
export class MissionRack {
  private chairs: T.Mesh<T.BufferGeometry,T.MeshLambertMaterial>[] = [];
  private seat = new T.Vector3();
  private rotation = new T.Quaternion();
  private car?: Car;
  private id?: string;
  private mesh?: T.Mesh<T.BufferGeometry, T.MeshLambertMaterial> | null;
  constructor(private scene: T.Scene) {}
  update(run: Run | null, pool: CarPool) {
    const car = run?.mark ?? undefined;
    if (car !== this.car || run?.def.id !== this.id) {
      if (this.mesh) {
        for (const chair of this.chairs) {
          chair.removeFromParent();
          chair.geometry.dispose();
          chair.material.dispose();
        }
        this.chairs = [];
        this.scene.remove(this.mesh);
        this.mesh.material.dispose();
        this.mesh.geometry.dispose();
      }
      this.car = car;
      this.id = run?.def.id;
      this.mesh = car && this.id ? fittings(this.id) : null;
      if (this.mesh) {
        if (this.id === 'moving-day') this.chairs = [...this.mesh.children] as typeof this.chairs;
        this.mesh.matrixAutoUpdate = false;
        this.mesh.name = 'mission-rack';
        this.scene.add(this.mesh);
      }
    }
    const mesh = this.mesh;
    if (!mesh || !car) return;
    mesh.visible = !car.burnt && !!pool.matrixOf(car, mesh.matrix);
    if (mesh.visible) {
      const a = mesh.matrix.elements, h = car.spec.H;
      a[12] += a[4] * h; a[13] += a[5] * h; a[14] += a[6] * h;
      mesh.matrixWorldNeedsUpdate = true;
    }
    const load = run?.moving;
    if (!load) return;
    this.chairs.forEach((chair, i) => {
      chair.visible = i >= load.lost;
      if (!chair.visible) return;
      const active = i === load.lost;
      if (active && load.body) {
        if (chair.parent !== this.scene) this.scene.add(chair);
        const t = load.reload, lift = t*t*(3-2*t);
        chair.position.copy(load.body.p);
        chair.quaternion.copy(load.body.q);
        if (t) {
          this.seat.set(chairX,chairY,chairZ(i)).applyMatrix4(mesh.matrix);
          chair.position.lerp(this.seat, lift);
          chair.position.y += 1.65 * Math.sin(Math.PI * lift);
          chair.quaternion.slerp(this.rotation.setFromRotationMatrix(mesh.matrix),lift);
        }
      } else {
        if (chair.parent !== mesh) mesh.add(chair);
        const slip = active ? load.slide * load.slide : 0;
        chair.position.set(chairX - slideLength * slip, chairY + .025*Math.abs(load.sway), chairZ(i) + .065*load.sway);
        chair.rotation.set(-load.sway*.12,0,0);
      }
    });
  }
}
