import * as THREE from 'three';

// Wear on painted metal and plastic that would otherwise be one flat colour: soft
// blotches in the paint, faint vertical streaks where rain runs down, road grime
// splashed up round the foot, and dust lying on what faces up. All of it is one factor
// on the colour, worked out per pixel from the position, so it needs no textures and the
// same factor goes on in TSL (webgpu/wear.ts, from material.userData.wear).
//
// `foot`: how high (m) the grime reaches above the object's base (its local y = 0, or the
// `wearH` attribute where the geometry is merged in place); `grime`, `streaks`, `dust`
// and `mottle`: how strong each is, 0 to 1. `world`: the pattern is fixed in the world
// (for what stands still, so no two poles are alike) rather than to the object (for what
// moves, so the dirt goes with it). `glass`: the dark blue-ish vertex colour of windows
// is left clean. `heightAttr`: read the height from `wearH`.
export interface Wear {
  foot?: number; grime?: number; streaks?: number; dust?: number; mottle?: number;
  world?: boolean; glass?: boolean; heightAttr?: boolean;
  // GLSL only: varyings the material's shader has already, for the local position and normal
  // (the cars' vCrack.xyz and vCrackN), instead of adding two of its own.
  reuse?: { position: string; normal: string };
}

// Prague's poles at the kerb (traffic lights, the overhead wires, metro signs, modern lamp
// masts) are hot-dip galvanised and left bare: a dull light grey, patchy as the zinc
// weathers (the mottle), splashed darker from the road up to knee height.
export const GALVANISED = '#959a99';
export const POLE_WEAR: Wear = { world: true, foot: 0.8, grime: 0.85, streaks: 0.6, mottle: 0.2 };
// Street lamps' galvanised shafts, far and near (lamps.ts, closeLanterns.ts): the zinc
// patchy, rain run down from the arm and the clamps, road dirt splashed up the foot.
export const LAMP_POLE_WEAR: Wear = { world: true, foot: 0.7, grime: 0.8, streaks: 0.5, dust: 0.15, mottle: 0.1 };

// Trams and the funicular: brake dust and grime along the skirts, dust on the roof.
export const VEHICLE_WEAR: Wear = { foot: 0.9, grime: 0.75, streaks: 0.35, dust: 0.45, mottle: 0.08, glass: true };

// What the wear mixes in (linear): road grime splashed up the foot, dust on what faces
// up, and the grey-brown of rain run down a side. Mixed rather than multiplied, so dark
// paint goes lighter with dirt and light paint darker, as it does.
export const WEAR_GRIME = [0.15, 0.125, 0.09], WEAR_DUST = [0.27, 0.24, 0.195], WEAR_STREAK = [0.1, 0.095, 0.085];
// How far each is mixed in at full strength.
export const WEAR_MIX = { grime: 0.85, dust: 0.5, streak: 0.6 };

const f = (v: number) => v.toFixed(3);
const v3 = (c: number[]) => `vec3(${c.map(f).join(', ')})`;

export const WEAR_GLSL = /* glsl */ `
uniform float uWear;
float wearHash(vec2 p) { vec3 p3 = fract(vec3(p.xyx) * .1031); p3 += dot(p3, p3.yzx + 33.33); return fract((p3.x + p3.y) * p3.z); }
float wearNoise(vec2 p) {
  vec2 i = floor(p), f = p - i; f = f * f * (3. - 2. * f);
  return mix(mix(wearHash(i), wearHash(i + vec2(1., 0.)), f.x), mix(wearHash(i + vec2(0., 1.)), wearHash(i + 1.), f.x), f.y);
}
// k: foot (m), grime, streaks, dust.
vec3 wearColor(vec3 c, vec3 p, vec3 n, float h, vec4 k, float mottle) {
  // Streaks fade out once they're finer than a pixel (from above, far off).
  float fine = 1. - smoothstep(.04, .25, length(fwidth(p)));
  float along = p.x * .83 + p.z * 1.07;
  vec2 q = vec2(along, p.y);
  // (The finer octave and the dust's blotches settle to their mean far off, as the streaks
  // do: grain smaller than a pixel only shimmers.)
  float m = wearNoise(q * 1.6 + 3.1) * .65 + mix(.5, wearNoise(q * 4.3 + 7.7), fine) * .35;
  c *= 1. + mottle * (m - .5) * 2.;
  float s = wearNoise(vec2(along * 9., p.y * .7 + along * .3));
  c = mix(c, ${v3(WEAR_STREAK)}, k.z * ${f(WEAR_MIX.streak)} * (1. - abs(n.y)) * fine * smoothstep(.5, .9, s) * (.5 + m));
  float edge = (wearNoise(vec2(along * 3.5, 1.7)) - .5) * k.x * .6;
  // (Splashed onto the sides: what faces up takes less of it, and dust instead.)
  float g = (1. - smoothstep(0., max(k.x, 1e-3), h - edge)) * (1. - .7 * smoothstep(.6, .95, n.y));
  c = mix(c, ${v3(WEAR_GRIME)}, g * k.y * ${f(WEAR_MIX.grime)} * (.7 + .6 * m));
  float d = smoothstep(.6, .92, n.y) * smoothstep(.3, .8, mix(.55, wearNoise(p.xz * 1.9 + 5.3), fine));
  return mix(c, ${v3(WEAR_DUST)}, d * k.w * ${f(WEAR_MIX.dust)});
}`;

// On with the rest of the grime (graphics.ts: DIRT); 0 leaves the flat colour.
export const WEAR = { value: 1 };

export const wearValues = (w: Wear) => ({
  foot: w.foot ?? 0, grime: w.grime ?? 0, streaks: w.streaks ?? 0, dust: w.dust ?? 0, mottle: w.mottle ?? 0.1,
  world: !!w.world, glass: !!w.glass, heightAttr: !!w.heightAttr, reuse: w.reuse,
});

function wearShader(sh: THREE.WebGLProgramParametersWithUniforms, w: ReturnType<typeof wearValues>) {
  sh.uniforms.uWear = WEAR;
  const glass = w.glass ? '\n  if (!(dot(vColor.rgb, vec3(.3, .59, .11)) < .04 && vColor.b > vColor.r * 1.2))' : '';
  const k = `vec4(${f(w.foot)}, ${f(w.grime)}, ${f(w.streaks)}, ${f(w.dust)}), ${f(w.mottle)}`;
  // (Worked out outside the glass's branch: fwidth needs every pixel of the quad.)
  const apply = (p: string, n: string, h: string) => `#include <color_fragment>
  vec3 wornC = mix(diffuseColor.rgb, wearColor(diffuseColor.rgb, ${p}, normalize(${n}), ${h}, ${k}), uWear);${glass} diffuseColor.rgb = wornC;`;
  if (w.reuse) {
    const { position: p, normal: n } = w.reuse;
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', `#include <common>\n${WEAR_GLSL}`)
      .replace('#include <color_fragment>', apply(p, n, `(${p}).y`));
    return;
  }
  const position = w.world ? `vec4 wearW = vec4(position, 1.);
#ifdef USE_INSTANCING
  wearW = instanceMatrix * wearW;
#endif
  vWear.xyz = (modelMatrix * wearW).xyz;` : 'vWear.xyz = position;';
  // (Packed in two varyings.)
  sh.vertexShader = sh.vertexShader
    .replace('#include <common>', `#include <common>\nvarying vec4 vWear;\nvarying vec3 vWearN;${w.heightAttr ? '\nattribute float wearH;' : ''}`)
    .replace('#include <project_vertex>', `#include <project_vertex>
  ${position}
  vWear.w = ${w.heightAttr ? 'wearH' : 'position.y'};
  vWearN = normal;`);
  sh.fragmentShader = sh.fragmentShader
    .replace('#include <common>', `#include <common>\nvarying vec4 vWear;\nvarying vec3 vWearN;\n${WEAR_GLSL}`)
    .replace('#include <color_fragment>', apply('vWear.xyz', 'vWearN', 'vWear.w'));
}

// Puts the wear on `material`, after whatever its own onBeforeCompile does. Materials
// that share a customProgramCacheKey must share their wear too (one program serves them).
export function worn<M extends THREE.Material>(material: M, wear: Wear): M {
  const w = wearValues(wear), previous = material.onBeforeCompile;
  material.userData.wear = w;
  material.onBeforeCompile = (sh, renderer) => { previous.call(material, sh, renderer); wearShader(sh, w); };
  return material;
}
