import * as T from 'three';

let print: T.CanvasTexture | undefined;
function rentalPrint() {
  if (print) return print;
  const canvas = document.createElement('canvas');
  canvas.width = 1024;
  canvas.height = 384;
  const ctx = canvas.getContext('2d')!;
  ctx.save();
  ctx.translate(445,209);
  ctx.rotate(-.16);
  ctx.fillStyle = '#171519';
  ctx.textAlign = 'right';
  ctx.font = '97px Arial';
  ctx.fillText('Půjč si',-18,0);
  ctx.textAlign = 'left';
  ctx.font = '900 132px Georgia, serif';
  ctx.fillText('VRAK',0,0);
  ctx.restore();
  ctx.fillStyle = '#ec1456';
  ctx.font = 'bold 142px Arial';
  ctx.fillText('59',589,308);
  ctx.font = 'bold 69px Arial';
  ctx.fillText('Kč/h',755,308);
  print = new T.CanvasTexture(canvas);
  print.colorSpace = T.SRGBColorSpace;
  print.anisotropy = 4;
  return print;
}

// Project the lettering onto the van's own stamped panels. Reuse the
// selected level of detail so the decal follows the body at every zoom.
export function rentalSign(body: T.BufferGeometry) {
  const pos = body.attributes.position, paint = body.attributes.painted, index = body.index!;
  const xyz: number[] = [], uv: number[] = [];
  for (let i=0; i<index.count; i+=3) {
    const a=index.getX(i), b=index.getX(i+1), c=index.getX(i+2);
    if (Math.floor(paint.getX(a)) !== 1) continue;
    const side = Math.sign(pos.getZ(a));
    if (Math.min(side*pos.getZ(a),side*pos.getZ(b),side*pos.getZ(c)) < .76 ||
        Math.min(pos.getX(a),pos.getX(b),pos.getX(c)) > .1 ||
        Math.max(pos.getY(a),pos.getY(b),pos.getY(c)) < 1.24) continue;
    for (const j of [a,b,c]) {
      const x=pos.getX(j), y=pos.getY(j);
      xyz.push(x,y,pos.getZ(j)+side*.002);
      uv.push(.5+side*(x+1.15)/2.46,.5+(y-1.601)/.652);
    }
  }
  const g = new T.BufferGeometry();
  g.setAttribute('position',new T.Float32BufferAttribute(xyz,3));
  g.setAttribute('uv',new T.Float32BufferAttribute(uv,2));
  g.computeVertexNormals();
  const sign = new T.Mesh(g,new T.MeshLambertMaterial({
    map:rentalPrint(),alphaTest:.32,polygonOffset:true,polygonOffsetFactor:-1,polygonOffsetUnits:-1,
  }));
  sign.receiveShadow = true;
  return sign;
}
