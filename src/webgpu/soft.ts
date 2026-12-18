// The ground's soft shading at shores and round buildings (the ShaderMaterial in
// surface.ts) in TSL: a dark, see-through layer that fades out towards its edges.

/* eslint-disable @typescript-eslint/no-explicit-any */
import * as THREE from 'three';
import { NodeMaterial } from 'three/webgpu';
import { Fn, If, Discard, vec2, texture, uniform, vec3, vec4, attribute, positionWorld, distance, abs, max, sRGBTransferEOTF, toneMappingExposure } from 'three/tsl';
import { setSoftShade } from '../surface.ts';
import { uCut, uDig } from './common.ts';

setSoftShade((opacity, deck) => {
  const m = new NodeMaterial();
  const alpha = attribute('alpha', 'float');
  // The deck participates in depth testing. Mask wear to its own
  // surface so it cannot shade the lower street or a cutaway.
  const mask = deck && texture(deck.texture);
  const box = deck && uniform(new THREE.Vector4().fromArray(deck.box));
  m.fragmentNode = Fn(() => {
    if (box && mask) {
      const uv = vec2(positionWorld.x, positionWorld.z.negate()).sub(box.xy).div(box.zw.sub(box.xy));
      const coverage = mask.sample(uv).r.toVar();
      If(coverage.lessThan(.5).or(positionWorld.y.greaterThan(uCut.y)
        .and(distance(positionWorld.xz, uCut.xz).lessThan(uCut.w))), () => { Discard(); });
    } else If(distance(positionWorld.xz, uDig.xy).lessThan(uDig.z), () => { Discard(); });
    // WebGL writes this colour as it is, after the tone curve; here the curve comes after the
    // blending, so it is turned back into what goes in before it.
    const colour = (sRGBTransferEOTF(vec3(0.08, 0.07, 0.06)) as any).div(max(abs(toneMappingExposure as any), 0.001));
    return vec4(colour, alpha.mul(alpha).mul(opacity));
  })();
  m.blending = THREE.CustomBlending;
  Object.assign(m, { depthWrite: false, depthTest: !!deck, fog: false, toneMapped: false });
  if (deck) Object.assign(m, { side: THREE.DoubleSide, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -8 });
  return m;
});
