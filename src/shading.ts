import * as THREE from 'three';
import { FACADE_ATLAS, FACADE_ON, STREET_FACADE, FACADE_GLSL } from './facades.ts';
import { LAMP_ON, lampLit } from './lamps.ts';
import { MIRROR, MIRROR_BRIGHT, MIRROR_K, MIRROR_MAP, MIRROR_MATRIX } from './mirror.ts';
import { ROOF_TILES } from './map/roofPalette.ts';
import { KINDS, STRIPS, STRIPS_ON } from './reflections.ts';
import { GRASS_SEASON, WOOD_SEASON, FIELD_SEASON, BED_SEASON } from './groundSeason.ts';

// Procedural surface patterns in world space, shared by the ground and the buildings.
// Everything is computed per pixel from the position in metres, so it stays sharp at
// any zoom and needs no textures. Detail fades out once it gets smaller than a pixel
// (and isn't worked out at all once it has).

// The value noise's lattice: random values, wrapping round every NOISE_SIZE cells.
const NOISE_SIZE = 256;
const LATTICE = (() => {
  const cells = new Uint8Array(NOISE_SIZE * NOISE_SIZE);
  let s = 7;
  for (let i = 0; i < cells.length; i++) cells[i] = ((s = (s * 16807) % 2147483647) >> 7) & 255;
  return cells;
})();
export const NOISE = {
  value: (() => {
    const tex = new THREE.DataTexture(LATTICE, NOISE_SIZE, NOISE_SIZE, THREE.RedFormat, THREE.UnsignedByteType);
    tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
    tex.magFilter = tex.minFilter = THREE.LinearFilter;
    tex.unpackAlignment = 1;
    tex.needsUpdate = true;
    return tex;
  })(),
};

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

// Dirt on the paving (grit in PATTERNS_GLSL), baked once into a texture that repeats every
// GRIT_M metres: red the broad grimy patches (about 8 m), green the smaller stains (about
// 2 m), each how dark from 0 to 1. One read a pixel instead of four noise reads, which cost
// about 12% of a frame at 2×. Its own noise, wrapping round the texture's width, so it
// repeats without a seam.
export const GRIT_M = 512;

// The least share of the ambient (sky) light a spot in the deepest courtyard gets; see map/skyView.ts.
export const SKY_LEAST = 0.3;
const GRIT_SIZE = 1024;
export const GRIT = {
  value: (() => {
    const hash = (i: number, j: number, s: number) => {
      let h = Math.imul(i, 374761393) + Math.imul(j, 668265263) + Math.imul(s, 2147483647);
      h = Math.imul(h ^ (h >>> 13), 1274126177);
      return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
    };
    // Value noise at x, y in cells, wrapping every `n` cells (its lattice worked out once).
    const noise = (n: number, s: number) => {
      const lattice = new Float32Array(n * n);
      for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) lattice[j * n + i] = hash(i, j, s);
      return (x: number, y: number) => {
        const i = Math.floor(x), j = Math.floor(y), fx = x - i, fy = y - j;
        const ux = fx * fx * (3 - 2 * fx), uy = fy * fy * (3 - 2 * fy);
        const i0 = i % n, i1 = (i0 + 1) % n, r0 = (j % n) * n, r1 = ((j + 1) % n) * n;
        return (lattice[r0 + i0] * (1 - ux) + lattice[r0 + i1] * ux) * (1 - uy) + (lattice[r1 + i0] * (1 - ux) + lattice[r1 + i1] * ux) * uy;
      };
    };
    const fbm2 = (n: number, s: number) => {
      const a = noise(n, s), b = noise(n * 2, s + 1);
      return (x: number, y: number) => (a(x, y) * 2 + b(x * 2, y * 2)) / 3;
    };
    const smooth = (a: number, b: number, x: number) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
    // Cells across the texture: as near as whole numbers allow to the 0.13 and 0.6 a
    // metre the shader had before.
    const nb = Math.round(0.13 * GRIT_M), ns = Math.round(0.6 * GRIT_M);
    const patches = fbm2(nb, 1), stains = fbm2(ns, 3);
    const px = new Uint8Array(GRIT_SIZE * GRIT_SIZE * 2);
    for (let v = 0; v < GRIT_SIZE; v++) {
      for (let u = 0; u < GRIT_SIZE; u++) {
        const x = (u + 0.5) / GRIT_SIZE, y = (v + 0.5) / GRIT_SIZE, k = (v * GRIT_SIZE + u) * 2;
        px[k] = Math.round(255 * smooth(0.3, 0.85, patches(x * nb, y * nb)));
        px[k + 1] = Math.round(255 * smooth(0.55, 0.85, stains(x * ns, y * ns)));
      }
    }
    const tex = new THREE.DataTexture(px, GRIT_SIZE, GRIT_SIZE, THREE.RGFormat, THREE.UnsignedByteType);
    tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
    tex.magFilter = THREE.LinearFilter;
    tex.minFilter = THREE.LinearMipmapLinearFilter;
    tex.generateMipmaps = true;
    tex.unpackAlignment = 2;
    tex.needsUpdate = true;
    return tex;
  })(),
};

// Value noise reads its random lattice from a small texture (NOISE, below) instead of
// hashing four corners per call: the smooth step between lattice points goes into
// the coordinate, so one filtered read gives the same curve. It's the ground's main
// cost: a pixel of paving takes a dozen of these or more.
export const NOISE_GLSL = /* glsl */ `
uniform sampler2D uNoise;
float hash12(vec2 p) { vec3 p3 = fract(vec3(p.xyx) * .1031); p3 += dot(p3, p3.yzx + 33.33); return fract((p3.x + p3.y) * p3.z); }
// A building's own number from its colour. The colour is rounded to 8-bit steps first:
// interpolation leaves it a hair different from pixel to pixel and as the camera moves,
// and a hash of the raw value turned that into a different number, so stains jumped.
float colourSeed(vec3 c) { vec3 k = floor(c * 255. + .5); return hash12(k.xy + k.z * vec2(.37, 1.71)); }
float vnoise(vec2 p) {
  vec2 i = floor(p), f = p - i;
  return textureLod(uNoise, (mod(i, ${NOISE_SIZE}.) + f * f * (3. - 2. * f) + .5) * (1. / ${NOISE_SIZE}.), 0.).r;
}
// Two octaves: for broad dirt, where the finer ones would only cost time.
float fbm2(vec2 p) { return (vnoise(p) * 2. + vnoise(p * 2.03 + 11.7)) / 3.; }
float fbm(vec2 p) { float a = .5, s = 0.; for (int i = 0; i < 4; i++) { s += a * vnoise(p); p = p * 2.03 + 11.7; a *= .5; } return s; }
// 1 while a pattern with cells of \`cell\` metres is well above pixel size, fading to 0.
float detail(vec2 p, float cell) { float w = length(fwidth(p)); return 1. - smoothstep(cell * .2, cell * .7, w); }
// Running-bond blocks: x = distance to the nearest joint (m), y = per-block random.
vec2 blocks(vec2 p, vec2 size) {
  vec2 q = p / size;
  q.x += step(1., mod(floor(q.y), 2.)) * .5;
  vec2 c = floor(q), f = fract(q), e = min(f, 1. - f) * size;
  return vec2(min(e.x, e.y), hash12(c));
}
// Three random numbers for a cell, for about the price of one hash12.
vec3 hash32(vec2 p) {
  vec3 p3 = fract(vec3(p.xyx) * vec3(.1031, .1030, .0973));
  p3 += dot(p3, p3.yxz + 33.33);
  return fract((p3.xxy + p3.yzz) * p3.zyx);
}
// Irregular stones (Prague mosaic pavement): x = gap to the neighbouring stone, y = random.
vec2 stones(vec2 p) {
  vec2 i = floor(p), f = fract(p);
  float d1 = 64., d2 = 64., id = 0.;
  for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
    vec2 g = vec2(x, y);
    vec3 h = hash32(i + g);
    vec2 r = g + h.xy * .8 + .1 - f;
    float d = dot(r, r);
    if (d < d1) { d2 = d1; d1 = d; id = h.z; } else if (d < d2) d2 = d;
  }
  return vec2(sqrt(d2) - sqrt(d1), id);
}
float luma(vec3 c) { return dot(c, vec3(.299, .587, .114)); }
`;

// Patterns by id. Each takes the base colour and the position in metres (x east, y north).
export const PATTERNS_GLSL = /* glsl */ `
uniform float uTime;
uniform float uDirt;
uniform vec4 uGroundSeason;
uniform vec4 uMeadowSeason;
uniform vec4 uLawnSeason;
uniform vec4 uGardenSeason;
uniform vec4 uBedSeason;
uniform vec4 uPitchSeason;
uniform vec3 uWoodSeason;
uniform vec3 uFieldSeason;
vec3 pAsphalt(vec3 c, vec2 p) {
  c *= .9 + .18 * fbm(p * .3);
  c *= mix(1., .9, smoothstep(.62, .66, fbm(p * .07 + 3.)));          // repair patches
  float d = detail(p, .06), dc = detail(p, .15);
  if (d > 0.) c += (vnoise(p * 16.) - .5) * .07 * d;                   // aggregate
  c *= 1. - .14 * smoothstep(.6, .85, vnoise(p * vec2(.9, .25) + 23.)); // oil and tyre marks
  if (dc > 0.) {
    // (Broken into stretches: whole, the noise's contours close into loops that read as scribbles from the pavement.)
    float crack = (1. - smoothstep(.0, .016, abs(vnoise(p * .7) - .5))) * smoothstep(.42, .6, vnoise(p * .31 + 9.));
    c *= 1. - .3 * crack * dc * smoothstep(.55, .7, vnoise(p * .06 + 2.));
  }
  return c;
}
vec3 pSetts(vec3 c, vec2 p, vec2 size) {
  float d = detail(p, size.x);
  vec3 s = c * .85;
  if (d > 0.) {
    vec2 b = blocks(p, size);
    vec3 stone = c * (.8 + .4 * b.y) * (.92 + .16 * vnoise(p * 9.));
    s = mix(s, mix(c * .5, stone, smoothstep(.004, .02, b.x)), d);
  }
  return s * (.94 + .12 * fbm(p * .2));
}
vec3 pMosaic(vec3 c, vec2 p) {
  float d = detail(p, .09);
  vec3 m = c * .9;
  if (d > 0.) {
    vec2 s = stones(p * 11.);
    float dark = step(.9, s.y);                                        // a few grey stones
    vec3 stone = mix(c * (.9 + .18 * s.y), c * .62, dark);
    m = mix(m, mix(c * .6, stone, smoothstep(.03, .12, s.x)), d);
  }
  return m * (.95 + .1 * fbm(p * .25));
}
vec3 pSlabs(vec3 c, vec2 p) {
  float d = detail(p, .4);
  vec3 s = c * .95;
  if (d > 0.) {
    vec2 b = blocks(p, vec2(.6, .4));
    s = mix(s, mix(c * .72, c * (.9 + .15 * b.y), smoothstep(.004, .015, b.x)), d);
  }
  return s * (.93 + .14 * fbm(p * .15));
}
vec3 pGrass(vec3 c, vec2 p, vec4 season) {
#if GROUND_YEAR
  c *= season.rgb;
#endif
  c *= .82 + .32 * fbm(p * .18);
  float dry = smoothstep(.55, .75, fbm(p * .04 + 7.));
#if GROUND_YEAR
  dry = clamp(dry * season.w, 0., 1.);
#endif
  c = mix(c, c * vec3(1.12, 1.05, .78), dry);  // same dry patches, changing through the year
  c = mix(c, c * vec3(1.05, .9, .7), smoothstep(.6, .8, fbm2(p * .15 + 3.)) * .6);  // worn to earth
  // Lusher patches a metre or so across (darker, bluer) and thinner ones (paler, yellower),
  // and a finer mottle of tufts, each until it's too small for the pixel (pGrass in webgpu.ts).
  float clump = vnoise(p * .85 + 41.), seen1 = detail(p, 1.2);
  c = mix(c, c * vec3(.84, .92, .96), smoothstep(.55, .8, clump) * seen1 * .7);
  c = mix(c, c * vec3(1.1, 1.04, .86), smoothstep(.45, .2, clump) * seen1 * .45);
  c *= 1. + (vnoise(p * 2.3 + 17.) - .5) * .2 * detail(p, .45);
  float d = detail(p, .2);
  if (d > 0.) c += (vnoise(p * 5.) - .5) * .07 * d;
  return c;
}
vec3 pWood(vec3 c, vec2 p) {
#if GROUND_YEAR
  c *= uWoodSeason;
#endif
  return c * (.75 + .45 * fbm(p * .12)) + (vnoise(p * 3.) - .5) * .05;
}
vec3 pPitch(vec3 c, vec2 p) { return pGrass(c, p, uPitchSeason) * (.94 + .1 * step(.5, fract(p.x / 6.))); }
vec3 pDirt(vec3 c, vec2 p) {
  float d = detail(p, .08);
  c *= .85 + .25 * fbm(p * .5);
  if (d > 0.) c += (vnoise(p * 12.) - .5) * .08 * d;
  return c;
}
// Gravel and railway ballast: packed small stones, a few bigger light and dark ones,
// and faint wheel tracks worn into it.
vec3 pGravel(vec3 c, vec2 p) {
  float d = detail(p, .05);
  vec3 g = c;
  if (d > 0.) {
    vec2 s = stones(p * 22.);
    g = c * (.84 + .3 * s.y) * mix(.7, 1., smoothstep(.02, .1, s.x));
    g = mix(g, c * vec3(1.18, 1.16, 1.12), step(.94, hash12(floor(p * 7.))) * .5);
  }
  c = mix(c * (.93 + .1 * vnoise(p * 4.)), g, d);
  return c * (.9 + .16 * fbm(p * .35)) * mix(1., .93, smoothstep(.6, .7, fbm(vec2(p.x * .05, p.y * .8) + 5.)));
}
// Fields: straight crop rows in strips that change direction and tone.
vec3 pField(vec3 c, vec2 p) {
#if GROUND_YEAR
  c *= uFieldSeason;
#endif
  vec2 cell = floor(p / 90.);
  float a = hash12(cell) * 3.1416, t = hash12(cell + 3.7);
  vec2 d = vec2(cos(a), sin(a));
  float row = fract(dot(p, d) / 1.6);
  c *= mix(vec3(.95, 1.02, .9), vec3(1.07, 1., .88), t);
  c *= 1. - .1 * smoothstep(.35, .5, abs(row - .5)) * detail(p, 1.2);
  float fine = detail(p, .15);
  c *= .9 + .2 * fbm(p * .03);
  if (fine > 0.) c += (vnoise(p * 6.) - .5) * .04 * fine;
  return c;
}
vec3 pConcrete(vec3 c, vec2 p) {
  vec2 b = blocks(p, vec2(3., 2.4));
  return c * (.9 + .12 * fbm(p * .4)) * mix(.8, 1., smoothstep(.01, .04, b.x) * detail(p, 1.) + (1. - detail(p, 1.)));
}
vec3 pWater(vec3 c, vec2 p) {
  float n = fbm(p * vec2(.05, .012) + vec2(0., uTime * .03));
  c *= .88 + .2 * n;
  float d = detail(p, .5);
  if (d > 0.) c += smoothstep(.72, .8, fbm(p * vec2(.5, .09) + vec2(uTime * .02, uTime * .12))) * .1 * d; // glints
  return c;
}
// Dirt on paved ground: broad grimy patches and smaller stains.
// (Baked into uGrit, see GRIT.)
uniform sampler2D uGrit;
vec3 grit(vec3 c, vec2 p) {
  if (uDirt < .5) return c;
  vec2 g = texture(uGrit, p * ${1 / GRIT_M}).rg;
  return c * (1. - .22 * g.r) * (1. - .12 * g.g * detail(p, .6));
}
// The 30th, 70th and 90th percentiles of the interpolated noise lattice,
// with short transitions between repaint ages. Keep in sync with webgpu.ts.
vec3 pPaint(vec3 c, vec2 p) {
  float section = vnoise(p / 140.);
  float age = .04 + .19 * smoothstep(.34, .40, section)
                  + .35 * smoothstep(.60, .66, section)
                  + .42 * smoothstep(.765, .825, section);
  vec3 fresh = c;
  c *= vec3(.93, .92, .88) * (.88 + .14 * fbm(p * .35));
  float wear = smoothstep(.5, .8, fbm(p * 1.1 + 13.) * .7 + vnoise(p * 4.3) * .3);
  float near = detail(p, .04);
  // Flaking in clusters (where the paint has started to go), not evenly over it.
  float flaky = smoothstep(.45, .7, fbm(p * 2.3 + 5.));
  float chips = near > 0. ? smoothstep(.55, .7, vnoise(p * 34.)) * flaky * near : 0.;
  float specks = near > 0. ? smoothstep(.86, .95, vnoise(p * 61. + 7.)) * near : 0.;
  c = mix(c, vec3(.3, .3, .29), clamp(wear * .72 + chips * .7, 0., .85));
  c *= 1. - specks * .35;
  return mix(fresh, grit(grit(c, p), p + 41.), age);
}
// Tactile paving (p in its laying's axes, x along the strip): 40 cm concrete tiles, studs
// 6 cm apart (23) or ribs across the strip's width running along it (24), lit from above
// up close and plain from afar (as tactile() in webgpu.ts).
vec3 pTactile(vec3 c, vec2 p, bool studs) {
  float tile = blocks(p, vec2(.4, .4)).x, d = detail(p, .06);
  c *= .92 + .1 * fbm(p * 3.) ;
  c *= mix(.86, 1., smoothstep(.004, .012, tile));
  if (d > 0.) {
    float relief;
    if (studs) {
      vec2 q = fract(p / .06) - .5;
      float r = length(q), top = smoothstep(.27, .2, r);
      relief = top * (.12 + .1 * (q.y - q.x) / .3) - .14 * smoothstep(.36, .27, r) * (1. - top);
    } else {
      float r = abs(fract(p.y / .075) - .5) * 2.;
      relief = .14 * smoothstep(.55, .25, r) - .1 * smoothstep(.75, .95, r);
    }
    c *= 1. + relief * d;
  }
  return c;
}
// A planted flower bed (as flowerbed() in webgpu.ts): bedding plants grown into a cover over
// the earth, flowering in one colour a bed (over some 40 m), the season's
// (uBedSeason); from afar, the bed's green and colour mixed.
vec3 pFlowerbed(vec3 c, vec2 p) {
  vec3 soil = pDirt(c, p);
  if (uBedSeason.x < .01) return soil;
  // (One colour over some 40 m, so a bed is mostly one: the shader doesn't know its outline.)
  float pick = hash12(floor(p / 40. + vec2(vnoise(p * .2), vnoise(p * .2 + 9.)) * .5) + uBedSeason.z * 17.);
  vec3 bloom = pick < .25 ? vec3(.62, .05, .05) : pick < .42 ? vec3(.82, .3, .45) : pick < .58 ? vec3(.86, .85, .8) : pick < .72 ? vec3(.36, .12, .5) : pick < .86 ? vec3(.88, .4, .04) : vec3(.88, .72, .08);
  // Plants grown together into a cover, a little earth showing between: leaves from two
  // scales of noise (no grid), flowers in specks over them.
  float cover = smoothstep(.3, .55, fbm(p * 3.1) * .55 + vnoise(p * 9.) * .45);
  float d = detail(p, .15);
  vec3 leaf = vec3(.09, .18, .055) * (.75 + .5 * vnoise(p * 5.3 + 3.));
  float fl = d > 0. ? smoothstep(.55, .72, vnoise(p * 31.) * .7 + vnoise(p * 67. + 4.) * .3) * cover : 0.;
  vec3 near = mix(soil, mix(leaf, bloom * (.8 + .4 * vnoise(p * 13.)), fl * uBedSeason.y), cover);
  vec3 far = mix(soil, mix(leaf * 1.1, bloom, .45 * uBedSeason.y), .85);
  return mix(soil, mix(far, near, d), uBedSeason.x);
}
#ifdef PATH_BORDER
varying vec2 vBorder;
#endif
vec3 pattern(int id, vec3 c, vec2 p) {
#ifdef PATH_BORDER
  if (id == 27) {
    float d = vBorder.y, q = vBorder.x / .22;
    float edge = min(min(d, .13-d), .22*abs(fract(q+.5)-.5));
    float flecks = vnoise(p*55.);
    if (-d > max(.009, .085*vnoise(p*2.8) + .055*flecks - .045)) discard;
    if (d < 0.) return mix(vec3(.175,.128,.077), vec3(.14,.20,.057), .65*smoothstep(.008,.11,-d))
      * (.55+flecks) * (.51+.49*smoothstep(0.,.022,-d));
    return grit(c * (.87 + .26*hash12(vec2(floor(q), 1.))) * (.55 + .45*smoothstep(.001,.008,edge)), p);
  }
#endif
  if (id == 1) return grit(pAsphalt(c, p), p);
  if (id == 25) return pFlowerbed(c, p);
  if (id == 22) return pPaint(c, p);
  if (id == 23 || id == 24) return grit(pTactile(c, p, id == 23), p);
  if (id == 2) return grit(pSetts(c, p, vec2(.17, .14)), p);
  if (id == 3 || id == 16) return grit(pMosaic(c, p), p);
  if (id == 4) return grit(pSlabs(c, p), p);
  if (id == 5) return pGrass(c, p, uGroundSeason);
  if (id == 6) return pWood(c, p);
  if (id == 7) return pPitch(c, p);
  if (id == 8) return pDirt(c, p);
  if (id == 9 || id == 20) return grit(pConcrete(c, p), p);
  if (id == 10 || id == 17) return pWater(c, p);
  if (id == 11) return pGravel(c, p);
  if (id == 12) return pField(c, p);
  if (id == 13) return pGrass(c, p, uMeadowSeason);
  if (id == 14) return pGrass(c, p, uLawnSeason);
  if (id == 15) return pGrass(c, p, uGardenSeason);
  return c;
}
`;

// Weather on the ground (weather.ts sets the uniforms): wet paving darker, with
// puddles that mirror the sky and the lamps and ripple while it rains; snow lying
// thick on grass and earth, thinner and slushy on the roads and pavements. `shine`:
// how much of a mirror the ground is there.
export const WEATHER_GLSL = /* glsl */ `
uniform float uWet;
uniform float uSnow;
uniform float uStreetSnow;
uniform float uRain;
uniform vec3 uSkyRef;
float ripples(vec2 p) {
  p *= 2.5;
  vec2 i = floor(p), f = fract(p);
  float t = fract(uTime * 1.1 + hash12(i));
  vec2 c = vec2(hash12(i + 1.7), hash12(i + 4.3)) * .6 + .2;
  return (1. - t) * smoothstep(.07, 0., abs(length(f - c) - t * .45));
}
vec3 weathered(int id, vec3 c, vec2 p, inout float shine) {
  if (id == 10 || id == 17) { shine = .35; return c; }
  bool paved = id <= 4 || id == 9 || id == 16 || id == 20 || (id >= 22 && id != 26), road = id == 1 || id == 2;
  // Streets cleared of snow are wet with the slush.
  float wet = paved && uSnow > .01 ? max(uWet, uSnow * (1. - uStreetSnow) * .8) : uWet;
  if (wet > .01) {
    c *= mix(1., paved ? .6 : .78, wet);
    if (paved) {
      float puddle = smoothstep(.66, .71, fbm2(p * .3 + 31.) * .75 + fbm2(p * .04 + 7.) * .35) * smoothstep(.35, .9, wet);
      shine = (.1 + .4 * puddle) * wet;
      c *= 1. - .35 * puddle;
      float d = uRain > .01 ? detail(p, .12) * puddle : 0.;
      if (d > 0.) shine += ripples(p) * uRain * .8 * d;
    }
  }
  // (A railway's rail heads, 26, stay bare: the trains keep them clear.)
  if (uSnow > .01 && id != 26) {
    // The roads are cleared first; the pavements keep some along their edges.
    float lie = road ? uStreetSnow : paved ? .15 + .85 * uStreetSnow : 1.;
    float n = fbm2(p * .3 + 9.);
    float cover = smoothstep(n * .6, n * .6 + .25, uSnow * lie * 1.15);
    vec3 snow = vec3(.78, .8, .84) * (.94 + .06 * vnoise(p * 4.));
    if (paved) snow = mix(snow * vec3(.72, .7, .68), snow, uStreetSnow * uStreetSnow);   // trodden and driven to slush
    c = mix(c, snow, cover);
    shine *= 1. - cover;
  }
  return c;
}
`;

// What a puddle mirrors there: the sky, under what mirror.ts drew of the scene, wavering with
// the ripples.
const MIRROR_GLSL = /* glsl */ `
uniform sampler2D uMirror;
uniform mat4 uMirrorMatrix;
uniform float uMirrorOn;
uniform float uMirrorK;
uniform vec2 uMirrorBright;
uniform float uMirrorNight;
vec3 mirrorOf(vec3 w, vec2 p) {
  if (uMirrorOn < .5) return uSkyRef;
  vec2 o = (vec2(vnoise(p * 3. + uTime * .7), vnoise(p * 3. + 17. - uTime * .6)) - .5) * (.06 + .3 * uRain);
  vec4 q = uMirrorMatrix * vec4(w.x + o.x, w.y, w.z - o.y, 1.);
  vec4 m = textureLod(uMirror, q.xy / q.w, 0.);
  return (uSkyRef * (1. - m.a) + m.rgb * .06) * (uMirrorK / .06) + max(m.rgb - uMirrorBright.x, 0.) * uMirrorBright.y * uMirrorNight;
}
`;

export const PATTERN: Record<string, number> = { flat: 0, asphalt: 1, setts: 2, mosaic: 3, slabs: 4, grass: 5, wood: 6, pitch: 7, dirt: 8, concrete: 9, water: 10, gravel: 11, field: 12, meadow: 13, lawn: 14, garden: 15, pavement: 16, quietWater: 17, groovedRail: 18, graniteKerb: 20, stairStone: 21, paint: 22, tactileStuds: 23, tactileRibs: 24, flowerbed: 25, railHead: 26, pathBorder: 27 };

// Buildings: tiles laid in rows down the slope of every roof face (the slope comes
// from the face normal), slate in smaller rows, gravel on flat roofs, and a grid of
// windows on the walls, one row per storey (fStorey) with shopfronts at street level.
const BUILDING_GLSL = /* glsl */ `
// A line width m wide, dist m from the pixel, as a pixel w across sees it: one too thin
// to draw is drawn wider and fainter, keeping its share of the pixel, instead of dropped.
// It fades out when lines period m apart come too close to draw apart (they'd shimmer).
float thinLine(float dist, float width, float w, float period) {
  float ww = max(w * .75, width);
  return (1. - smoothstep(ww * .35, ww, dist)) * width / ww * (1. - smoothstep(period * .3, period * .6, w));
}
// Tiles of a roof aren't all alike: some patches newer, some more weathered, in streaks
// along the rows. Fixed to the roof (q: across and down the slope, m), and broad enough to
// stay when the tiles and rows are too fine to draw. The finer part fades by rowMap, a
// row's depth on the map; w: the pixel's footprint.
float tileMottle(vec2 q, float w, float rowMap) {
  float fine = (vnoise(vec2(q.x / 1.4, q.y / .6) + 3.7) - .5) * .2;
  float broad = (vnoise(vec2(q.x / 4.5, q.y / 1.8) + 11.3) - .5) * .16;
  return 1. + fine * (1. - smoothstep(rowMap * 1.2, rowMap * 2.6, w)) + broad;
}
vec3 roofTilesAs(vec3 c, vec2 wp, vec3 n, float slate) {
  vec2 down = normalize(vec2(n.x, -n.z) + vec2(0., .0001));   // the nudge keeps a flat face from being 0/0
  vec2 across = vec2(-down.y, down.x);
  vec2 size = mix(vec2(.26, .32), vec2(.3, .22), slate);
  vec2 q = vec2(dot(wp, across), dot(wp, down) / max(n.y, .3));
  vec2 b = blocks(q, size);
  float row = fract(q.y / size.y);
  float rowTone = .96 + .08 * hash12(vec2(floor(q.y / size.y), 4.7));
  vec3 t = c * (.9 + .2 * b.y);
  t *= mix(vec3(1.07, .95, .86), vec3(.95, 1., 1.05), fract(b.y * 7.3));           // fired-clay variation, tile by tile
  t *= (.8 + .25 * smoothstep(0., .4, row)) * rowTone;                         // overlap shadow
  t = mix(t * .72, t, smoothstep(0., .012, b.x));
  // Further off, the rows without their tiles, then all of it averaged (beaverTiles).
  vec3 mean = c * vec3(.98, .945, .925);
  vec3 rows = mean * (.8 + .25 * smoothstep(0., .4, row)) * rowTone;
  float rowMap = max(n.y, .3) * size.y, w = length(fwidth(wp));
  float tilesSeen = 1. - smoothstep(size.x * .25, size.x * .7, w), rowsSeen = 1. - smoothstep(rowMap * .3, rowMap * .7, w);
  c = mix(mean * .99, mix(rows, t, tilesSeen), rowsSeen) * tileMottle(q, w, rowMap);
  c *= .88 + .24 * fbm(wp * .22);                                              // weathering
  return mix(c, c * vec3(.86, .9, .8), smoothstep(.62, .75, fbm(wp * .09 + 4.)) * .7);
}
// Beaver-tail tiles (bobrovky), as on most of the old town's roofs, laid double: the
// rows one above the other without offset, and under each row a second layer half a
// tile over, whose round ends show in the gaps between the round ends above. Tile to
// tile from orange to brown, darker in patches.
float beaverEnd(float x) { float u = fract(x) * 2. - 1.; return 1. - .32 * (1. - sqrt(max(0., 1. - u * u))); }
vec3 beaverTiles(vec3 c, vec2 wp, vec3 n) {
  vec2 down = normalize(vec2(n.x, -n.z) + vec2(0., .0001));
  vec2 q = vec2(dot(wp, vec2(-down.y, down.x)), dot(wp, down) / max(n.y, .3)) / vec2(.18, .3);
  float row = floor(q.y), fy = fract(q.y);
  // The top layer, or where its round end leaves a gap, the layer under it, or deeper.
  float top = step(fy, beaverEnd(q.x)), under = (1. - top) * step(fy, beaverEnd(q.x + .5));
  float x = q.x + .5 * (1. - top);
  float col = floor(x), fx = fract(x);
  float h = hash12(vec2(col, row * 2. + 1. - top));
  float patch_ = vnoise(vec2(col, row) * .23);
  float rowTone = .96 + .08 * hash12(vec2(row, 4.7));   // a row laid together, a shade of its own
  vec3 t = c * (.8 + .28 * h) * (1.08 - .28 * smoothstep(.55, .85, patch_));
  t *= mix(vec3(1.06, .97, .9), vec3(.9, .94, 1.), fract(h * 7.3));
  t *= (.9 + .14 * smoothstep(0., .6, fy)) * rowTone;
  t *= mix(1., mix(.45, .72, under), 1. - top);  // under the top layer, in its shadow
  t *= mix(.62, 1., smoothstep(0., .05, min(fx, 1. - fx)));
  // Further off, the tiles across a row are too fine to draw but the rows, deeper, aren't
  // yet: the row as its tiles average out (colour, joints, the gaps between the round
  // ends). Further still, all of that averaged, and a mottle fixed to the roof that stays.
  vec3 mean = c * vec3(.93, .905, .9);
  float a = 1. - clamp((1. - fy) / .32, 0., 1.), gap = 1. - sqrt(max(0., 1. - a * a));
  vec3 rows = mean * (.9 + .14 * smoothstep(0., .6, fy)) * (1. - .42 * gap) * rowTone;
  float rowMap = max(n.y, .3) * .3, w = length(fwidth(wp));
  float tilesSeen = 1. - smoothstep(.045, .126, w), rowsSeen = 1. - smoothstep(rowMap * .3, rowMap * .7, w);
  c = mix(mean * .99 * .971, mix(rows, t, tilesSeen), rowsSeen) * tileMottle(q * vec2(.18, .3), w, rowMap);
  c *= .9 + .2 * fbm(wp * .22);
  return mix(c, c * vec3(.86, .9, .8), smoothstep(.62, .75, fbm(wp * .09 + 4.)) * .7);
}
// Clay tiles, or slate on grey roofs where the material isn't known.
vec3 roofTiles(vec3 c, vec2 wp, vec3 n) {
  if (max(c.r, max(c.g, c.b)) - min(c.r, min(c.g, c.b)) > .08) return beaverTiles(c, wp, n);
  return roofTilesAs(c, wp, n, 1.);
}
// Sheet metal: pans running down the slope between thin standing seams (a lit edge and
// a faint shadow beside it), each a shade of its own and laid in sheets of about 2.4 m,
// now and then one replaced or gone rusty (not on copper), so that it reads as metal
// from the game's height; a broad, soft sheen; copper with verdigris in patches.
vec3 sheetRoof(vec3 c, vec2 wp, vec3 n, float copper) {
  vec2 down = normalize(vec2(n.x, -n.z) + vec2(0., .0001));
  float a = dot(wp, vec2(-down.y, down.x)) / .6, b = dot(wp, down) / 2.4;
  float seam = fract(a);
  float pan = fract(sin(floor(a) * 12.9898) * 43758.5453);
  float sheet = fract(sin(floor(a) * 78.233 + floor(b) * 37.719) * 43758.5453);
  vec3 tone = c * (.92 + .09 * pan);
  tone = mix(tone, tone * 1.12, step(.93, sheet) * step(sheet, .97) * (1. - copper));
  tone = mix(tone, tone * vec3(1.02, .8, .62), step(.97, sheet) * (1. - copper));
  vec3 t = tone * (1. + .07 * (1. - smoothstep(0., .035, seam)) - .06 * smoothstep(.94, 1., seam));
  t = mix(t, t * vec3(.82, 1.1, 1.02) + vec3(.02, .06, .05), copper * smoothstep(.45, .8, fbm(wp * .25)) * .7);
  // Further off, each seam a thin dark line between the pans.
  float w = length(fwidth(wp));
  vec3 lines = mix(c, tone, detail(wp, .6)) * (1. - .25 * thinLine(min(seam, 1. - seam) * .6, .03, w, .6));
  return mix(lines, t, detail(wp, .3)) * (.95 + .1 * fbm(wp * .04));
}
// A mansard's steep lower slope (facades.ts, mansardCoords): a window in every bay of
// about 3.2 m, 1.3 m high from 0.6 m up the slope, in a light frame. mansardGlass is 1 on
// the glass, for the windows lit at night.
float mansardGlass(vec4 f, float grow) {
  float bays = max(1., floor(f.z / 3.2 + .5)), bay = fract(f.x / f.z * bays) * f.z / bays;
  float half_ = f.z / bays * .5;
  return step(abs(bay - half_), .45 + grow) * step(.6 - grow, f.y) * step(f.y, 1.9 + grow);
}
vec3 mansardWindows(vec3 c, vec4 f) {
  c = mix(c, vec3(.74, .72, .68), mansardGlass(f, .08));
  return mix(c, vec3(.16, .19, .23), mansardGlass(f, 0.));
}
// A roof window (pipeline/roof_details.py; f.xy 0-1 across and up it): a grey metal
// frame round glass that shows more sky towards the top.
float roofGlass(vec4 f) {
  return step(.1, min(min(f.x, 1. - f.x), min(f.y, 1. - f.y)));
}
vec3 roofWindow(vec4 f) {
  return mix(vec3(.42, .4, .38), mix(vec3(.12, .15, .19), vec3(.3, .36, .43), f.y), roofGlass(f));
}
// A flat roof's own axes (map/roofEdges.ts: its grain, the fraction of w, 0-.45 for
// 0-90°): x along one pair of its walls, y along the other.
vec2 roofAxes(vec2 wp, float w) {
  float a = fract(w) * 3.4906585;
  vec2 g = vec2(cos(a), sin(a));
  return vec2(dot(wp, g), dot(wp, vec2(-g.y, g.x)));
}
// What every flat roof gets with age: broad patches the sun has bleached, and round each
// drain (one in most cells of 14 m) the grime that rain leaves where it gathers, with a
// tide line at its edge. q: the roof's own axes; seed: the building's.
vec3 flatAge(vec3 c, vec2 wp, vec2 q, float seed) {
  c *= .95 + .1 * fbm2(wp * .045 + seed * 31.);
  vec2 dq = q / 14. + seed * 5.3, id = floor(dq);
  vec2 off = (fract(dq) - .3 - .4 * vec2(hash12(id + 3.1), hash12(id + 8.7))) * 14.;
  float has = step(.3, hash12(id + 1.3)), r = 2. + 2.2 * hash12(id + 5.9);
  float d = length(off) / r + (fbm2(wp * .22 + seed * 7.) - .5) * 1.3 + (vnoise(wp * .9) - .5) * .3;
  float grime = (1. - smoothstep(.15, 1., d)) * has, tide = smoothstep(.8, .97, d) * (1. - smoothstep(.97, 1.12, d)) * has;
  c = mix(c, c * vec3(.74, .72, .69), grime * .7);
  c *= 1. - .12 * tide * detail(wp, .3);
  return mix(c, vec3(.07), (1. - smoothstep(.12, .16, length(off))) * has * .85 * detail(wp, .2));
}
// Gravel, or a roof we know nothing of: grains and stones.
vec3 flatRoof(vec3 c, vec2 wp, vec2 q, float seed) {
  c *= .86 + .22 * fbm(wp * .5);
  c *= 1. + (vnoise(wp * 7.) - .5) * .22 * detail(wp, .15) + (vnoise(wp * 23. + 5.) - .5) * .2 * detail(wp, .05);
  c *= 1. + (vnoise(wp * 2.2 + 9.1) - .5) * .12 * detail(wp, .45);   // raked and trodden unevenly
  return flatAge(c, wp, q, seed);
}
// Bitumen in rolls a metre wide and about eight long, each a shade of its own, the next
// one's lap a darker line along the seam; patches of newer sheet over old repairs.
// q: the roof's own axes.
vec3 bitumenRoof(vec3 c, vec2 wp, vec2 q, float seed) {
  float row = floor(q.y), along = q.x / 8. + hash12(vec2(row, seed * 91.));
  float rollTone = .91 + .18 * hash12(vec2(row, floor(along)) + seed * 13.);
  vec3 t = c * rollTone;
  float s = fract(q.y), e = fract(along) * 8.;
  t *= 1. - .3 * (1. - smoothstep(.02, .08, s)) + .06 * smoothstep(.08, .14, s) * (1. - smoothstep(.14, .3, s));
  t *= 1. - .12 * (1. - smoothstep(0., .05, min(e, 8. - e)));
  // Further off, the rolls a shade each and their laps thin dark lines, a metre apart.
  vec3 rolls = mix(c, c * rollTone, detail(wp, 1.)) * (1. - .3 * thinLine(min(s, 1. - s), .05, length(fwidth(wp)), 1.));
  t = mix(rolls, t, detail(wp, .4));
  // Patches: one in a few cells of 5 by 4 m, square to the walls.
  vec2 cs = vec2(5., 4.), cq = q / cs + seed * 3.7, id = floor(cq), f = fract(cq);
  vec3 h = vec3(hash12(id), hash12(id + 7.3), hash12(id + 19.1));
  vec2 lo = .1 + .3 * h.xy, hi = lo + .25 + .3 * h.yz;
  vec2 in2 = step(lo, f) * step(f, min(hi, .95));
  vec2 rim2 = step(lo - .015, f) * step(f, min(hi, .95) + .015);
  float repair = in2.x * in2.y * step(.78, h.z), rim = rim2.x * rim2.y * step(.78, h.z) - repair;
  t = mix(t, mix(vec3(luma(c)), c, .6) * (.84 + .08 * vnoise(wp * 3.)), repair * detail(wp, 1.));
  t = mix(t, c * 1.18, rim * .7 * detail(wp, .3));
  t *= 1. + (vnoise(wp * 25.) - .5) * .1 * detail(wp, .05);
  return flatAge(t, wp, q, seed);
}
// A plastic membrane in sheets two metres wide, welded along a paler seam, and dirt.
vec3 membraneRoof(vec3 c, vec2 wp, vec2 q, float seed) {
  float row = floor(q.y / 2.), s = fract(q.y / 2.) * 2., along = q.x / 18. + hash12(vec2(row, seed * 37.));
  float e = fract(along) * 18.;
  float sheetTone = .96 + .08 * hash12(vec2(row, floor(along)) + seed * 11.);
  vec3 t = c * sheetTone;
  // The weld: a paler strip 4 cm wide, the edge of the sheet over it a fine dark line,
  // and dirt caught along it.
  float weld = 1. - smoothstep(.015, .045, s), edge = 1. - smoothstep(.0, .015, s);
  t *= 1. + .12 * weld - .22 * edge;
  t = mix(mix(c, c * sheetTone, detail(wp, 2.)), t, detail(wp, .25));   // (further off the sheets keep their shades)
  t *= 1. - (.12 + .06 * vnoise(wp * 2.)) * (1. - smoothstep(.04, .16, s)) * detail(wp, .6);
  t *= 1. - .14 * (1. - smoothstep(.0, .06, min(e, 18. - e))) * detail(wp, .4);
  t *= .97 + .06 * vnoise(wp * 1.3) + (vnoise(wp * 6. + 2.) - .5) * .05 * detail(wp, .1);
  return flatAge(t, wp, q, seed);
}
// A sedum roof, the usual planted one: mats of little plants, greener where they grow
// well and dry brown where they don't, with paler specks of dry tips and stones.
vec3 plantedRoof(vec3 c, vec2 wp) {
  float d1 = detail(wp, .3), d2 = detail(wp, .1);
  float grow = smoothstep(.35, .7, fbm2(wp * .12 + 3.));
  vec3 t = mix(c * vec3(1.1, .88, .7), c * vec3(.95, 1.25, .72), grow);
  t *= .82 + .3 * fbm2(wp * .7 + 9.);
  t *= .85 + .3 * mix(.5, vnoise(wp * 2.6), d1);
  t *= 1. + (vnoise(wp * 9. + 3.1) - .5) * .25 * d2;
  // Single plants: a round speck in some cells of 25 cm, green, rust or pale.
  vec2 cq = wp * 4., id = floor(cq);
  float h = hash12(id + 17.), rr = (.045 + .03 * fract(h * 13.)) * 4.;
  vec2 o = fract(cq) - .5 - (vec2(fract(h * 7.), fract(h * 31.)) - .5) * .4;
  float dot_ = (1. - smoothstep(rr * .7, rr, length(o))) * step(.45, h) * detail(wp, .12);
  vec3 tint = h < .65 ? c * vec3(1.25, 1.45, .75) : h < .85 ? c * vec3(1.4, .95, .72) : c * vec3(1.7, 1.6, 1.3) + .02;
  t = mix(t, tint, dot_ * .5);
  // and the same in broader clumps, for the view from further up.
  return mix(t, c * vec3(1.15, 1.3, .8), smoothstep(.72, .85, fbm2(wp * 1.1 + 19.)) * .35 * d1);
}
// A glass roof over an atrium: panes about 1.5 by 3 m between light bars, each pane
// catching the sky a little differently.
vec3 glassRoof(vec3 c, vec2 wp, vec2 q) {
  vec2 cs = vec2(1.5, 3.), cq = q / cs, f = fract(cq), e = min(f, 1. - f) * cs;
  vec3 pane = c * (.85 + .3 * hash12(floor(cq))) + vec3(.02, .03, .04) * f.y;
  float bar = 1. - smoothstep(.015, .035, min(e.x, e.y));
  return mix(c, mix(pane, mix(c, vec3(.3, .32, .34), .7), bar * .7), detail(wp, .5));
}
// An air-conditioning unit's top (map/roofDetails.ts; f: metres along and across it, its
// depth): a fan in each square of it, a dark grille of rings round a hub inside a shroud.
vec3 fanTop(vec3 c, vec4 f, vec2 wp) {
  vec2 p = vec2(fract(f.x / f.z) - .5, f.y / f.z - .5) * f.z;
  float r = length(p), R = f.z * .4, d = detail(wp, .15);
  vec3 grille = vec3(.05, .055, .06) * (1. + .8 * (.5 + .5 * sin(r * 70.)) * d);
  vec3 t = mix(c, c * 1.08, 1. - smoothstep(R, R + .06, r));
  t = mix(t, grille, 1. - smoothstep(R - .02, R, r));
  return mix(t, vec3(.2, .21, .22), 1. - smoothstep(.08, .1, r));
}
// A solar panel (map/roofDetails.ts; f: metres across the row and up its slope): modules
// a metre wide in a silver frame, each of 6 by 10 dark cells, a little sky in the glass
// towards the top.
vec3 solarPanel(vec4 f, vec2 wp) {
  vec2 m = vec2(f.x, f.y / 1.68), id = floor(m), g = fract(m);
  vec3 c = vec3(.022, .03, .052) * (.9 + .2 * hash12(id + 3.)) + vec3(.012, .016, .024) * g.y;
  vec2 cell = fract(g * vec2(6., 10.)), ce = min(cell, 1. - cell) / vec2(6., 10.);
  c = mix(c, vec3(.06, .075, .1), (1. - smoothstep(.004, .01, min(ce.x, ce.y * 1.68))) * detail(wp, .08) * .7);
  float edge = min(min(g.x, 1. - g.x), min(g.y, 1. - g.y) * 1.68);
  return mix(c, vec3(.33, .34, .35), (1. - smoothstep(.02, .035, edge)) * detail(wp, .2));
}
// A terrace: slabs half a metre across with dark joints.
vec3 pavingRoof(vec3 c, vec2 wp) {
  vec2 b = blocks(wp, vec2(.5));
  vec3 t = c * (.93 + .12 * b.y);
  t = mix(t * .72, t, smoothstep(0., .02, b.x));
  return mix(c, t, detail(wp, .5)) * (.93 + .12 * fbm(wp * .2));
}
// A dark roof the photos called bitumen, but too coloured to be: blue is glass (2), olive
// or brown a planted roof gone brown (1); else 0.
float darkRoofAs(vec3 c) {
  float hi = max(c.r, max(c.g, c.b)), sat = (hi - min(c.r, min(c.g, c.b))) / max(hi, 1e-3);
  return sat < .4 ? 0. : c.b > c.r * 1.3 && c.b >= c.g ? 2. : 1.;
}
// Age on top of any roof colour: moss in clumps (more on the shaded north slopes), dark
// streaks running down from the ridge, and stains. Each building ages differently, by a
// number taken from its colour. Flat roofs get only a little. c0: the colour before shading.
// more: 0-1, thicker moss (ROOF_CLUTTER, on clay tiles).
vec3 roofWeatherMore(vec3 c, vec3 c0, vec2 wp, vec3 n, float more) {
  float seed = colourSeed(c0);
  float age = .25 + .75 * smoothstep(.2, .9, fract(seed * 7.3 + vnoise(wp * .02) * .35));
  float flat_ = smoothstep(.85, .97, n.y);
  vec2 down = normalize(vec2(n.x, -n.z));
  vec2 s = vec2(dot(wp, vec2(-down.y, down.x)), dot(wp, down));
  float north = .5 + .5 * down.y;
  float d = detail(wp, .3);
  float clump = fbm2(wp * .35 + seed * 40.);
  float moss = smoothstep(.5 - .13 * more, .72, clump + (north - .5) * (.18 + .12 * more)) * mix(age, 1., .4 * more) * mix(.9, .2, flat_) * d;
  c = mix(c, c * vec3(.62, .82, .42) + vec3(.01, .03, 0.), moss * (.75 + .13 * more));
  float streak = smoothstep(.5, .85, vnoise(vec2(s.x * 2.2 + seed * 50., s.y * .1)));
  c *= 1. - streak * .22 * age * (1. - flat_) * d;
  return c * (1. - .1 * flat_ * age * smoothstep(.5, .8, fbm2(wp * .12 + seed * 9.)));
}
vec3 roofWeather(vec3 c, vec3 c0, vec2 wp, vec3 n) { return roofWeatherMore(c, c0, wp, n, 0.); }
// Weathering on every wall: soot in broad patches, rain streaks running down, and the
// splashed dirt along the bottom. f: along the wall, height, length, style.seed.
vec3 grime(vec3 c, vec4 f) {
  float seed = fract(f.w) * 97.;
  c *= .76 + .34 * fbm2(vec2(f.x * .1 + seed, f.y * .07));
  float streak = fbm2(vec2(f.x * 1.8 + seed, f.y * .12));
  c *= 1. - .28 * smoothstep(.5, .8, streak) * detail(f.xy, .4);
  c *= mix(.66, 1., smoothstep(0., 1.4, f.y));
  // The dirt rain splashes up off the pavement, and the dark where wall and pavement meet
  // (wallFoot in webgpu/buildings.ts, which also has the plaster's mottling and grain).
  float edge = .16 + .55 * fbm2(vec2(f.x * 1.1 + seed, 3.7));
  c = mix(c, c * vec3(.74, .71, .66), .75 * (1. - smoothstep(edge * .35, edge, f.y)) * detail(f.xy, .5));
  return c * mix(.6, 1., smoothstep(0., .14, f.y));
}
vec3 facade(vec3 c, vec2 f, float bayWidth, vec2 st) {
  float along = f.x, h = f.y;
  float bay = fract(along / bayWidth), storey = fract((h - st.x) / st.y);
  float upper = step(st.x, h);
  float win = step(.3, bay) * step(bay, .7) * step(.3, storey) * step(storey, .78) * upper;
  float shop = step(.12, bay) * step(bay, .88) * step(.6, h) * step(h, st.x - .7) * (1. - upper);
  vec3 glass = vec3(.16, .19, .23) + .06 * vnoise(vec2(along, h) * .7);
  float m = max(win, shop * .85);
  float d = detail(f, .9);
  c = mix(c, glass, m * d);
  return mix(c, c * 1.08, (1. - m) * step(.92, storey) * upper * d);           // cornice line
}
`;

// A round hole through the buildings above the player while they're in a passage
// under a building, so the car stays in view: (x, y above which to cut, z, radius).
// Shadows are drawn without it, so the passage stays in the building's shade.
// Graphics settings (graphics.ts): dirt on the paving and grime on the walls (1 on,
// 0 off), and the small leaves on the trees (vegetation.ts).
export const DIRT = { value: 1 };
export const LEAVES = { value: 1 };
// Roof tiles, gravel and weathering; kept separate from wall and ground dirt.
export const ROOF_DETAIL = { value: 1 };
// Roof clutter: aerials, chimney pots, more chimneys and small dormers (map/roofClutter.ts,
// added to tiles as they load) and thicker moss on clay tiles. On at the High graphics
// setting and above, pending a look at it.
export const ROOF_CLUTTER = { value: 0 };

// The weather (weather.ts): how wet the ground is, how much snow lies, how hard it's
// raining (0–1 each), and the colour of the sky mirrored in the puddles.
export const WET = { value: 0 };
// From above, a puddle mirrors a lamp only close to the spot under its head: where the
// lamp's light on the ground (its brightness) is between these, it starts to show, and
// it is whole where it is brightest. (Mirroring all of a pool's light lit the puddles up
// as pale blotches over the whole street.)
export const LAMP_MIRROR = [0.8, 1.5];
export const SNOW = { value: 0 };
// How much of that snow is still on the streets and pavements (weather.ts: all of it
// at night, less and less through the day).
export const STREET_SNOW = { value: 1 };
export const RAIN = { value: 0 };
// The drifting mist, the mist over the river and the rings of raindrops in the puddles:
// 0 on the Lowest graphics tier (graphics.ts), which draws none of them.
export const WEATHER_DETAIL = { value: 1 };
// How bare the broadleaf trees are (weather.ts): 1 in winter or under snow, their
// leaves falling as it grows, each tree's in its own time; evergreens keep theirs
// (vegetation.ts).
export const BARE = { value: 0 };
// The time of year for the trees (season.ts, set by weather.ts): how far the leaves have
// turned, how much the fruit trees are in flower, and how fresh the new leaves are; and
// whether the Christmas lights are up (w, christmasLights.ts).
export const SEASON = { value: new THREE.Vector4(0, 0, 0, 0) };
// The wind in the trees seen from the street (webgpu/streetTrees.ts): the clock in seconds,
// how hard it blows (about 0.3 on a calm day, 1 in a storm) and which way (x, z).
export const TREE_SWAY = { value: new THREE.Vector4(0, 0.3, 1, 0) };
export const SKY_REF = { value: new THREE.Color(0, 0, 0) };
// What a car's paint mirrors low down, where a real street has its buildings and trees:
// in the same light as SKY_REF, darker (sky.ts).
export const STREET_REF = { value: new THREE.Color(0, 0, 0) };
// The river and ponds (webgpu.ts): waves that mirror the sky, the sun and the lamps
// (graphics.ts: 1 on, 0 the plain water; a setting, and never on Lowest), and for them where the sun or the
// moon stands and how bright it is (sky.ts).
export const WATER = { value: 1 };
export const SUN_DIR = { value: new THREE.Vector3(0, 1, 0) };
export const SUN_LIGHT = { value: new THREE.Color(0, 0, 0) };
// How strong the sunlight through the street trees' leaves is (webgpu/streetTrees.ts), 1;
// here to be tried in the page.
export const LEAF_LIGHT = { value: 1 };
// How much the street trees' sprays vary in their green, one from the next (1.3).
export const LEAF_VARY = { value: 1.3 };
// Lit windows at night: the share of them (0 by day).
export const WINDOWS = { value: 0 };
// Shop signs after dark (0 by day): x the lettered signs, lit till half past eleven; y the
// neon of bars, pubs and cafés, lit till half past two in the morning; z the hour of the day;
// w how dark it is, for the signs that know when their shop closes (sky.ts).
export const SHOP_LIGHTS = { value: new THREE.Vector4(0, 0, 0, 0) };

export const CUTAWAY = { value: new THREE.Vector4(0, 0, 0, 0) };

// When you're in a tunnel, the ground round you is shown as bare earth, cut open
// down to the tunnel: (x, z, radius, 0).
export const DIG = { value: new THREE.Vector4(0, 0, 0, 0) };

// The same hole in any other material (trees, the ground's depth under a tunnel).
export function cutAway<M extends THREE.Material>(material: M, key: string): M {
  material.onBeforeCompile = (sh) => {
    sh.uniforms.uCut = CUTAWAY;
    lampLit(sh);
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vCutWorld;')
      .replace('#include <project_vertex>', `#include <project_vertex>
  vec4 cutP = vec4(transformed, 1.0);
#ifdef USE_INSTANCING
  cutP = instanceMatrix * cutP;
#endif
  vCutWorld = (modelMatrix * cutP).xyz;`);
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vCutWorld;\nuniform vec4 uCut;')
      .replace('#include <clipping_planes_fragment>', `#include <clipping_planes_fragment>
  if (vCutWorld.y > uCut.y && distance(vCutWorld.xz, uCut.xz) < uCut.w) discard;`);
  };
  material.customProgramCacheKey = () => `cut-${key}`;
  return material;
}

// The panes share a draw with the masonry. The loader marks their vertices once.
export function shadeLandmarkGlass(material: THREE.MeshLambertMaterial, street: number) {
  cutAway(material, 'landmark-glass');
  material.userData.glassStreet = street;
  const cut = material.onBeforeCompile;
  material.onBeforeCompile = (sh, renderer) => {
    cut(sh, renderer);
    Object.assign(sh.uniforms, { uGlassKind: { value: street }, uGlassSky: SKY_REF, uGlassStreet: STREET_REF,
      uGlassStrip: STRIPS, uGlassStripOn: STRIPS_ON, uGlassSun: SUN_DIR });
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nattribute float landmarkGlass; varying float vLandmarkGlass;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvLandmarkGlass = landmarkGlass;');
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', `#include <common>
varying float vLandmarkGlass;
uniform float uGlassKind;
uniform vec3 uGlassSky, uGlassStreet, uGlassSun;
uniform sampler2D uGlassStrip;
uniform float uGlassStripOn;`)
      .replace('#include <lights_fragment_end>', `#include <lights_fragment_end>
#ifdef USE_MAP
  if (vLandmarkGlass > 0.) {
    vec3 eye = isOrthographic ? vec3(0., 0., 1.) : normalize(vViewPosition);
    vec3 ray = (vec4(reflect(-eye, normal), 0.) * viewMatrix).xyz;
    float daylight = dot(uGlassSky, vec3(.3, .59, .11));
    vec3 haze = mix(uGlassSky, vec3(daylight), .64);
    vec3 sky = mix(haze * 8., uGlassSky * 3.2, smoothstep(.05, .85, ray.y));
    vec3 glaze = mix(uGlassStreet, sky, smoothstep(-.12, .14, ray.y));
    float v = .806 * (1. - ray.y / max(length(ray.xz), .001) / .7);
    if (uGlassStripOn > .5 && v >= 0. && v <= 1.) {
      vec2 at = vec2(atan(ray.z, ray.x) / 6.2831853 + .5, 1. - (uGlassKind + clamp(v, .01, .99)) / ${KINDS.length}.);
      vec4 strip = textureLod(uGlassStrip, at, 2.);
      glaze = mix(glaze, strip.rgb * dot(uGlassStreet, vec3(.3, .59, .11)) * 18., strip.a);
    }
    // The bright sector of sky and waterfront beneath the sun. Following its azimuth
    // keeps the silver reflection running down the tower as its individual panes tilt.
    float sunward = dot(ray.xz, uGlassSun.xz) / max(length(ray.xz) * length(uGlassSun.xz), .001);
    float silver = smoothstep(.59, .97, sunward) * smoothstep(-.42, -.02, ray.y);
    glaze += vec3(1., .99, .94) * daylight * 24. * silver * smoothstep(.003, .018, daylight);
    float slant = 1. - clamp(abs(dot(eye, normal)), 0., 1.);
    totalEmissiveRadiance += glaze * vLandmarkGlass * (.46 + .74 * slant * slant);
  }
#endif`);
  };
  return material;
}

// Landmark roofs: the colour of their tiles (linear) is the mean of the other roofs' palette;
// a texel counts as a red roof by its saturation and hue (roofs in shadow are low in
// saturation, so texels near black count too) on a face pointing up (the ranges are
// smoothsteps); the tiles are drawn at the texel's brightness relative to `light`.
export const LANDMARK_ROOF = {
  rgb: (() => {
    const mean = new THREE.Color(0, 0, 0);
    for (const h of ROOF_TILES) mean.add(new THREE.Color(h));
    mean.multiplyScalar(1 / ROOF_TILES.length);
    return [mean.r, mean.g, mean.b];
  })(),
  light: 0.15, minLight: 0.15, maxLight: 1.7,
  sat: [0.18, 0.3], hue: [0.11, 0.16], black: [0.02, 0.06], face: [0.15, 0.3], flat: [0.94, 0.98],
};

// A landmark: the cutaway, and its roofs, where the photograph shows a red one, drawn with
// the tile pattern of the other roofs at the photograph's brightness. The face's own
// normal comes from derivatives: the model's normals are all "up" for the light.
export function shadeLandmark(material: THREE.MeshLambertMaterial) {
  const R = LANDMARK_ROOF;
  cutAway(material, 'landmark-roof');
  const cut = material.onBeforeCompile;
  material.onBeforeCompile = (sh, r) => {
    cut(sh, r);
    sh.uniforms.uNoise = NOISE;
    sh.uniforms.uRoofDetail = ROOF_DETAIL;
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', `#include <common>\nuniform float uRoofDetail;\n${NOISE_GLSL}\n${BUILDING_GLSL}`)
      .replace('#include <map_fragment>', `#include <map_fragment>
  vec3 lmFn = cross(dFdx(vCutWorld), dFdy(vCutWorld));
  vec3 lmUp = normalize(lmFn * (lmFn.y < 0. ? -1. : 1.));
  vec3 lmC = diffuseColor.rgb;
  float lmMax = max(lmC.r, max(lmC.g, lmC.b)), lmMin = min(lmC.r, min(lmC.g, lmC.b));
  float lmHue = (lmC.g - lmC.b) / max(lmMax - lmMin, .001) / 6.;
  float lmWarm = max(smoothstep(${R.sat[0]}, ${R.sat[1]}, (lmMax - lmMin) / max(lmMax, .001)) * (1. - smoothstep(${R.hue[0]}, ${R.hue[1]}, lmHue)),
    1. - smoothstep(${R.black[0]}, ${R.black[1]}, dot(lmC, vec3(.299, .587, .114))))
    * step(max(lmC.g, lmC.b), lmC.r + .01) * smoothstep(${R.face[0]}, ${R.face[1]}, lmUp.y) * (1. - smoothstep(${R.flat[0]}, ${R.flat[1]}, lmUp.y));
  if (uRoofDetail > .5) {
  vec3 lmTile = roofTiles(vec3(${R.rgb.map((v) => v.toFixed(4)).join(',')}) * clamp(dot(lmC, vec3(.299, .587, .114)) / ${R.light}, ${R.minLight}, ${R.maxLight}), vec2(vCutWorld.x, -vCutWorld.z), lmUp);
  diffuseColor.rgb = mix(lmC, lmTile, lmWarm);
  }`);
  };
  material.customProgramCacheKey = () => 'landmark-roof';
  return material;
}

export function shadeBuildings(material: THREE.MeshLambertMaterial) {
  material.onBeforeCompile = (sh) => {
    sh.uniforms.uCut = CUTAWAY;
    sh.uniforms.uNoise = NOISE;
    sh.uniforms.uDirt = DIRT;
    sh.uniforms.uRoofDetail = ROOF_DETAIL;
    sh.uniforms.uRoofClutter = ROOF_CLUTTER;
    sh.uniforms.uFacades = FACADE_ATLAS;
    sh.uniforms.uFacadeOn = FACADE_ON;
    sh.uniforms.uStreetFacade = STREET_FACADE;
    sh.uniforms.uWet = WET;
    sh.uniforms.uSnow = SNOW;
    sh.uniforms.uWindows = WINDOWS;
    lampLit(sh, 'vWorld');
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nattribute vec4 facade;\nattribute float sky;\nvarying float vSky;\nvarying vec3 vWorld;\nvarying vec3 vWN;\nvarying vec4 vFacade;\nvarying float vRows;')
      .replace('#include <worldpos_vertex>', '#include <worldpos_vertex>\n  vWorld = (modelMatrix * vec4(transformed, 1.0)).xyz;\n  vWN = normalize(mat3(modelMatrix) * objectNormal);\n  vFacade = vec4(facade.xy, mod(facade.z, 1024.), facade.w);\n  vRows = floor(facade.z / 1024.);\n  vSky = sky;');
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', `#include <common>\nvarying float vSky;\nvarying vec3 vWorld;\nvarying vec3 vWN;\nvarying vec4 vFacade;\nvarying float vRows;\nuniform vec4 uCut;\nuniform float uDirt;\nuniform float uRoofDetail;\nuniform float uRoofClutter;\nuniform float uWet;\nuniform float uSnow;\nuniform float uWindows;\n${NOISE_GLSL}\n${BUILDING_GLSL}\n${FACADE_GLSL}`)
      .replace('#include <color_fragment>', `#include <color_fragment>
  if (vWorld.y > uCut.y && distance(vWorld.xz, uCut.xz) < uCut.w) discard;
  vec3 bn = normalize(vWN);
  vec4 fdx = dFdx(vFacade), fdy = dFdy(vFacade);
  vec2 bwp = vec2(vWorld.x, -vWorld.z);
  vec3 roofBase = diffuseColor.rgb;
  // Flat roofs by their material (tileWorker.ts: the facade attribute's w on roofs;
  // 5-9 flat ones, 0 not known), unless it says it's a shallow roof of tiles or metal.
  bool roofWin = abs(vFacade.w - 10.) < .5 && bn.y > .15;
  if (roofWin) diffuseColor.rgb = roofWindow(vFacade);
  else if (uRoofDetail > .5 && bn.y > .97 && (vFacade.w < .5 || vFacade.w > 4.5)) {
    float m = floor(vFacade.w + .001), seed = colourSeed(roofBase);
    vec2 q = roofAxes(bwp, vFacade.w);
    vec3 r;
    if (m > 4.5 && m < 5.5) { float as = darkRoofAs(roofBase); m = as > 1.5 ? 10. : as > .5 ? 8. : m; }
    // Membrane and gravel measured off the photos come out nearly white; real ones reflect less.
    if (m > 5.5 && m < 7.5) roofBase *= min(1., .17 / max(luma(roofBase), .01));
    // Photos make sheets and gravel more coloured than they are.
    if (m < 7.5) roofBase = mix(vec3(luma(roofBase)), roofBase, .75);
    if (m > 11.5 && m < 12.5) r = fanTop(roofBase, vFacade, bwp);
    else if (m > 9.5) r = glassRoof(roofBase, bwp, q);
    else if (m > 8.5) r = pavingRoof(roofBase, bwp);
    else if (m > 7.5) r = plantedRoof(roofBase, bwp);
    else if (m > 5.5 && m < 6.5) r = membraneRoof(roofBase, bwp, q, seed);
    else if (m > 4.5 && m < 5.5) r = bitumenRoof(roofBase, bwp, q, seed);
    else r = flatRoof(roofBase, bwp, q, seed);
    diffuseColor.rgb = roofWeather(r, roofBase, bwp, bn);
  }
  else if (uRoofDetail > .5 && bn.y > .15) {
    // The roof's material (tileWorker.ts: the facade attribute's w on roofs).
    float m = vFacade.w;
    vec3 r;
    if (m > 12.5 && m < 13.5) r = solarPanel(vFacade, bwp);
    else {
      if (m > 2.5 && m < 4.5) r = sheetRoof(roofBase, bwp, bn, step(3.5, m));
      else if (m > .5 && m < 1.5) r = beaverTiles(roofBase, bwp, bn);
      else if (m > 1.5 && m < 2.5) r = roofTilesAs(roofBase, bwp, bn, 1.);
      else r = roofTiles(roofBase, bwp, bn);
      r = roofWeatherMore(r, roofBase, bwp, bn, uRoofClutter * step(.5, m) * step(m, 1.5));
      if (bn.y < .5 && vFacade.z > .1) r = mansardWindows(r, vFacade);
    }
    diffuseColor.rgb = r;
  }
  else if (bn.y <= .15) {
    if (uFacadeOn > .5 && vFacade.z > .1) diffuseColor.rgb = facadeModules(diffuseColor.rgb, vFacade, fdx, fdy);
    else if (fBays(vFacade) > .5) diffuseColor.rgb = facade(diffuseColor.rgb, vFacade.xy, vFacade.z / fBays(vFacade), fStorey(vFacade));
    if (uDirt > .5) diffuseColor.rgb = grime(diffuseColor.rgb, vFacade);
  }
  // Lit windows at night: dark glass above the ground floor, in a share of the
  // windows by the time; shop windows at street level the same.
  vec3 windowGlow = vec3(0.);
  float bays = fBays(vFacade);
  if (uWindows > .005 && bn.y < .15 && vFacade.z > .1 && bays > .5) {
    vec2 st = fStorey(vFacade);
    vec2 cell = vec2(floor(vFacade.x / vFacade.z * bays), floor((vFacade.y - st.x) / st.y));
    float lit = step(fHash(cell.x + fSeed(vFacade) * 97., cell.y), uWindows * (vFacade.y < st.x ? 1.6 : 1.));
    float glass = 1. - smoothstep(.13, .22, luma(diffuseColor.rgb) / max(luma(vColor.rgb), .02));
    // Upper floors: only the bluish glass, not the dark shadowed mouldings and sills round it.
    if (vFacade.y >= st.x) glass *= smoothstep(1.03, 1.12, diffuseColor.b / max(diffuseColor.r, .01));
    windowGlow = mix(vec3(1., .62, .3), vec3(1., .8, .55), fHash(cell.y, cell.x)) * lit * glass * .55;
  } else if (uWindows > .005 && roofWin) {
    float lit = step(fHash(floor(vWorld.x * .7), floor(vWorld.z * .7)), uWindows * .6);
    windowGlow = mix(vec3(1., .62, .3), vec3(1., .8, .55), fHash(floor(vWorld.z), 3.)) * lit * roofGlass(vFacade) * .45;
  } else if (uWindows > .005 && bn.y > .15 && bn.y < .5 && vFacade.z > .1) {
    float cell = floor(vFacade.x / vFacade.z * max(1., floor(vFacade.z / 3.2 + .5)));
    // (The face's length rounded first: as it reaches each pixel it can be a hair off, and
    // the hash would turn that into windows switching on and off as the camera moves.)
    float lit = step(fHash(cell + floor(vFacade.z * 8. + .5) * .04625, 7.), uWindows);
    windowGlow = mix(vec3(1., .62, .3), vec3(1., .8, .55), fHash(7., cell)) * lit * mansardGlass(vFacade, 0.) * .55;
  }
  // Rain darkens the walls and the roofs; snow lies on the roofs, less on steep ones.
  diffuseColor.rgb *= mix(1., bn.y > .15 ? .72 : .84, uWet);
  if (uSnow > .01 && bn.y > .15) {
    float cover = smoothstep(.0, .25, uSnow * smoothstep(.25, .7, bn.y) * 1.2 - .45 * fbm2(bwp * .4));
    diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.8, .82, .86) * (.93 + .07 * vnoise(bwp * 3.)), cover);
  }`)
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n  totalEmissiveRadiance += windowGlow;')
      .replace('#include <lights_fragment_end>', `#include <lights_fragment_end>\n  reflectedLight.indirectDiffuse *= mix(${SKY_LEAST.toFixed(2)}, 1., vSky);`);
  };
  material.customProgramCacheKey = () => 'buildings-procedural';
  material.needsUpdate = true;
  return material;
}

// Thin paint that stays visible from high up (the lines of pitches and courts): a strip
// keeps its real width while that covers HOLD_PX pixels, and above that is widened
// about its centre line to stay HOLD_PX wide. A line 12 cm wide is under a pixel from
// 200 m up, and then fades into the ground round it. The geometry carries `hold` per
// vertex: its offset from the centre line (x, z) and the strip's width (ground.ts).
export const HOLD_PX = 1.6;
const HOLD_SCREEN = { value: 1080 }; // the drawing buffer's height (px), set as a held layer is drawn
export function held(material: THREE.MeshLambertMaterial, mesh: THREE.Mesh): THREE.MeshLambertMaterial {
  if (heldBy) return heldBy(material, mesh);
  const size = new THREE.Vector2();
  mesh.onBeforeRender = (renderer) => { HOLD_SCREEN.value = renderer.getDrawingBufferSize(size).y; };
  const before = material.onBeforeCompile, key = material.customProgramCacheKey;
  material.onBeforeCompile = (sh, r) => {
    before.call(material, sh, r);
    sh.uniforms.uHoldScreen = HOLD_SCREEN;
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nattribute vec3 hold; uniform float uHoldScreen;')
      .replace('#include <begin_vertex>', `#include <begin_vertex>
  // Metres a pixel covers at this vertex (a perspective camera's; the lines aren't in any other view).
  float holdPixel = -(modelViewMatrix * vec4(transformed, 1.0)).z * 2.0 / (projectionMatrix[1][1] * uHoldScreen);
  transformed.xz += hold.xy * (max(1.0, ${HOLD_PX.toFixed(1)} * holdPixel / hold.z) - 1.0);`);
  };
  material.customProgramCacheKey = () => `${key.call(material)}-held`;
  return material;
}
let heldBy: typeof held | null = null;
export const setHeld = (f: typeof held) => { heldBy = f; };

// The WebGPU trial's own version (webgpu.ts), set before any ground is made.
let patternedBy: typeof patterned | null = null;
let rasterBackend = false;
export const setPatterned = (f: typeof patterned, webgpu = false) => { patternedBy = f; rasterBackend = webgpu; };
export const roadRasterEnabled = () => rasterBackend && new URLSearchParams(location.search).has('roadraster');
export interface RasterGroundInput { texture: THREE.Texture; box: number[] }

// Add a world-position varying to a Lambert/Standard shader and colour it by pattern.
// `relief`: optional { texture, box } hill shading for a tile, times broad() (see
// tiles.ts).
// `deck`: for a bridge deck, { mask, box } to draw it only where the tile's decks are
// (mask null: everywhere), and with a hole round the player under it (CUTAWAY).
// userData.flatten() makes the same material without the pattern, for measuring what
// the patterns cost (bench.mjs --ab).
export function patterned(
  material: THREE.MeshLambertMaterial,
  id: number,
  time: { value: number },
  relief: { texture: THREE.Texture; box: number[]; sky?: { texture: THREE.Texture; box: number[] } | null } | null = null,
  deck: { mask: THREE.Texture | null; box?: number[] } | null = null,
  dig = false,
  photo: { texture: THREE.Texture; box: number[] } | null = null,
  sheltered = false, // in a tunnel: no rain or snow
  seasonal = true, // false only for the original-summer cost comparison
  raster: RasterGroundInput | null = null,
  upright = false, // a wall at a step: the pattern laid along its face and up it, not in plan
): THREE.MeshLambertMaterial {
  if (patternedBy) return patternedBy(material, id, time, relief, deck, dig, photo, sheltered, seasonal, raster, upright);
  material.userData.flatten = () => patterned(material.clone(), 0, time, relief, deck, dig, photo, sheltered);
  if (id === 18) id = PATTERN.flat;
  if (id === 21) id = PATTERN.concrete;

  if ([5, 6, 7, 12, 13, 14, 15].includes(id)) material.userData.summerGround = () => patterned(material.clone(), id, time, relief, deck, dig, photo, sheltered, false);
  material.onBeforeCompile = (sh) => {
    sh.defines = { ...sh.defines, GROUND_YEAR: seasonal ? 1 : 0 };
    sh.uniforms.uTime = time;
    sh.uniforms.uNoise = NOISE;
    sh.uniforms.uGrit = GRIT;
    sh.uniforms.uDirt = DIRT;
    sh.uniforms.uWet = WET;
    sh.uniforms.uSnow = SNOW;
    sh.uniforms.uStreetSnow = STREET_SNOW;
    sh.uniforms.uRain = RAIN;
    sh.uniforms.uSkyRef = SKY_REF;
    const mirror = id !== 10 && !sheltered;
    if (mirror) Object.assign(sh.uniforms, { uMirror: MIRROR_MAP, uMirrorMatrix: MIRROR_MATRIX, uMirrorOn: MIRROR, uMirrorK: MIRROR_K, uMirrorBright: MIRROR_BRIGHT, uMirrorNight: LAMP_ON });
    sh.uniforms.uGroundSeason = GRASS_SEASON.park;
    sh.uniforms.uMeadowSeason = GRASS_SEASON.meadow;
    sh.uniforms.uLawnSeason = GRASS_SEASON.lawn;
    sh.uniforms.uGardenSeason = GRASS_SEASON.garden;
    sh.uniforms.uBedSeason = BED_SEASON;
    sh.uniforms.uPitchSeason = GRASS_SEASON.pitch;
    sh.uniforms.uWoodSeason = WOOD_SEASON;
    sh.uniforms.uFieldSeason = FIELD_SEASON;
    if (photo) {
      sh.uniforms.uPhoto = { value: photo.texture };
      sh.uniforms.uPhotoBox = { value: photo.box };
    }
    sh.uniforms.uRelief = { value: relief?.texture || null };
    sh.uniforms.uReliefBox = { value: relief?.box || [0, 0, 1, 1] };
    sh.uniforms.uReliefOn = { value: relief ? 1 : 0 };
    sh.uniforms.uSky = { value: relief?.sky?.texture || null };
    sh.uniforms.uSkyBox = { value: relief?.sky?.box || [0, 0, 1, 1] };
    sh.uniforms.uSkyOn = { value: relief?.sky ? 1 : 0 };
    if (dig) sh.uniforms.uDig = DIG;
    if (deck) {
      sh.uniforms.uCut = CUTAWAY;
      sh.uniforms.uDeck = { value: deck.mask };
      sh.uniforms.uDeckBox = { value: deck.box };
    }
    // Setts, mosaic, slabs and concrete: in the axes they are laid along (laying.ts).
    // (On a wall the pattern runs along the face and up it: laid in plan, each of its
    // texels ran straight down the face, in stripes.)
    const laid = !upright && [2, 3, 4, 9, 16, 23, 24].includes(id);
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', `#include <common>\nvarying vec3 vWorld;${laid ? '\nattribute float lay;\nvarying float vLay;' : ''}${upright ? '\nvarying vec3 vUp;' : ''}`)
      .replace('#include <worldpos_vertex>', `#include <worldpos_vertex>\n  vWorld = (modelMatrix * vec4(transformed, 1.0)).xyz;${laid ? '\n  vLay = lay;' : ''}${upright ? '\n  vUp = mat3(modelMatrix) * objectNormal;' : ''}`);
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', `#include <common>\nvarying vec3 vWorld;${laid ? '\nvarying float vLay;' : ''}${upright ? '\nvarying vec3 vUp;' : ''}\nuniform sampler2D uRelief; uniform vec4 uReliefBox; uniform float uReliefOn;\nuniform sampler2D uSky; uniform vec4 uSkyBox; uniform float uSkyOn;\n${photo ? 'uniform sampler2D uPhoto; uniform vec4 uPhotoBox;\n' : ''}${deck ? 'uniform vec4 uCut; uniform sampler2D uDeck; uniform vec4 uDeckBox;\n' : ''}${dig ? 'uniform vec4 uDig;\n' : ''}${NOISE_GLSL}\n${PATTERNS_GLSL}\n${WEATHER_GLSL}${mirror ? MIRROR_GLSL : ''}`)
      .replace('#include <color_fragment>', `#include <color_fragment>
  vec2 wp = vec2(vWorld.x, -vWorld.z);
${deck ? `  if (vWorld.y > uCut.y && distance(vWorld.xz, uCut.xz) < uCut.w) discard;
${deck.mask ? '  if (texture2D(uDeck, (wp - uDeckBox.xy) / (uDeckBox.zw - uDeckBox.xy)).r < .5) discard;\n' : ''}` : ''}  diffuseColor.rgb = ${photo ? 'texture2D(uPhoto, (wp - uPhotoBox.xy) / (uPhotoBox.zw - uPhotoBox.xy)).rgb' : `pattern(${id}, diffuseColor.rgb, ${laid ? 'mat2(cos(vLay), -sin(vLay), sin(vLay), cos(vLay)) * wp' : upright ? 'vec2(dot(vWorld.xz, normalize(vec2(-vUp.z, vUp.x) + 1e-6)), vWorld.y)' : 'wp'})`};
  // Hill shading and the broad variation (broad), baked together for a tile.
  if (uReliefOn > .5) diffuseColor.rgb *= texture2D(uRelief, (wp - uReliefBox.xy) / (uReliefBox.zw - uReliefBox.xy)).r;
  else diffuseColor.rgb *= .93 + .14 * fbm(wp * .004);
  float shine = 0.;
${sheltered ? '' : `  diffuseColor.rgb = weathered(${id}, diffuseColor.rgb, wp, shine);\n`}${dig ? `  if (distance(vWorld.xz, uDig.xy) < uDig.z) diffuseColor.rgb = vec3(.23, .19, .15) * (.8 + .4 * fbm(wp * .7));
` : ''}`);
    lampLit(sh, 'vWorld');
    // Wet ground mirrors the sky and the lamps, and on Ultra what stands over it (mirror.ts).
    sh.fragmentShader = sh.fragmentShader.replace('#include <lights_fragment_end>', `#include <lights_fragment_end>\n  vec3 lampOn = lampLightOn(vWorld, normal);\n  reflectedLight.directDiffuse += shine * (${mirror ? '(shine > .001 ? mirrorOf(vWorld, wp) : uSkyRef)' : 'uSkyRef'} + lampOn * .85 * smoothstep(${LAMP_MIRROR[0].toFixed(2)}, ${LAMP_MIRROR[1].toFixed(2)}, dot(lampOn, vec3(.3, .59, .11))));\n  // Courtyards and lanes see less of the sky: less ambient light, never less sun or lamplight.\n  if (uSkyOn > .5) reflectedLight.indirectDiffuse *= mix(${SKY_LEAST.toFixed(2)}, 1., texture2D(uSky, (wp - uSkyBox.xy) / (uSkyBox.zw - uSkyBox.xy)).r);`);
    if (id === PATTERN.pathBorder) {
      sh.vertexShader = 'attribute float trackCoord, kerbAt; varying vec2 vBorder;\n' +
        sh.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\n vBorder = vec2(trackCoord, kerbAt);');
      sh.defines.PATH_BORDER = 1;
    }
  };
  material.customProgramCacheKey = () => `pattern-${id}-${relief ? 1 : 0}${relief?.sky ? 's' : ''}-${deck ? (deck.mask ? 'mask' : 'cut') : ''}-${dig ? 'dig' : ''}${photo ? '-photo' : ''}${sheltered ? '-in' : ''}${seasonal ? '' : '-summer'}${upright ? '-up' : ''}`;
  return material;
}
