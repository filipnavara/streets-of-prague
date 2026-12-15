// The photographic surfaces of ../triplanar.ts in TSL.
/* eslint-disable @typescript-eslint/no-explicit-any */
import { Fn, vec2, vec3, vec4, abs, normalize, cross, dFdx, dFdy, positionWorld, positionGeometry, texture, uv, step, mix, float, materialColor } from 'three/tsl';
import { type Detail, PLAIN_UV, detailMap } from '../triplanar.ts';
import type { N } from './common.ts';

const graphs = new Map<string, N>();
export function triplanarNode(node: N, d: Detail) {
  const key = JSON.stringify(d);
  let graph = graphs.get(key);
  if (!graph) {
    graph = Fn(() => {
      const map = detailMap(d.file), at: N = d.world ? positionWorld : positionGeometry;
      const n: N = abs(normalize(cross(dFdx(at) as any, dFdy(at) as any))).toVar();
      n.assign(n.mul(n).mul(n).mul(n));
      n.divAssign(n.x.add(n.y).add(n.z));
      const p: N = at.div(d.tile).toVar();
      const t: N = texture(map, p.zy).rgb.mul(n.x).add(texture(map, p.xz).rgb.mul(n.y)).add(texture(map, p.xy).rgb.mul(n.z)).mul(2);
      let k: N = float(d.strength ?? 1);
      if (d.plain) {
        const q: N = abs(uv().sub(vec2(PLAIN_UV[0], PLAIN_UV[1])));
        k = k.mul(step(q.x, 0.004)).mul(step(q.y, 0.004));
      }
      return vec4(mix(vec3(1), t, k), 1);
    })();
    graphs.set(key, graph);
  }
  node.colorNode = vec4(node.colorNode ?? materialColor).mul(graph);
}
