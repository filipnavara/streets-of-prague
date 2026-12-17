import * as T from 'three';

// Both liveries use the same print in the briefing and on the street.
const prints = new Map<string,T.CanvasTexture>();
function print(rear: boolean) {
  const key = rear ? 'rear' : 'side';
  const known = prints.get(key);
  if (known) return known;
  const canvas = document.createElement('canvas');
  canvas.width = 1024;
  canvas.height = rear ? 640 : 448;
  const ctx = canvas.getContext('2d')!;
  const ink = '#161316';
  if (rear) {
    ctx.fillStyle = '#171a20';
    ctx.fillRect(0,160,1024,480);
  }
  ctx.textAlign = 'center';
  ctx.fillStyle = ink;
  ctx.font = 'bold 43px Arial';
  if (rear) {
    ctx.fillText('PŮJČUJEME DODÁVKY',512,60);
    ctx.fillText('I OSOBÁKY ZA PÁR KORUN',512,122);
  } else {
    ctx.fillText('www.pujcsivrak.cz     tel.: 777 44 77 44',512,48);
    ctx.font = 'bold 36px Arial';
    ctx.fillText('PŮJČUJEME DODÁVKY  |  OSOBÁKY ZA PÁR KORUN',512,437,990);
  }
  ctx.save();
  ctx.translate(rear ? 504 : 425, rear ? 373 : 239);
  ctx.rotate(-.29);
  ctx.fillStyle = rear ? 'white' : ink;
  ctx.textAlign = 'right';
  ctx.font = '76px Arial';
  ctx.fillText('Půjč si',-12,0);
  ctx.textAlign = 'left';
  ctx.font = '900 99px Georgia, serif';
  ctx.fillText('VRAK',0,0);
  ctx.textAlign = 'center';
  ctx.font = '26px Arial';
  ctx.fillText('Nevoním novotou, ale makat umím! :-)',8,39);
  ctx.restore();
  ctx.fillStyle = rear ? '#ffe8ca' : '#f31457';
  ctx.font = 'bold 172px Arial';
  ctx.fillText('59',705,rear ? 593 : 382,158);
  ctx.font = 'bold 68px Arial';
  ctx.fillText('Kč/h',876,rear ? 590 : 380);
  const texture = new T.CanvasTexture(canvas);
  texture.colorSpace = T.SRGBColorSpace;
  texture.anisotropy = 4;
  prints.set(key,texture);
  return texture;
}

export function rentalSign(side: number, rear: boolean) {
  const geometry = new T.PlaneGeometry(rear ? .79 : 2.45,rear ? .99 : 1.03);
  if (rear) {
    // Split the lettering at the latch so each half travels with its door.
    const uv = geometry.attributes.uv;
    for (let i=0;i<uv.count;i++) uv.setX(i,uv.getX(i)*.5+(side>0 ? .5 : 0));
  }
  const sign = new T.Mesh(geometry,new T.MeshLambertMaterial({map:print(rear),alphaTest:.32}));
  sign.receiveShadow = true;
  if (rear) {
    sign.rotation.y = -Math.PI/2;
    sign.position.set(-.051,1.64,-side*.418);
  } else {
    sign.rotation.y = side<0 ? Math.PI : 0;
    sign.rotateX(side*.05);
    sign.position.set(-1.19,1.665,side*.985);
  }
  return sign;
}
