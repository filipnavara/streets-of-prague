import * as T from 'three';
import { LAMP_CAST_LAYER } from './figures.ts';

let lettering: T.CanvasTexture | undefined;
function rearPrint() {
  if (lettering) return lettering;
  const canvas = document.createElement('canvas');
  canvas.width = 1024;
  canvas.height = 384;
  const ctx = canvas.getContext('2d')!;
  ctx.translate(512,230);
  ctx.rotate(-.095);
  ctx.fillStyle = '#18151a';
  ctx.textAlign = 'right';
  ctx.font = 'bold 153px Arial';
  ctx.fillText('Půjč si',-35,0,421);
  ctx.textAlign = 'left';
  ctx.font = '900 177px Georgia, serif';
  ctx.fillText('VRAK',37,0,427);
  lettering = new T.CanvasTexture(canvas);
  lettering.colorSpace = T.SRGBColorSpace;
  lettering.anisotropy = 4;
  return lettering;
}

// Index the painted tailgate triangles by height. Sample their depth at
// each point of the two new leaves, including the recessed stampings.
function tailSurface(body: T.BufferGeometry) {
  const { position: p, painted } = body.attributes, index = body.index!;
  const rows: number[][] = Array.from({length: 48}, () => []);
  const row = (y: number) => Math.max(0,Math.min(rows.length-1,Math.floor((y-.6)*28)));
  for (let i=0; i<index.count; i+=3) {
    const a=index.getX(i), b=index.getX(i+1), c=index.getX(i+2);
    if (Math.floor(painted.getX(a)) !== 1 || Math.max(p.getX(a),p.getX(b),p.getX(c)) > -2.32) continue;
    const lo = row(Math.min(p.getY(a),p.getY(b),p.getY(c)));
    const hi = row(Math.max(p.getY(a),p.getY(b),p.getY(c)));
    for (let j=lo; j<=hi; j++) rows[j].push(a,b,c);
  }
  const a = new T.Vector3(), b = new T.Vector3(), c = new T.Vector3();
  const point = new T.Vector3(), weights = new T.Vector3();
  return (z: number, y: number) => {
    const ids = rows[row(y)];
    point.set(0,y,z);
    for (let i=0; i<ids.length; i+=3) {
      a.set(0,p.getY(ids[i]),p.getZ(ids[i]));
      b.set(0,p.getY(ids[i+1]),p.getZ(ids[i+1]));
      c.set(0,p.getY(ids[i+2]),p.getZ(ids[i+2]));
      if (T.Triangle.getBarycoord(point,a,b,c,weights) &&
          Math.min(weights.x,weights.y,weights.z) >= -.0001)
        return weights.x*p.getX(ids[i]) + weights.y*p.getX(ids[i+1]) + weights.z*p.getX(ids[i+2]);
    }
    return body.userData.lacquer ? -2.5+.13*Math.max(0,y-1.24) : -2.54;
  };
}

export function rearDoors(body: T.BufferGeometry) {
  const depth = tailSurface(body), street = !!body.userData.lacquer;
  const group = new T.Group();
  for (const side of [-1,1]) {
    const bottom = .65, top = street ? 1.957 : 2.185;
    const hinge = new T.Vector3(street ? -2.51 : -2.55,0,side*(street ? .755 : .83));
    const cols = street ? 32 : 20, rows = street ? 54 : 32;
    const skin = new T.PlaneGeometry(1,1,cols,rows);
    const {position,uv} = skin.attributes;
    const inner = skin.clone(), back = inner.attributes.position;
    const colours = [];
    // Round off the corners at the roof and the step. The upper half of
    // the street van tapers in towards the roof on both sides.
    for (let j=0; j<position.count; j++) {
      const u = side>0 ? uv.getX(j) : 1-uv.getX(j);
      // Space the rows more closely around the rolled top and bottom corners.
      const y = bottom+(top-bottom)*(.5-.5*Math.cos(Math.PI*uv.getY(j)));
      const r = y>1.3 ? .106 : .052;
      const edge = Math.min(top-y,y-bottom);
      const corner = r-Math.sqrt(Math.max(0,r*r-Math.max(0,r-edge)**2));
      const width = street ? .751-.066*Math.max(0,y-1.28) : .833;
      const seam = .004 + corner*.42;
      const z = side*(seam+u*(width-corner-seam));
      const x = depth(z,y);
      position.setXYZ(j,x-hinge.x,y,z-hinge.z);
      uv.setXY(j,.5+z/(street ? 1.46 : 1.63),.5+(y-(street ? 1.566 : 1.64))/.56);
      const border = Math.min(u*(width-corner),(1-u)*(width-corner),edge);
      const inset = Math.min(border,Math.abs(y-1.253)-.012);
      const bevel = T.MathUtils.smoothstep(inset,.042,.083);
      const fold = T.MathUtils.smoothstep(border,0,.03);
      back.setXYZ(j,x-hinge.x+.036+.049*fold-.028*bevel,y,z-hinge.z);
      const tint = new T.Color(0xe4dfd4);
      if (inset>.09) tint.setHex(0x97683f);
      else if (inset>.062) tint.setHex(0x443630);
      colours.push(tint.r,tint.g,tint.b);
    }
    // A plane's front faces +Z. After mapping its horizontal axis to +Z
    // the outer skin faces -X. Reverse the inner winding and join the lip.
    const innerIndex = inner.index!;
    for (let i=0; i<innerIndex.count; i+=3) {
      const tmp = innerIndex.getX(i);
      innerIndex.setX(i,innerIndex.getX(i+1));
      innerIndex.setX(i+1,tmp);
    }
    inner.setAttribute('color',new T.Float32BufferAttribute(colours,3));
    skin.computeVertexNormals();
    inner.computeVertexNormals();
    const rim: number[] = [];
    const strip = (a: number,b: number) => {
      for (const [pos,j] of [[position,a],[back,a],[back,b],[position,a],[back,b],[position,b]] as const)
        rim.push(pos.getX(j),pos.getY(j),pos.getZ(j));
    };
    const stride = cols+1;
    for (let i=0;i<cols;i++) {
      strip(i,i+1);
      strip(rows*stride+i,rows*stride+i+1);
    }
    for (let i=0;i<rows;i++) {
      strip(i*stride,(i+1)*stride);
      strip(i*stride+cols,(i+1)*stride+cols);
    }
    const edge = new T.BufferGeometry();
    edge.setAttribute('position',new T.Float32BufferAttribute(rim,3));
    edge.computeVertexNormals();
    const door = new T.Mesh(skin,new T.MeshLambertMaterial({color:0xf8f6ee}));
    door.name = 'moving-door-' + side;
    door.position.copy(hinge);
    // The top hinge is further forward and inboard on the street van.
    door.userData.axis = new T.Vector3(street ? .086 : .005,1,street ? -side*.036 : 0).normalize();
    door.add(new T.Mesh(inner,new T.MeshLambertMaterial({vertexColors:true})),
      new T.Mesh(edge,new T.MeshLambertMaterial({color:0x393638,side:T.DoubleSide})));
    door.traverse(o => {
      o.castShadow = o.receiveShadow = true;
      o.layers.enable(LAMP_CAST_LAYER);
    });
    // The print sits on the stock skin when closed and pivots on the same
    // hinge as the moving leaf. The centre seam runs between the words.
    const sign = new T.Mesh(skin.clone().translate(-.004,0,0),new T.MeshLambertMaterial({
      map:rearPrint(),alphaTest:.3,polygonOffset:true,polygonOffsetFactor:-1,polygonOffsetUnits:-1,
    }));
    sign.name = 'moving-logo-' + side;
    sign.position.copy(hinge);
    sign.receiveShadow = true;
    group.add(door,sign);
  }
  return group;
}
