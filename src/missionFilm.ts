import { beerCast } from './beerRun.ts';
import './missionFilm.css';
import * as T from 'three';
import { carGeometry, filmBody, TYPES } from './car.ts';
import { filmTram } from './trams.ts';
import { tramDestination } from './tramStreet.ts';
import type { TileWorld } from './tiles.ts';
import type { FilmPlace } from './portraits.ts';
import { filmLocation } from './filmLocation.ts';
import { filmCast } from './filmCast.ts';
import { chairX, chairY, chairZ, slideLength } from './movingDay.ts';
import { fittings, openRearDoors, rentalLivery, Parts } from './missionModels.ts';
import { costume, type Role } from './missionCast.ts';

// Cast, featured vehicle, action and paint for each briefing.
type Cue = 'run' | 'board' | 'miss' | 'reveal' | 'toast' | 'case' | 'chase' | 'slate' | 'drop' | 'rally' | 'deal' | 'snow' | 'hail' | 'count';
const reels: Record<string, [Role, string, Cue, number]> = {
  'wrong-skoda':['publican','sedan','reveal',0xb8bec4],
  'tram-heist':['conductor','tram','miss',0xcc3023],
  'just-one-beer':['regular','van','toast',0xcae0eb],
  'wheres-my-skoda':['regular','hatch','reveal',0xbe2824],
  'keg-almighty':['publican','truck','chase',0x2f5140],
  'prague-marathon':['tycoon','sedan','hail',0x101820],
  'marathon-start':['tycoon','sedan','hail',0x101820],
  'marathon-arrival':['tycoon','sedan','hail',0x101820],
  'pub-robbery':['publican','mini','case',0xfa9942],
  'welcome-to-prague':['tourist','taxi','hail',0xe9c62f],
  'five-stars':['driver','taxi','count',0xe9c62f],
  'surge-pricing':['driver','taxi','chase',0xe9c62f],
  'the-passenger':['witness','taxi','board',0xe9c62f],
  'airport-wars':['driver','taxi','rally',0xe9c62f],
  'do-not-open':['courier','van','case',0xd37723],
  'cash-on-delivery':['courier','hatch','chase',0x923f71],
  'thirty-minutes':['courier','van','count',0xd37723],
  'return-to-sender':['courier','estate','drop',0x326579],
  'last-delivery':['courier','sedan','deal',0x315960],
  'keep-the-change':['publican','estate','deal',0x537242],
  'off-the-meter':['driver','sedan','chase',0x263645],
  'paper-trail':['courier','hatch','reveal',0xb75619],
  'affordable-housing':['tycoon','estate','chase',0x224f68],
  'historical-accident':['inspector','van','drop',0x97322a],
  'public-consultation':['witness','estate','hail',0x224f68],
  'missing-billion':['tycoon','sedan','case',0x263645],
  'luxury-living':['tycoon','sedan','deal',0x12131a],
  'gone-in-60':['mechanic','mini','count',0x8e2447],
  'quiet-on-set':['director','coupe','slate',0xcb271f],
  'italian-job':['director','mini','rally',0xc92929],
  'mind-the-gap':['courier','tram','board',0xcc3023],
  'first-snow':['mechanic','coupe','snow',0x33539a],
  'presidential-treatment':['tycoon','sedan','rally',0x101820],
  'moving-day':['mechanic','van','drop',0xf8f6ee],
  'runaway-bride':['bride','estate','hail',0xd6e0e8],
  'last-tram':['tourist','tram','miss',0xcc3023],
  'film-crew':['director','coupe','slate',0xdf5925],
  'parking-inspector':['inspector','hatch','reveal',0x334468],
  'suitcase':['tourist','estate','case',0x287359],
  'imposter':['driver','taxi','reveal',0xe9c62f],
  'billionaire':['tycoon','sedan','toast',0x23232c],
  'lost-tourist':['tourist','van','deal',0x328c95],
  'red-light':['mechanic','coupe','rally',0x9e3038],
  'old-acquaintance':['witness','suv','chase',0x151820],
};

const ink = 0x181b27, ivory = 0xffefd2, gold = 0xf3a728, crimson = 0xc53532;
const clamp = (n: number) => Math.max(0, Math.min(1, n));
function ease(n: number) { const t = clamp(n); return t*t*(3-2*t); }
function mount(parent: T.Object3D, b: Parts, x=0, y=0, z=0) {
  const mesh = b.mesh();
  mesh.position.set(x,y,z);
  parent.add(mesh);
  return mesh;
}

function handProp(role:Role,cue:Cue) {
  const held = new Parts();
  if (cue === 'toast') {
    held.drum(gold,0,.075,.121,.092,.238);
    held.drum(ivory,0,.211,.121,.1,.065);
    held.box(ivory,0,.08,.021,.054,.15,.044);
  } else if (cue === 'slate') {
    held.box(ink,0,0,.045,.58,.313,.048);
    for (let i=-2;i<3;i++) held.box(ivory,i*.106,.108,.073,.064,.057,.01,.32);
    held.box(ivory,0,-.041,.071,.47,.018,.01);
  } else if (cue === 'deal' || cue === 'reveal') {
    held.box(ivory,0,.063,.046,.265,.333,.021);
    for (let i=0;i<4;i++) held.box(ink,0,.16-i*.04,.06,.19,.011,.01);
    held.drum(crimson,.06,-.033,.061,.045,.01,'z');
  } else {
    held.box(ink,0,-.083,0,.157,.16,.045);
    held.box(role === 'courier'?gold:0x853c2a,0,-.267,0,.493,.314,.18);
    for (const x of [-.156,.156]) held.box(ink,x,-.267,0,.035,.329,.186);
  }
  const prop = held.mesh();
  if(role==='tycoon' && cue==='hail') prop.rotation.y=Math.PI/2;
  // The conductor has already left the money on board.
  prop.visible = ['toast','deal','reveal','slate','hail','board'].includes(cue);
  const clapper = new Parts();
  clapper.box(ink,.29,0,0,.58,.062,.053);
  for (let i=0;i<5;i++) clapper.box(ivory,.06+i*.107,0,.031,.058,.058,.01,-.32);
  const bar = cue === 'slate' ? mount(prop,clapper,-.29,.19,.047) : null;
  return {prop,bar};
}

// Joint origins are in metres from the floor. Local forward is +Z.
export function actor(role: Role, cue: Cue, held = handProp(role,cue)) {
  const look = costume(role), color = (s:string) => parseInt(s.slice(1),16);
  const shirt = color(look.shirt), hair = color(look.hair), skin = color(look.skin), pants = color(look.trousers);
  const root = new T.Group(), body = new Parts(), head = new Parts();
  body.drum(shirt,0,1.19,0,.224,.56,'y',.252);
  body.drum(ink,0,.953,0,.228,.07);
  body.drum(skin,0,1.48,0,.093,.13);
  body.box(gold,0,.95,.229,.092,.054,.014);
  if (role === 'tycoon' || role === 'driver' || role === 'conductor') {
    body.box(ivory,0,1.32,.24,.14,.27,.021);
    body.box(crimson,0,1.285,.261,.052,.326,.018);
  }
  if (role === 'courier') {
    body.box(shirt,0,1.25,-.342,.58,.58,.36);
    body.box(ink,0,1.49,-.342,.594,.04,.37);
    for (const x of [-.163,.163]) body.box(ink,x,1.32,.185,.05,.314,.03);
  }
  if (role === 'bride') {
    body.drum(ivory,0,.64,0,.45,.82,'y',.2);
    head.box(ivory,0,-.16,-.181,.415,.74,.05);
  }
  if (role === 'publican') {
    body.box(0xf7dfb0,0,.91,.222,.367,.48,.047);
    head.drum(hair,0,.114,-.142,.1,.16);
  }
  if (role === 'inspector' || role === 'mechanic') {
    for (const y of [1.08,1.22]) body.drum(ivory,0,y,0,.244,.04);
  }
  head.drum(skin,0,0,0,.137,.327,'y',.165);
  head.drum(hair,0,.15,-.013,.177,.105,'y',.14);
  head.box(hair,0,.027,-.094,.265,.24,.124);
  head.box(skin,0,-.024,.151,.044,.069,.056);
  head.box(0x743b32,0,-.094,.135,.066,.013,.017);
  for (const s of [-1,1]) {
    head.box(ink,s*.064,.019,.139,.028,.03,.021);
    head.box(hair,s*.066,.062,.141,.064,.017,.017,s*.09);
    head.drum(skin,s*.147,-.008,0,.031,.083);
  }
  if (role === 'director' || role === 'tycoon' || role === 'witness') {
    head.box(ink,0,.02,.157,.29,.02,.029);
    for (const s of [-1,1]) head.box(ink,s*.077,.008,.163,.114,.071,.032);
  }
  if (['driver','mechanic','inspector','conductor','courier','tourist'].includes(role)) {
    head.drum(shirt,0,.17,0,.187,.117,'y',.153);
    head.box(role === 'conductor'?ink:shirt,0,.12,.17,.28,.029,.207);
    if (role === 'conductor') head.box(gold,0,.17,.178,.08,.066,.025);
  }
  if (role === 'regular' || role === 'conductor') head.box(hair,0,-.072,.148,.166,.038,.03);
  if (role === 'director') head.drum(ink,0,.156,0,.19,.143,'y',.132);
  if (role === 'tourist') {
    body.box(ink,0,1.19,.28,.26,.15,.1);
    body.drum(0x376484,0,1.19,.352,.059,.074,'z');
  }
  mount(root,body);
  const skull = mount(root,head,0,1.661);
  const limbs = [-1,1].map(s => {
    const thigh = new Parts(), shin = new Parts(), arm = new Parts(), fore = new Parts();
    thigh.drum(pants,0,-.198,0,.094,.463,'y',.113);
    shin.drum(pants,0,-.203,0,.077,.417,'y',.094);
    shin.box(ink,0,-.421,.044,.166,.125,.297);
    arm.drum(shirt,0,-.132,0,.078,.334,'y',.099);
    fore.drum(look.sleeves?shirt:skin,0,-.127,0,.058,.282,'y',.079);
    if(role==='tycoon' && s===-1) {
      fore.drum(gold,0,-.245,0,.082,.046);
      fore.drum(ink,-.082,-.245,0,.033,.014,'x');
    }
    fore.box(skin,0,-.312,0,.112,.145,.133);
    const leg = mount(root,thigh,s*.108,.923);
    const upper = mount(root,arm,s*.285,1.418);
    return {s,leg,knee:mount(leg,shin,0,-.432),upper,hand:mount(upper,fore,0,-.295)};
  });
  const {prop,bar} = held;
  limbs[1].hand.add(prop);
  prop.position.y = -.318;
  function pose(t: number, walk: number, gesture: number) {
    const phase = t*8.2, swing = Math.sin(phase)*walk;
    skull.rotation.y = Math.sin(t*1.35)*.28 - .49*gesture;
    skull.rotation.x = .18*gesture + .045*Math.cos(t*3);
    root.position.y = .036*Math.abs(swing)+.006*Math.sin(t*3);
    for (const {s,leg,knee,upper,hand} of limbs) {
      leg.rotation.x = s*swing*.46;
      knee.rotation.x = Math.max(0,s*Math.cos(phase))*.73*walk;
      upper.rotation.x = -s*swing*.4;
      hand.rotation.x = -.14;
      if (s===1 && ['slate','toast','deal','reveal'].includes(cue)) {
        upper.rotation.x -= .48 + .58*gesture;
        hand.rotation.x -= .7 + .67*gesture;
      }
      if (s===-1) {
        upper.rotation.x -= gesture*(cue==='hail'||cue==='miss'?2.63:1.04);
        upper.rotation.z = -gesture*(.41+.21*Math.sin(t*10));
        hand.rotation.x -= .25*gesture;
        if(role==='tycoon' && cue==='hail') {
          upper.rotation.x=-.26*gesture+swing*.4;
          upper.rotation.z=.1*gesture;
          hand.rotation.x=-.14-1.94*gesture;
          hand.rotation.z=.57*gesture;
        }
      }
    }
    prop.rotation.x = -limbs[1].upper.rotation.x-limbs[1].hand.rotation.x;
    if (bar) bar.rotation.z = .51*(1-ease((t-2.15)*6));
  }
  return {root,pose};
}

function glass() {
  return new T.MeshPhongMaterial({color:0x50687a, transparent:true, opacity:.38, depthWrite:false,
    side:T.DoubleSide, shininess:95, specular:0xcccccc});
}
function paintedBody(source:T.BufferGeometry, paint:number) {
  const g = source.clone(), c = new T.Color(paint);
  const {color,painted} = g.attributes;
  for (let i=0;i<color.count;i++) if (Math.floor(painted.getX(i))%16===1) color.setXYZ(i,c.r,c.g,c.b);
  const finish = new T.MeshPhongMaterial({vertexColors:true, shininess:35, specular:0x393939});
  const shell = new T.Mesh(g,g.groups.length ? [finish,glass()] : finish);
  shell.castShadow = shell.receiveShadow = true;
  return shell;
}

type Body = Awaited<ReturnType<typeof filmBody>>;
type Tram = Awaited<ReturnType<typeof filmTram>>;
export function vehicle(id: string, type: string, paint: number, detail?:Body, tram?:Tram, at?:FilmPlace) {
  const root = new T.Group();
  if (tram) {
    const body = new T.Mesh(tram.body.clone(),new T.MeshPhongMaterial({vertexColors:true,shininess:28}));
    body.castShadow = body.receiveShadow = true;
    root.add(body,new T.Mesh(tram.glass.clone(),glass()));
    for (const display of tram.displays) root.add(new T.Mesh(display.clone(),tramDestination(at?.ref ?? '22',at?.direction ?? 'Bílá Hora',true).clone()));
    if (id!=='mind-the-gap') {
      // The case is on the window seat behind the glass.
      const seat = new Parts();
      seat.rounded(0x802523,1.66,1.73,.79,.96,.14,.64,.06);
      seat.rounded(0xa03731,1.66,2,.52,.96,.63,.1,.05);
      seat.drum(0x353238,1.66,1.28,.79,.055,.82);
      mount(root,seat);
    }
  } else if (type === 'tram') {
    const b = new Parts();
    b.box(crimson,0,.81,0,10.6,1.03,2.4);
    b.box(ivory,0,2.14,0,10.6,1.66,2.4);
    b.box(ink,0,3.04,0,10.32,.15,2.35);
    for (let i=-4;i<=4;i++) {
      if (i===1 || i===2) continue;
      b.box(0x26374a,i*1.126,2.14,0,1.02,1.26,2.43);
    }
    // A cutaway into the passenger compartment. The case goes with the tram.
    b.box(0x253447,1.66,2.14,1.21,2.17,1.26,.03);
    b.box(0x843334,1.66,2.05,1.244,1.78,.67,.085);
    b.box(0xbb4939,1.66,1.78,1.32,1.78,.12,.19);
    for(const x of [.67,2.65]) b.drum(gold,x,2.13,1.31,.033,1.28);
    for (const x of [-4.5,0,4.5]) {
      b.box(ink,x,1.53,1.22,1.06,2.41,.03);
      for (const side of [-1,1]) b.box(gold,x+side*.263,1.53,1.248,.484,2.31,.025);
      for (const side of [-1,1]) b.box(0x304456,x+side*.263,1.79,1.27,.382,1.56,.025);
    }
    for (const x of [-3.61,-2.61,2.61,3.61]) b.drum(ink,x,.384,0,.384,1.97,'z');
    for (const side of [-1,1]) {
      b.box(0x253642,side*5.31,2.13,0,.04,1.31,2.35);
      b.drum(ivory,5.34,.88,side*.82,.14,.08,'x');
      b.box(ink,-2,3.56,side*.23,2.19,.067,.067,-.43);
      b.box(ink,-2,4.42,side*.23,2.19,.067,.067,.43);
    }
    b.box(ink,-1,4.87,0,.12,.064,1.9);
    mount(root,b);
  } else {
    // Geometry belongs to the city pool. Only tint a private copy.
    const shell = paintedBody(detail?.body ?? carGeometry(type),paint);
    root.add(shell);
    if (id === 'moving-day' && detail?.open) {
      root.add(rentalLivery(shell.geometry));
      // The briefing and gameplay both start with the regular closed van.
      shell.name = 'van-closed';
      const open = paintedBody(detail.open,paint);
      open.name = 'van-open';
      root.add(open);
    }
    const gear = fittings(id);
    if (gear) { gear.position.y = id === 'moving-day' ? 0 : TYPES[type].H; root.add(gear); }
  }
  return root;
}

function street(scene:T.Scene, snowy:boolean, tram:boolean, id:string) {
  const b = new Parts();
  b.box(snowy?0x9caab9:0x40394a,0,-.12,0,82,.2,36);
  b.box(snowy?ivory:0x716374,0,-.04,5,80,.08,9);
  for (let x=-25;x<26;x+=2) b.box(ivory,x,.002,.58,1.91,.04,.17);
  for (const z of [-2.26,-.74]) {
    b.box(tram?0xb4abab:ivory,0,-.015,z,80,.026,.067);
    if (tram) b.box(ink,0,4.9,z,80,.029,.026);
  }
  if (id==='welcome-to-prague' || id==='airport-wars') {
    // The rank looks across the apron towards the control tower.
    b.box(0x696679,0,-.17,-19,94,.29,29);
    for(let i=-16;i<=16;i++) {
      b.box(0x697584,i*2,.68,-6,.043,1.36,.06);
      b.box(gold,i*2,.002,-9,1.34,.021,.12);
    }
    for(const y of [.48,1.3]) b.box(0x9ca5b1,0,y,-6,66,.055,.072);
    b.drum(0xb7ada1,6,3,-23,1.12,6);
    b.drum(0x35384b,6,6.37,-23,1.42,.85,'y',2.03);
    b.drum(0x25445c,6,7.44,-23,2.03,1.31,'y',2.42);
    b.drum(0xece2d2,6,8.17,-23,2.57,.18);
    b.drum(ink,6,9.24,-23,.048,2);
    b.drum(crimson,6,10.26,-23,.137,.182);
    for(const x of [-16,21]) {
      b.box(0x344961,x,2,-23,21,4,4);
      b.box(ivory,x,4.14,-23,21.5,.32,4.76);
      for(let i=-10;i<=10;i++) b.box(0x8497a7,x+i,2,-20.97,.075,4,.09);
    }
  } else if (['gone-in-60','moving-day','first-snow','keg-almighty','quiet-on-set','italian-job'].includes(id)) {
    // Brick workshops with roll-up doors and a sawtooth roof.
    for(let i=-3;i<=3;i++) {
      const x=i*7;
      b.box(0x854031,x,2.66,-11,7,5.32,7);
      b.box(0x273446,x,5.33,-11,7,.25,7.8);
      b.box(0x33404a,x,5.98,-10.9,7.28,.19,7.64,.186);
      b.box(0x243241,x,1.91,-7.43,5,3.82,.21);
      for(let j=0;j<13;j++) b.box(0x52626d,x,j*.26+.16,-7.31,4.81,.232,.08);
      for(let j=-2;j<=2;j++) b.box(0xffcc79,x+j,4.51,-7.45,.84,.68,.18);
      for(const sign of [-1,1]) {
        b.drum(gold,x+sign*2.7,.5,-6.82,.11,1);
        b.drum(ink,x+sign*2.7,.71,-6.82,.115,.22);
      }
    }
  } else {
    const walls = [0x9a5845,0x645469,0x456372,0xc78258,0x816580];
    for (let i=-5;i<=5;i++) {
      const x=i*6, h=7+(i*i%4)*1.5;
      b.box(walls[(i+5)%5],x,h/2,-10,5.96,h,6);
      b.box(0x412f41,x,h,-9.95,6.1,.38,6.36);
      b.box(0x282133,x,1.4,-6.94,1.43,2.8,.15);
      for (const dx of [-2,0,2]) for (let j=0;j<h-1;j+=2.8) {
        if (!dx&&!j) continue;
        const y=j+1.6;
        b.box((i+j+dx)%3>0?0xffbe6d:0x343043,x+dx,y,-6.96,.98,1.68,.17);
        b.box(ink,x+dx,y,-6.856,.048,1.68,.056);
        b.box(ivory,x+dx,y-.9,-6.83,1.23,.1,.33);
      }
      for (let j=-2;j<=2;j++) b.box(j%2?ivory:crimson,x+j*.5,2.86,-6.45,.5,.12,1.28);
    }
  }
  for(const x of [-6.4,4.4,14.4]) {
    b.drum(ink,x,2.16,.85,.084,4.32);
    b.drum(ink,x,.468,.85,.19,.936,'y',.116);
    b.drum(0xffdf8b,x,4.62,.85,.19,.61,'y',.323);
    b.drum(ink,x,5.06,.85,.42,.3,'y',.047);
  }
  mount(scene,b);
}

// Shots that depend on the exact story, separate from the shared street blocking.
type ActorFactory = (role: Role, cue: Cue) => ReturnType<typeof actor>;
const lineups: Record<string,Role[]> = {
  'last-delivery':['publican','driver','courier'], 'luxury-living':['publican','mechanic','tycoon'],
  suitcase:['tourist','witness','inspector'],
};
const runnersCast: Role[] = ['driver','tourist','courier','conductor'];
function insert(scene:T.Scene, id:string, bag:T.Mesh, actor:ActorFactory) {
  const roles = lineups[id];
  if (roles) {
    const line = roles.map(role => actor(role,'count'));
    for (const a of line) scene.add(a.root);
    return (t:number) => {
      line.forEach(({root,pose},i)=>{
        const advance=ease((t-3.1-i*.4)/1.44);
        root.position.set(.66+i*1.14,0,.96-2.27*(1-advance));
        root.rotation.y=-.55;
        root.visible=t>3.32;
        pose(t+i,Math.sin(advance*Math.PI),ease((t-4.46-i*.49)*3)*.51);
      });
    };
  }
  if (['paper-trail','historical-accident','public-consultation','missing-billion','keep-the-change'].includes(id)) {
    const pages = Array.from({length:16},(_,i)=>{
      const b=new Parts();
      b.box(ivory,0,0,0,.28,.391,.008);
      for(let j=0;j<4;j++) b.box(ink,0,.12-j*.05,.005,.209,.012,.003);
      b.drum(i%2?crimson:gold,.056,-.109,.006,.052,.004,'z');
      return mount(scene,b);
    });
    if(id==='historical-accident') bag.visible=false;
    return (t:number) => {
      pages.forEach((p,i)=>{
        const age=t-1.6-i*.119;
        p.visible=age>0;
        p.position.set(-1.04+age*(1.46+i%4*.25),1.24+Math.sin(age*2+i*.1)*.84+age*.16,1.43+.64*Math.cos(i));
        p.rotation.set(age*3.13,i+age,age*2.7);
      });
    };
  }
  if (id==='do-not-open'||id==='thirty-minutes'||id==='return-to-sender') {
    const b=new Parts();
    b.box(0xc17b3d,0,.241,0,.68,.48,.56);
    b.box(0xe9b870,0,.24,0,.128,.487,.568);
    b.box(ivory,.169,.301,.283,.174,.159,.008);
    for(let i=0;i<6;i++) b.box(ink,.117+i*.02,.278,.289,.009,.071,.003);
    const parcel=mount(scene,b);
    bag.visible=false;
    return (t:number)=>{
      const u=clamp((t-1.8)/.57), vibrate=id==='do-not-open'?Math.sin(52*t)*Math.sin(3*t)*.059:0;
      parcel.position.copy(bag.position);
      parcel.rotation.z=id==='return-to-sender'?bag.rotation.z:vibrate;
      if(id==='thirty-minutes') parcel.position.set(-.6+u*1.26,1.5*(1-u*u),1.1);
    };
  }
  if (id==='welcome-to-prague'||id==='airport-wars') {
    const b=new Parts();
    b.drum(ivory,0,0,0,.39,6.9,'x');
    b.drum(ivory,3.8,0,0,.07,.7,'x',.39);
    b.box(crimson,-3.1,.65,0,.79,1.77,.115,.38);
    b.box(0xbcbfd1,-.28,0,0,.89,.12,7.2);
    b.box(ivory,-2.83,.21,0,.52,.11,2.4);
    for(const z of [-1.47,1.47]) b.drum(crimson,.12,-.29,z,.296,1.27,'x');
    for(let i=-6;i<7;i++) b.box(ink,i*.44,.09,.38,.16,.17,.04);
    const plane=mount(scene,b);
    return (t:number)=>{plane.position.set(t*13-20,2.43+t*1.72,-15);plane.rotation.z=.147;};
  }
  if (id==='runaway-bride') {
    const flowers=new Parts();
    for(let i=0;i<12;i++){
      const x=.126*Math.cos(i*2.39), z=.126*Math.sin(i*2.39);
      flowers.drum(0x235c41,x*.5,.135,z*.5,.012,.299);
      flowers.drum(i%2?ivory:crimson,x,.308,z,.093,.147,'y',.118);
    }
    const bouquet=mount(scene,flowers);
    return (t:number)=>{
      const u=clamp((t-2.16)/1.46);
      bouquet.visible=t>2.16;
      bouquet.position.set(-1.56+u*4.04,1.5*(1-u)+5.8*u*(1-u)+.164,1.96);
      bouquet.rotation.z=u*-7.81;
    };
  }
}

// The same table fills up as the quiz team grows. Each newcomer raises
// the first glass, then the others answer down the line.
function pubTable(scene:T.Scene, team:Role[], actor:ActorFactory, terrace:boolean) {
  const b=new Parts(), oak=0x86462b, green=0x185144;
  if (!terrace) {
    b.box(oak,0,-.055,0,16,.1,18);
    b.box(green,0,2,-2.4,16,5,.14);
    for(let i=-16;i<=16;i++) b.box(i%2?0x5d301e:0x68351c,i*.4,.65,-2.28,.39,1.3,.12);
    b.box(gold,0,1.29,-2.25,14,.035,.15);
    for(const x of [-4,-2,0,2,4]) {
      b.box(oak,x,2.1,-2.25,1.52,1.19,.12);
      b.box(ink,x,2.1,-2.17,1.38,1.06,.08);
      for(let i=-3;i<=3;i++) b.box(ivory,x+i*.14,2.14,-2.12,.025,.41,.026,-.1);
      b.drum(gold,x,3.54,-.63,.02,1.6);
      b.drum(green,x,2.76,-.63,.37,.31,'y',.11);
      b.drum(0xffdf8b,x,2.58,-.63,.27,.12);
    }
  }
  b.box(oak,0,.91,.85,7,.13,.78);
  b.box(0x5d301e,0,.44,.85,6.85,.88,.68);
  for(let i=-3;i<=3;i++) {
    b.drum(ivory,i,.987,.87,.13,.018);
    b.drum(gold,i,1.1,.87,.079,.21);
    b.drum(ivory,i,1.22,.87,.083,.05);
  }
  mount(scene,b);
  const mates=team.map((role,i)=>{
    const a=actor(role,'toast');
    a.root.position.x=(i-(team.length-1)/2)*.98;
    scene.add(a.root);
    return a;
  });
  return (t:number,camera:T.PerspectiveCamera)=>{
    const span=team.length-1;
    const wide=ease((t-.65)/2.3);
    const focus=span*.49*(1-wide);
    mates.forEach(({root,pose},i)=>{
      const start=(span-i)*.32;
      root.rotation.y=-.12*root.position.x;
      pose(t+i*.6,0,ease((t-start)/.65)*(1-ease((t-start-2.8)/1.4)));
    });
    const depth=Math.max(3.2,(span*.98+1.6)*1.8/camera.aspect);
    camera.position.set(focus+.4*Math.sin(t*.6),1.69,3.2+wide*(depth-3.2));
    camera.lookAt(focus,1.36,.1);
  };
}

const companion = (id:string,cue:Cue,type:string) => id==='keg-almighty' ? 'van' : cue==='chase' ? 'sedan' : type;
let renderer:T.WebGLRenderer | undefined;
type Location = Awaited<ReturnType<typeof filmLocation>>;
export function project(id: string, title: string, world?:TileWorld, at?:FilmPlace) {
  const round = id==='beer-team' ? beerCast.length : id.startsWith('beer-') ? beerCast.findIndex(r=>'beer-'+r===id)+1 : 0;
  const reel: typeof reels[string] = round ? [beerCast[round-1],'','toast',0] : reels[id];
  if (!reel) return;
  const [role,type,cue] = reel;
  const r = renderer ??= new T.WebGLRenderer({antialias:true,alpha:false,stencil:true});
  r.shadowMap.enabled=true;
  const team = beerCast.slice(0,round);
  const roles = round ? team : id==='marathon-start' ? runnersCast : [role,...(lineups[id] ?? [])];
  const other = companion(id,cue,type);
  const types = !type || type==='tram' || id.startsWith('marathon-') ? [] : [...new Set([type,other])];
  const controller = new AbortController();
  let stop: (()=>void) | undefined;
  // Don't start the action clock until the cast and the featured body are in.
  // Skipping a briefing while a model is decoding must never reopen its film.
  void Promise.all([
    filmCast(r,roles),
    Promise.all(types.map(async key => [key,await filmBody(key,id==='moving-day')] as const)),
    type==='tram' ? filmTram() : undefined,
    world && at ? filmLocation(world,at,type==='tram',controller.signal,cue==='snow').catch(error=>{
      if (!controller.signal.aborted) console.warn('Film location unavailable',error);
    }) : undefined,
  ]).then(([cast,bodies,tram,location])=>{
    if (controller.signal.aborted) { cast.dispose(); location?.dispose(); return; }
    const models = new Map(bodies);
    const makeActor = (role:Role,cue:Cue) => {
      const {prop,bar} = handProp(role,cue);
      const person = cast.actor(role,cue,prop);
      if (!person) return actor(role,cue,{prop,bar});
      return {root:person.root, pose(t:number,walk:number,gesture:number) {
        person.pose(t,walk,gesture);
        if (bar) bar.rotation.z = .51*(1-ease((t-2.15)*6));
      }};
    };
    const end = play(r,id,title,reel,team,makeActor,models,tram,location || undefined,at);
    stop = () => { end(); cast.dispose(); };
  }).catch(error => console.warn('Mission film unavailable',error));
  return () => { controller.abort(); stop?.(); };
}

function play(r:T.WebGLRenderer,id:string,title:string,reel:typeof reels[string],team:Role[],
  actor:ActorFactory,models:Map<string,Body>,tram:Tram,location:Location,at?:FilmPlace) {
  const [role,type,cue,paint] = reel;
  const scene = new T.Scene(), camera = new T.PerspectiveCamera(33,1,.04,location ? 155 : 80);
  scene.background = new T.Color(cue==='snow'?0xbacbdf:0xf9aa79);
  scene.fog = new T.FogExp2(cue==='snow'?0xbacbdf:0xad706d,.047);
  scene.add(new T.HemisphereLight(0xfff0ec,0xa79bbe,1.68));
  const sun = new T.DirectionalLight(cue==='snow'?0xebf5ff:0xffd79c,2.32);
  sun.position.set(6,9,3);
  sun.castShadow = true;
  Object.assign(sun.shadow.camera,{left:-7,right:7,bottom:-5,top:6,near:1,far:28});
  sun.shadow.mapSize.set(1024,1024);
  sun.shadow.normalBias=.018;
  scene.add(sun);
  if (location) {
    scene.background = new T.Color(cue==='snow' ? 0xcbd6e1 : 0xb5d5ef);
    scene.fog = new T.Fog(scene.background, cue==='snow' ? 65 : 28, cue==='snow' ? 150 : 90);
    scene.add(location.root);
  }
  const toast = team.length ? pubTable(scene,team,actor,!!location) : null;
  if (!toast && !location) street(scene,cue==='snow',type==='tram',id);
  const lead = toast || id==='marathon-start' ? {root:new T.Group(),pose() {}} : actor(role,cue);
  const hero = toast || id.startsWith('marathon-') ? new T.Group() : vehicle(id,type,paint,models.get(type),tram,at);
  scene.add(lead.root,hero);
  const convoy = cue==='rally'||cue==='chase'||cue==='reveal'||cue==='count';
  const cars = convoy ? Array.from({length:cue==='count'?4:cue==='rally'?2:1},(_,i)=>{
    const key = companion(id,cue,type);
    const car = vehicle(id,key,id==='italian-job'?[ivory,0x2257c1][i]:cue==='chase'?ink:paint,models.get(key));
    scene.add(car);
    return car;
  }):[];
  const baggage = new Parts();
  const chair = hero.getObjectByName('moving-chair-0');
  if (chair) scene.add(chair);
  baggage.box(0x76381f,0,.23,0,.73,.46,.24);
  baggage.box(ink,0,.49,0,.24,.079,.049);
  for(const x of [-.215,.215]) baggage.box(gold,x,.23,0,.044,.48,.255);
  const bag = mount(scene,baggage);
  bag.visible=!chair && ['drop','case','miss','deal'].includes(cue);
  const action = insert(scene,id,bag,actor);
  const runners = id==='marathon-start' ? Array.from({length:15},(_,i)=>{
    const runner=actor(runnersCast[i%runnersCast.length],'run');
    scene.add(runner.root);
    return runner;
  }) : [];
  if(runners.length) {
    const arch=new Parts();
    for(const z of [-3.6,.6]) arch.box(crimson,0,1.7,z,.38,3.4,.38);
    arch.box(ink,0,3.55,-1.5,.4,.65,4.6);
    for(let i=0;i<10;i++) arch.box(i%2?gold:ivory,0,3.55,-3.3+i*.4,.43,.43,.37);
    mount(scene,arch);
  }
  if(id==='marathon-arrival') {
    const door=new Parts();
    door.box(ink,1,1.65,-2,2.4,3.3,.24);
    for(const x of [.48,1.52]) {
      door.box(0x38677e,x,1.54,-1.86,.97,2.99,.05);
      door.box(gold,x,1,-1.79,.65,.065,.09);
    }
    mount(scene,door);
  }
  const flakes = new Parts();
  if(cue==='snow') for(let i=0;i<650;i++) flakes.box(ivory,Math.sin(i*353)*9,(i*1.311)%12,Math.cos(i*213)*6,.026,.039,.025);
  const snow = cue==='snow'?mount(scene,flakes):null;
  const frame = document.createElement('div'), label=document.createElement('span');
  frame.className='job-film';
  if (location) frame.dataset.location=location.name ?? at?.name ?? 'Praha';
  label.textContent=title;
  frame.append(r.domElement,label);
  document.body.append(frame);
  const start = performance.now(), still=matchMedia('(prefers-reduced-motion: reduce)').matches;
  let raf=0,last=-100,w=0,h=0;
  function draw(now:number) {
    const t=still?3.6:Math.min(8,(now-start)/1000);
    if(t<8&&!still) raf=requestAnimationFrame(draw);
    if(now-last<33 && t<8) return;
    last=now;
    const width=frame.clientWidth,height=frame.clientHeight;
    if(!width||!height)return;
    if(width!==w||height!==h){
      w=width; h=height;
      const ratio=Math.min(1.5,devicePixelRatio,1600/w);
      r.setSize(w*ratio,h*ratio,false);
      camera.aspect=w/h;
      camera.updateProjectionMatrix();
    }
    const rush=['chase','count','rally','miss'].includes(cue), arrive=ease(t/2.6);
    const departure=Math.max(0,t-(cue==='board'?5.41:3.34));
    const pass=rush||cue==='board'?departure*ease(departure/1.76):0;
    hero.position.set((arrive-1)*7+pass*6,0,-1.5);
    // Keep the frame on the crew at the end of the convoy pass.
    if(cue==='rally'||cue==='count') hero.position.x = Math.min(hero.position.x, 5.45*cars.length);
    if(cue==='snow'){
      hero.rotation.y=.64*Math.sin(arrive*Math.PI);
      snow!.position.set(.42*t,-.73*t,0);
    }
    if (tram && cue==='board') {
      const open = ease((t-2.2)/.7)*(1-ease((t-5.15)/.55));
      for (const part of hero.children) if (part instanceof T.Mesh && part.morphTargetInfluences)
        part.morphTargetInfluences[0] = open;
    }
    cars.forEach((car,i)=>{
      car.position.set(hero.position.x-(i+1)*5.45,0,cue==='reveal'?-1.5:-4.43);
    });
    const approach=ease(t/1.94),depart=cue==='board'?ease((t-3.5)/2):0;
    lead.root.position.set(-1.28-(1-approach)*1.74+depart*1.28,0,1.76-depart*1.85);
    lead.root.rotation.y=1.46-1.09*approach+depart*2.52;
    lead.root.visible=depart<.97;
    lead.pose(t,Math.sin(approach*Math.PI)+Math.sin(depart*Math.PI),ease((t-1.4)/.74)*(1-ease((t-4)/1.8)));
    if(runners.length) {
      hero.visible=lead.root.visible=false;
      runners.forEach((runner,i)=>{
        runner.root.rotation.y=Math.PI/2;
        runner.root.position.set(-7+(t*(3.28+i%3*.15)+i*2.7)%14,0,-3+i%3*1.28);
        runner.pose(t*1.4+i,1.48,0);
      });
    }
    if(id==='marathon-arrival') {
      hero.visible=false;
      const go=ease((t-3.1)/3.3);
      lead.root.position.set(-1.28+go*2.28,0,1.76-go*3.48);
      lead.root.rotation.y=.37+2.25*ease((t-2.9)/.75);
      lead.pose(t,Math.sin(go*Math.PI),Math.sin(Math.PI*ease((t-1.6)/1.5)));
      lead.root.visible=go<.99;
    }
    const fall=clamp((t-1.46)/.67);
    bag.position.set(cue==='drop'?-.32+fall*1.4:cue==='miss'?hero.position.x+1.66:.32,
      cue==='drop'?1.91*(1-fall*fall)+Math.abs(Math.sin((t-2.13)*12))*.24*fall*Math.exp(-4*Math.max(0,t-2.13)):cue==='miss'?1.8:0,
      cue==='miss'?hero.position.z+(tram ? .86 : 1.4):1.04);
    bag.rotation.z=cue==='drop'?Math.PI*2*fall:0;
    action?.(t);
    const narrow=Math.max(1,1.85/camera.aspect);
    if(t<1.86){
      camera.position.set(5-t*1.23,1.05+t*.58,8.26*narrow);
      camera.lookAt(-1.57,id==='welcome-to-prague'||id==='airport-wars'?2.04:1.23,0);
    }else if(t<3.36){
      if((cue==='drop' && id!=='historical-accident')||cue==='case'||cue==='miss'){
        camera.position.set(bag.position.x+1.47,1.32,bag.position.z+3.1*narrow);
        camera.lookAt(bag.position.x,bag.position.y+.35,bag.position.z);
      }else{
        camera.position.set(-.42,1.51,3.93*narrow);
        camera.lookAt(-1.2,1.37,1.71);
      }
    }else{
      const wide=cue==='count'||cue==='rally', zoom=ease((t-3.36)/4.64);
      camera.position.set(4.3-zoom*3,wide?5.7:2.24-zoom*.7,(wide?12:8.9-zoom*1.62)*narrow);
      camera.lookAt(wide?-2.8:cue==='deal'?.55:-.49,1.18,wide?-2:.53);
    }
    if (location && cue==='snow' && (t<1.86 || t>=3.36)) {
      // Look southeast from the parking lot towards the stadium facade.
      camera.position.set(-5.4+t*.28,1.2+arrive*.65,7.3*narrow);
      camera.lookAt(.15,1.3,-1);
    }
    if(runners.length) {
      camera.position.set(6-t*.55,1.24+t*.38,6*narrow);
      camera.lookAt(0,1.32,-1.3);
    }
    if (chair) {
      // A low tracking shot, a close-up of the loose load, then the
      // chair in the foreground as the van brakes further down the street.
      const doors = clamp((t-2.1)/.51);
      openRearDoors(hero,doors);
      hero.getObjectByName('van-closed')!.visible = !doors;
      hero.getObjectByName('van-open')!.visible = doors > 0;
      hero.getObjectByName('moving-chair-1')!.parent!.visible = doors > 0;
      chair.visible = doors > 0;
      const launch = 3.25, air = Math.max(0,t-launch), skid = Math.max(0,air-.43);
      const slip = clamp((t-launch+.62)/.62);
      const travel = Math.max(0,t-1.6);
      hero.position.x = travel < 2 ? travel*travel : 4+4*(1-Math.exp(2-travel));
      const roll = clamp(air/.43);
      const jolt = Math.sin(skid*16)*Math.exp(-5*skid);
      chair.position.set(
        air ? 1.65**2 + chairX - slideLength + .55*roll + .34*(1-Math.exp(-4*skid))
          : hero.position.x + chairX - slideLength*slip*slip,
        chairY - (chairY - .25)*roll*roll + .41*Math.abs(jolt),
        hero.position.z + chairZ(0) + .62*roll);
      chair.rotation.set(0,.37*roll,Math.PI*.5*roll+.24*jolt);
      lead.root.position.set(-1.6,0,1.3);
      lead.root.rotation.y=2.3;
      lead.pose(t,0,ease((t-3.68)/.5));
      if (t < 2.3) {
        camera.position.set(-6.3+t*1.25,1.15+t*1.11,hero.position.z+7*narrow);
        camera.lookAt(-.6,1.8,-1);
      } else if (t < 4.38) {
        camera.position.set(chair.position.x-3.13,chair.position.y+.43-roll*.17,hero.position.z+.32*narrow);
        camera.lookAt(chair.position.x+.3,chair.position.y+.13,hero.position.z+roll*.81);
      } else {
        camera.position.set(-4.1,.38+(t-4.38)*.17,4.52*narrow);
        camera.lookAt(.95,1.11,-.31);
      }
    }
    if(toast) { lead.root.visible=false; toast(t,camera); }
    // Retain the authored movements above the local ground on sloping streets.
    if (location) {
      const lifted: [T.Object3D,number][] = [];
      for (const obj of scene.children) {
        if (obj===location.root || obj instanceof T.Light || !obj.visible) continue;
        const {x,y,z}=obj.position;
        lifted.push([obj,y]);
        obj.position.y += location.height(x,z);
        if (obj===hero || cars.some(car=>obj===car))
          obj.rotation.z = Math.atan2(location.height(x+1.6,z)-location.height(x-1.6,z),3.2);
      }
      r.render(scene,camera);
      for (const [obj,y] of lifted) obj.position.y=y;
    } else r.render(scene,camera);
  }
  function resize() { last = -100; cancelAnimationFrame(raf); draw(performance.now()); }
  window.addEventListener('resize',resize);
  try { draw(start); } catch (error) { close(); throw error; }
  return close;
  function close() {
    cancelAnimationFrame(raf);
    window.removeEventListener('resize',resize);
    frame.remove();
    location?.dispose();
    scene.traverse(obj=>{
      if (obj instanceof T.SkinnedMesh) {
        obj.skeleton.dispose();
        if (obj.userData.dye) obj.material.dispose();
      }
      else if (obj instanceof T.Mesh) {
        obj.geometry.dispose();
        for (const material of Array.isArray(obj.material) ? obj.material : [obj.material]) material.dispose();
      }
    });
    sun.shadow.dispose();
    r.renderLists.dispose();
  };
}
