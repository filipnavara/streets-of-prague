import * as T from 'three';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import { LAMP_CAST_LAYER } from './figures.ts';
import { rearDoors } from './removalDoors.ts';
import { rentalSign } from './removalSigns.ts';
import { looseFurniture } from './looseFurniture.ts';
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
  rounded(c: number, x: number, y: number, z: number, l: number, h: number, w: number, radius: number) {
    const g = new RoundedBoxGeometry(l,h,w,2,radius);
    // RoundedBoxGeometry expands its triangles, the other parts are indexed.
    g.setIndex(Array.from({ length: g.attributes.position.count }, (_,i) => i));
    this.add(g,c,x,y,z,0);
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

// A soft contact patch stays visible under diffuse light, where the small gaps
// between chair legs are below the resolution of the city shadow map.
function contactShadow() {
  const shape = new T.PlaneGeometry(1,1,10,10).rotateX(-Math.PI/2);
  const pos = shape.attributes.position, colours = [];
  for (let i=0; i<pos.count; i++) {
    const d = 4*(pos.getX(i)**2 + pos.getZ(i)**2);
    colours.push(.022,.012,.008,Math.max(0,1-d)**2);
  }
  shape.setAttribute('color',new T.Float32BufferAttribute(colours,4));
  return new T.Mesh(shape,new T.MeshBasicMaterial({
    vertexColors:true, transparent:true, depthWrite:false, polygonOffset:true, polygonOffsetFactor:-1,
  }));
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
      // Fit the lining inside the stock van's tapered shoulders. Leave
      // the original pillars, lamp clusters and bumper exposed.
      b.box(0x372a22,-1.34,.62,0,2.24,.07,1.66);
      for (let i=0; i<9; i++) b.box(i%2 ? 0x805031 : 0x986946,-1.34,.646,(i-4)*.183,2.24,.028,.18);
      b.box(0x393736,-.22,1.34,0,.06,1.42,1.59);
      b.box(0x454344,-1.31,2.08,0,2.1,.055,1.56);
      b.box(0xffe6ad,-2.14,2.04,0,.16,.03,.55);
      b.box(rubber,-2.47,.62,0,.16,.08,1.65);
      b.box(steel,-2.47,.664,0,.15,.012,1.62);
      for (const side of [-1,1]) {
        b.box(0x94613c,-1.285,1.33,side*.811,2.1,1.36,.028);
        for (const x of [-2.32,-1.75,-1.1,-.38]) b.box(steel,x,1.32,side*.797,.035,1.31,.016);
        for (const y of [.76,1.74,1.93]) b.box(0x423930,-1.285,y,side*.795,2.1,.046,.023);
      }
      b.rounded(0x673821,-.63,1.36,0,.66,1.39,1.51,.026);
      for (const y of [.726,2.02]) {
        b.rounded(0x49261a,-.66,y,0,.74,.1,1.6,.02);
        b.box(0xcb9153,-1.033,y,0,.016,.018,1.55);
      }
      for (const z of [-.375,.375]) {
        b.box(0xae6535,-.98,1.37,z,.048,1.17,.73);
        b.box(0x4e2c1f,-1.007,1.37,z,.015,1.07,.62);
        b.rounded(0xc3854a,-1.02,1.37,z,.036,1.026,.582,.014);
        b.drum(0xffcf6b,-1.07,1.44,z*.23,.041,.09,'x');
      }
      for (const y of [1.01,1.79]) {
        b.box(0x193743,-1.053,y,0,.025,.089,1.72);
        b.box(amber,-1.074,y,.43,.021,.12,.17);
        b.box(steel,-1.09,y,.43,.012,.06,.12);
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
    mesh.layers.enable(LAMP_CAST_LAYER);
    // The distant van has a taller opening and no inner faces on its shell.
    const lining = new Parts();
    lining.box(0x443935,-2.36,2.14,0,.37,.17,1.77);
    for (const side of [-1,1]) {
      lining.box(0x453731,-2.39,1.41,side*.859,.31,1.54,.105);
      lining.box(0x684930,-1.34,2.087,side*.821,2.15,.202,.075);
    }
    const surround = lining.mesh();
    surround.name = 'moving-lining';
    mesh.add(surround);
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
      // Piped cushion, button tufting and brass ferrules.
      chair.rounded(0xf6d69d,0,-.013,0,.507,.035,.507,.016);
      chair.rounded(fabric,0,.015,0,.505,.087,.505,.042);
      for (const x of [-.21,.21]) for (const z of [-.214,.214]) {
        chair.drum(0xd59b48,x,-.446,z,.037,.045);
        chair.drum(0x693623,x*.56,.058,z*.56,.013,.008);
        chair.drum(0xd8a567,x,-.105,z,.039,.022);
      }
      for (const z of [-.105,0,.105]) chair.box(wood,-.21,.23,z,.031,.41,.035);
      chair.rounded(0x69361f,-.21,.425,0,.071,.135,.53,.024);
      for (const x of [-.249,-.171]) {
        chair.rounded(0xe2ae67,x,.424,0,.016,.095,.425,.008);
        chair.rounded(fabric,x + Math.sign(x+.21)*.009,.424,0,.016,.071,.397,.008);
      }
      const seat = chair.mesh();
      seat.layers.enable(LAMP_CAST_LAYER);
      seat.name = 'moving-chair-' + i;
      seat.position.set(chairX,chairY,chairZ(i));
      mesh.add(seat);
    });
  }
  return mesh;
}

export function rentalLivery(body: T.BufferGeometry) {
  const group = rearDoors(body);
  group.add(rentalSign(body));
  for (const side of [-1,1]) {
    const door = group.getObjectByName('moving-door-' + side)!;
    const trim = new Parts(), w = Math.abs(door.position.z);
    const latch = -side*(w-.08);
    trim.rounded(rubber,-.018,1.076,latch,.035,.064,.125,.015);
    trim.rounded(steel,.113,1.235,latch,.028,.14,.037,.012);
    trim.rounded(rubber,.122,1.233,latch+side*.061,.031,.042,.153,.015);
    trim.rounded(0xc33825,.093,.764,-side*w*.5,.014,.042,.185,.006);
    for (const y of [.79,1.61]) {
      const axle = door.userData.axis as T.Vector3;
      trim.drum(0x343338,axle.x*y,y,axle.z*y,.03,.095);
      trim.drum(steel,axle.x*y,y,axle.z*y,.032,.025);
    }
    const hardware = trim.mesh();
    hardware.layers.enable(LAMP_CAST_LAYER);
    door.add(hardware);
  }
  return group;
}

export function openRearDoors(mesh: T.Object3D, amount: number) {
  const turn = amount*amount*(3-2*amount) * 1.99;
  for (const side of [-1,1]) {
    const door = mesh.getObjectByName('moving-door-' + side)!;
    door.visible = amount > 0;
    door.quaternion.setFromAxisAngle(door.userData.axis,side*turn);
    mesh.getObjectByName('moving-logo-' + side)!.quaternion.copy(door.quaternion);
  }
}

// Follow the exact pitched, banked and suspended matrix of the rendered car.
// The chairs can leave the cargo bay and become independent world objects.
export class MissionRack {
  private chairs: T.Mesh<T.BufferGeometry,T.MeshLambertMaterial>[] = [];
  private livery?: T.Group;
  private body?: T.BufferGeometry;
  private shadows: ReturnType<typeof contactShadow>[] = [];
  private seat = new T.Vector3();
  private rotation = new T.Quaternion();
  private car?: Car;
  private id?: string;
  private mesh?: T.Mesh<T.BufferGeometry, T.MeshLambertMaterial> | null;
  constructor(private scene: T.Scene) {}
  private hand = new T.Vector3();
  private held?: T.Object3D;
  private lift = 0;
  private gripAt = (hand: T.Vector3) => {
    // At street level the avatar gives us the animated hand after its pose is sampled.
    // Replace the overhead hand estimate, preserving the pickup interpolation.
    this.held!.position.addScaledVector(hand, this.lift).addScaledVector(this.hand, -this.lift);
  };
  get grip() { return this.held ? this.gripAt : undefined; }
  update(run: Run | null, pool: CarPool, walker: {x:number; y:number; h:number; gz?:number; z:number; perch:number}) {
    this.held = undefined;
    const car = run?.mark ?? undefined;
    if (car !== this.car || run?.def.id !== this.id) {
      if (this.mesh) {
        for (const chair of this.chairs) {
          chair.removeFromParent();
          chair.geometry.dispose();
          chair.material.dispose();
        }
        this.chairs = [];
        for (const shadow of this.shadows) {
          shadow.removeFromParent();
          shadow.geometry.dispose();
          shadow.material.dispose();
        }
        this.shadows = [];
        this.livery = undefined;
        this.body = undefined;
        this.mesh.traverse(o => {
          if (o !== this.mesh && o instanceof T.Mesh) {
            o.geometry.dispose();
            o.material.dispose();
          }
        });
        this.scene.remove(this.mesh);
        this.mesh.material.dispose();
        this.mesh.geometry.dispose();
      }
      this.car = car;
      this.id = run?.def.id;
      this.mesh = car && this.id ? fittings(this.id) : null;
      if (this.mesh) {
        if (this.id === 'moving-day') {
          this.chairs = this.mesh.children.filter(o => o.name.startsWith('moving-chair-')) as typeof this.chairs;
          this.chairs.forEach(chair => { chair.visible = false; });
          this.shadows = this.chairs.map(() => {
            const shadow = contactShadow();
            shadow.visible = false;
            return shadow;
          });
          this.mesh.add(...this.shadows);
        }
        this.mesh.matrixAutoUpdate = false;
        this.mesh.name = 'mission-rack';
        this.scene.add(this.mesh);
      }
    }
    const mesh = this.mesh;
    if (!mesh || !car) return;
    mesh.visible = !car.burnt && !!pool.matrixOf(car, mesh.matrix);
    if (mesh.visible) {
      const a = mesh.matrix.elements, h = this.id === 'moving-day' ? 0 : car.spec.H;
      a[12] += a[4] * h; a[13] += a[5] * h; a[14] += a[6] * h;
      mesh.matrixWorldNeedsUpdate = true;
    }
    if (this.id === 'moving-day') {
      const body = pool.bodyOf(car);
      if (body && this.body?.attributes.position !== body.attributes.position) {
        this.livery?.removeFromParent();
        this.livery?.traverse(o => {
          if (o instanceof T.Mesh) { o.material.dispose(); o.geometry.dispose(); }
        });
        this.body = body;
        this.livery = rentalLivery(body);
        mesh.add(this.livery);
      }
      const open = !!run?.moving?.doors;
      mesh.material.visible = open;
      const detailed = !!body?.userData.lacquer;
      mesh.getObjectByName('moving-lining')!.visible = open && !detailed;
      if (this.livery) openRearDoors(this.livery,run?.moving?.doors ?? 0);
    }
    const load = run?.moving;
    if (!load) return;
    this.chairs.forEach((chair, i) => {
      chair.visible = i >= load.lost && load.doors > 0;
      const shadow = this.shadows[i];
      shadow.visible = chair.visible;
      // A long frame can skip straight from loading to fully shut. Still
      // return the chair to its slot even when it is hidden behind the doors.
      if (i < load.lost) return;
      const active = i === load.lost;
      if (active && load.body) {
        if (chair.parent !== this.scene) this.scene.add(chair);
        chair.position.copy(load.body.p);
        chair.quaternion.copy(load.body.q);
        if (shadow.parent !== this.scene) this.scene.add(shadow);
        const {p,level} = load.body;
        const ground = looseFurniture.world?.ground(p.x,-p.z,level) ?? p.y-.3;
        shadow.position.set(p.x,ground+.052,p.z);
        shadow.scale.set(1.85,1,1.57);
        shadow.material.opacity = .85 * (1-load.lift) / Math.max(1,p.y-ground+.6);
        if (!load.held) return;
        const c = Math.cos(walker.h), s = Math.sin(walker.h);
        this.hand.set(walker.x + .42*c - .05*s, (walker.gz ?? 0) + walker.z + walker.perch + 1.29,
          -walker.y - .42*s - .05*c);
        const t = load.lift;
        this.lift = t*t*(3-2*t);
        this.seat.copy(this.hand);
        this.seat.x += .21*c;
        this.seat.z -= .21*s;
        this.seat.y -= .425;
        chair.position.lerp(this.seat,this.lift);
        this.rotation.setFromAxisAngle(T.Object3D.DEFAULT_UP,walker.h);
        chair.quaternion.slerp(this.rotation,this.lift);
        this.held = chair;
        shadow.position.x = chair.position.x;
        shadow.position.z = chair.position.z;
        shadow.position.y += ((walker.gz ?? ground)-ground)*this.lift;
        shadow.material.opacity += .41*this.lift*(1-load.reload);
        if (load.reload) {
          // Lift the feet over the sill, then slide the chair into the empty space.
          const f = load.reload, reach = Math.min(1,Math.max(0,(f-.38)/.62));
          this.seat.set(chairX,chairY,chairZ(i)).applyMatrix4(mesh.matrix);
          const up = Math.min(1,f/.68);
          chair.position.x += (this.seat.x-chair.position.x)*reach;
          chair.position.z += (this.seat.z-chair.position.z)*reach;
          chair.position.y += (this.seat.y-chair.position.y)*up + .17*Math.sin(Math.PI*f);
          this.lift = 1-up;
          chair.quaternion.slerp(this.rotation.setFromRotationMatrix(mesh.matrix),up);
        }
      } else {
        if (chair.parent !== mesh) mesh.add(chair);
        const slip = active ? load.slide * load.slide : 0;
        chair.position.set(chairX - slideLength * slip, chairY + .025*Math.abs(load.sway), chairZ(i) + .065*load.sway);
        chair.rotation.set(-load.sway*.12,0,0);
        if (shadow.parent !== mesh) mesh.add(shadow);
        shadow.position.set(chair.position.x,.664,chair.position.z);
        shadow.scale.set(.99,1,.75);
        shadow.material.opacity = .78 * Math.max(0,1-slip*3);
      }
    });
  }
}
