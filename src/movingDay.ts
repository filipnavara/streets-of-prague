import { Vector3 } from 'three';
import type { Car } from './car.ts';
import { t } from './i18n.ts';
import { looseFurniture } from './looseFurniture.ts';
import { apart, type Spot, type Step } from './missions.ts';

// Three dining chairs, one across each third of the rear rack. The origin of
// each model is its seat, roughly the centre of its collision box.
export const upholstery = [0xc84331, 0x278281, 0xedaa37];
export const chairX = -1.76, chairY = .61, slideLength = 1.22;
export const chairZ = (i: number) => [.61, -.61, 0][i];
const key = 'moving-day-chair';

function release(car: Car, index: number) {
  const x = chairX - slideLength, z = chairZ(index);
  const cos = Math.cos(car.h), sin = Math.sin(car.h);
  const level = car.level ?? 0;
  const ground = car.gz ?? looseFurniture.world?.ground(car.x, car.y, level) ?? 0;
  const middle = new Vector3(car.x + cos*x + sin*z, ground + car.spec.H + chairY, -(car.y + sin*x - cos*z));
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
  slide: number;
  body?: ReturnType<typeof release>;
  reload: number;
}

export function movingDay(to: Spot): Step {
  const load: MovingLoad = { lost: 0, sway: 0, slide: 0, reload: 0 };
  let damage = 0, elapsed = 0;
  return {
    begin(run) {
      run.moving = load;
      damage = run.cargo!.damage;
    },
    at: () => load.body ? { x: load.body.p.x, y: -load.body.p.z } : to,
    end: () => looseFurniture.dropBodies(key),
    goal: () => load.reload ? ['Loading the chair…']
      : load.body ? ['Stop by the fallen furniture or drive on and lose 250 Kč']
      : ['Deliver the furniture to {name}', { name: to.name }],
    tick(run, w, dt) {
      const c = run.cargo!;
      const corner = c.w * c.speed;
      load.sway += (Math.max(-1, Math.min(1, corner / 9)) - load.sway) * Math.min(1, dt * 8);
      const body = load.body;
      if (body) {
        elapsed += dt;
        const distance = Math.hypot(c.x - body.p.x, c.y + body.p.z);
        if (load.reload) {
          load.reload = Math.min(1, load.reload + dt / .95);
          if (load.reload === 1) {
            load.body = undefined;
            load.reload = 0;
            w.banner(t('Furniture loaded again'));
          }
        } else if (distance > 70) {
          looseFurniture.dropBodies(key);
          load.body = undefined;
          run.pay = Math.max(100, run.pay - 250);
          w.banner(t(['That was my chair!', 'Another chair?!', 'I’m moving back in with Mum.'][load.lost++]), true);
        } else if (elapsed > 1 && distance < 8 && c.speed < 1 && w.car() === c && body.v.length() < 2) {
          looseFurniture.dropBodies(key);
          load.reload = dt;
        }
      } else if (load.slide > 0) {
        load.slide = Math.min(1, load.slide + dt / .48);
        if (load.slide === 1) {
          load.body = release(c, load.lost);
          load.slide = elapsed = 0;
        }
      } else if (load.lost < upholstery.length && (c.damage > damage + 3 || Math.abs(corner) > 9)) {
        load.slide = dt;
        damage = c.damage;
        w.banner(t('The chair’s slipping!'), true);
      }
      return w.car() === c && !load.body && !load.slide && apart(c, to) < 20 && c.speed < 1;
    },
  };
}
