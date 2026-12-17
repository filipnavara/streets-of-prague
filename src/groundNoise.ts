// The value noise's lattice: random values, wrapping round every NOISE_SIZE cells.
export const NOISE_SIZE = 256;
export const LATTICE = (() => {
  const cells = new Uint8Array(NOISE_SIZE * NOISE_SIZE);
  let s = 7;
  for (let i = 0; i < cells.length; i++) cells[i] = ((s = (s * 16807) % 2147483647) >> 7) & 255;
  return cells;
})();

// The same noise in JavaScript, for what's baked into textures ahead (see BROAD_GLSL).
function vnoise(x: number, y: number) {
  const i = Math.floor(x), j = Math.floor(y), fx = x - i, fy = y - j;
  const ux = fx * fx * (3 - 2 * fx), uy = fy * fy * (3 - 2 * fy);
  const i0 = ((i % NOISE_SIZE) + NOISE_SIZE) % NOISE_SIZE, j0 = ((j % NOISE_SIZE) + NOISE_SIZE) % NOISE_SIZE;
  const i1 = (i0 + 1) % NOISE_SIZE, j1 = (j0 + 1) % NOISE_SIZE;
  const v = (a: number, b: number) => LATTICE[b * NOISE_SIZE + a] / 255;
  return (v(i0, j0) * (1 - ux) + v(i1, j0) * ux) * (1 - uy) + (v(i0, j1) * (1 - ux) + v(i1, j1) * ux) * uy;
}
function fbm(x: number, y: number) {
  let s = 0, a = 0.5;
  for (let k = 0; k < 4; k++) { s += a * vnoise(x, y); x = x * 2.03 + 11.7; y = y * 2.03 + 11.7; a *= 0.5; }
  return s;
}
// The ground's broadest variation, over a few hundred metres: a factor on its colour
// (BROAD_GLSL is the same in the shader). Tiles bake it into their hill shading.
export const broad = (x: number, y: number) => 0.93 + 0.14 * fbm(x * 0.004, y * 0.004);
