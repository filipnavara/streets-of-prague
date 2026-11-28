// The wear in ../wear.ts (WEAR_GLSL) in TSL: put on any node material whose legacy
// material carries userData.wear (see configureRenderer in ../webgpu.ts).

/* eslint-disable @typescript-eslint/no-explicit-any */
import { float, vec2, vec3, floor, mix, smoothstep, length, fwidth, abs, normalize, dot, select, cross, dFdx, dFdy, cameraPosition, attribute, positionGeometry, positionWorld, vertexColor, diffuseColor } from 'three/tsl';
import { WEAR, WEAR_DUST, WEAR_GRIME, WEAR_STREAK, WEAR_MIX, wearValues } from '../wear.ts';
import { type N, hash12, follow } from './common.ts';

const uWear = follow(WEAR);

const wearNoise = (p: N) => {
  const i = floor(p), t = p.sub(i), u = t.mul(t).mul(t.mul(-2).add(3));
  return mix(mix(hash12(i), hash12(i.add(vec2(1, 0))), u.x), mix(hash12(i.add(vec2(0, 1))), hash12(i.add(1)), u.x), u.y);
};

// The colour `c0` worn (wearColor in WEAR_GLSL). Called where there's a stack (setupDiffuseColor).
export function wearColor(c0: N, w: ReturnType<typeof wearValues>): N {
  const p: N = (w.world ? positionWorld : positionGeometry).toVar();
  // The face's normal from the world position's derivatives, turned to face the camera:
  // positionWorld is a varying already (the lamps' light), and a car's close shader has
  // no room for another (WebGPU allows 16).
  const fn: N = normalize(cross(dFdx(positionWorld), dFdy(positionWorld))).toVar();
  const n: N = fn.mul(select(dot(fn, cameraPosition.sub(positionWorld)).lessThan(0), float(-1), float(1))).toVar();
  const h: N = w.heightAttr ? attribute('wearH', 'float') : positionGeometry.y;
  const fine = float(1).sub(smoothstep(0.04, 0.25, length(fwidth(p)))).toVar();
  const along = p.x.mul(0.83).add(p.z.mul(1.07)).toVar();
  const q = vec2(along, p.y);
  const m = wearNoise(q.mul(1.6).add(3.1)).mul(0.65).add(mix(0.5, wearNoise(q.mul(4.3).add(7.7)), fine).mul(0.35)).toVar();
  const c = vec3(c0).mul(m.sub(0.5).mul(2 * w.mottle).add(1)).toVar();
  const s = wearNoise(vec2(along.mul(9), p.y.mul(0.7).add(along.mul(0.3))));
  c.assign(mix(c, vec3(...WEAR_STREAK), float(w.streaks * WEAR_MIX.streak).mul(float(1).sub(abs(n.y))).mul(fine).mul(smoothstep(0.5, 0.9, s)).mul(m.add(0.5))));
  const edge = wearNoise(vec2(along.mul(3.5), 1.7)).sub(0.5).mul(w.foot * 0.6);
  const g = float(1).sub(smoothstep(0, Math.max(w.foot, 1e-3), h.sub(edge))).mul(float(1).sub(smoothstep(0.6, 0.95, n.y).mul(0.7))).toVar();
  c.assign(mix(c, vec3(...WEAR_GRIME), g.mul(w.grime * WEAR_MIX.grime).mul(m.mul(0.6).add(0.7))));
  const d = smoothstep(0.6, 0.92, n.y).mul(smoothstep(0.3, 0.8, mix(0.55, wearNoise(p.xz.mul(1.9).add(5.3)), fine)));
  c.assign(mix(c, vec3(...WEAR_DUST), d.mul(w.dust * WEAR_MIX.dust)));
  c.assign(mix(vec3(c0), c, uWear));
  if (!w.glass) return c;
  const vc = vertexColor().rgb;
  return select(dot(vc, vec3(0.3, 0.59, 0.11)).lessThan(0.04).and(vc.z.greaterThan(vc.x.mul(1.2))), vec3(c0), c);
}

// After three.js has put together the material's colour and its vertex and instance colours
// (where the GLSL wears it too: after color_fragment).
// (The node material shares its legacy material's userData, so what has been worn is kept here.)
const done = new WeakSet<object>();
export function wearNode(node: N, w: ReturnType<typeof wearValues>) {
  if (done.has(node)) return;
  done.add(node);
  const setup = node.setupDiffuseColor;
  node.setupDiffuseColor = function (builder: N) {
    setup.call(this, builder);
    diffuseColor.rgb.assign(wearColor(diffuseColor.rgb, w));
  };
}
