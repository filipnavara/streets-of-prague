// The game's renderer, three.js's WebGPURenderer (it began as a trial, ?renderer=webgpu), to measure what the ground
// costs there against WebGL. The ground, buildings, trees, lamp light and the ground's soft
// shading are ported (to TSL, in webgpu/), and the tone curve (sky.ts). Everything
// else that changes three.js's GLSL (onBeforeCompile) is drawn with the plain material,
// and what is written in GLSL outright (ShaderMaterial: rain, snow, lamp glows,
// skid marks) isn't drawn at all. Not for playing: for
// scripts/bench.mjs, e.g. --extra "&renderer=webgl" for the old renderer, with --ab (see ground's flatten).

/* eslint-disable @typescript-eslint/no-explicit-any */
import * as THREE from 'three';
import { WebGPURenderer, MeshLambertNodeMaterial, MeshStandardNodeMaterial, CubeRenderTarget } from 'three/webgpu';
import { PROBE_OPTIONS, PROBE_SIZE, setProbeTargets } from './probe.ts';
import {
  Fn, If, Discard, float, vec2, vec3, vec4, texture, materialReference, positionWorld, normalView, normalWorldGeometry, materialColor, fract, floor, mod, dot,
  mix, smoothstep, step, length, fwidth, abs, sqrt, min, max, distance, cos, sin, select, clamp, transformNormalToView,
  attribute, positionLocal, modelViewMatrix, cameraProjectionMatrix, screenSize, uniform, renderGroup, uv, cameraPosition, normalize,
  dFdx, dFdy, cross, sign, atan,
} from 'three/tsl';
import { PAINT_ON_SETTS } from './laying.ts';
import { setSignRenderer } from './shopSigns.ts';
import { GRASS_SEASON, WOOD_SEASON, FIELD_SEASON, HEDGE_SEASON, BED_SEASON } from './groundSeason.ts';
import { setPatterned, setHeld, HOLD_PX, SKY_REF, GRIT, GRIT_M, LAMP_MIRROR, SEASON } from './shading.ts';
import type { RasterGroundInput } from './shading.ts';
import {
  type N, follow, uDirt, uWet, uSnow, uStreetSnow, uRain, uCut, uDig, timeOf, followColor, followVec, addPort, hash12, hash32, vnoise, fbm, fbm2, detail, blocks, stones, ports, skyAmbient,
} from './webgpu/common.ts';
import { lampLight, paleLit, uLampOn } from './webgpu/lamps.ts';
import { wearNode } from './webgpu/wear.ts';
import { triplanarNode } from './webgpu/triplanar.ts';
import { MIRROR, MIRROR_BRIGHT, MIRROR_K, MIRROR_MAP, MIRROR_MATRIX } from './mirror.ts';
import './webgpu/buildings.ts';
import './webgpu/trees.ts';
import './webgpu/streetTrees.ts';
import './webgpu/streetHedges.ts';
import './webgpu/streetGrass.ts';
import './webgpu/streetLitter.ts';
import './webgpu/shadows.ts';
import './webgpu/wake.ts';
import './webgpu/soft.ts';
import './webgpu/vehicles.ts';
import './webgpu/figures.ts';
import './webgpu/avatars.ts';
import './webgpu/avatarBatches.ts';
import './webgpu/buildingDepth.ts';
import './webgpu/glows.ts';
import './webgpu/weather.ts';
import './webgpu/underground.ts';
import { CloudSunNode } from './webgpu/clouds.ts';
import { gradeCurve } from './webgpu/grade.ts';
import { makePost } from './webgpu/post.ts';
import { asphalt, setts, CLOSE_RELIEF } from './streetSurface.ts';
import { dome } from './webgpu/dome.ts';
import { DOME_NODE, DOME } from './sky.ts';
import { OLD_GRADE } from './grade.ts';
import { pavementStones, pavementNormal } from './webgpu/mosaic.ts';
import { uWater, ripples, waves, waveNormal, waterShine, flatMirror } from './webgpu/water.ts';

// PATTERNS_GLSL.
const uGroundSeason = followVec(GRASS_SEASON.park), uMeadowSeason = followVec(GRASS_SEASON.meadow), uLawnSeason = followVec(GRASS_SEASON.lawn), uGardenSeason = followVec(GRASS_SEASON.garden), uPitchSeason = followVec(GRASS_SEASON.pitch), uWoodSeason = followColor(WOOD_SEASON), uFieldSeason = followColor(FIELD_SEASON);
// Evergreen hedges keep their opaque geometry and shadows. One graph for all tiles.
// (As HEDGE_SHADE_GLSL in map/fences.ts: darker low on the sides and along the top's edges.)
const hedgeV = uv().y;
const hedgeShade = select(hedgeV.lessThan(1.5), mix(0.55, 1.0, smoothstep(0.0, 1.0, hedgeV)),
  float(1).sub(smoothstep(0.12, 0.3, abs(fract(hedgeV).sub(0.5))).mul(0.3)));
// From the pavement the leaf texture is a blur of blobs: within a few metres single leaves
// show, lighter and darker, with dark gaps into the hedge between them.
const hedgeAt = vec2(positionWorld.x.add(positionWorld.z.mul(0.7)), positionWorld.y.add(positionWorld.z.mul(0.3)));
const hedgeNear = detail(hedgeAt, 0.05);
const hedgeLeaf = vnoise(hedgeAt.mul(31)).mul(0.6).add(vnoise(hedgeAt.mul(vec2(83, 71)).add(9)).mul(0.4)).sub(0.5);
const hedgeGap = smoothstep(0.6, 0.8, vnoise(hedgeAt.mul(12).add(3)));
const hedgeClose = float(1).add(hedgeLeaf.mul(1.1).mul(hedgeNear)).mul(float(1).sub(hedgeGap.mul(0.5).mul(hedgeNear)));
// Along a hedge some stretches are denser and darker, some lighter, and the newest growth
// near the top is a yellower green (at any distance: this is what stops it reading as one flat band).
const hedgePatch = vnoise(hedgeAt.mul(0.55).add(21)).mul(0.3).add(0.86);
const hedgeGrowth = mix(vec3(1), vec3(1.16, 1.12, 0.72), smoothstep(0.55, 1, hedgeV).mul(vnoise(hedgeAt.mul(1.7).add(5))).mul(0.7));
const hedgeColour = vec4(materialColor.rgb.mul(followColor(HEDGE_SEASON)).mul(hedgeShade).mul(hedgeClose).mul(hedgePatch).mul(hedgeGrowth), 1);
addPort(/^hedge-season$/, (node) => { node.colorNode = hedgeColour; });
// The cars' probe of the street (probe.ts) needs WebGPU's kind of cube target.
setProbeTargets(() => new CubeRenderTarget(PROBE_SIZE, PROBE_OPTIONS) as never);
const surfaceDetail: N = follow(asphalt.active);
const scan = texture(asphalt.map);
asphalt.onLoad = t => { scan.value = t; };
const settDetail = follow(setts.active), settScan = texture(setts.map);
setts.onLoad = t => { settScan.value = t; };
// The scan covers four metres. Hardware mipmaps take the aggregate back to its
// mean at distance; anisotropic filtering preserves it at the player's feet.
const aggregate = (p: N) => scan.sample(p.div(4));
const trackCoord: N = attribute('trackCoord', 'float');
// On a kerb stone, metres from its street edge: back across the top, or down the face as a
// negative (kerbStones in ground.ts).
const kerbAt: N = attribute('kerbAt', 'float');
function railProfile(base: N, p: N) {
  const u = trackCoord, width = max(.004, fwidth(u).mul(.6));
  const edge = (p: number) => smoothstep(float(p).sub(width),float(p).add(width),u);
  const band = (a: number,b: number) => edge(a).sub(edge(b));
  // From the track centre outwards: the narrow keeper lip, flangeway, running
  // head, and the dark bedding seal. The two running faces are 1.435 m apart.
  const steel = base.mul(.83).add(vec3(.12,.12,.105).mul(band(.10,.235)))
    .mul(float(1).sub(band(.25,.483).mul(.58)))
    .add(vec3(.20,.225,.23).mul(band(.483,.865))).add(vec3(.064,.069,.066).mul(band(.54,.67))).toVar();
  // From the street (High and Ultra): a Prague grooved rail as it lies in the road. Only the
  // running head is bright, polished by the wheels; the keeper lip beside the groove, which
  // the wheels barely touch, is rusty; the groove holds dark grime, rust and sand; and a
  // strip of black bitumen seals the rail into the road each side, stained with rust here
  // and there where it has run off the steel.
  If(reliefOn.greaterThan(.5), () => {
    const patch = vnoise(p.mul(1.7).add(23)), fine = vnoise(p.mul(13).add(5));
    const rust = mix(vec3(.075, .048, .032), vec3(.12, .07, .042), fine);
    steel.assign(mix(steel, rust.mul(patch.mul(.5).add(.75)), band(.10, .235).mul(.7)));
    const grime = mix(vec3(.035, .032, .03), vec3(.09, .05, .03), smoothstep(.4, .7, patch));
    steel.assign(mix(steel, mix(grime, vec3(.2, .18, .15), smoothstep(.62, .78, fine.mul(.5).add(patch.mul(.5)))), band(.25, .483).mul(.9)));
    steel.assign(mix(steel, vec3(.3, .32, .33).mul(fine.mul(.15).add(.92)), band(.483, .865).mul(.6)));
    const seal = band(0, .10).add(band(.865, 1));
    const stained = smoothstep(.55, .8, patch).mul(.6);
    steel.assign(mix(steel, mix(vec3(.045, .045, .048), vec3(.12, .07, .04), stained), seal.mul(.85)));
  });
  return mix(base,steel,float(1).sub(smoothstep(.12,.72,fwidth(u))));
}
// Short stone setts inside the path and a broken strip of soil outside.
// Discard beyond the worn strip to reveal the actual seasonal grass below.
function borderEdge(p: N) {
  const q = trackCoord.add(vnoise(p.mul(32)).sub(.5).mul(.006)).div(.22);
  return min(min(kerbAt, float(.13).sub(kerbAt)), abs(fract(q.add(.5)).sub(.5)).mul(.22));
}
function pathBorder(c: N, p: N) {
  const edge = borderEdge(p), aa = max(.001, fwidth(edge).mul(.6));
  const joint = smoothstep(float(.003).sub(aa), float(.005).add(aa), edge);
  const block = vnoise(vec2(floor(trackCoord.div(.22)), 7.3)).mul(.28).add(.86);
  const grain = aggregate(p.mul(3.1)).r.sub(.5).mul(1.6).add(1);
  const stone = grit(c.mul(grain).mul(block).mul(joint.mul(.54).add(.46)), p);
  const flecks = vnoise(p.mul(55));
  const wear = vnoise(p.mul(2.8)).mul(.085).add(flecks.mul(.055)).sub(.045).max(.009);
  const grass = smoothstep(.008, .11, kerbAt.negate()).mul(.65);
  const soil = mix(vec3(.175,.128,.077), vec3(.14,.20,.057), grass).mul(grain).mul(flecks.add(.55)).mul(smoothstep(0,.022,kerbAt.negate()).mul(.49).add(.51));
  If(kerbAt.lessThan(wear.negate()), () => { Discard(); });
  return select(kerbAt.lessThan(0), soil, stone);
}
function graniteKerb(c: N, p: N) {
  const aa = max(.0015, fwidth(trackCoord).mul(.62));
  const stone = c.toVar();
  If(surfaceDetail.greaterThan(.5), () => {
    // A course of cut granite with three different block lengths. The quartz
    // and dark grains are finer than the stone, and the worn edge catches light.
    const q = mod(trackCoord.add(vnoise(p.mul(23)).mul(.006)), 3.12);
    const edge = min(min(q, float(3.12).sub(q)), min(abs(q.sub(1.08)), abs(q.sub(2.02))));
    const joint = float(1).sub(smoothstep(float(.007).sub(aa), float(.007).add(aa), edge));
    const arris = float(1).sub(smoothstep(.009, .022, edge)).sub(joint);
    const id = floor(trackCoord.div(3.12)).mul(3).add(step(1.08, q)).add(step(2.02, q));
    const bed = vnoise(vec2(id, 17.3)).mul(.19).add(.89);
    // (On the face, across it and down it: the ground's own coordinates stretch the grain
    // down a vertical face into streaks.)
    const onStone = vec2(trackCoord, positionWorld.y).add(p);
    const grit = aggregate(onStone.mul(3.1)).r.sub(.5);
    const mineral = vec3(grit.mul(1.7).add(1), grit.mul(1.55).add(1), grit.mul(1.4).add(1));
    // Dark mica and pale feldspar specks, as on the stairs (stairStone).
    const fine = onStone.mul(70);
    const specks = float(1).sub(smoothstep(.7, .86, vnoise(fine)).mul(.25)).add(smoothstep(.74, .9, vnoise(fine.add(17.3))).mul(.14));
    const fade = float(1).sub(smoothstep(.025, .15, aa));
    stone.assign(c.mul(bed).mul(mineral).mul(specks).mul(float(1).add(arris.mul(.12).sub(joint.mul(.48)).mul(fade))));
    If(reliefOn.greaterThan(.5), () => { stone.assign(kerbWear(stone, id, fade)); });
  }).Else(() => { stone.assign(grit(pConcrete(c, p), p)); });
  return stone;
}
// What the street does to a kerb (High and Ultra): its edge worn round and paler, chipped
// here and there by wheels and snowploughs, the face grimier the lower down, with black
// rubber where tyres scraped it, and sand and dirt in the joint behind the top.
// Allow one small nick in about 2% of metre intervals. Use the same position
// on the cap and face, independent of the noise that shifts the stone joints.
const kerbChip = () => {
  const cell = floor(trackCoord);
  const nick = step(.98, vnoise(vec2(cell, 7)));
  const centre = vnoise(vec2(cell, 13)).mul(.8).add(.1);
  const distance = abs(fract(trackCoord).sub(centre));
  return smoothstep(0, .024, distance).oneMinus().mul(.009).mul(nick);
};
function kerbWear(c: N, id: N, fade: N) {
  const k = kerbAt, ka = max(fwidth(k), .0015), face = k.lessThan(0);
  const edge = abs(k), chipD = kerbChip();
  const chipped = smoothstep(chipD.sub(ka), chipD.add(ka), edge).oneMinus().mul(smoothstep(0, .005, chipD)).mul(fade);
  // Worn round and polished by feet and tyres.
  const round = float(1).sub(smoothstep(0, max(.025, ka.mul(2)), edge)).mul(fade);
  const out = c.mul(float(1).add(round.mul(.3))).toVar();
  out.mulAssign(chipped.mul(.12).add(1));
  If(face, () => {
    const down = smoothstep(.01, .13, k.negate());
    out.mulAssign(mix(vec3(.8, .79, .78), vec3(.46, .43, .38), down));
    // Tyre rubber: long black smears in a band a few centimetres up, where cars parked.
    const scraped = smoothstep(.45, .7, vnoise(vec2(trackCoord.mul(.27), id.mul(.13).add(5))));
    const smear = smoothstep(.35, .7, vnoise(vec2(trackCoord.mul(2.2), k.mul(55)))).mul(smoothstep(.02, .045, k.negate())).mul(smoothstep(.13, .08, k.negate()));
    out.assign(mix(out, vec3(.03, .03, .032), scraped.mul(smear).mul(.8).mul(fade)));
  }).Else(() => {
    // Sand and dirt in the joint with the paving behind.
    const back = smoothstep(.25, .3, k).mul(fade);
    out.assign(mix(out, out.mul(vec3(.78, .74, .66)), back));
  });
  return out;
}
// ---- Relief and sheen up close (High and Ultra: CLOSE_RELIEF) ----
// The kerbs, stairs and tram rails are lit as if their surface had the depth it has: joints
// sunk between the blocks, each kerb stone's face leaning a little its own way, a dish worn
// into the middle of a tread, the rail's groove. Each is a height field in metres, turned
// into a normal from its change across the pixel (Mikkelsen's surface gradient), so it works
// on a riser or a kerb's face as on the ground. It fades out before the joints come down to a
// pixel, where it would only shimmer. They also get a sheen (roughness): polished treads and
// rail heads catch the sun, and all of them more when wet.
const uRelief: N = follow(CLOSE_RELIEF);
const reliefOn: N = uRelief.mul(surfaceDetail);
function bumped(h: N) {
  const n: N = normalWorldGeometry, dpx: N = dFdx(positionWorld), dpy: N = dFdy(positionWorld);
  const r1: N = cross(dpy, n), r2: N = cross(n, dpx), det: N = dot(dpx, r1);
  const grad: N = r1.mul(dFdx(h)).add(r2.mul(dFdy(h))).mul(sign(det));
  return transformNormalToView(normalize(n.mul(abs(det)).sub(grad)));
}
// The relief's normal where it is on, else the ground's own (no cost for the height there).
const reliefNormal = (height: () => N) => Fn(() => {
  const n = transformNormalToView(normalWorldGeometry).toVar();
  If(reliefOn.greaterThan(.5), () => { n.assign(bumped(height())); });
  return n;
})();
const closeFade = (aa: N) => float(1).sub(smoothstep(.008, .05, aa)).mul(reliefOn);
// A joint is a centimetre or so wide: drawn narrower than a few pixels, its slope comes and goes
// from one pixel to the next (dotted, glinting lines), so it goes sooner than the rest.
const jointFade = (aa: N) => float(1).sub(smoothstep(.0022, .0045, aa));
function kerbHeight(p: N) {
  const aa = max(.0015, fwidth(trackCoord).mul(.62));
  const q = mod(trackCoord.add(vnoise(p.mul(23)).mul(.006)), 3.12);
  const edge = min(min(q, float(3.12).sub(q)), min(abs(q.sub(1.08)), abs(q.sub(2.02))));
  const joint = float(1).sub(smoothstep(.003, max(.016, aa.mul(5)), edge)).mul(jointFade(aa));
  const id = floor(trackCoord.div(3.12)).mul(3).add(step(1.08, q)).add(step(2.02, q));
  const lean = vnoise(vec2(id, 4.7)).sub(.5).mul(.1);
  const grain = aggregate(vec2(trackCoord, positionWorld.y).add(p).mul(3.1)).r.sub(.5);
  // The edge worn round, and the chips out of it (kerbWear).
  const fromEdge = abs(kerbAt), round = smoothstep(.03, 0, fromEdge).mul(smoothstep(.03, 0, fromEdge)).mul(-.007);
  const chip = kerbChip().sub(fromEdge).max(0).mul(-.2);
  return joint.mul(-.005).add(lean.mul(q.sub(1.5))).add(grain.mul(.0007)).add(round).add(chip).mul(closeFade(aa));
}
// (stairStone's own coordinates: the step, metres across, the block, how worn.)
function stairCoords(p: N) {
  const id = floor(trackCoord.div(16)), u = trackCoord.sub(id.mul(16)).sub(8), y = positionWorld.y;
  const riser = float(1).sub(smoothstep(.45, .85, abs(normalWorldGeometry.y)));
  const len = vnoise(vec2(id, 5.7)).mul(.6).add(1.15);
  const along = u.add(vnoise(vec2(id, 1.3)).mul(len));
  const block = floor(along.div(len)).add(id.mul(7));
  const wear = float(1).sub(smoothstep(.3, .85, abs(u))).mul(riser.oneMinus());
  // u locates block joints, but is constant along the side of a step.
  // Project the granite grain along each vertical face's own tangent.
  const tangent = vec2(normalWorldGeometry.z.negate(), normalWorldGeometry.x.negate());
  const at = mix(p, vec2(dot(p, tangent), y), riser);
  return { id, u, y, riser, len, along, block, wear, at };
}
function stairHeight(p: N) {
  const { u, len, along, block, at } = stairCoords(p);
  const riser = float(1).sub(smoothstep(.45, .85, abs(normalWorldGeometry.y)));
  const aa = max(.0015, fwidth(u).mul(.62));
  const q = fract(along.div(len)).mul(len), edge = min(q, len.sub(q));
  const joint = float(1).sub(smoothstep(.003, max(.014, aa.mul(5)), edge)).mul(jointFade(aa));
  const dish = float(1).sub(smoothstep(.1, .8, abs(u))).mul(riser.oneMinus());
  const undulate = fbm2(at.mul(2.3).add(vec2(block, block.mul(.37)))).sub(.5);
  // Each block has settled a degree or so its own way.
  const tilt = vnoise(vec2(block, 2.2)).sub(.5).mul(.05).mul(q.sub(len.mul(.5)));
  const grain = aggregate(at.mul(3.1)).r.sub(.5);
  return joint.mul(-.004).sub(dish.mul(.02)).add(tilt).add(undulate.mul(.008)).add(grain.mul(.0007)).mul(closeFade(aa));
}
const railBand = (a: number, b: number, w: N) =>
  smoothstep(float(a).sub(w), float(a).add(w), trackCoord).sub(smoothstep(float(b).sub(w), float(b).add(w), trackCoord));
function railHeight() {
  const aa = max(.004, fwidth(trackCoord).mul(.6));
  return railBand(.25, .483, max(aa, .008)).mul(-.025).mul(closeFade(aa));
}
// Roughness: 1 (no sheen) where the relief is off.
function closeRoughness(id: number, p: N): N {
  let r: N;
  if (id === 20) r = float(.6).add(aggregate(p.mul(3.1)).r.sub(.5).mul(.2));
  else if (id === 21) r = float(.78).sub(stairCoords(p).wear.mul(.36));
  else r = mix(.8, .14, railBand(.483, .865, float(.01)));
  return mix(1, mix(r, min(r, .18), uWet.mul(.8)), reliefOn);
}

// Outdoor stairs of cut granite. Each step is laid in two or three blocks with staggered joints. The middle of
// each tread is worn smoother and paler, and the risers are darker and streaked.
function stairStone(c: N, p: N) {
  // trackCoord is the step's number times 16, plus 8 m plus the metres across (stoneCoord in map/stairs.ts).
  const { u, y, riser, len, along, block, wear, at } = stairCoords(p);
  const tone = vnoise(vec2(block, 3.1)).mul(.2).add(.89);
  const tint = mix(vec3(1.03, 1, .96), vec3(.97, 1, 1.03), vnoise(vec2(block, 8.9)));
  const stone = c.mul(tone).mul(tint).mul(mix(1, .76, riser)).mul(wear.mul(.07).add(1)).toVar();
  // Lichen and old dirt in patches, as on a garden flight under trees.
  const patch = smoothstep(.56, .78, fbm2(p.mul(.45).add(vec2(u, y).mul(.3)))).mul(wear.mul(.7).oneMinus());
  stone.mulAssign(mix(vec3(1), vec3(.84, .88, .8), patch.mul(.6)));
  If(surfaceDetail.greaterThan(.5), () => {
    const aa = max(.0015, fwidth(u).mul(.62));
    const q = fract(along.div(len)).mul(len), edge = min(q, len.sub(q));
    const joint = float(1).sub(smoothstep(float(.006).sub(aa), float(.006).add(aa), edge));
    const fade = float(1).sub(smoothstep(.025, .15, aa));
    // Quartz and dark mica, finer than the stone; on a riser the grain is laid out
    // across and up its face instead of over the ground.
    const grain = aggregate(at.mul(3.1)).r.sub(.5).mul(wear.mul(.4).oneMinus());
    stone.mulAssign(vec3(grain.mul(1.9).add(1), grain.mul(1.75).add(1), grain.mul(1.55).add(1)));
    // Dark mica and pale feldspar specks, and a cloudy mottle over each block.
    const fine = at.mul(70);
    stone.mulAssign(float(1).sub(smoothstep(.7, .86, vnoise(fine)).mul(.28)).add(smoothstep(.74, .9, vnoise(fine.add(17.3))).mul(.16)));
    stone.mulAssign(fbm2(at.mul(1.7).add(vec2(block, block.mul(.37)))).mul(.16).add(.92));
    // Rain runs down the risers and leaves darker streaks.
    stone.mulAssign(float(1).sub(riser.mul(smoothstep(.45, .8, vnoise(vec2(at.x.mul(7), y.mul(.6))))).mul(.12)));
    stone.mulAssign(float(1).sub(joint.mul(.5).mul(fade)));
  });
  return grit(stone, p);
}
// How far a point is from the nearest edge of a Voronoi cell (in cell units): straight
// edges meeting at angles, as asphalt cracks into blocks. (Inigo Quilez's two-pass border
// distance, over the cells next to the point.)
const CRACK_CELL = 2.4; // m
const PATCH_CUT = [2.3, 1.4] as const; // m
function cellBorder(x: N) {
  const n = floor(x), f = fract(x);
  const mr = vec2(0).toVar(), mg = vec2(0).toVar(), md = float(8).toVar();
  for (let j = -1; j <= 1; j++) for (let i = -1; i <= 1; i++) {
    const g = vec2(i, j), r = g.add(hash32(n.add(g)).xy).sub(f), d = dot(r, r);
    If(d.lessThan(md), () => { md.assign(d); mr.assign(r); mg.assign(g); });
  }
  const border = float(8).toVar();
  for (let j = -1; j <= 1; j++) for (let i = -1; i <= 1; i++) {
    const g = mg.add(vec2(i, j)), r = g.add(hash32(n.add(g)).xy).sub(f), e = r.sub(mr);
    If(dot(e, e).greaterThan(1e-5), () => { border.assign(min(border, dot(mr.add(r).mul(.5), normalize(e)))); });
  }
  return border;
}
function pAsphalt(c0: N, p: N) {
  const c = c0.mul(fbm(p.mul(0.3)).mul(0.18).add(0.9)).toVar();
  c.mulAssign(mix(1, 0.9, smoothstep(0.62, 0.66, fbm(p.mul(0.07).add(3)))));
  const d = detail(p, 0.06), dc = detail(p, 0.15), dp = detail(p, .3), dn = detail(p, .04);
  // (Half a pixel, in metres, for the patches' sealed edges.)
  const patchAa = max(length(fwidth(p)).mul(.5), 1e-4);
  // (Half a pixel, in metres, for the cracks' edges.)
  const crackAa = max(length(fwidth(p)).mul(.5), 1e-4);
  If(surfaceDetail.greaterThan(.5), () => {
    const stone=aggregate(p).r.sub(.5);
    c.mulAssign(float(1).add(stone.mul(1.48)));
    // Patched where it has been dug up: a newer, darker and smoother mix, cut in with a saw
    // in rectangles a metre or two across (some side by side), its edge sealed with a band
    // of bitumen a couple of centimetres wide. Each stretch of street of 40 m or so has its
    // cuts turned its own way. (High and Ultra.)
    If(reliefOn.greaterThan(.5), () => {
      const turn = hash12(floor(p.div(40)).add(3.3)).mul(3.1416);
      const q = settPoint(p, vec2(cos(turn), sin(turn)));
      const g: N = q.div(vec2(PATCH_CUT[0], PATCH_CUT[1])), f: N = fract(g);
      const cut = step(.8, vnoise(floor(g).mul(.53).add(51))).mul(step(.55, vnoise(p.mul(.05).add(17))));
      const edge = min(min(f.x, f.x.oneMinus()).mul(PATCH_CUT[0]), min(f.y, f.y.oneMinus()).mul(PATCH_CUT[1])).add(vnoise(p.mul(23)).sub(.5).mul(.006));
      const patch = cut.mul(dp);
      const seal = float(1).sub(smoothstep(.018, patchAa.add(.02), edge)).mul(cut).mul(dn);
      c.mulAssign(float(1).add(stone.mul(mix(1.48, 1.1, patch))).div(float(1).add(stone.mul(1.48))));
      c.mulAssign(mix(1, .86, patch).mul(float(1).sub(seal.mul(.4))));
    });
  }).Else(() => {
    If(d.greaterThan(0), () => { c.addAssign(vnoise(p.mul(16)).sub(0.5).mul(0.07).mul(d)); });
  });
  // (Fainter than it was: these streaks run north to south whichever way the street does, and
  // what traffic leaves along the lanes is now laid on the street itself, ground.ts streetWear.)
  c.mulAssign(float(1).sub(smoothstep(0.6, 0.85, vnoise(p.mul(vec2(0.9, 0.25)).add(23))).mul(0.06)));
  If(dc.greaterThan(0), () => {
    // (Broken into stretches: whole, the noise's contours close into loops that read as scribbles from the pavement.)
    // (Shaken off the noise's smooth contours by a finer one, so a crack zigzags as one does.)
    const pc = vec2(p).toVar(), line = float(0).toVar(), dark = float(.3).toVar();
    If(reliefOn.greaterThan(.5), () => {
      // From the street (High and Ultra): asphalt cracks into blocks a couple of metres
      // across, along straight runs that meet at angles, jagged at the centimetre; a few
      // millimetres to a centimetre wide, changing along the run, drawn sharp. Some have
      // been sealed with a band of bitumen a few centimetres wide, darker still.
      pc.addAssign(vec2(.05, -.04).mul(vnoise(p.mul(3.1).add(3)).sub(.5)).add(vec2(.014, .018).mul(vnoise(p.mul(23).add(7)).sub(.5))));
      const sealed = smoothstep(.6, .66, vnoise(p.mul(.11).add(41)));
      const width = mix(mix(.0015, .005, vnoise(p.mul(1.3).add(5))), .02, sealed);
      const border = cellBorder(pc.div(CRACK_CELL)).mul(CRACK_CELL);
      line.assign(float(1).sub(smoothstep(width.sub(crackAa).max(0), width.add(crackAa), border)));
      dark.assign(mix(.42, .72, sealed));
    }).Else(() => {
      line.assign(float(1).sub(smoothstep(0, 0.016, abs(vnoise(pc.mul(0.7)).sub(0.5)))));
    });
    const crack = line.mul(smoothstep(0.42, 0.6, vnoise(p.mul(0.31).add(9))));
    c.mulAssign(float(1).sub(crack.mul(dark).mul(dc).mul(smoothstep(0.55, 0.7, vnoise(p.mul(0.06).add(2))))));
  });
  return c;
}
// Setts, mosaic, slabs and concrete are laid along the edges of what they cover: `lay`
// is that direction (laying.ts). The axes turn the world into the laying's own (u along
// it); the scanned normals are turned back before lighting, including on a sloping road.
const lay: N = attribute('lay', 'float');
const layAxes = () => vec2(cos(lay), sin(lay).negate());
function settPoint(p: N, axes: N) {
  return vec2(p.x.mul(axes.x).sub(p.y.mul(axes.y)), p.x.mul(axes.y).add(p.y.mul(axes.x)));
}
const laid = (p: N) => settPoint(p, layAxes());
function pSetts(c: N, p: N, sx: number, sy: number) {
  const d = detail(p, sx), s = c.mul(0.85).toVar();
  const q = laid(p);
  If(settDetail.greaterThan(0.5), () => {
    const scan = settScan.sample(q.div(2.5)), value = scan.r;
    s.assign(c.mul(value.sub(0.5).mul(1.72).add(0.9)));
    // The joints dark with dirt and grit, a centimetre to two wide, as on the old streets
    // (the scan's alpha, as for the paint on them in pPaint).
    const jw = vnoise(q.mul(9).add(31)).mul(.18).add(.1);
    s.assign(mix(s, c.mul(.32), smoothstep(jw.add(.04), jw.sub(.04), scan.a).mul(.8)));
  }).Else(() => {
    If(d.greaterThan(0), () => {
      const b = blocks(q, sx, sy);
      const stone = c.mul(b.y.mul(0.4).add(0.8)).mul(vnoise(p.mul(9)).mul(0.16).add(0.92));
      s.assign(mix(s, mix(c.mul(0.5), stone, smoothstep(0.004, 0.02, b.x)), d));
    });
  });
  // Where feet and wheels have polished the stones they are lighter, in patches a few metres
  // across: the lighter parts of the broad variation, lifted a little more (no noise read of its own).
  const broad = fbm(p.mul(0.2)).toVar();
  return s.mul(broad.mul(0.12).add(0.94)).mul(smoothstep(0.5, 0.68, broad).mul(0.1).add(0.97));
}
// (The stones are a texture: webgpu/mosaic.ts.)
const pMosaic = (c: N, p: N) => c.mul(pavementStones(p, false)).mul(fbm(p.mul(0.25)).mul(0.1).add(0.95));
// (A surveyed pavement: the same stones in Prague's patterns, webgpu/mosaic.ts.)
const pPaved = (c: N, p: N) => c.mul(pavementStones(p, true)).mul(fbm(p.mul(0.25)).mul(0.1).add(0.95));
// One slab (or pour) of a laid surface, as blocks() lays them, in rows half a slab apart:
// how far the point is from the nearest joint (metres, the edge a little chipped), the
// slab's own number, and where in it the point is (from its middle, metres).
function slabAt(q: N, sx: number, sy: number, chip: number) {
  const qy = q.y.div(sy), qx = q.x.div(sx).add(step(1, mod(floor(qy), 2)).mul(.5));
  const g = vec2(qx, qy), f = fract(g);
  const e = min(f, f.oneMinus()).mul(vec2(sx, sy));
  const id = hash12(floor(g));
  const edge = min(e.x, e.y);
  return { edge: chip ? edge.add(vnoise(q.mul(23).add(id.mul(57))).sub(.5).mul(chip)) : edge, id, at: f.sub(.5).mul(vec2(sx, sy)) };
}
// Each slab has settled a little its own way: a slope of up to `tilt` across it, so the
// sun catches one edge of a joint and not the other.
const slabTilt = (s: ReturnType<typeof slabAt>, tilt: number) =>
  dot(vec2(hash12(vec2(s.id, 1.3)), hash12(vec2(s.id, 2.9))).sub(.5).mul(tilt * 2), s.at);
// Up close in street view (High and Ultra), stone slabs as cut granite: each its own shade and tint, the
// grain of quartz and dark mica, sand in the joints, the arrises worn paler and the dirt
// kept along the joints. `aa`: a pixel's size in metres.
const STONE_SLAB = [.6, .4] as const;
function stoneSlabs(c: N, q: N, aa: N, near: N, mid: N) {
  const s = slabAt(q, STONE_SLAB[0], STONE_SLAB[1], .004);
  const joint = float(1).sub(smoothstep(float(.004).sub(aa), float(.004).add(aa), s.edge));
  const arris = float(1).sub(smoothstep(.006, .02, s.edge)).sub(joint);
  const verge = float(1).sub(smoothstep(.006, .06, s.edge));
  const tint = mix(vec3(1.04, 1, .95), vec3(.96, .99, 1.04), hash12(vec2(s.id, 8.9)));
  const k = c.mul(s.id.mul(.2).add(.89)).mul(tint).toVar();
  const grain: N = aggregate(q.mul(3.1)).r.sub(.5).mul(mid);
  k.mulAssign(vec3(grain.mul(1.5).add(1), grain.mul(1.4).add(1), grain.mul(1.25).add(1)));
  // (Dark mica where one fine noise is high, pale feldspar where it is low: one lookup for both.)
  const fine = vnoise(q.mul(70));
  k.mulAssign(float(1).sub(smoothstep(.7, .86, fine).mul(.24).mul(near)).add(smoothstep(.26, .1, fine).mul(.14).mul(near)));
  k.mulAssign(vnoise(q.mul(1.7).add(vec2(s.id.mul(41), s.id.mul(13)))).mul(.14).add(.93));
  const fade = float(1).sub(smoothstep(.006, .03, aa));
  k.mulAssign(float(1).sub(verge.mul(.1)).add(arris.mul(.08).mul(fade)));
  // Beyond the joints' own width they still show, as a faint line.
  const line = float(1).sub(float(1).sub(smoothstep(.004, .015, s.edge)).mul(.28));
  return k.mul(mix(line, float(1).sub(joint.mul(.55)), fade));
}
function slabHeight(q: N) {
  const aa = max(.0015, length(fwidth(q)).mul(.62));
  const s = slabAt(q, STONE_SLAB[0], STONE_SLAB[1], 0);
  const joint = float(1).sub(smoothstep(.003, max(.012, aa.mul(5)), s.edge)).mul(jointFade(aa));
  // (Not the stone's grain: at a millimetre a texel it tilts the light away from the sun.)
  return joint.mul(-.004).add(slabTilt(s, .012)).mul(closeFade(aa));
}
function pSlabs(c: N, p: N) {
  const d = detail(p, 0.4), s = c.mul(0.95).toVar();
  const aa = max(.0015, length(fwidth(p)).mul(.62)), near = detail(p, .05), mid = detail(p, .3);
  If(reliefOn.greaterThan(.5), () => {
    s.assign(mix(s, stoneSlabs(c, p, aa, near, mid), d));
  }).ElseIf(d.greaterThan(0), () => {
    const b = blocks(p, 0.6, 0.4);
    s.assign(mix(s, mix(c.mul(0.72), c.mul(b.y.mul(0.15).add(0.9)), smoothstep(0.004, 0.015, b.x)), d));
  });
  return s.mul(fbm(p.mul(0.15)).mul(0.14).add(0.93));
}
// The year's turn as the trees have it (x autumn, y in blossom, z fresh leaves): the grass's flowers go by it.
const uBloom: N = followVec(SEASON);
function pGrass(c0: N, p: N, seasonal: boolean, season: typeof uGroundSeason = uGroundSeason) {
  if (seasonal) c0 = c0.mul(season.rgb);
  const c = c0.mul(fbm(p.mul(0.18)).mul(0.32).add(0.82)).toVar();
  let dry = smoothstep(0.55, 0.75, fbm(p.mul(0.04).add(7)));
  if (seasonal) dry = clamp(dry.mul(season.w), 0, 1);
  c.assign(mix(c, c.mul(vec3(1.12, 1.05, 0.78)), dry));
  c.assign(mix(c, c.mul(vec3(1.05, 0.9, 0.7)), smoothstep(0.6, 0.8, fbm2(p.mul(0.15).add(3))).mul(0.6)));
  const d = detail(p, 0.2), near = detail(p, 0.035);
  // Lusher patches a metre or so across (darker and bluer: clover, longer grass) and thinner
  // ones (paler and yellower, the soil showing), and a finer mottle of tufts and weeds, which
  // a lawn always has. Each stays until it's too small for the pixel, so a lawn seen from the
  // usual height isn't a green felt.
  const clump = vnoise(p.mul(0.85).add(41)), tufts = vnoise(p.mul(2.3).add(17)).sub(0.5);
  const seen1 = detail(p, 1.2), seen2 = detail(p, 0.45);
  c.assign(mix(c, c.mul(vec3(0.84, 0.92, 0.96)), smoothstep(0.55, 0.8, clump).mul(seen1).mul(0.7)));
  c.assign(mix(c, c.mul(vec3(1.1, 1.04, 0.86)), smoothstep(0.45, 0.2, clump).mul(seen1).mul(0.45)));
  c.mulAssign(float(1).add(tufts.mul(0.2).mul(seen2)));
  // From the street (High and Ultra): a lawn is never one green. Broad swathes a dozen
  // metres or so across run drier and yellower, others lusher and darker, and the whole is a
  // little less vivid than paint.
  If(reliefOn.greaterThan(.5), () => {
    const swathe = vnoise(p.mul(0.075).add(vec2(13, 71)));
    c.assign(mix(c, c.mul(vec3(1.1, 1.0, 0.72)), smoothstep(0.55, 0.8, swathe).mul(0.6)));
    c.assign(mix(c, c.mul(vec3(0.78, 0.88, 0.92)), smoothstep(0.42, 0.2, swathe).mul(0.6)));
    c.assign(mix(vec3(dot(c, vec3(0.3, 0.59, 0.11))), c, 0.85));
  });
  If(d.greaterThan(0), () => {
    // The blades themselves, close up: fine streaks that all lean one way over a few metres.
    const lean = vnoise(p.mul(0.11).add(5)).mul(6.2832);
    const q = vec2(dot(p, vec2(cos(lean), sin(lean))), dot(p, vec2(sin(lean).negate(), cos(lean))));
    c.mulAssign(float(1).add(vnoise(q.mul(vec2(3, 13))).sub(0.5).mul(0.26).mul(d)));
    c.addAssign(vnoise(p.mul(5)).sub(0.5).mul(0.05).mul(d));
    // At your feet: single blades, some of them catching the light.
    If(near.greaterThan(0), () => {
      const blade = vnoise(q.mul(vec2(21, 96)).add(3)).toVar(), fine = vnoise(q.mul(vec2(55, 230)).add(17));
      c.mulAssign(float(1).add(blade.sub(0.5).mul(0.5).add(fine.sub(0.5).mul(0.34)).mul(near)));
      c.assign(mix(c, c.mul(vec3(1.14, 1.12, 0.82)), smoothstep(0.62, 0.9, blade).mul(near).mul(0.5)));
    });
  });
  if (seasonal) c.assign(flowers(c, p, clump));
  return c;
}
// Daisies and dandelions while the trees are in blossom. Daisies in drifts a couple of
// metres across, dandelions where the grass is thin; at most one flower in each cell of
// FLOWER_CELL. A daisy is a head 1.5-2.2 cm across, a ring of white petals (some pink at
// the tips) round a yellow eye; a dandelion a ragged yellow head 3-4 cm across, deeper
// orange in the middle. Both shade the grass a little. Too small for the pixel, they become
// what they'd add up to: a faint white or yellow over the drifts. `clump`: the lawn's
// lush and thin patches (pGrass).
const FLOWER_CELL = 0.08;
function flowers(c: N, p: N, clump: N) {
  const w: N = length(abs(dFdx(p)).add(abs(dFdy(p))));
  // (In drifts, and within them in clusters of a few dozen centimetres.)
  const cluster: N = smoothstep(0.25, 0.7, vnoise(p.mul(2.5).add(5)));
  const daisies: N = uBloom.y.mul(smoothstep(0.4, 0.75, vnoise(p.mul(0.45).add(23)))).mul(cluster).mul(0.95);
  const dandelions: N = uBloom.y.mul(smoothstep(0.5, 0.2, clump).mul(0.22).add(0.02));
  // From afar: a daisy covers about 3.4 % of its cell, a dandelion 15 %, made a little
  // more of, as bright flowers in grass catch the eye beyond their share.
  const out = mix(c, vec3(0.82, 0.8, 0.74), daisies.mul(0.12)).toVar();
  out.assign(mix(out, vec3(0.8, 0.6, 0.08), dandelions.mul(0.25)));
  // (Drawn on as faint dots while a head is still about a pixel across.)
  const seen: N = float(1).sub(smoothstep(0.015, 0.04, w));
  If(seen.greaterThan(0), () => {
    const g: N = p.div(FLOWER_CELL), cell: N = floor(g), h: N = hash12(cell.add(7.7)), pick: N = hash12(cell.add(3.1));
    const isDaisy: N = step(pick, daisies), isDandelion: N = step(float(1).sub(dandelions), pick);
    // Anywhere in the cell that the head fits (a grid shows through otherwise).
    const R: N = h.mul(0.0035).add(0.0075), D: N = h.mul(0.005).add(0.015);
    const room: N = float(1).sub(select(isDandelion.greaterThan(0.5), D, R).mul(2 / FLOWER_CELL));
    const at: N = fract(g).sub(vec2(fract(h.mul(13.1)), fract(h.mul(29.3))).sub(0.5).mul(room).add(0.5)).mul(FLOWER_CELL);
    const r: N = length(at), a: N = atan(at.y, at.x), edge: N = max(w.mul(0.5), 0.0015);
    // A daisy: 14 petals, the eye a third of the way out.
    const petalTip: N = R.mul(abs(cos(a.mul(7).add(h.mul(40)))).mul(0.3).add(0.7));
    const inDaisy: N = float(1).sub(smoothstep(petalTip.sub(edge), petalTip.add(edge), r));
    const eye: N = float(1).sub(smoothstep(R.mul(0.3).sub(edge), R.mul(0.3).add(edge), r));
    const pink: N = smoothstep(R.mul(0.6), R, r).mul(step(0.6, fract(h.mul(53.7)))).mul(0.6);
    const daisy: N = mix(mix(vec3(0.84, 0.83, 0.79), vec3(0.8, 0.52, 0.6), pink), vec3(0.86, 0.62, 0.08), eye);
    // A dandelion: a ragged edge, fine florets out from the middle.
    const rim: N = D.mul(sin(a.mul(23).add(h.mul(31))).mul(0.07).add(sin(a.mul(37).add(h.mul(17))).mul(0.05)).add(0.88));
    const inDandelion: N = float(1).sub(smoothstep(rim.sub(edge), rim.add(edge), r));
    const dandelion: N = mix(vec3(0.82, 0.42, 0.04), vec3(0.88, 0.7, 0.1), smoothstep(0, D.mul(0.7), r)).mul(float(1).sub(abs(sin(a.mul(60))).mul(0.15)));
    // The grass under a head in its shade.
    const head: N = select(isDandelion.greaterThan(0.5), D, R);
    const shade: N = float(1).sub(smoothstep(head, head.mul(1.5), r)).mul(isDaisy.add(isDandelion)).mul(0.3);
    const near = c.mul(float(1).sub(shade)).toVar();
    near.assign(mix(near, daisy, inDaisy.mul(isDaisy)));
    near.assign(mix(near, dandelion, inDandelion.mul(isDandelion)));
    out.assign(mix(out, near, seen));
  });
  return out;
}
const pWood = (c: N, p: N) => c.mul(fbm(p.mul(0.12)).mul(0.45).add(0.75)).add(vnoise(p.mul(3)).sub(0.5).mul(0.05));
const pPitch = (c: N, p: N, seasonal: boolean) => pGrass(c, p, seasonal, uPitchSeason).mul(step(0.5, fract(p.x.div(6))).mul(0.1).add(0.94));
function pDirt(c0: N, p: N) {
  const d = detail(p, 0.08), c = c0.mul(fbm(p.mul(0.5)).mul(0.25).add(0.85)).toVar();
  If(d.greaterThan(0), () => { c.addAssign(vnoise(p.mul(12)).sub(0.5).mul(0.08).mul(d)); });
  return c;
}
function pGravel(c: N, p: N) {
  const d = detail(p, 0.05), g = vec3(c).toVar();
  If(d.greaterThan(0), () => {
    const s = stones(p.mul(22));
    g.assign(c.mul(s.y.mul(0.3).add(0.84)).mul(mix(0.7, 1, smoothstep(0.02, 0.1, s.x))));
    g.assign(mix(g, c.mul(vec3(1.18, 1.16, 1.12)), step(0.94, hash12(floor(p.mul(7)))).mul(0.5)));
  });
  const m = mix(c.mul(vnoise(p.mul(4)).mul(0.1).add(0.93)), g, d);
  return m.mul(fbm(p.mul(0.35)).mul(0.16).add(0.9)).mul(mix(1, 0.93, smoothstep(0.6, 0.7, fbm(vec2(p.x.mul(0.05), p.y.mul(0.8)).add(5)))));
}
function pField(c0: N, p: N) {
  const cell = floor(p.div(90));
  const a = hash12(cell).mul(3.1416), t = hash12(cell.add(3.7));
  const row = fract(dot(p, vec2(cos(a), sin(a))).div(1.6));
  const c = c0.mul(mix(vec3(0.95, 1.02, 0.9), vec3(1.07, 1, 0.88), t)).toVar();
  c.mulAssign(float(1).sub(smoothstep(0.35, 0.5, abs(row.sub(0.5))).mul(0.1).mul(detail(p, 1.2))));
  const fine = detail(p, 0.15);
  c.mulAssign(fbm(p.mul(0.03)).mul(0.2).add(0.9));
  If(fine.greaterThan(0), () => { c.addAssign(vnoise(p.mul(6)).sub(0.5).mul(0.04).mul(fine)); });
  return c;
}
// Up close in street view (High and Ultra), cast concrete in yards and on open ground: each pour a
// slightly different mix, the sand and stones of the aggregate, pores, the broom's lines
// across the pour, water marks and oil, a hairline crack across some pours, dirt and
// moss along the sawn joints and their edges chipped.
const POUR = [3, 2.4] as const;
const pourDamp = (q: N, id: N) => vnoise(q.mul(.3).add(vec2(id.mul(5), 1)));
// A hairline crack over some pours, in stretches (a crack is about a centimetre wide; the
// noise runs about 1.2 of its units a metre).
const pourCrack = (q: N, id: N, damp: N, w: N) => float(1).sub(smoothstep(0, w, abs(vnoise(q.mul(.8).add(id.mul(17))).sub(.5))))
  .mul(step(.6, id)).mul(smoothstep(.48, .6, damp));
function castConcrete(c: N, q: N, aa: N, near: N, mid: N) {
  const s = slabAt(q, POUR[0], POUR[1], .008);
  const joint = float(1).sub(smoothstep(float(.005).sub(aa), float(.005).add(aa), s.edge));
  const verge = float(1).sub(smoothstep(.01, .09, s.edge));
  const tint = mix(vec3(1.03, 1.01, .96), vec3(.97, 1, 1.03), hash12(vec2(s.id, 3.7)));
  const k = c.mul(s.id.sub(.5).mul(.12).add(1)).mul(tint).toVar();
  k.mulAssign(vnoise(q.mul(.45).add(vec2(s.id.mul(9), 4))).mul(.16).add(.92));
  k.mulAssign(aggregate(q.mul(1.4)).r.sub(.5).mul(.6).mul(mid).add(1));
  k.mulAssign(vnoise(vec2(q.x.mul(.7), q.y.mul(48)).add(s.id.mul(31))).sub(.5).mul(.07).mul(near).add(1));
  // (Pores where one fine noise is high, pale sand where it is low.)
  const fine = vnoise(q.mul(63));
  k.mulAssign(float(1).sub(smoothstep(.76, .9, fine).mul(.22).mul(near)).add(smoothstep(.22, .08, fine).mul(.12).mul(near)));
  // One broad noise for the damp: water marks where it is high, moss in the joints and
  // the cracks' stretches where it is lower.
  const damp = pourDamp(q, s.id);
  k.mulAssign(float(1).sub(smoothstep(.62, .84, damp).mul(.13)));
  const crack = pourCrack(q, s.id, damp, max(.01, aa.mul(1.4))).mul(mid);
  k.mulAssign(float(1).sub(crack.mul(.3)));
  const moss = smoothstep(.5, .25, damp).mul(verge);
  k.assign(mix(k, k.mul(vec3(.8, .88, .68)), moss.mul(.55)));
  k.mulAssign(float(1).sub(verge.mul(.1)));
  const fade = float(1).sub(smoothstep(.006, .03, aa));
  const line = float(1).sub(float(1).sub(smoothstep(.01, .04, s.edge)).mul(.2));
  return k.mul(mix(line, float(1).sub(joint.mul(.6)), fade));
}
function concreteHeight(q: N) {
  const aa = max(.0015, length(fwidth(q)).mul(.62));
  const s = slabAt(q, POUR[0], POUR[1], 0);
  const joint = float(1).sub(smoothstep(.004, max(.016, aa.mul(5)), s.edge)).mul(jointFade(aa));
  const crack = pourCrack(q, s.id, pourDamp(q, s.id), float(.012)).mul(jointFade(aa));
  return joint.mul(-.007).sub(crack.mul(.002)).add(slabTilt(s, .006)).mul(closeFade(aa));
}
function pConcrete(c: N, p: N) {
  const b = blocks(p, 3, 2.4), dl = detail(p, 1);
  const out = c.mul(fbm(p.mul(0.4)).mul(0.12).add(0.9)).mul(mix(0.8, 1, smoothstep(0.01, 0.04, b.x).mul(dl).add(dl.oneMinus()))).toVar();
  const aa = max(.0015, length(fwidth(p)).mul(.62)), near = detail(p, .05), mid = detail(p, .3);
  If(reliefOn.greaterThan(.5), () => {
    out.assign(mix(out, castConcrete(c, p, aa, near, mid), dl));
  });
  return out;
}
function pWater(c0: N, p: N, time: N) {
  const c = vec3(c0).toVar(), d = detail(p, 0.5);
  If(uWater.greaterThan(0.5), () => {
    // Deep and green, lighter over the shallows: what it mirrors comes on top (webgpu/water.ts).
    c.mulAssign(vec3(0.56, 0.69, 0.63).mul(fbm2(p.mul(vec2(0.05, 0.012)).add(vec2(0, time.mul(0.03)))).mul(0.3).add(0.85)));
    // (Less of it the more of a mirror the water is from here.)
    c.mulAssign(flatMirror(positionWorld).mul(0.9).oneMinus());
  }).Else(() => {
    c.mulAssign(fbm(p.mul(vec2(0.05, 0.012)).add(vec2(0, time.mul(0.03)))).mul(0.2).add(0.88));
    If(d.greaterThan(0), () => {
      c.addAssign(smoothstep(0.72, 0.8, fbm(p.mul(vec2(0.5, 0.09)).add(vec2(time.mul(0.02), time.mul(0.12))))).mul(0.1).mul(d));
    });
  });
  return c;
}
const gritMap = texture(GRIT.value);
function grit(c0: N, p: N) {
  const c = vec3(c0).toVar(), d = detail(p, 0.6), g = gritMap.sample(p.div(GRIT_M)).rg.toVar();
  If(uDirt.greaterThan(0.5), () => {
    c.mulAssign(float(1).sub(g.x.mul(0.22)).mul(float(1).sub(g.y.mul(0.12).mul(d))));
  });
  return c;
}
// The setts' stone where paint has worn off them (COLORS.sett in ground.ts, in linear light).
const SETT_STONE = vec3(.254, .231, .194);
// Neighbouring lines and crossings share a repaint age. The ramps straddle
// the 30th, 70th and 90th percentiles of vnoise (pPaint in shading.ts).
function pPaint(c0: N, p: N) {
  const section = vnoise(p.div(140)).toVar();
  const age = smoothstep(.34, .40, section).mul(.19).add(.04)
    .add(smoothstep(.60, .66, section).mul(.35))
    .add(smoothstep(.765, .825, section).mul(.42)).toVar();
  const c = vec3(c0).mul(vec3(.93, .92, .88)).mul(fbm(p.mul(.35)).mul(.14).add(.88)).toVar();
  const sheet = mix(c0, c, age).toVar(); // (the paint itself, dirtied with age but not worn through)
  const wear = smoothstep(.5, .8, fbm(p.mul(1.1).add(13)).mul(.7).add(vnoise(p.mul(4.3)).mul(.3)));
  const near = detail(p, .04);
  // Flaking in clusters (where the paint has started to go), not evenly over it.
  const flaky = smoothstep(.45, .7, fbm(p.mul(2.3).add(5)));
  const chips = smoothstep(.55, .7, vnoise(p.mul(34))).mul(flaky).mul(near);
  const specks = smoothstep(.86, .95, vnoise(p.mul(61).add(7))).mul(near);
  c.assign(mix(c, vec3(.3, .3, .29), clamp(wear.mul(.72).add(chips.mul(.7)), 0, .85)));
  c.mulAssign(float(1).sub(specks.mul(.35)));
  c.assign(mix(c0, c, age));
  // Paint on setts lies on the stones and not in the joints between them, which stay dark
  // with dirt (the scan's alpha is low in its joints), and it takes the stones' humps and hollows (the setts' scan, laid as the setts
  // under it are: `lay` less PAINT_ON_SETTS; 0 where the paint isn't on setts).
  // (The same two ways pSetts draws them: the scan in street view, else plain blocks.)
  // On setts it wears stone by stone, as on Prague's old crossings: one stone keeps nearly all
  // its paint, the next is bare, most lie between, the paint gone in sharp-edged flakes a few
  // centimetres across, from the tops of the stones that tyres and feet wear; it lasts
  // longest on their rounded edges, down towards the joints; where it has gone the stone
  // shows (the setts' own colour). Each stone's number is the scan's alpha
  // (scripts/setts-stone-ids.py), or the plain blocks' own in the far view; from high above,
  // where no stone shows, the crossing is as grey as its stones are bare on the whole. The
  // older the paint, the more of the stones are bare.
  const onSetts = step(PAINT_ON_SETTS - 1, lay), angle = lay.sub(PAINT_ON_SETTS);
  const q = settPoint(p, vec2(cos(angle), sin(angle).negate()));
  const gone = age.mul(.7).add(.1), flakeNear = detail(p, .03);
  If(settDetail.greaterThan(.5), () => {
    const scan = settScan.sample(q.div(2.5));
    const stones = scan.r, own = scan.a.sub(.5).mul(2);
    // (Joints a centimetre to two and a half wide, varying along them: the alpha rises
    // across the joint from its middle, scripts/setts-stone-ids.py.)
    const jw = vnoise(q.mul(9).add(31)).mul(.22).add(.12), joint = smoothstep(jw.add(.04), jw.sub(.04), scan.a);
    const keep = smoothstep(gone.sub(.45), gone.add(.45), own);
    const flakes = vnoise(q.mul(17)).mul(.6).add(vnoise(q.mul(48).add(3)).mul(.3)).add(vnoise(q.mul(130).add(9)).mul(.1));
    const edge = smoothstep(.05, .18, length(scan.gb.sub(.5)));
    const flaked = smoothstep(-.04, .04, keep.mul(1.25).sub(flakes).add(edge.mul(.35)).add(.05));
    const left = mix(keep, flaked, flakeNear);
    const bare = SETT_STONE.mul(stones.sub(.5).mul(1.72).add(.9));
    const coat = sheet.mul(float(1).add(stones.sub(.5).mul(.2)));
    c.assign(mix(c, mix(bare, coat, left), onSetts));
    c.assign(mix(c, vec3(.11, .105, .1), max(smoothstep(.43, .33, stones), joint).mul(.9).mul(onSetts)));
  }).Else(() => {
    const d = detail(p, .17);
    const b = blocks(q, .17, .14);
    const left = mix(float(1).sub(gone.mul(.8)), smoothstep(gone.sub(.3), gone.add(.3), b.y), d);
    c.assign(mix(c, mix(SETT_STONE.mul(.9), sheet, left), onSetts));
    If(onSetts.mul(d).greaterThan(0), () => {
      c.assign(mix(c, vec3(.11, .105, .1), float(1).sub(smoothstep(.004, .02, b.x)).mul(.9).mul(d)));
    });
  });
  // From the street (High and Ultra): paint as it lies on a city road. It is a film over the
  // asphalt, so the stone's pits and voids show through it as grey dots; traffic has laid a
  // dull grey film of dirt over it, thicker in broad drifts; and tyres have left long dark
  // smears. Fresh white is never as bright as the sun makes it here otherwise.
  If(reliefOn.greaterThan(.5), () => {
    const mid = detail(p, .2);
    const stone = aggregate(p.mul(1.4)).r;
    c.assign(mix(c, c.mul(vec3(.5, .5, .49)), smoothstep(.48, .4, stone).mul(near.mul(.6).add(.4))));
    const film = vnoise(p.mul(.6).add(31));
    c.assign(mix(c, vec3(.36, .35, .33), smoothstep(.3, .8, film).mul(.35).add(.12).mul(age)));
    // (Smears a few metres long and a hand or two wide, at the angle traffic crosses them.)
    const q = vec2(dot(p, vec2(.8, .6)), dot(p, vec2(-.6, .8)));
    const smear = smoothstep(.62, .82, vnoise(q.mul(vec2(.35, 6)).add(7))).mul(smoothstep(.45, .75, film));
    c.assign(mix(c, vec3(.06, .06, .065), smear.mul(.55).mul(mid).mul(age)));
    // Old paint's edges: lines and bars aren't cut clean after a few winters but eaten in by
    // a few centimetres, raggedly, the road showing where the paint has gone, and what is
    // left at the edge thin and grey. (`hold`: the strip's offset from its centre line and
    // its width, held() in shading.ts; none on painted shapes that aren't strips.)
    const hold = attribute('hold', 'vec3');
    If(hold.z.greaterThan(0), () => {
      const edge = hold.z.mul(.5).sub(length(hold.xy)).max(0);
      const localWear = smoothstep(.2, .7, vnoise(p.mul(.13).add(57)));
      // (Mostly a straight edge a little worn back, broken by sharp chips a few centimetres
      // long, now and then a deeper one: not a wave.)
      const chip = smoothstep(.58, .66, vnoise(p.mul(16).add(11))), fleck = smoothstep(.55, .62, vnoise(p.mul(47).add(3)));
      const eaten = localWear.mul(.008).add(chip.mul(localWear.mul(.045).add(.01))).add(fleck.mul(.01)).mul(mid).mul(age);
      If(edge.lessThan(eaten), () => { Discard(); });
      const thin = float(1).sub(smoothstep(eaten, eaten.add(.04), edge)).mul(mid);
      c.assign(mix(c, vec3(.33, .33, .32), thin.mul(.6).mul(age)));
    });
  });
  return mix(c, grit(grit(c, p), p.add(41)), age);
}
// A planted flower bed (pFlowerbed in shading.ts): bedding plants grown into a cover over the
// earth, flowering in one colour a bed, the season's; from afar the bed's green and colour mixed.
const uBedSeason: N = followVec(BED_SEASON);
const BLOOMS = [[.62, .05, .05], [.82, .3, .45], [.86, .85, .8], [.36, .12, .5], [.88, .4, .04], [.88, .72, .08]];
function flowerbed(c0: N, p: N) {
  const soil = pDirt(c0, p).toVar(), out = vec3(soil).toVar();
  If(uBedSeason.x.greaterThan(.01), () => {
    const pick = hash12(floor(p.div(40).add(vec2(vnoise(p.mul(.2)), vnoise(p.mul(.2).add(9))).mul(.5))).add(uBedSeason.z.mul(17)));
    const bloom = vec3(BLOOMS[5][0], BLOOMS[5][1], BLOOMS[5][2]).toVar();
    for (const [k, edge] of [[4, .86], [3, .72], [2, .58], [1, .42], [0, .25]] as const) {
      If(pick.lessThan(edge), () => { bloom.assign(vec3(BLOOMS[k][0], BLOOMS[k][1], BLOOMS[k][2])); });
    }
    const cover = smoothstep(.3, .55, fbm(p.mul(3.1)).mul(.55).add(vnoise(p.mul(9)).mul(.45)));
    const d = detail(p, .15);
    const leaf = vec3(.09, .18, .055).mul(vnoise(p.mul(5.3).add(3)).mul(.5).add(.75));
    const fl = smoothstep(.55, .72, vnoise(p.mul(31)).mul(.7).add(vnoise(p.mul(67).add(4)).mul(.3))).mul(cover).mul(d);
    const near = mix(soil, mix(leaf, bloom.mul(vnoise(p.mul(13)).mul(.4).add(.8)), fl.mul(uBedSeason.y)), cover);
    const far = mix(soil, mix(leaf.mul(1.1), bloom, uBedSeason.y.mul(.45)), .85);
    out.assign(mix(soil, mix(far, near, d), uBedSeason.x));
  });
  return out;
}
// Tactile paving (pTactile in shading.ts): 40 cm tiles, studs 6 cm apart or ribs along the strip.
function tactile(c0: N, p: N, studs: boolean) {
  const q = laid(p), d = detail(p, .06), tile = blocks(q, .4, .4).x;
  const c = vec3(c0).mul(fbm(q.mul(3)).mul(.1).add(.92)).mul(mix(.86, 1, smoothstep(.004, .012, tile))).toVar();
  let relief: N;
  if (studs) {
    const f = fract(q.div(.06)).sub(.5), r = length(f), top = smoothstep(.27, .2, r);
    relief = top.mul(f.y.sub(f.x).div(.3).mul(.1).add(.12)).sub(smoothstep(.36, .27, r).mul(top.oneMinus()).mul(.14));
  } else {
    const r = abs(fract(q.y.div(.075)).sub(.5)).mul(2);
    relief = smoothstep(.55, .25, r).mul(.14).sub(smoothstep(.75, .95, r).mul(.1));
  }
  c.mulAssign(relief.mul(d).add(1));
  return grit(c, p);
}
function pattern(id: number, c: N, p: N, time: N, seasonal: boolean): N {
  switch (id) {
    case 22: return pPaint(c, p);
    case 25: return flowerbed(c, p);
    case 23: return tactile(c, p, true);
    case 24: return tactile(c, p, false);
    case 1: {
      const road = pAsphalt(c,p).toVar();
      If(surfaceDetail.lessThan(.5),()=>{ road.assign(grit(road,p)); });
      return road;
    }
    case 18: return railProfile(c, p);
    case 27: return pathBorder(c,p);
    case 20: return graniteKerb(c,p);
    case 21: return stairStone(c,p);
    case 2: return grit(pSetts(c, p, 0.17, 0.14), p);
    case 3: return grit(pMosaic(c, laid(p)), p);
    case 16: return grit(pPaved(c, laid(p)), p);
    case 4: return grit(pSlabs(c, laid(p)), p);
    case 5: return pGrass(c, p, seasonal);
    case 6: return pWood(seasonal ? c.mul(uWoodSeason) : c, p);
    case 7: return pPitch(c, p, seasonal);
    case 8: return pDirt(c, p);
    case 9: return grit(pConcrete(c, laid(p)), p);
    case 10: case 17: return pWater(c, p, time);
    case 11: return pGravel(c, p);
    case 12: return pField(seasonal ? c.mul(uFieldSeason) : c, p);
    case 13: return pGrass(c, p, seasonal, uMeadowSeason);
    case 14: return pGrass(c, p, seasonal, uLawnSeason);
    case 15: return pGrass(c, p, seasonal, uGardenSeason);
    default: return c;
  }
}

// WEATHER_GLSL: the colour, and in .a how much of a mirror the ground is there (shine).
function weathered(id: number, c0: N, p: N, time: N) {
  if (id === 10 || id === 17) return vec4(c0, select(uWater.greaterThan(0.5), 0, 0.35));
  const paved = id <= 4 || id === 9 || id === 16 || id === 18 || id === 20 || id === 21 || (id >= 22 && id !== 26), road = id === 1 || id === 2;
  const c = vec3(c0).toVar(), shine = float(0).toVar();
  // (Derivatives outside the branches.)
  const ripple = paved ? detail(p, 0.12) : float(0);
  const wet = (paved ? select(uSnow.greaterThan(0.01), max(uWet, uSnow.mul(uStreetSnow.oneMinus()).mul(0.8)), uWet) : uWet).toVar();
  If(wet.greaterThan(0.01), () => {
    c.mulAssign(mix(1, paved ? 0.6 : 0.78, wet));
    if (paved) {
      const puddle = smoothstep(0.66, 0.71, fbm2(p.mul(0.3).add(31)).mul(0.75).add(fbm2(p.mul(0.04).add(7)).mul(0.35))).mul(smoothstep(0.35, 0.9, wet)).toVar();
      // Away from the puddles, how much a wet surface shines depends on it: the setts' worn caps
      // more than the sand between them, the asphalt's stones here and there, a stair's worn
      // middle, a rail's polished head (up close only).
      let gloss: N = float(1);
      if (id === 2) gloss = select(settDetail.greaterThan(0.5), smoothstep(0.35, 0.65, settScan.sample(laid(p).div(2.5)).r).mul(1.1).add(0.45), float(1));
      else if (id === 1) gloss = select(surfaceDetail.greaterThan(.5), aggregate(p).r.mul(0.9).add(0.55), float(1));
      else if (id === 21) gloss = stairCoords(p).wear.mul(0.8).add(0.8);
      else if (id === 18) gloss = railBand(.483, .865, float(.01)).mul(1.5).add(0.8);
      shine.assign(puddle.mul(0.4).add(gloss.mul(0.1)).mul(wet));
      c.mulAssign(float(1).sub(puddle.mul(0.35)));
      If(uRain.greaterThan(0.01).and(ripple.mul(puddle).greaterThan(0)), () => {
        shine.addAssign(ripples(p, time).mul(uRain).mul(0.8).mul(ripple).mul(puddle));
      });
    }
  });
  // (A railway's rail heads, 26, stay bare: the trains keep them clear.)
  if (id !== 26) If(uSnow.greaterThan(0.01), () => {
    const lie = road ? uStreetSnow : paved ? uStreetSnow.mul(0.85).add(0.15) : float(1);
    const n = fbm2(p.mul(0.3).add(9)).mul(0.6).toVar();
    const cover = smoothstep(n, n.add(0.25), uSnow.mul(lie).mul(1.15));
    let snow: N = vec3(0.78, 0.8, 0.84).mul(vnoise(p.mul(4)).mul(0.06).add(0.94));
    if (paved) snow = mix(snow.mul(vec3(0.72, 0.7, 0.68)), snow, uStreetSnow.mul(uStreetSnow));
    c.assign(mix(c, snow, cover));
    shine.mulAssign(cover.oneMinus());
  });
  return vec4(c, shine);
}

const uSkyRef: N = followColor(SKY_REF);
const followVec2 = (v: { value: THREE.Vector2 }) => { const u = uniform(v.value.clone()).setGroup(renderGroup); u.onRenderUpdate(() => { u.value.copy(v.value); return u.value; }); return u; };
// What a puddle mirrors there: the sky, under what mirror.ts drew of the scene, wavering with the ripples (MIRROR_GLSL).
const uMirrorOn = follow(MIRROR), uMirrorK = follow(MIRROR_K), uMirrorBright: N = followVec2(MIRROR_BRIGHT), mirrorMap = texture(MIRROR_MAP.value);
const uMirrorMatrix: N = (() => {
  const u = uniform(MIRROR_MATRIX.value.clone()).setGroup(renderGroup);
  u.onRenderUpdate(() => { u.value.copy(MIRROR_MATRIX.value); return u.value; });
  return u;
})();
// How much of the horizon's sky wet ground mirrors along the street, for each unit of its shine.
const WET_SHEEN = 2.5;
const uHorizon: N = followColor(DOME.horizon);
const mirrorOf = (shine: N, time: N) => Fn(() => {
  const r = vec3(uSkyRef).toVar();
  If(uMirrorOn.greaterThan(0.5).and(shine.greaterThan(0.001)), () => {
    const w = positionWorld, p = vec2(w.x, w.z.negate());
    const o = vec2(vnoise(p.mul(3).add(time.mul(0.7))), vnoise(p.mul(3).add(17).sub(time.mul(0.6)))).sub(0.5).mul(uRain.mul(0.3).add(0.06));
    const q = uMirrorMatrix.mul(vec4(w.x.add(o.x), w.y, w.z.sub(o.y), 1));
    const m = (mirrorMap.sample(q.xy.div(q.w)) as N).level(float(0));
    r.assign(uSkyRef.mul(m.a.oneMinus()).add(m.rgb.mul(0.06)).mul(uMirrorK.div(0.06)).add(max(m.rgb.sub(uMirrorBright.x), 0).mul(uMirrorBright.y).mul(uLampOn)));
  });
  return r;
})();
// A tile's texture, read from the material drawn: the ground's node graphs are shared by every
// tile (three.js builds a shader for each graph it hasn't seen, 7–60 ms on the main thread), and
// each material carries its own tile's textures and their boxes (`${name}Map`, `${name}Box`).
const tileTexture = (name: string, p: N) => {
  const b: N = materialReference(`${name}Box`, 'vec4');
  const uv = p.sub(b.xy).div(b.zw.sub(b.xy));
  return (materialReference(`${name}Map`, 'texture') as N).context({ getUV: () => uv });
};
const boxOf = (box: number[]) => new THREE.Vector4(box[0], box[1], box[2], box[3]);

type GroundInputs = {
  relief: { texture: THREE.Texture; box: number[]; sky?: { texture: THREE.Texture; box: number[] } | null } | null;
  deck: { mask: THREE.Texture | null; box?: number[] } | null;
  photo: { texture: THREE.Texture; box: number[] } | null;
  raster: RasterGroundInput | null;
};
const groundGraphs = new Map<{ value: number }, Map<string, { color: N; ao: N | null; emissive: N; normal: N | null; mask: N | null; roughness: N | null }>>();

// patterned() in shading.ts, as a node material.
function groundMaterial(
  base: THREE.MeshLambertMaterial, id: number, time: { value: number },
  relief: GroundInputs['relief'] = null, deck: GroundInputs['deck'] = null,
  dig = false, photo: GroundInputs['photo'] = null, sheltered = false,
  seasonal = true, raster: GroundInputs['raster'] = null, upright = false,
) {
  // (The kerbs, stairs and rails can shine: closeRoughness.)
  const glossy = id === 18 || id === 20 || id === 21;
  const m: N = glossy ? new MeshStandardNodeMaterial() : new MeshLambertNodeMaterial();
  m.color.copy(base.color);
  m.map = base.map;
  Object.assign(m, { side: base.side, depthWrite: base.depthWrite, depthTest: base.depthTest, transparent: base.transparent, opacity: base.opacity });
  const inputs = { relief, deck, photo, raster };
  const shade = (n: N, pattern: number, seasonal = true, day = false) => {
    const g = groundGraph(pattern, time, inputs, dig, sheltered, seasonal, day, upright);
    Object.assign(n, {
      colorNode: g.color, aoNode: g.ao, emissiveNode: g.emissive, normalNode: g.normal, ...(g.roughness ? { roughnessNode: g.roughness, metalnessNode: float(0) } : {}),
      maskNode: g.mask, rasterMap: raster?.texture, rasterBox: raster && boxOf(raster.box),
      reliefMap: relief?.texture, reliefBox: relief && boxOf(relief.box), skyMap: relief?.sky?.texture, skyBox: relief?.sky && boxOf(relief.sky.box),
      maskMap: deck?.mask, maskBox: deck?.mask && boxOf(deck.box!), photoMap: photo?.texture, photoBox: photo && boxOf(photo.box),
    });
  };
  shade(m, id, seasonal);
  m.userData.flatten = () => {
    const f = m.clone();
    shade(f, 0);
    return f;
  };
  // The same ground without the lamps' light and the wet mirror (scripts/ground-ab.js 'day'):
  // what their code costs while both are off.
  m.userData.day = () => {
    const f = m.clone();
    shade(f, id, seasonal, true);
    return f;
  };
  if ([5, 6, 7, 12, 13, 14, 15].includes(id)) m.userData.summerGround = () => {
    const f = m.clone();
    shade(f, id, false);
    return f;
  };
  return m as unknown as THREE.MeshLambertMaterial;
}
// held() in shading.ts: thin paint widened about its centre line to stay HOLD_PX pixels wide.
// Only geometry, camera and screen inputs: share the complete graph so equivalent
// paint materials can reuse a builder state as tiles arrive.
let heldPosition: N | null = null;
function heldMaterial(material: THREE.MeshLambertMaterial) {
  if (!heldPosition) {
    const hold = attribute('hold', 'vec3');
    const pixel = modelViewMatrix.mul(vec4(positionLocal, 1)).z.negate().mul(2).div((cameraProjectionMatrix as N).element(1).y.mul(screenSize.y));
    const grow = max(1, pixel.mul(HOLD_PX).div(hold.z)).sub(1);
    heldPosition = positionLocal.add(vec3(hold.x, 0, hold.y).mul(grow));
  }
  (material as unknown as MeshLambertNodeMaterial).positionNode = heldPosition;
  return material;
}
function groundGraph(id: number, time: { value: number }, { relief, deck, photo, raster }: GroundInputs, dig: boolean, sheltered: boolean, seasonal: boolean, day = false, upright = false) {
  const key = `${id} ${!!relief} ${!!relief?.sky} ${!!deck} ${!!deck?.mask} ${!!photo} ${!!raster} ${dig} ${sheltered} ${seasonal} ${day} ${upright}`;
  let byKey = groundGraphs.get(time);
  if (!byKey) groundGraphs.set(time, (byKey = new Map()));
  let graph = byKey.get(key);
  if (graph) return graph;
  const g = groundColor(id, timeOf(time), !!relief, deck ? !!deck.mask : null, dig, !!photo, sheltered, seasonal, upright).toVar();
  // Open water: its waves' slope, shared by the lighting and by what it mirrors.
  const wp = vec2(positionWorld.x, positionWorld.z.negate());
  const isWater = id === 10 || id === 17, quietWater = id === 17;
  const slope = isWater && !photo && !sheltered ? waves(wp, timeOf(time), quietWater).toVar() : null;
  graph = {
    color: vec4(g.rgb, 1),
    mask: raster ? tileTexture('raster', wp).r.greaterThan(0.5) : null,
    // Courtyards and lanes see less of the sky: less of the ambient light, none of the sun's or the lamps'.
    ao: relief?.sky ? skyAmbient(tileTexture('sky', vec2(positionWorld.x, positionWorld.z.negate())).r) : null,
    // Lamp light on the ground, and the wet ground's mirror of the sky and the lamps.
    emissive: Fn(() => {
      const l = day ? vec3(0) : lampLight(slope ? positionWorld.add(vec3(slope.x, 0, slope.y).mul(6)) : positionWorld, normalView).toVar();
      const sky = !isWater && !sheltered && !day ? mirrorOf(g.a, timeOf(time)) : uSkyRef;
      const e: N = day ? uSkyRef.mul(g.a).toVar()
        : paleLit(g.rgb, l).add(sky.add(l.mul(smoothstep(LAMP_MIRROR[0], LAMP_MIRROR[1], dot(l, vec3(0.3, 0.59, 0.11))).mul(0.85))).mul(g.a)).toVar();
      // Seen at a slant (from the street), wet ground mirrors far more than from above: the
      // sky low over the far end of the street, on what is wet enough to shine.
      if (!isWater && !sheltered) {
        const slant: N = float(1).sub(max(normalize(cameraPosition.sub(positionWorld)).y, 0));
        const s2: N = slant.mul(slant);
        e.addAssign(uHorizon.mul(s2.mul(s2).mul(s2)).mul(min(g.a.mul(WET_SHEEN), 0.6)));
      }
      return slope ? e.add(waterShine(positionWorld, wp, slope, timeOf(time), uSkyRef, l, quietWater)) : e;
    })(),
    normal: slope ? transformNormalToView(waveNormal(slope)) : id === 1 ? Fn(() => {
      const n = normalWorldGeometry.toVar();
      If(surfaceDetail.greaterThan(.5),()=>{
        const xy=aggregate(wp).gb.sub(.5).mul(.48).mul(float(1).sub(uWet.mul(.65)));
        n.assign(normalize(n.add(vec3(xy.x,0,xy.y.negate()).mul(abs(n.y)))));
      });
      return transformNormalToView(n);
    })() : id === 2 ? Fn(() => {
      const n = normalWorldGeometry.toVar();
      If(settDetail.greaterThan(0.5), () => {
        const axes = layAxes(), uv = settPoint(wp, axes).div(2.5);
        const xy = settScan.sample(uv).gb.sub(0.5).mul(1.5);
        const world = vec2(dot(xy, axes), xy.y.mul(axes.x).sub(xy.x.mul(axes.y)));
        n.assign(normalize(n.add(vec3(world.x, 0, world.y.negate()).mul(abs(n.y)))));
      });
      return transformNormalToView(n);
    })() : id === 22 ? Fn(() => {
      // (Paint on setts takes the stones' humps and rounded edges, as the setts do.)
      const n = normalWorldGeometry.toVar();
      If(settDetail.greaterThan(0.5).and(lay.greaterThan(PAINT_ON_SETTS - 1)), () => {
        const angle = lay.sub(PAINT_ON_SETTS), axes = vec2(cos(angle), sin(angle).negate());
        const xy = settScan.sample(settPoint(wp, axes).div(2.5)).gb.sub(0.5).mul(1.5);
        const world = vec2(dot(xy, axes), xy.y.mul(axes.x).sub(xy.x.mul(axes.y)));
        n.assign(normalize(n.add(vec3(world.x, 0, world.y.negate()).mul(abs(n.y)))));
      });
      return transformNormalToView(n);
    })() : id === 4 ? reliefNormal(() => slabHeight(laid(wp))) : id === 9 && !upright ? reliefNormal(() => concreteHeight(laid(wp)))
      : id === 3 || id === 16 ? pavementNormal(laid(wp), layAxes())
      : id === 27 ? reliefNormal(() => smoothstep(0, .012, borderEdge(wp)).mul(.005))
      : id === 20 ? bumped(kerbHeight(wp)) : id === 21 ? bumped(stairHeight(wp)) : id === 18 ? bumped(railHeight()) : null,
    roughness: id === 18 || id === 20 || id === 21 ? closeRoughness(id, wp) : null,
  };
  byKey.set(key, graph);
  return graph;
}
// deck: null off the bridges and out of the tunnels, else whether its level has a mask.
// `upright`: a wall at a step, its pattern laid along the face and up it (patterned in shading.ts).
function groundColor(id: number, time: N, relief: boolean, deck: boolean | null, dig: boolean, photo: boolean, sheltered: boolean, seasonal: boolean, upright = false) {
  return Fn(() => {
    const w = positionWorld.toVar();
    const wp = vec2(w.x, w.z.negate()).toVar();
    if (deck !== null) {
      If(w.y.greaterThan(uCut.y).and(distance(w.xz, uCut.xz).lessThan(uCut.w)), () => { Discard(); });
      if (deck) If(tileTexture('mask', wp).r.lessThan(0.5), () => { Discard(); });
    }
    const at = upright ? vec2(dot(w.xz, normalize(vec2(normalWorldGeometry.z.negate(), normalWorldGeometry.x).add(1e-6))), w.y) : wp;
    const c = vec3(photo ? tileTexture('photo', wp).rgb : pattern(id, vec3(materialColor), at, time, seasonal)).toVar();
    // Hill shading and the broad variation (broad), baked together for a tile.
    if (relief) c.mulAssign(tileTexture('relief', wp).r);
    else c.mulAssign(fbm(wp.mul(0.004)).mul(0.14).add(0.93));
    const shine = float(0).toVar();
    if (!sheltered) { const wc = weathered(id, c, wp, time); c.assign(wc.rgb); shine.assign(wc.a); }
    if (dig) If(distance(w.xz, uDig.xy).lessThan(uDig.z), () => { c.assign(vec3(0.23, 0.19, 0.15).mul(fbm(wp.mul(0.7)).mul(0.4).add(0.8))); });
    return vec4(c, shine);
  })();
}

// The tone curve in sky.ts.
const toneCurve = Fn(([color, exposure]: N[]) => {
  const c = color.mul(exposure).toVar();
  c.assign(c.mul(c.div(36).add(1)).div(c.add(1)));
  c.assign(mix(c, vec3(dot(c, vec3(0.2126, 0.7152, 0.0722))), 0.12));
  c.assign(mix(c, c.mul(c).mul(c.mul(-2).add(3)), 0.35));
  return select(exposure.lessThan(0), color.mul(exposure.negate()), c.add(vec3(0.016, 0.012, 0.006).mul(c.oneMinus())));
}).setLayout({ name: 'customToneMapping', type: 'vec3', inputs: [{ name: 'color', type: 'vec3' }, { name: 'exposure', type: 'float' }] });

// Off, every instance matrix in a uniform buffer is sent each frame again, as three.js
// does by itself (to compare: bench.mjs --ab).
export const SEND_CHANGED_MATRICES = { value: true };

export function configureRenderer(renderer: WebGPURenderer) {
  // Shops' own signs are drawn and copied into their atlas as walls are built (shopSigns.ts).
  setSignRenderer(renderer as never);
  const library = renderer.library as any;
  const fromMaterial = library.fromMaterial.bind(library);
  library.fromMaterial = (legacy: THREE.Material) => {
    const node = fromMaterial(legacy);
    if (node && node !== legacy && legacy.customProgramCacheKey) {
      const key = legacy.customProgramCacheKey();
      for (const p of ports) if (p.match.test(key)) p.port(node, legacy);
      // Wear on flat paint (wear.ts), over whatever colour the ports gave it.
      // A photographic surface over the flat paint (triplanar.ts), before the wear.
      if (legacy.userData?.detail) triplanarNode(node, legacy.userData.detail);
      if (legacy.userData?.wear) wearNode(node, legacy.userData.wear);
      // The shadow pass reads the scene's own (legacy) material, not this one: a port's
      // shadow position (the people's animation, the trees' crowns) goes on it too, and
      // its version moves on so that shadow nodes worked out without it are made again.
      const cast = (node as any).castShadowPositionNode;
      if (cast && !(legacy as any).castShadowPositionNode) {
        (legacy as any).castShadowPositionNode = cast;
        legacy.needsUpdate = true;
      }
    }
    return node;
  };
  // In the shadow pass three.js gives every material with a map a shadow colour of its own
  // (the map's alpha, for an alpha test), so each is built apart: six builds for each of
  // the avatars as it first comes near. The avatars' (all but anything transparent) share
  // three.js's plain shadow instead. The body, the head and the dyed body never read the
  // map. The alpha-tested hair now casts its whole cards: a paused frame of four people in
  // low sun differed less than two shots of the same build, and it saves one build per avatar.
  // (Asked for every object in the shadow pass every frame: whether a material is an avatar's
  // is kept, since a node material's customProgramCacheKey walks its whole graph, 5% of the
  // main thread standing on the Old Town Square.)
  const shadowNodes = (renderer as any)._getShadowNodes.bind(renderer);
  const avatar = new WeakMap<THREE.Material, boolean>();
  const isAvatar = (m: THREE.Material) => {
    let a = avatar.get(m);
    if (a === undefined) avatar.set(m, a = !(m as { isNodeMaterial?: boolean }).isNodeMaterial && /^cut-rocketbox/.test(m.customProgramCacheKey?.() ?? ''));
    return a;
  };
  (renderer as any)._getShadowNodes = (m: THREE.Material & { depthNode?: any; positionNode?: any; castShadowPositionNode?: any }) => {
    if (m.transparent || !isAvatar(m)) return shadowNodes(m);
    return {
      colorNode: null,
      depthNode: m.depthNode?.isNode ? m.depthNode : null,
      positionNode: m.castShadowPositionNode?.isNode ? m.castShadowPositionNode : m.positionNode?.isNode ? m.positionNode : null,
    };
  };
  // The tiles' ground and buildings share their node graphs (groundGraph, the building and
  // cutaway ports), so a builder state made for one tile serves every later tile with that
  // variant. three.js drops a state as soon as no object uses it, which happens when the
  // last tile with that variant is undressed, and builds it afresh when one comes back: a
  // building's took 0.65–1 s on a Pixel 5. Those are held instead: one extra use each, a
  // few dozen variants in all.
  const nodes = (renderer as any)._nodes;
  const decided = new WeakSet<object>();
  const sharedGraph = (m: THREE.Material) => !m.userData?.avatarBatchOwned && !m.userData?.buildingDepthOwned && (!!m.userData?.flatten || /^(buildings-procedural|street-facade|cut-)/.test(m.customProgramCacheKey?.() ?? ''));
  const hold = (ro: { material: THREE.Material }, state: { usedTimes: number } | undefined) => {
    if (!state || decided.has(state)) return;
    decided.add(state);
    if (sharedGraph(ro.material)) state.usedTimes++;
  };
  const getForRender = nodes.getForRender.bind(nodes);
  const webgpu = 'isWebGPUBackend' in renderer.backend && renderer.backend.isWebGPUBackend === true;
  const backend = renderer.backend as any;
  // A texture loaded as an <img> is decoded on the main thread when it's uploaded, in the
  // first frame that draws it: cloud-bank.webp took 87 ms, and the street's textures 210 ms
  // in one frame on stepping into the street (RTX 5060 Ti). An ImageBitmap is decoded off
  // the main thread as it loads, and its upload took 1 ms, so on WebGPU the TextureLoader
  // hands one instead. (Not on the WebGL backend, ?gl2: WebGL doesn't flip an ImageBitmap.)
  if (webgpu && typeof createImageBitmap === 'function') {
    THREE.TextureLoader.prototype.load = function (url, onLoad, onProgress, onError) {
      // (Typed as an <img>: what reads it uses its width and height, which both have.)
      const texture = new THREE.Texture() as THREE.Texture<HTMLImageElement>, manager = this.manager;
      const full = manager.resolveURL((this.path ?? '') + url);
      manager.itemStart(full);
      fetch(full, { credentials: this.withCredentials ? 'include' : 'same-origin' })
        .then((r) => { if (!r.ok) throw new Error(`HTTP ${r.status}: ${full}`); return r.blob(); })
        .then((blob) => createImageBitmap(blob, { premultiplyAlpha: 'none' }))
        .then((bitmap) => {
          texture.image = bitmap as unknown as HTMLImageElement;
          texture.needsUpdate = true;
          onLoad?.(texture);
          manager.itemEnd(full);
        }, (e) => {
          if (onError) onError(e); else console.error('TextureLoader', e);
          manager.itemError(full);
          manager.itemEnd(full);
        });
      void onProgress;
      return texture;
    };
  }
  // Instance matrices three.js keeps in a uniform buffer (a mesh with too many attributes
  // for its shared build: the trees, the people), by their array.
  const matrices = new WeakMap<object, THREE.InstancedBufferAttribute>();
  const uniformLimit: number = webgpu ? backend.capabilities.getUniformBufferLimit() : Infinity;
  nodes.getForRender = (ro: { material: THREE.Material; object?: THREE.Object3D }, useAsync?: boolean) => {
    const m = (ro.object as THREE.InstancedMesh | undefined)?.instanceMatrix as (THREE.InstancedBufferAttribute & { isStorageInstancedBufferAttribute?: boolean }) | undefined;
    if (m && webgpu) {
      // Matrices too many for a uniform buffer go in a storage buffer the mesh's shaders
      // share (shareInstances in webgpu/trees.ts). Said here, before anything is built for
      // the mesh: its shadow can be built before its colours (a mesh the sun sees before the
      // camera does), and three.js's plain instancing then made the buffer for vertex
      // input only, which the storage binding that followed was refused ("Binding usage
      // … doesn't match expected usage (BufferUsage::Storage)", and nothing drawn).
      if (ro.object!.userData.sharedMatrices && !m.isStorageInstancedBufferAttribute && Math.max(m.count, 1) * 64 > uniformLimit) m.isStorageInstancedBufferAttribute = true;
      if (!matrices.has(m.array)) matrices.set(m.array, m);
    }
    const out = getForRender(ro, useAsync);
    if (typeof out?.then === 'function') out.then((state: { usedTimes: number }) => hold(ro, state), () => {});
    else hold(ro, out);
    return out;
  };
  // Buffers that geometries share (the tree crown's, in every tile) are marked `shared`. Left to
  // three.js, disposing one tile's geometry destroys the buffer for all of them, and objects that
  // haven't changed are never checked again, so they would draw without it.
  const attributes = (renderer as any)._geometries.attributes;
  const deleteAttribute = attributes.delete.bind(attributes);
  attributes.delete = (attribute: { shared?: boolean }) => (attribute.shared ? null : deleteAttribute(attribute));
  // The sun's light node is swapped for one that takes the cloud shadows into account.
  // (`&nocloud` in the address leaves them out, to compare with and without.)
  if (!location.search.includes('nocloud')) THREE.DirectionalLight.registerNode(CloudSunNode);
  library.addToneMapping(OLD_GRADE ? toneCurve : gradeCurve, THREE.CustomToneMapping);
  if (webgpu) makePost(renderer as any);
  DOME_NODE.value = dome;
  // GLSL materials can't be drawn: hide them all. (Material's constructor sets
  // visible through this setter too.)
  // WebGPURenderer calls camera.updateProjectionMatrix(); the lamps' light map is drawn with a bare THREE.Camera, which has none.
  (THREE.Camera.prototype as { updateProjectionMatrix?: () => void }).updateProjectionMatrix ??= () => {};
  Object.defineProperty(THREE.ShaderMaterial.prototype, 'visible', { get: () => false, set: () => {}, configurable: true });
  // Keep compileAsync's real completion promise: the application's compilation
  // queue must not start another job while a timed-out native compile still runs.
  // three.js sends every uniform buffer again each frame its object is drawn, changed or
  // not. For matrices that is the whole array, once for each of the mesh's shaders that
  // reads it: about 60 buffers and 600 KB a frame for the trees round Újezd. They are sent
  // when their attribute's version has moved on (needsUpdate, as send() in gpu.ts sets it)
  // or the buffer on the GPU is a new one.
  if (webgpu) {
    const updateBinding = backend.updateBinding.bind(backend);
    backend.updateBinding = (binding: { isNodeUniformBuffer?: boolean; buffer: object }) => {
      const attribute = binding.isNodeUniformBuffer && SEND_CHANGED_MATRICES.value ? matrices.get(binding.buffer) : undefined;
      if (attribute) {
        const data = backend.get(binding) as { buffer: unknown; sent?: unknown; sentVersion?: number };
        if (data.sent === data.buffer && data.sentVersion === attribute.version) return;
        data.sent = data.buffer;
        data.sentVersion = attribute.version;
      }
      updateBinding(binding);
    };
  }
  setPatterned(groundMaterial, webgpu);
  setHeld(heldMaterial);
  console.info(`Renderer: three.js WebGPURenderer on ${webgpu ? 'WebGPU' : 'WebGL 2 (no WebGPU here)'}`);
  return renderer as unknown as THREE.WebGLRenderer;
}
