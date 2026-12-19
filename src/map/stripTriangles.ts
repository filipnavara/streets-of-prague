// Ear clipping a long strip of asphalt can leave diagonals hundreds of
// metres long. Splitting each of them in half at every refinement pass
// creates rows of slivers. Prefer a short diagonal across the strip
// inside a pair of very thin triangles. Never move a boundary or a vertex.
export function shortenStripEdges(pos: number[], idx: number[]) {
  const edges = new Map<number, number>();
  const used = new Uint8Array(idx.length / 3);
  const stride = pos.length / 3;
  const length2 = (i: number, j: number) =>
    (pos[i * 3] - pos[j * 3]) ** 2 + (pos[i * 3 + 2] - pos[j * 3 + 2]) ** 2;
  const area = (i: number, j: number, k: number) =>
    (pos[j * 3] - pos[i * 3]) * (pos[k * 3 + 2] - pos[i * 3 + 2])
    - (pos[k * 3] - pos[i * 3]) * (pos[j * 3 + 2] - pos[i * 3 + 2]);

  for (let t = 0; t < idx.length; t += 3) for (let j = 0; j < 3; j++) {
    const a = idx[t + j], b = idx[t + (j + 1) % 3], c = idx[t + (j + 2) % 3];
    // Twice the area divided by length squared is altitude / length.
    const long = length2(a, b), signed = area(a, b, c);
    if (long < .25 ** 2 || Math.abs(signed) > long / 20) continue;
    const prev = edges.get(b * stride + a);
    if (prev === undefined) {
      edges.set(a * stride + b, t + j);
      continue;
    }
    const g = prev - prev % 3;
    if (used[g / 3]) continue;
    const d = idx[g + (prev + 2) % 3];
    if (length2(c, d) > long / 2) continue;
    // Strict convexity with the original winding. A collinear midpoint
    // can pick up roundoff at map coordinates. It must not become a face.
    const sign = Math.sign(signed), tol = Math.sqrt(long) * 1e-6;
    if (Math.abs(signed) <= tol || sign * area(b, a, d) <= tol ||
        sign * area(c, d, b) <= tol || sign * area(d, c, a) <= tol) continue;
    idx[t] = c; idx[t + 1] = d; idx[t + 2] = b;
    idx[g] = d; idx[g + 1] = c; idx[g + 2] = a;
    // Other edges of either triangle may still be in the map.
    used[t / 3] = used[g / 3] = 1;
    break;
  }
}
