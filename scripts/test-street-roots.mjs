import { test } from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import { rootGeometry, StreetRoots, setRootBark } from '../src/map/treeRoots.ts';

const tree = { x: 0, y: 0, radius: 7, seed: 56, distance: 2 };
const slope = { grass: (x, y) => y > -.8, height: (x, y) => .45 * y };
function build(trees, ground) {
  const job = rootGeometry(trees, ground);
  let step;
  do { step = job.next(); } while (!step.done);
  return step.value;
}

test('root collars stay in the lawn and taper into a rising bank', () => {
  const g = build([tree], slope);
  const p = g.attributes.position;
  assert.ok(g.groups.every(group => group.count > 0));
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), y = -p.getZ(i), h = p.getY(i);
    assert.ok(slope.grass(x,y));
    if (Math.hypot(x,y) > .85) assert.ok(h < slope.height(x,y) + .09);
  }
  assert.equal(build([tree], { ...slope, grass: () => false }), undefined);
  assert.equal(build([{ ...tree, radius: 1 }, { ...tree, distance: 30 }], slope), undefined);
  g.dispose();
});

test('nearby trees reuse buffers and vanish when their tile leaves', () => {
  const roots = new StreetRoots();
  setRootBark(new THREE.Texture());
  const nearby = () => Array.from({ length: 20 }, (_, i) => ({ ...tree, x: i, distance: i }));
  for (let i = 0; i < 50; i++) roots.street(true,0,0,slope,0,1,nearby);
  const [mesh] = roots.group.children;
  assert.ok(mesh.visible && mesh.geometry.drawRange.count <= 8 * (420+120) * 3);
  roots.street(true,1,0,slope,0,1,() => assert.fail('unnecessary rebuild'));
  roots.street(false,1,0,slope,0,1,nearby);
  assert.equal(roots.group.visible,false);
  roots.street(true,1,0,slope,0,2,() => []);
  assert.equal(mesh.visible,false);
  roots.dispose();
});
