import * as T from 'three';
import type { Bay } from './parkingJob.ts';

// Stamp the parking lines on the pavement, following the slope along
// each side of the gap. A dashed end strip reserves room at both bumpers.
export class BayMarker {
  private last?:Bay;
  private mesh?:T.Mesh<T.BufferGeometry,T.MeshBasicMaterial>;
  constructor(private scene:T.Scene, private ground:(x:number,y:number)=>number) {}

  update(bay?:Bay) {
    if(this.last===bay) return;
    this.last=bay;
    if(this.mesh) {
      this.mesh.removeFromParent();
      this.mesh.geometry.dispose();
      this.mesh.material.dispose();
      this.mesh=undefined;
    }
    if(!bay) return;
    const {x,y,h,length,width}=bay;
    const points:number[]=[], co=Math.cos(h), si=Math.sin(h);
    const vertex=(u:number,v:number)=>{
      const a=x+co*u-si*v, b=y+si*u+co*v;
      points.push(a,this.ground(a,b)+.09,-b);
    };
    const stripe=(u:number,v:number,l:number,d:number)=>{
      vertex(u,v);vertex(u+l,v);vertex(u+l,v+d);
      vertex(u,v);vertex(u+l,v+d);vertex(u,v+d);
    };
    const end=length/2-.35, side=width/2;
    for(const sign of [-1,1]) {
      for(let u=-end;u<end;u+=.5) stripe(u,sign*side-.07,Math.min(.5,end-u),.14);
      for(let v=-side;v<side;v+=.48) stripe(sign*end-.1,v,.2,.3);
    }
    const geometry=new T.BufferGeometry();
    geometry.setAttribute('position',new T.Float32BufferAttribute(points,3));
    this.mesh=new T.Mesh(geometry,new T.MeshBasicMaterial({color:0x5ee6a8,side:T.DoubleSide}));
    this.mesh.name='parking-bay';
    this.scene.add(this.mesh);
  }
}
