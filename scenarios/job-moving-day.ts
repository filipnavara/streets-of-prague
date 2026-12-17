import type { Scene } from 'three';
import { Car } from '../src/car.ts';
import { atTramStop, parkAtKerb } from '../src/missionParking.ts';
import type { TileWorld } from '../src/tiles.ts';
import type { Missions } from '../src/missions.ts';
import type { Scenario } from '../src/testkit.ts';

export default {
  title: 'Moving Day drops, recovers and charges for the actual chairs in the van',
  async run(t) {
    await t.onFoot();
    await t.go('ujezd');
    t.time('14:00');
    t.clearJobs();
    const { scene, missions, world } = window.__drive as { world: TileWorld; scene: Scene; missions: Missions };
    t.startJob('moving-day');
    await t.toJob(42);
    for (let i=0; i<12 && !t.jobCar(); i++) await t.wait(.25);
    const van = t.jobCar()!;
    const stops = await world.tramHalts;
    t.check('parked parallel to the curb', [...world.loaded.values()].some(tile =>
      tile.kerbSpaces.some(p => Math.hypot(van.x-p.x, van.y-p.y) < .5 && Math.cos(van.h-p.h) > .99)));
    t.check('whole van clear of tram stops', van.worldOutline().every(([x,y]) =>
      !stops.some(h => atTramStop(x,y,h))));
    // Replay the same bay with a city car, then a car left by the player.
    const spot = { x: van.x, y: van.y, name: 'Pickup' };
    const parked = new Car('hatch', () => .5, van.x, van.y, van.h);
    parked.settled = true;
    const trial = new Car('van', () => .5);
    const removed: Car[] = [];
    const w = { ...missions['w'], parked: () => [parked], removeCar: (c: Car) => removed.push(c),
      me: () => ({ x: van.x + 15, y: van.y, h: 0 }), traffic: () => [] };
    const cityCars = new Set([parked]);
    t.check('use the occupied bay without moving the pickup', parkAtKerb(w,world,stops,trial,spot,cityCars,1)
      && removed.length === 1 && removed[0] === parked && !cityCars.has(parked));
    t.check('never replace a car the player left here', !parkAtKerb(w,world,stops,trial,spot,cityCars,1)
      && removed.length === 1);
    await t.enter(van);
    const distance = t.job().away!;
    t.check('delivery is 1.3–2.2 km from the actual van', distance >= 1300 && distance <= 2200, distance);
    // A flat open car park gives room for the fall and the return walk.
    await t.go([50.082325,14.385073], { heading: 178 });
    await t.wait(.4);
    const rack = scene.getObjectByName('mission-rack')!;
    const chairs = [0,1,2].map(i => rack.getObjectByName('moving-chair-' + i)!);
    const door = rack.getObjectByName('moving-door-1')!;
    const logos = [-1,1].map(side => rack.getObjectByName('moving-logo-' + side)!);
    t.check('both halves of the logo are visible with the doors shut', logos.every(o => o?.visible && o.rotation.y === 0));
    t.check('stock van with closed rear panels', van.key === 'van' && !door.visible && door.rotation.y === 0);
    t.check('three seats inside', chairs.every(c => c?.parent === rack));
    const red = chairs[0], x = red.position.x;
    van.damage += 4;
    await t.wait(.3);
    t.check('doors open first', door.visible && door.rotation.y > .9 && Math.abs(red.position.x-x)<.01);
    await t.wait(.35);
    t.check('each half swings with its door', logos.every((o,i) =>
      o.quaternion.equals(rack.getObjectByName('moving-door-' + (i ? 1 : -1))!.quaternion)) &&
      logos[0].rotation.y < 0 && logos[1].rotation.y > 0);
    t.check('slides before falling', red.parent === rack && red.position.x < x - .1);
    await t.wait(.28);
    const height = red.position.y;
    t.check('same chair airborne', red.parent === scene && height > van.gz! + .8);
    await t.wait(.45);
    t.check('tumbles down', red.position.y < height - .32);
    await t.wait(4);
    t.check('parking cannot recover a chair', red.parent === scene && !missions.handoffLabel());
    for (let recovery = 0; recovery < 2; recovery++) {
      if (recovery) {
        await t.enter(van);
        await t.wait(.35);
        t.check('leave the doors open and resume delivery', door.visible && t.job().away! > 20);
        await t.wait(1.35, { move: 1 });
        t.check('accelerating with open doors spills the load', red.parent === scene);
        await t.wait(3);
      }
      // Park further up the street so the pickup and loading ranges cannot overlap.
      await t.toJob(11);
      await t.wait(.3);
      await t.onFoot();
      await t.wait(.8);
      await t.toJob(.85);
      await t.wait(.25);
      t.check('walking up requires a pickup', missions.handoffLabel() === 'Pick up chair');
      const onGround = red.position.clone();
      t.press();
      await t.wait(.65);
      t.check('held above the street', red.position.y > onGround.y + .2 && missions.run?.moving?.held === true);
      t.check('no remote reloading', !missions.handoffLabel());
      const held = red.position.clone();
      await t.toJob(.4);
      await t.wait(.25);
      t.check('carry to the rear without the vehicle countdown', red.position.distanceTo(held) > 1 && t.job().out === 0);
      t.check('second action required', missions.handoffLabel() === 'Load chair into van' && red.parent === scene);
      t.press();
      await t.wait(.55);
      t.check('lifts over the sill', red.position.y > held.y + .17 && red.parent === scene);
      await t.wait(1.1);
      t.check('loading leaves the doors open', red.parent === rack && door.visible && door.rotation.y > .9);
      t.check('manual closing prompt at the rear', missions.handoffLabel() === 'Close rear doors' && t.job().out === 0);
      await t.toJob(5);
      await t.wait(.35);
      t.check('cannot shut from a distance', !missions.handoffLabel() && door.visible && t.job().out === 0);
    }
    await t.toJob(.45);
    await t.wait(.25);
    t.press();
    await t.wait(.25);
    t.check('closing animation starts on the third action', door.visible && door.rotation.y > 0 && door.rotation.y < 1);
    await t.wait(.4);
    t.check('doors latch again', !door.visible && door.rotation.y === 0 && van.key === 'van');
    t.check('rear lettering returns to the seam', logos.every(o => o.visible && o.rotation.y === 0));
    t.check('same chair secured for free', red.parent === rack && red.position.x === x && t.job().pay === 1600);
    await t.enter(van);
    await t.wait(.4);
    await t.wait(1.35, { move: 1 });
    t.check('latched doors withstand the same acceleration', !door.visible && red.parent === rack);
    for (const [i, chair] of chairs.entries()) {
      // Reset before each spill so the 90 m skip doesn't compound into buildings.
      await t.go([50.082325,14.385073], { heading: 178 });
      await t.wait(.35);
      van.damage += 4;
      await t.wait(1.05);
      t.check('chair ' + i + ' falls', chair.parent === scene && chair.visible);
      await t.toJob(90);
      await t.wait(.7);
      t.check('one deduction per abandoned chair', !chair.visible && t.job().pay === 1600 - 250*(i+1), {away: t.job().away, pay: t.job().pay, damage: van.damage});
    }
    van.damage += 4;
    await t.wait(.8);
    t.check('no phantom fourth chair', t.job().pay === 850 && !scene.getObjectByName('moving-chair-3'));
    t.check('abandoning a chair leaves the doors open', door.visible);
    await t.toJob(4);
    await t.wait(.6);
    t.check('delivery clears detached seats', !!t.job().done['moving-day'] && chairs.every(c => !c.parent));
  },
} satisfies Scenario;
