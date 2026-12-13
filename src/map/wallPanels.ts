// The same sandstone courses and coping as Charles Bridge (assets/ground/bridge.py).
// Keep the lip at the crest and crop shorter faces from below, so courses line
// up even where the foot drops away. The builder takes distances in metres.
export const STONE_REPEAT = 5.8;
// wallTextures.ts adds 512 pixels of courses below the original atlas.
export const STONE_TOP = .5 + .761 / 2;
export const CAP_START = .5 + .803 / 2, CAP_END = .5 + .978 / 2;
export const stoneFoot = (height: number) => Math.max(.035, STONE_TOP - .691 / 2 * Math.max(0, height) / 2.2);

export interface WallBuffers { position: Float32Array; normal: Float32Array; uv: Float32Array }

export function wallPanels() {
  const pos: number[] = [], nor: number[] = [], uv: number[] = [];
  function quad(a: number[], b: number[], c: number[], d: number[], n: number[], start: number, end: number, cap = false) {
    const u0 = start / STONE_REPEAT, u1 = end / STONE_REPEAT;
    const left = cap ? CAP_START : stoneFoot(d[2] - a[2]), right = cap ? CAP_START : stoneFoot(c[2] - b[2]);
    const top = cap ? CAP_END : STONE_TOP;
    uv.push(u0, left, u1, right, u1, top, u0, left, u1, top, u0, top);
    for (const p of [a, b, c, a, c, d]) {
      pos.push(p[0], p[2], -p[1]);
      nor.push(n[0], n[2], -n[1]);
    }
  }
  function finish(): WallBuffers {
    return { position: new Float32Array(pos), normal: new Float32Array(nor), uv: new Float32Array(uv) };
  }
  return { quad, finish };
}
