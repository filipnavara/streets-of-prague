import { Vector3 } from 'three';
import type { Car } from './car.ts';
import { BURNING } from './fire.ts';
import { t } from './i18n.ts';
import { looseFurniture } from './looseFurniture.ts';
import { apart, type MissionWorld, type Run, type Spot, type Step, type Text } from './missions.ts';

// Three dining chairs, one across each third of the cargo bay. The origin of
// each model is its seat, roughly the centre of its collision box.
export const upholstery = [0xc84331, 0x278281, 0xedaa37];
export const chairX = -2.13, chairY = 1.135, slideLength = .85;
export const chairZ = (i: number) => [.55, -.55, 0][i];
const key = 'moving-day-chair';

function release(car: Car, index: number) {
  const x = chairX - slideLength, z = chairZ(index);
  const cos = Math.cos(car.h), sin = Math.sin(car.h);
  const level = car.level ?? 0;
  const ground = car.gz ?? looseFurniture.world?.ground(car.x, car.y, level) ?? 0;
  const middle = new Vector3(car.x + cos*x + sin*z, ground + chairY, -(car.y + sin*x - cos*z));
  const body = looseFurniture.launch({
    tile: key, from: [middle.x, -middle.z], middle, level, ground,
    half: new Vector3(.26, .49, .26), mass: 8, sound: 'timber',
    ang: car.h, speed: 0, put() {}, // MissionRack reads the body directly, including after it settles.
  });
  // Carry the van's velocity, including the tail swinging out in a turn.
  const side = car.w * x;
  body.v.set(car.vx - 4*cos - side*sin, .25, -car.vy + 4*sin - side*cos);
  body.q.setFromAxisAngle(new Vector3(0,1,0), car.h);
  body.w.set(3.4*sin, car.w, 3.4*cos);
  return body;
}

export interface MovingLoad {
  lost: number;
  sway: number;
  doors: number;
  slide: number;
  body?: ReturnType<typeof release>;
  // Once lifted, the chair follows the player's hand until the second interaction.
  held: boolean;
  lift: number;
  reload: number;
  needsClosing: boolean;
}

// Check the assigned van even before boarding and while retrieving a chair.
export function vanFailure(run: Run): Text | undefined {
  const van = run.cargo ?? run.mark;
  if (!van) return;
  if (van.burnt || van.damage >= BURNING) return ['The car is a wreck'];
  if (van.overturned) return ['The van overturned'];
}

export function movingDay(to: Spot): Step {
  const load: MovingLoad = { lost: 0, sway: 0, doors: 0, slide: 0, held: false, lift: 0, reload: 0, needsClosing: false };
  let damage = 0, elapsed = 0;
  let van: Car;
  const rear = () => {
    const d = van.spec.L/2 + .65;
    return { name: '', x: van.x - d*Math.cos(van.h), y: van.y - d*Math.sin(van.h) };
  };
  const fallen = () => ({ name: '', x: load.body!.p.x, y: -load.body!.p.z });
  const pickup = {
    label: 'Pick up chair',
    near: (w: MissionWorld) => elapsed > 1 && load.body!.v.length() < 2 &&
      apart(w.me(), fallen()) < 2 && w.canReachContact(fallen()),
    take() {
      looseFurniture.dropBodies(key);
      load.held = true;
      load.lift = 0;
    },
  };
  const atRear = (w: MissionWorld) => van.speed < 1 &&
    apart(w.me(), rear()) < 1.4 && w.canReachContact(rear());
  const putBack = {
    label: 'Load chair into van',
    near: (w: MissionWorld) => load.lift === 1 && atRear(w),
    take() { load.reload = .001; },
  };
  const closeDoors = {
    label: 'Close rear doors',
    near: atRear,
    take() { load.needsClosing = false; },
  };
  return {
    get handoff() {
      if (load.needsClosing) return closeDoors;
      if (!load.body || load.reload) return undefined;
      return load.held ? putBack : pickup;
    },
    begin(run) {
      run.moving = load;
      van = run.cargo!;
      damage = van.damage;
    },
    at: () => load.held || load.needsClosing ? rear() : load.body ? fallen() : to,
    end: () => looseFurniture.dropBodies(key),
    goal: w => load.needsClosing ? ['Close the rear doors of the van']
      : load.reload ? ['Loading the chair…']
      : load.held ? ['Carry the chair to the back of the van']
      : load.body ? [w.onFoot() ? 'Walk to the fallen chair and pick it up' : 'Get out to collect the chair or drive on and lose 250 Kč']
      : ['Deliver the furniture to {name}', { name: to.name }],
    tick(run, w, dt) {
      const failure = vanFailure(run);
      if (failure) return failure;
      const c = run.cargo!;
      const corner = c.w * c.speed;
      load.sway += (Math.max(-1, Math.min(1, corner / 9)) - load.sway) * Math.min(1, dt * 8);
      const body = load.body;
      const open = !!body || !!load.slide || load.needsClosing;
      load.doors = Math.min(1,Math.max(0,load.doors + (open ? dt : -dt) / .42));
      if (body) {
        elapsed += dt;
        const distance = Math.hypot(c.x - body.p.x, c.y + body.p.z);
        if (load.reload) {
          load.reload = Math.min(1, load.reload + dt / .95);
          if (load.reload === 1) {
            load.body = undefined;
            load.reload = load.lift = 0;
            load.held = false;
            load.needsClosing = true;
            damage = c.damage;
            w.banner(t('Furniture loaded again'));
          }
        } else if (load.held) {
          load.lift = Math.min(1, load.lift + dt / .43);
        } else if (distance > 70) {
          looseFurniture.dropBodies(key);
          load.body = undefined;
          run.pay = Math.max(100, run.pay - 250);
          w.banner(t(['That was my chair!', 'Another chair?!', 'I’m moving back in with Mum.'][load.lost++]), true);
        }
      } else if (load.slide > 0) {
        if (load.doors === 1) load.slide = Math.min(1, load.slide + dt / .42);
        if (load.slide === 1) {
          load.body = release(c, load.lost);
          load.slide = elapsed = 0;
        }
      } else if (!load.doors && load.lost < upholstery.length && (c.damage > damage + 3 || Math.abs(corner) > 9)) {
        load.slide = dt;
        damage = c.damage;
        w.banner(t('The back doors flew open!'), true);
      }
      return w.car() === c && !load.body && !load.slide && !load.doors && apart(c, to) < 20 && c.speed < 1;
    },
  };
}
