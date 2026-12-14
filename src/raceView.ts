import * as T from 'three';
import { Anim, Figures, type FigureKit } from './figures.ts';
import { Parts } from './missionModels.ts';
import { actor, vehicle } from './missionFilm.ts';
import type { Marathon } from './marathon.ts';
import type { RaceStraight } from './streetEvent.ts';
import type { Sound } from './audio.ts';

const red=0xe64038, navy=0x143058, cream=0xfff8de, yellow=0xffbf23;
const shirts=['#eb3523','#36c6bf','#f8cb22','#3c63c8','#f7f3e5','#812784','#f06086'];
const frac = (i:number) => (i*0.61803398875)%1;
const capacity = 156;
type Ground = (x:number,y:number) => number;

function sign() {
  const canvas = document.createElement('canvas');
  canvas.width=1024; canvas.height=192;
  const ctx=canvas.getContext('2d')!, map=new T.CanvasTexture(canvas);
  map.colorSpace=T.SRGBColorSpace;
  const board=new T.Group();
  const face=new T.Mesh(new T.PlaneGeometry(1,1),new T.MeshBasicMaterial({map}));
  face.rotation.y=Math.PI/2;
  const back=face.clone();
  back.rotation.y=-Math.PI/2;
  board.add(face,back);
  let prev='';
  function write(text:string) {
    if(prev===text) return;
    prev=text;
    ctx.fillStyle='#132545'; ctx.fillRect(0,0,1024,192);
    ctx.fillStyle='#f33d37'; ctx.fillRect(0,163,1024,29);
    ctx.fillStyle='#ffc631'; ctx.font='900 48px sans-serif'; ctx.textAlign='center';
    ctx.fillText('P R A Ž S K Ý   M A R A T O N',512,53);
    ctx.fillStyle='white'; ctx.font='900 101px monospace'; ctx.fillText(text,512,148);
    map.needsUpdate=true;
  }
  return {board,write};
}

function bib(number:number) {
  const panel=document.createElement('canvas');
  panel.width=128; panel.height=96;
  const ctx=panel.getContext('2d')!;
  ctx.fillStyle='white'; ctx.fillRect(0,0,128,96);
  ctx.fillStyle='#ffbc23'; ctx.fillRect(0,0,128,29);
  ctx.fillStyle='#132545'; ctx.font='900 25px sans-serif'; ctx.textAlign='center';
  ctx.fillText('PRAHA',64,24);
  ctx.font='900 55px monospace'; ctx.fillText(String(number),64,80);
  const map=new T.CanvasTexture(panel);
  map.colorSpace=T.SRGBColorSpace;
  const mesh=new T.InstancedMesh(new T.PlaneGeometry(.31,.23),new T.MeshBasicMaterial({map}),capacity);
  mesh.frustumCulled=false;
  return mesh;
}

function fence() {
  const p=new Parts();
  for (const x of [-.78,.78]) {
    p.box(navy,x,.05,0,.25,.1,.54);
    p.box(cream,x,.49,0,.063,.95,.07);
  }
  p.box(cream,0,.85,0,2,.26,.08);
  for(let i=-2;i<=2;i++) p.box(red,i*.4,.85,0,.21,.23,.09,-.28);
  p.box(red,0,.42,0,1.94,.09,.07);
  return p.mesh();
}

function aid() {
  const p=new Parts();
  for(const x of [-1.25,1.25]) for(const z of [-.86,.86]) p.drum(cream,x,1.16,z,.032,2.32);
  p.box(red,0,2.36,0,2.8,.26,2);
  p.box(cream,0,2.5,0,.37,.04,1.48);
  p.box(cream,0,2.5,0,1.48,.04,.37);
  for(const x of [-.89,.89]) p.box(navy,x,.4,.55,.09,.8,.47);
  p.box(cream,0,.82,.55,2.24,.08,.54);
  for(let i=0;i<11;i++) p.drum(i%3?cream:0x48bfd6,i*.17-.85,.94,.55,.044,.16,'y',.061);
  return p.mesh();
}

// One pooled field for the nearest straight. Its ground heights can change as
// tiles arrive, so sample at placement time instead of baking a flat track.
export class RaceView {
  private root=new T.Group();
  private field=new T.Group();
  private guest=actor('tycoon','hail');
  private clock=sign();
  private bibs=[127,286,412,615,838].map(bib);
  private bibMatrix=new T.Matrix4();
  private fig:Figures;
  private gait:Anim[];
  private rails:T.InstancedMesh;
  private posts:T.InstancedMesh;
  private aid=aid();
  private van=vehicle('race-service','van',0xf3eddd);
  private time=0;
  private matrix=new T.Matrix4();
  private nextSound=0;
  constructor(private scene:T.Scene,kit:FigureKit,private ground:Ground,private sound:Sound) {
    this.fig=new Figures(kit,capacity);
    this.gait=Array.from({length:capacity},(_,i)=>{
      this.fig.look(i,{shirt:i<5?'#c3ef42':shirts[(i*3)%shirts.length],trousers:i%3?'#1a2541':'#404963',
        hair:i%3?'#382422':'#ad6437',skin:['#ffd0a1','#9d6043','#e6a76d','#6d463a'][i%4],sleeves:i%5===0});
      return new Anim(kit,'idle',frac(i));
    });
    const f=fence(), p=new Parts();
    this.rails=new T.InstancedMesh(f.geometry,f.material,100);
    p.box(navy,0,1.69,0,.43,3.38,.43);
    for(const h of [.3,.64,.98,2.9]) p.box(yellow,0,h,0,.445,.13,.445);
    const column=p.mesh();
    this.posts=new T.InstancedMesh(column.geometry,column.material,2);
    this.rails.frustumCulled=this.posts.frustumCulled=false;
    this.field.add(...this.bibs,this.fig.mesh,this.rails,this.posts,this.clock.board,this.aid,this.van);
    this.root.add(this.guest.root,this.field);
  }
  update(race:Marathon,x:number,y:number,dt:number,density:number) {
    if (!race.guest && !race.event.active) {this.root.removeFromParent(); this.time=0; return;}
    if (!this.root.parent) this.scene.add(this.root);
    const guest=race.guest;
    this.guest.root.visible=!!guest;
    this.time=race.elapsed;
    if(guest) {
      this.guest.pose(performance.now()*.001*(guest.walking?1.45:1),guest.walking?1:0,race.event.active?0:.8);
      this.guest.root.rotation.y=guest.h+Math.PI/2;
      this.guest.root.position.set(guest.x,this.ground(guest.x,guest.y)+this.guest.root.position.y,-guest.y);
    }
    const s=race.event.active && race.event.course.find(s=>s.distance(x,y)<300);
    this.field.visible=!!s;
    if(!s)return;
    const finish=s===race.event.course[2], arch=finish?82:12;
    const edge=s.width/2+.24;
    const place=(m:number,z:number,angle=0)=>{
      const [x,y]=s.point(m,z);
      return this.matrix.makeRotationY(s.angle+angle).setPosition(x,this.ground(x,y),-y);
    };
    let n=0;
    for(const side of [-1,1]) {
      this.posts.setMatrixAt(side===1?1:0,place(arch,side*edge));
      for(let m=1;m<s.length;m+=3.8) {
        if(Math.abs(m-arch)>3) this.rails.setMatrixAt(n++,place(m,side*edge));
      }
      for(const m of [0,s.length]) this.rails.setMatrixAt(n++,place(m,side*(edge-1),Math.PI/2));
    }
    this.rails.count=n;
    this.rails.instanceMatrix.needsUpdate=this.posts.instanceMatrix.needsUpdate=true;
    const board=this.clock.board;
    board.position.setFromMatrixPosition(place(arch,0)); board.position.y+=3.59;
    board.rotation.y=s.angle; board.scale.set(1,1.04,edge*2+.48);
    const sec=Math.floor(this.time);
    this.clock.write((finish?'CÍL':s===race.event.course[0]?'START':'PRAHA')+'  '+Math.floor(sec/60)+':'+String(sec%60).padStart(2,'0'));
    this.aid.position.setFromMatrixPosition(place(arch+11,edge+1.25));
    this.aid.rotation.y=s.angle;
    this.van.position.setFromMatrixPosition(place(arch+17,edge+1.55));
    this.van.rotation.y=s.angle;
    const count=Math.floor(48+108*Math.min(1,density)), fans=Math.floor(count*.28);
    for(const bib of this.bibs) bib.count=0;
    for(let i=0;i<count;i++) {
      const anim=this.gait[i];
      if(i<fans) {
        const side=i%2?1:-1;
        anim.play('idle'); anim.step(dt);
        this.fig.place(i,place(arch-9+frac(i)*17,side*(edge+.6+frac(i*23)*.75),-side*Math.PI/2),anim);
      } else {
        const k=i-fans, lane=k%3, speed=finish?2.45+lane*.32:3.3+lane*.39;
        const row=Math.floor(k/3);
        const m=((row+Math.floor(row/6)*2)*s.length/Math.ceil((count-fans)*.4)+this.time*speed+frac(k)*1.3)%s.length;
        anim.move(dt,speed);
        const frame=place(m,(lane-1)*s.width*.28+.15*Math.sin(k+this.time));
        this.fig.place(i,frame,anim);
        const bib=this.bibs[k%this.bibs.length];
        for(const side of [-1,1]) {
          const label=this.bibMatrix.makeRotationY(side*Math.PI/2);
          label.setPosition(.19*side+.055,1.32+.035*Math.sin(anim.phase*4*Math.PI),0);
          bib.setMatrixAt(bib.count++,label.premultiply(frame));
        }
      }
    }
    for(const bib of this.bibs) bib.instanceMatrix.needsUpdate=true;
    this.fig.commit(count);
    this.cheer(s,x,y);
  }
  private cheer(s:RaceStraight,x:number,y:number) {
    const {ctx,on,buses,noise}=this.sound;
    if(!ctx || !on || ctx.currentTime<this.nextSound)return;
    const level=Math.max(0,1-s.distance(x,y)/80);
    if(!level)return;
    const now=ctx.currentTime;
    this.nextSound=now+.10+Math.random()*.16;
    const pan=ctx.createStereoPanner(), gain=ctx.createGain(), band=ctx.createBiquadFilter();
    pan.pan.value=Math.sin(now*13)*.68;
    band.type='bandpass'; band.frequency.value=900+Math.random()*1700;
    const clap=ctx.createBufferSource();
    clap.buffer=noise;
    clap.connect(band).connect(gain).connect(pan).connect(buses.city);
    gain.gain.setValueAtTime(level*.12,now);
    gain.gain.exponentialRampToValueAtTime(.0001,now+.13);
    clap.start(now);clap.stop(now+.15);
    if(Math.random()<.035) {
      const whistle=ctx.createOscillator(), vol=ctx.createGain();
      whistle.frequency.setValueAtTime(1650,now);
      whistle.frequency.linearRampToValueAtTime(2140,now+.24);
      vol.gain.setValueAtTime(.015*level,now); vol.gain.exponentialRampToValueAtTime(.0001,now+.45);
      whistle.connect(vol).connect(pan); whistle.start(now);whistle.stop(now+.46);
    }
  }
}
