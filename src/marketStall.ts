import * as THREE from 'three';
import { box, finish, join, rod } from './furnitureParts.ts';
import type { Point } from './furnitureParts.ts';

// One material for the canvas, timber, goods and lettering. The small cards
// hang from the front of the counter, where a shopper can read them.
const BOARDS = ['ZELENINA', 'CHLÉB A PEČIVO', 'ŘEZANÉ KVĚTINY', 'OVOCE ZE SADU'];
function stallCards() {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 512;
  const ctx = canvas.getContext('2d')!;
  ctx.fillStyle = 'white'; ctx.fillRect(0, 0, 512, 512);
  BOARDS.forEach((title,i) => {
    const y = 8+i*102;
    ctx.fillStyle = '#79583e'; ctx.fillRect(4,y,398,80);
    ctx.fillStyle = '#2c3733'; ctx.fillRect(10,y+6,386,68);
    ctx.font = 'bold 34px Georgia, serif'; ctx.textAlign = 'center';
    ctx.fillStyle = '#f2e9ca'; ctx.fillText(title,203,y+52,362);
  });
  const map = new THREE.CanvasTexture(canvas);
  map.colorSpace = THREE.SRGBColorSpace;
  return map;
}

const tents = [
  ['#687a4e', '#e3d6af'], ['#b2a288','#e9dec6'], ['#a16054','#edd7b8'], ['#60798a','#60798a'],
];
const wood = '#997449', steel = '#8b9090';
function ellipsoid(x: number, y: number, z: number, rx: number, ry: number, rz: number, color: string, lean = 0) {
  return finish(new THREE.IcosahedronGeometry(1,0).scale(rx,ry,rz).rotateZ(lean).translate(x,y,z),color);
}

function stall(kind: number, street: boolean) {
  const parts: THREE.BufferGeometry[] = [];
  const plank = (...args: Parameters<typeof box>) => parts.push(box(...args));
  const beam = (...args: Parameters<typeof rod>) => parts.push(rod(...args));
  const fruit = (...args: Parameters<typeof ellipsoid>) => parts.push(ellipsoid(...args));
  // Shallow ridge canopy, made from alternating widths of sewn canvas. Canvas
  // with a plain roof has a matching solid valance. Each model has its own pitch.
  const peak = [2.91,2.77,3.04,2.85][kind], eave = 2.26, depth = 1.16;
  const strip = (a: Point, b: Point, c: Point, d: Point, color: string) => {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position',new THREE.Float32BufferAttribute([...a,...b,...c,...a,...c,...d],3));
    g.setAttribute('uv',new THREE.Float32BufferAttribute(new Float32Array(12),2));
    g.computeVertexNormals(); parts.push(finish(g,color));
  };
  for (let i=0; i<10; i++) {
    const x = -1.6+i*.32, xx = x+.32, cloth = tents[kind][i%2];
    for (const sign of [-1,1]) {
      const z = sign*depth;
      const roof: [Point, Point, Point, Point] = [[x,peak,0],[x,eave,z],[xx,eave,z],[xx,peak,0]];
      if (sign < 0) roof.reverse();
      strip(...roof,cloth);
      strip([x,eave,z],[x,eave-.15,z],[xx,eave-.15,z],[xx,eave,z],cloth);
    }
  }
  for (const x of [-1.41,1.41]) {
    for (const z of [-.91,.91]) {
      plank(.052, eave, .052, x, eave/2, z, steel);
      if (street) beam([x,eave-.34,z],[x,eave,z*.67],.018,4,steel);
    }
    if (street) {
      beam([x,eave,-.91],[x,peak,0],.035,4,steel);
      beam([x,peak,0],[x,eave,.91],.035,4,steel);
    }
  }
  // The roof, poles, counter top and linen keep their outline in both views.
  const cloth = ['#566d47','#ccbd99','#857154','#536c77'][kind];
  plank(2.78,.09,.73,0,.81,.625,wood);
  plank(2.74,.44,.03,0,.585,.986,cloth);
  if (!street) return join(parts);

  plank(2.84,.045,.045,0,peak-.035,0,steel);
  for (const x of [-1.16,1.16]) for (const z of [.35,.88])
    beam([x*1.04,0,z],[x*.98,.82,z],.04,4,wood);
  const card = new THREE.PlaneGeometry(1.05,.22);
  parts.push(finish(card.translate(0,.64,1.007),'#ffffff',[4,8+kind*102,402,88+kind*102]));

  for (let k=0; k<3; k++) {
    const x = -.89+k*.89;
    if (kind === 2) {
      // Galvanised buckets with stems rising above the display at unequal heights.
      beam([x,.86,.61],[x,1.15,.61],.12,8,'#718587',.18);
      beam([x,1.13,.61],[x,1.16,.61],.188,8,'#bac3b4');
      const bloom = ['#c7666a','#e4c15b','#b88fa5'][k];
      for (let j=0; j<8; j++) {
        const a = j*2.4, r = j ? .17 : .01, h = 1.42+.12*Math.cos(j*2.9+k);
        const bx = x+Math.sin(a)*r, bz = .61+Math.cos(a)*r;
        beam([x+.035*Math.sin(a),1.11,.61+.035*Math.cos(a)],[bx,h,bz],.012,4,'#496642');
        fruit(bx-.025,h-.12,bz,.035,.074,.026,'#637e4c',.55);
        fruit(bx,h,bz,.066,.055,.063,bloom);
        fruit(bx,h+.036,bz,.028,.021,.027,'#dfba65');
      }
    } else {
      // Low slatted boxes with open tops, thin rims and dark gaps between the boards.
      plank(.78,.045,.55,x,.89,.62,wood);
      for (const z of [.345,.895]) for (const h of [.932,1.006])
        plank(.79,.055,.026,x,h,z,'#b59262');
      for (const side of [-.38,.38]) plank(.035,.15,.55,x+side,.96,.62,wood);
      if (kind === 1) {
        for (let j=0; j<4; j++) {
          const bx=x-.256+j*.168, bz=.63+.035*Math.sin(j+k);
          // Long loaves and short boules. The scores break up the crust.
          const rz = k===2 ? .14 : .22;
          fruit(bx,1.058,bz,.096,.088,rz,j%2?'#b8793e':'#c9904d');
          for (const d of [-.07,.04]) plank(.103,.012,.018,bx,1.127,bz+d,'#edd3a2');
        }
      } else {
        const color = (kind === 0 ? ['#6c8445','#c85a41','#698644'] : ['#bd5945','#b4a84e','#914c60'])[k];
        for (let j=0; j<5; j++) for (let l=0; l<3; l++) {
          const bx=x-.28+j*.14, bz=.46+l*.154+.012*Math.sin(j);
          fruit(bx,1.026+.015*Math.sin(j*3+l),bz,.081,kind===0 && k===2?.1:.074,.082,color);
        }
      }
    }
  }
  return join(parts);
}

export function marketStallModels() {
  let streetModels: THREE.BufferGeometry[] | undefined, overheadModels: THREE.BufferGeometry[] | undefined;
  const build = (street: boolean) => BOARDS.map((_, kind) => {
    const geometry = stall(kind, street);
    // Both forms fit this sphere. Keep the instance batch's culling volume
    // valid across camera changes without revisiting its stall transforms.
    geometry.boundingSphere = new THREE.Sphere(new THREE.Vector3(0,1.5,0),2.6);
    return geometry;
  });
  return { geometries(street: boolean) {
      if (street) return streetModels ??= build(true);
      return overheadModels ??= build(false);
    },
    material: new THREE.MeshLambertMaterial({vertexColors:true, map:stallCards(), side:THREE.DoubleSide}) };
}
