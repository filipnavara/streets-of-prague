// Bake 6 × 4.5 m of cast concrete, repeating in both directions. Run with
// node assets/ground/concrete.mjs (needs cwebp). No network or source images.
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const width = 1024, height = 768;
let seed = 1931;
const random = () => (seed = Math.imul(1664525, seed) + 1013904223 >>> 0) / 2**32;
const mix = (a, b, t) => a + (b - a) * t;
const smooth = t => t * t * (3 - 2 * t);
function noise(w, h) {
  const values = Float32Array.from({ length: w*h }, () => 2 * random() - 1);
  const at = (i, j) => values[(j % h) * w + i % w];
  return (x, y) => {
    const i = Math.floor(x *= w), j = Math.floor(y *= h), u = smooth(x - i), v = smooth(y - j);
    return mix(mix(at(i,j), at(i+1,j), u), mix(at(i,j+1), at(i+1,j+1), u), v);
  };
}

const cloud = noise(9,7), patch = noise(42,32), grit = noise(248,186);
const runoff = noise(64,4), streak = noise(240,9), board = noise(18,128);
const forms = noise(3,3);
const bell = d => Math.exp(-d*d);
const edge = t => t - Math.round(t);
const rgb = new Uint8ClampedArray(width*height*3);
for (let j = 0, k = 0; j < height; j++) for (let i = 0; i < width; i++) {
  const x = (i+.5)/width, y = (j+.5)/height;
  const coarse = cloud(x,y), mid = patch(x,y), fine = grit(x,y);
  const grain = (random()+random()-1)*17 + fine*10;
  const stain = Math.max(0, runoff(x,y) + .42*streak(x,y) + .25*mid);
  let value = 153 + 11*coarse + 12*mid + grain - 19*stain + 6*board(x,y);
  // Slightly different pours, chipped joints and the sunlit lower reveal.
  value += 7 * forms(Math.floor(3*x)/3, Math.floor(3*y)/3);
  const dx = edge(3*x)*width/3 + .7*fine, dy = edge(3*y)*height/3 + .6*fine;
  value += 19*bell((dy-2)/1.1) - 53*bell(dy/1.35) - 42*bell(dx/1.45);
  value -= 12*bell(dx/5) + 8*bell(dy/6) + 10*bell(edge(24*y)*24);
  // Recesses left by form ties. A little rust bleeds down from the holes.
  const u = edge(6*x-.5)*width/6, v = edge(6*y-.5)*height/6;
  const radius = Math.hypot(u,v) + .4*fine;
  const rust = v > 0 ? bell(u/3)*Math.exp(-v/16)*(1+mid) : 0;
  value += 19*bell((radius-4)/.8) - 89*bell(radius/3.3) - 13*rust;
  if (random() < .026) value -= random()*48; // air pockets
  rgb[k++] = value + 4 + 3*coarse + 6*rust;
  rgb[k++] = value + 1;
  rgb[k++] = value - 6 - 4*coarse - 8*rust;
}

const dest = fileURLToPath(new URL('../../public/retaining-concrete.webp', import.meta.url));
execFileSync('cwebp', ['-quiet', '-q', '73', '-m', '6', '-o', dest, '--', '-'], {
  input: Buffer.concat([Buffer.from(`P6\n${width} ${height}\n255\n`), Buffer.from(rgb.buffer)]),
});
