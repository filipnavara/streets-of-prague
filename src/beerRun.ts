import { t } from './i18n.ts';
import { costume, type Role } from './missionCast.ts';
import { apart, talk, type MissionDef, type MissionWorld, type Spot, type Step } from './missions.ts';
import type { Pedestrian } from './people.ts';
import { jarka } from './storySteps.ts';

// Fictional pubs on surveyed stretches of Žižkov pavement.
interface Pub {
  pub: string; lon: number; lat: number; who: string; name: string; role: Role; line: string;
}
const pubs: Pub[] = [
  { pub:'U Poslední tramvaje', lon:14.447873, lat:50.085977, who:'conductor', name:'Olda', role:'conductor',
    line:'I met my wife at Lipanská. She missed her tram. I was driving it.' },
  { pub:'Zlatá struna', lon:14.450422, lat:50.085217, who:'rocker', name:'Bára', role:'director',
    line:'I’ll take music. If they play my old band, nobody say a word.' },
  { pub:'U Tří matek', lon:14.452105, lat:50.085155, who:'mechanic', name:'Míra', role:'mechanic',
    line:'I fixed the quiz buzzer. Now it plays the first three notes of Bára’s song.' },
  { pub:'Na rohu', lon:14.453151, lat:50.084153, who:'neighbour', name:'Květa', role:'publican',
    line:'Local history? I’ve lived upstairs since 1963. Some of it was my fault.' },
  { pub:'Malý tisk', lon:14.454804, lat:50.082933, who:'journalist', name:'Roman', role:'witness',
    line:'I write the crossword. Květa, I’ve been trying to get an interview for twenty years.' },
  { pub:'Sedmá židle', lon:14.457338, lat:50.081891, who:'student', name:'Vítek', role:'regular',
    line:'You saved me a seat? Brilliant. First question’s on the back of Olda’s wedding photo.' },
];

export const beerCast = pubs.map(pub=>pub.role);

// Follow the player's recent footsteps round corners. Rejoin after a tram
// journey or a streamed-out tile without claiming a recycled crowd slot.
class Team {
  people: (Pedestrian | undefined)[] = [];
  trail: {x:number;y:number;h:number}[] = [];
  private sign?: {at:Spot; remove:()=>void};
  constructor(private w: MissionWorld) {}
  member(i:number) {
    const p=this.people[i];
    return p && p.group===this && this.w.crowd().people[p.i]===p ? p : undefined;
  }
  remove(i:number) {
    const p=this.member(i);
    if(p) this.w.crowd().retire(p);
    this.people[i]=undefined;
  }
  clear() {
    this.people.forEach((_,i)=>this.remove(i));
    this.trail.length=0;
    this.sign?.remove();
    this.sign=undefined;
  }
  update(n:number, at:Spot) {
    const w=this.w, me=w.me(), crowd=w.crowd();
    if(!w.onFoot() || !crowd.walk.edges.length) { this.clear(); return; }
    const last=this.trail[0];
    if(last && apart(me,last)>18) this.clear();
    if(!this.trail.length || apart(this.trail[0],me)>.45) {
      this.trail.unshift({x:me.x,y:me.y,h:me.h});
      if(this.trail.length>16) this.trail.pop();
    }
    const near=apart(me,at)<40 && w.loaded(at.x,at.y);
    if(this.sign && (!near || this.sign.at!==at)) {
      this.sign.remove();
      this.sign=undefined;
    }
    if(!near) this.remove(n);
    else if(!this.sign) {
      const h=Math.atan2(me.y-at.y,me.x-at.x);
      for(const angle of [h+Math.PI/2,h-Math.PI/2,h+Math.PI,h]) {
        const x=at.x+1.35*Math.cos(angle), y=at.y+1.35*Math.sin(angle);
        if(!w.free(x,y) || w.parked(x,y,1.85).length) continue;
        this.sign={at,remove:w.pubSign({x,y,name:at.name},h+Math.PI/2)};
        break;
      }
    }
    for(let i=0;i<n+Number(near);i++) {
      const row=Math.floor(i/2), side=i%2 ? .72 : -.72;
      const back=this.trail[(row+1)*4];
      const origin=back ?? me;
      const lag=back ? 0 : 1.7+row*1.25;
      const x=origin.x-lag*Math.cos(origin.h)-side*Math.sin(origin.h);
      const y=origin.y-lag*Math.sin(origin.h)+side*Math.cos(origin.h);
      const [a,b]=i===n ? [at.x,at.y] : w.free(x,y) ? [x,y] : w.standAt(x,y);
      let p=this.member(i);
      if(p && apart(p,me)>45) { this.remove(i); p=undefined; }
      if(!p) {
        p=crowd.spawnAt(a,b,costume(pubs[i].role));
        Object.assign(p,{kept:true,group:this,speed:3.8});
        this.people[i]=p;
      }
      if(p.state==='down') continue;
      p.state='hold';
      p.hold={x:a,y:b,h:Math.atan2(me.y-b,me.x-a)};
    }
  }
}

export const beerRun: MissionDef = {
  id:'beer-run', title:'Beer Run', from:jarka, faction:'pubs', rep:6, once:true,
  offer:'Six pubs. Six beers. Find me six friends for the Žižkov pub quiz.',
  brief:['I entered a team of seven. So far it’s you.', 'The rounds are on me. Start with Olda on Kostnické náměstí. Listen to his stories.'],
  plan(w) {
    const team=new Team(w), steps:Step[]=[];
    const answers=['Florenc','Lipanská','Anděl'];
    let choice=0, answered=false;
    const ending=[{...jarka,text:''}];
    for(const [i,pub] of pubs.entries()) {
      const at=w.location(pub.pub,pub.lon,pub.lat);
      if(!at) return null;
      let shared=false;
      const near=() => !!team.member(i) && team.member(i)?.state!=='down' && apart(w.me(),at)<3 && w.canReachContact(at);
      steps.push({
        goal:['Beer {n}/6 · {pub} · Meet {friend}',{n:i+1,pub:pub.pub,friend:pub.name}],
        at:()=>at,
        handoff:{label:'Share a beer',near:()=>!shared && near(),take:()=>{shared=true;}},
        tick() {
          if(shared) return true;
          team.update(i,at);
          return false;
        },
        end:i===0 ? ()=>team.clear() : undefined,
      },talk([{who:pub.who,name:pub.name,text:t(pub.line)}],
        ['{n}/6 beers · {friend} joined the team',{n:i+1,friend:pub.name}],'beer-'+pub.role));
      if(i===pubs.length-1) {
        steps.push({
          goal:()=>['Where did Olda meet his wife? · {answer}',{answer:answers[choice]}],
          at:()=>at, cycleLabel:'Next answer', cycle:()=>{choice=(choice+1)%answers.length;},
          handoff:{label:'Give answer',near,take:()=>{answered=true;}},
          tick(run) {
            if(!answered) { team.update(i,at); return false; }
            if(choice===1) run.pay+=300;
            ending[0].text=t(choice===1 ? 'Lipanská! That’s 300 Kč for the team. Olda, stop showing everyone the photo.'
              : 'Lipanská, love. Olda’s been carrying that photo for forty years.');
            ending.push({...jarka,text:t('Seven chairs, seven friends. Same table next Thursday?')});
            return true;
          },
        },talk(ending,['Six beers · Six new friends'],'beer-team'));
      }
    }
    return {pay:900,steps};
  },
};
