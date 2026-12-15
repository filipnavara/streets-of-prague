// The galvanised steel of ../zinc.ts in TSL: the same texture from the world's three axes,
// blended by the face's slope, multiplying the paint's colour.
/* eslint-disable @typescript-eslint/no-explicit-any */
import { Fn, vec4, abs, normalize, cross, dFdx, dFdy, positionWorld, texture, materialColor } from 'three/tsl';
import { ZINC_TILE, zincMap } from '../zinc.ts';
import type { N } from './common.ts';

let graph: N | undefined;
export function galvanisedNode(node: N) {
  graph ??= Fn(() => {
    const map = zincMap(), w: N = positionWorld.div(ZINC_TILE).toVar();
    const n: N = abs(normalize(cross(dFdx(positionWorld), dFdy(positionWorld)))).toVar();
    n.assign(n.mul(n).mul(n).mul(n));
    n.divAssign(n.x.add(n.y).add(n.z));
    const z: N = texture(map, w.zy).rgb.mul(n.x).add(texture(map, w.xz).rgb.mul(n.y)).add(texture(map, w.xy).rgb.mul(n.z)).mul(2);
    return vec4(materialColor as any).mul(vec4(z, 1));
  })();
  node.colorNode = graph;
}
