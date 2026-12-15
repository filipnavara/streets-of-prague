import type { Car } from './car.ts';
import { apart, type Step, type Text } from './missions.ts';
import { t } from './i18n.ts';

// One uninterrupted tracking shot. The player supplies the location and
// chooses the corner. Distances are measured along the driven line.
const TRACK = 2, TURN = 65, MARK = 18, WINDOW = 4;
const degrees = 180 / Math.PI;
const angle = (h:number) => Math.atan2(Math.sin(h),Math.cos(h));

export function filmTake(): Step {
  let phase: 'track' | 'turn' | 'stop' = 'track';
  let car: Car | null = null;
  let take = 1, elapsed = 0, wear = 0, hold = 0, sweep = 0, turned = 0, distance = 0;
  let origin = 0, heading = 0, still = 0, speed = 0, grace = 0;
  let direction = '', cooldown = 0, arc = 0;
  let brake = false;
  const previous = { x: 0, y: 0 };

  function cut(reason: string) {
    if (car) take++;
    car = null;
    phase = 'track';
    elapsed = hold = sweep = turned = distance = still = grace = arc = 0;
    brake = false;
    direction = reason;
  }

  function goal(): Text {
    if (direction) return [direction];
    if (phase === 'track') return ['Take {n} · Hold 25–45 km/h for 2 s · {speed} km/h', {n:take,speed}];
    if (phase === 'turn') return ['Sweep either way · {angle}° / 65° · Keep moving', {angle:Math.floor(sweep)}];
    if (!brake) return ['Stop in {m} m · {speed} km/h', {m:Math.ceil(MARK-distance),speed}];
    return ['Brake! Hold still on the mark'];
  }

  return {
    goal,
    cycleLabel: 'Retake here',
    cycle: () => { cooldown = 0; cut(''); },
    meter: () => {
      if (!car) return null;
      if (phase === 'track') return { fill:hold/TRACK };
      if (phase === 'turn') return { fill:sweep/TURN };
      return { fill:distance/(MARK+WINDOW), target:(MARK-WINDOW)/(MARK+WINDOW) };
    },
    tick(run,w,dt) {
      const c = w.car();
      if (!c || c.two || c.burnt) {
        cut('Find a car and pick a street with a bend');
        return false;
      }
      if (car && car !== c) { cut(''); w.banner(t('Cut! Same car for the whole shot.')); }
      direction = '';
      const forward = c.vx*Math.cos(c.h) + c.vy*Math.sin(c.h);
      speed = Math.round(c.speed*3.6);
      const tracking = speed>=25 && speed<=45 && forward>c.speed*.9;
      if (!car) {
        if ((cooldown=Math.max(0,cooldown-dt))>0 || !tracking || Math.abs(c.w)>.35) return false;
        car = c;
        wear = c.damage;
        origin = heading = c.h;
        previous.x = c.x; previous.y = c.y;
      }
      function miss(reason:string) {
        w.banner(t(reason),true);
        cooldown = 1.5;
        cut('');
        return false;
      }
      const moved = apart(previous,c), yaw = angle(c.h-heading);
      previous.x = c.x; previous.y = c.y; heading = c.h;
      if (c.damage>wear || c.roll || c.physics?.tipped) return miss('Cut! We need that car in one piece.');
      if (moved>c.speed*dt+2) return miss('Cut! You left the frame.');
      elapsed += dt;
      if (phase === 'track') {
        if (!tracking || Math.abs(angle(c.h-origin))>20/degrees) {
          if ((grace+=dt)>.25) return miss('Cut! Steady speed, straight line.');
          return false;
        }
        grace = 0;
        if ((hold+=dt)>=TRACK) {
          phase = 'turn';
          elapsed = 0;
          w.banner(t('Camera rolling. Take the next bend!'));
        }
      } else if (phase === 'turn') {
        if (elapsed>25 || forward<2) return miss('Cut! Keep rolling through the bend.');
        // Net rotation cancels steering wiggles. Require actual travel
        // through the turn so spinning in place cannot complete the shot.
        turned += yaw;
        sweep = Math.abs(turned)*degrees;
        if (Math.abs(yaw)>.04*dt) arc += moved;
        if (sweep>=TURN && arc>=4 && forward>c.speed*.6) {
          phase = 'stop';
          elapsed = 0;
          w.banner(t('And stop in 18 metres!'));
        }
      } else {
        distance += moved;
        // Allow a short reaction time plus the coast-to-rest distance
        // with the handbrake. Score the actual stop, including slope.
        if (!brake && MARK-distance <= Math.max(WINDOW,c.speed*.28+c.speed*c.speed/11.2)) {
          brake = true;
          w.banner(t('Brake!'));
        }
        if (distance>MARK+WINDOW) return miss('Cut! Past the mark. Brake earlier.');
        if (forward < -1 || elapsed>10) return miss('Cut! One clean stop. No reversing.');
        still = c.speed<.5 ? still+dt : 0;
        if (still<.45) return false;
        if (distance<MARK-WINDOW) return miss('Cut! Short of the mark. Brake later.');
        const exact = Math.abs(distance-MARK)<=1.5;
        if (exact) run.pay += 300;
        run.finishLine = exact ? 'Print it! Right on the mark.' : 'Print it! That’s a wrap.';
        return true;
      }
      return false;
    },
  };
}
