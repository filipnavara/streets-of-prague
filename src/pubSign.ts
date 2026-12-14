import * as T from 'three';
import { Parts } from './missionModels.ts';
import type { Spot } from './missions.ts';

// A freestanding inn sign, with a matching enamel top for the overhead view.
export function pubSign(scene:T.Scene, at:Spot, height:number, heading:number) {
  const post=new Parts();
  post.drum(0x28251e,0,.09,0,.31,.18);
  post.drum(0x284539,0,1.25,0,.062,2.4);
  post.box(0xc49347,0,2.5,0,1.59,1.16,.16);
  post.box(0x163f37,0,3.10,0,1.76,.10,1.14);
  const base=post.mesh();
  base.position.set(at.x,height,-at.y);
  base.rotation.y=heading;
  const canvas=document.createElement('canvas');
  canvas.width=512; canvas.height=352;
  const c=canvas.getContext('2d')!;
  c.fillStyle='#153e34'; c.fillRect(0,0,512,352);
  c.strokeStyle='#ffcb67'; c.lineWidth=6; c.strokeRect(10,10,492,332);
  c.lineWidth=22; c.strokeStyle='#ffeab0'; c.strokeRect(289,89,61,83);
  c.fillStyle='#efa927'; c.fillRect(184,69,126,133);
  c.fillStyle='#ffeab0';
  for(let i=0;i<4;i++) {
    c.beginPath(); c.arc(197+i*33,65,21+i%2*4,0,2*Math.PI); c.fill();
  }
  c.fillRect(180,194,134,12);
  for(const x of [203,241,279]) c.fillRect(x,99,10,78);
  c.font='900 48px Georgia'; c.textAlign='center';
  c.fillText(at.name,256,282,455);
  const map=new T.CanvasTexture(canvas);
  map.colorSpace=T.SRGBColorSpace;
  const material=new T.MeshBasicMaterial({map});
  const panel=new T.PlaneGeometry(1.54,1.08);
  for(const side of [-1,0,1]) {
    const sign=new T.Mesh(panel,material);
    sign.position.set(0,side ? 2.5 : 3.16,side*.084);
    sign.rotation.set(side ? 0 : -Math.PI/2,side<0 ? Math.PI : 0,0);
    base.add(sign);
  }
  scene.add(base);
  return ()=>{
    base.removeFromParent();
    panel.dispose(); material.dispose(); map.dispose();
    base.geometry.dispose(); base.material.dispose();
  };
}
