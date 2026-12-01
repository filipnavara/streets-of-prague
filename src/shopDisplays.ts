// A florist's metal buckets and a greengrocer's slatted crates. Each arrangement is
// one mesh with vertex colours. Nearby shops reuse the two variants of each trade.
import * as THREE from 'three';
import { box, finish, join, rod, type Point, type Swatch } from './furnitureParts.ts';
import { FLOWER_BUCKETS } from './facadeFinishes.ts';
const material = new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide });
const models = new Map<number, THREE.BufferGeometry>();
let produceMaterial: THREE.MeshLambertMaterial | undefined;
// furnitureParts uses coordinates in a 512-square atlas. Keep its white swatch
// clear for all the vertex-coloured timber and produce around these two cards.
const tags: { patch: Swatch; fruit: string; price: string }[] = [
  { patch: [8, 8, 232, 136], fruit: 'Hrušky', price: '49 Kč/kg' },
  { patch: [8, 152, 232, 280], fruit: 'Jablka', price: '35 Kč/kg' },
];
function priceCards() {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 256;
  const ctx = canvas.getContext('2d')!;
  ctx.scale(.5, .5);
  ctx.fillStyle = '#fff'; ctx.fillRect(0, 0, 512, 512);
  ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  for (const {patch: [l, t, r, b], fruit, price} of tags) {
    const width = r - l, cx = (l + r) / 2;
    ctx.fillStyle = '#f1e4b7'; ctx.fillRect(l - 2, t - 2, width + 4, b - t + 4);
    ctx.fillStyle = '#2c3228';
    const hand = '"Bradley Hand", "Segoe Print", "Comic Sans MS", cursive';
    ctx.font = `bold 43px ${hand}`; ctx.fillText(fruit, cx - 3, t + 37, width - 18);
    ctx.font = `bold 52px ${hand}`; ctx.fillText(price, cx + 2, t + 87, width - 16);
  }
  const tex = new THREE.CanvasTexture(canvas); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 4;
  return new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide, map: tex });
}

// A folded leaf or petal, tapered at both ends with a raised central vein.
function blade(a: Point, b: Point, width: number, angle: number, rise: number, color: string) {
  const mid = a.map((v, i) => v * .42 + b[i] * .58) as Point;
  const dx = Math.cos(angle) * width, dz = Math.sin(angle) * width;
  const ridge: Point = [mid[0], mid[1] + rise, mid[2]];
  const l: Point = [mid[0] - dx, mid[1], mid[2] - dz], r: Point = [mid[0] + dx, mid[1], mid[2] + dz];
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute([a,l,ridge, l,b,ridge, a,ridge,r, ridge,b,r].flat(), 3));
  g.computeVertexNormals();
  g.setAttribute('uv', new THREE.Float32BufferAttribute(new Float32Array(24), 2));
  return finish(g, color);
}
function bulb(x: number, y: number, z: number, rx: number, ry: number, rz: number, color: string) {
  return finish(new THREE.SphereGeometry(1, 7, 4).scale(rx, ry, rz).translate(x, y, z), color);
}
function florist(variant: number) {
  const parts: THREE.BufferGeometry[] = [];
  for (let k = 0; k < 3; k++) {
    const x = (k - 1) * .277, z = k === 1 ? .033 : -.025, h = [.30, .39, .33][k];
    const silver = k === 1 ? '#65706a' : '#9aaba7';
    // Tapered zinc bucket, rolled rim and the dark water between the stems.
    parts.push(rod([x,.008,z],[x,h,z],.085,12,silver,.122),
      rod([x,h-.013,z],[x,h+.003,z],.127,12,'#b9c3bc'),
      rod([x,h+.003,z],[x,h+.004,z],.113,12,'#39483d'));
    for (let i=0; i<10; i++) {
      const a=i*2.39996+k+variant*.63, spread=.026+.085*Math.sqrt(i/9);
      const tx=x+Math.cos(a)*spread, tz=z+Math.sin(a)*spread;
      const ty=h+.24+.075*Math.cos(i*1.8+k)+(.09*(1-i/9));
      const stem: Point=[x+(tx-x)*.36,h-.02,z+(tz-z)*.36], tip: Point=[tx,ty,tz];
      parts.push(rod(stem,tip,.004,4,'#477140'));
      for (const sign of [-1,1]) {
        const angle=a+sign*.75, along=sign>0 ? .43 : .65;
        const base=stem.map((v,idx)=>v+(tip[idx]-v)*along) as Point;
        parts.push(blade(base,[base[0]+Math.cos(angle)*.065,base[1]+.077,base[2]+Math.sin(angle)*.065],.015,angle+Math.PI/2,.006,sign>0?'#69864b':'#3e623d'));
      }
      const daisy=(k+variant)%3===1;
      const petal=daisy?'#f0e9ce':(k+variant)%3===2?'#e1a3b2':'#bd4a5a';
      const n=daisy?8:5;
      for(let j=0;j<n;j++) {
        const angle=a+j*2*Math.PI/n, r=daisy?.034:.029;
        parts.push(blade(tip,[tx+Math.cos(angle)*r,ty+(daisy?.009:.038),tz+Math.sin(angle)*r],daisy?.010:.019,angle+Math.PI/2,.007,petal));
      }
      if(daisy) parts.push(bulb(tx,ty+.007,tz,.010,.008,.010,'#d7ad45'));
    }
  }
  return join(parts);
}
function grocer(variant: number) {
  const parts: THREE.BufferGeometry[]=[];
  function crate(x: number, y: number, z: number, paint: string, light: string) {
    // Slats and four stout corner posts leave the lifting slots open at the ends.
    parts.push(box(.38,.022,.32,x,y+.012,z,paint));
    for (const side of [-1,1]) {
      for(const h of [.052,.123]) {
        parts.push(box(.41,.049,.015,x,y+h,z+side*.169,light),
          box(.016,h>.1?.031:.054,.33,x+side*.198,y+h,z,paint));
      }
      for (const end of [-1,1]) parts.push(box(.026,.16,.026,x+side*.182,y+.08,z+end*.153,paint));
    }
  }
  for(let k=0;k<2;k++) {
    const x=k===0?-.209:.209, z=k===0?.025:-.015, levels=(k+variant)%2+1;
    for(let i=0;i<levels;i++) crate(x,.005+.158*i,z,'#67756b','#778575');
    const start=parts.length;
    crate(x,0,z,'#997147','#b28f61');
    for(let j=0;j<3;j++) for(let i=0;i<4;i++) {
      const fx=x+(i-1.5)*.084+.009*Math.sin(j*3+i), fz=z+(j-1)*.083;
      const ripe=(i+j)%3, fy=.135+.009*Math.cos(i*3+j);
      if ((k+variant)%2) {
        parts.push(bulb(fx,fy,fz,.044,.040,.043,['#ac4431','#cb5633','#aa4537'][ripe]));
        if ((i+j)%2===0) parts.push(rod([fx,fy+.033,fz],[fx+.003,fy+.052,fz],.003,3,'#5b5031'));
      } else {
        const c=['#b4ae50','#9f9e48','#c3b858'][ripe];
        parts.push(bulb(fx,fy-.004,fz,.042,.043,.039,c),bulb(fx+.003,fy+.027,fz,.025,.032,.024,c));
        parts.push(rod([fx+.003,fy+.046,fz],[fx+.009,fy+.068,fz],.003,3,'#625134'));
      }
    }
    // A handwritten card on a wooden peg at the back, tilted up to the shopper.
    const card = new THREE.PlaneGeometry(.245, .14).rotateX(-.48).rotateZ(k ? .045 : -.035);
    parts.push(rod([x,.11,z-.105], [x,.32,z-.105], .007, 4, '#a78255'),
      finish(card.translate(x,.298,z-.096), '#ffffff', tags[(k+variant)%2].patch));
    for(const g of parts.slice(start)) g.translate(0,0,-z).rotateX(.15).translate(0,.034+.158*levels,z);
  }
  return join(parts);
}

export function shopDisplay(kind: number, variant: number) {
  const key=kind*2+variant;
  let geometry=models.get(key);
  if (!geometry) { geometry=kind===FLOWER_BUCKETS ? florist(variant) : grocer(variant); models.set(key,geometry); }
  const mesh=new THREE.Mesh(geometry, kind===FLOWER_BUCKETS ? material : (produceMaterial ??= priceCards()));
  mesh.name=kind===FLOWER_BUCKETS ? 'Florist flower buckets' : 'Greengrocer produce crates';
  mesh.castShadow=mesh.receiveShadow=true;
  return mesh;
}
