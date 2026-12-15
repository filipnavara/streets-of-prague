// The buildings in TSL (BUILDING_GLSL, FACADE_GLSL and the body of shadeBuildings in
// shading.ts / facades.ts): roof tiles, slate and gravel, the windows and facade pictures,
// grime, lit windows at night, rain and snow, and the cutaway over the player in a
// passage. Registered as a port of the 'buildings-procedural' material (see addPort).

/* eslint-disable @typescript-eslint/no-explicit-any */
import * as THREE from 'three';
import {
  Fn, If, Discard, uniformArray, float, int, vec2, vec3, vec4, texture, attribute, vertexColor, positionWorld, normalWorld, normalWorldGeometry, transformNormalToView, diffuseColor,
  materialColor, materialEmissive, materialReference, fract, floor, mod, dot, atan, sin, cos, mix, smoothstep, step, length, abs, max, min, clamp, normalize, dFdx, dFdy, distance, select, cross, sqrt, cameraPosition, cameraWorldMatrix, positionViewDirection, normalView, reflect, pow, uniform, renderGroup, uv,
} from 'three/tsl';
import { finishMap } from '../landmarkFinish.ts';
import { passageAtlas } from '../passageMaterial.ts';
import { facadeFinishes, shopReady, SIGN_WORDS, SHOP_ROWS, STOCK_METRES, SIGN_SLOT_STEP, STOCK_SIGNS } from '../facadeFinishes.ts';
import { signAtlas, ATLAS, SLOT, INFO, SIGN_LEVELS, BANNERS, LET_BANNER } from '../shopSigns.ts';
import { STRIPS, STRIPS_ON, onStrips, KINDS } from '../reflections.ts';
import { FACADE_ATLAS, FACADE_ON, STREET_FACADE, F_SURFACE as S, BLANK, F_BAY as BAY_WIDTH, F_UP as UP, F_DOOR as DOOR, F_WALL as WALL, F_MOD as MOD, F_ELEVATION, INTERWAR_BAY, F_PANEL, F_STREET_WIDTH, F_GROUND as GROUND, F_STOREY as STOREY, STOREY_FIT, ROWS_STEP, FLOWERS } from '../facades.ts';
import { WINDOWS, SHOP_LIGHTS, ROOF_DETAIL, ROOF_CLUTTER, LANDMARK_ROOF as R, SUN_DIR, SUN_LIGHT, SKY_REF, STREET_REF, BARE } from '../shading.ts';
import { lampLit } from './lamps.ts';
import { EDGE, EDGE_STEP } from '../map/roofEdges.ts';
import { FESTIVE_GLOW, GOODS_GLOW } from '../christmasTree.ts';
import { type N, follow, followColor, followVec, addPort, uCut, uDirt, uWet, uSnow, vnoise, fbm, fbm2, blocks, hash12, colourSeed, skyAmbient } from './common.ts';
import { DOME } from '../sky.ts';
import { CLOSE_RELIEF } from '../streetSurface.ts';

const uZenith: N = followColor(DOME.zenith), uHorizon: N = followColor(DOME.horizon);
// The street-level finish of plaster and bare walls (High and Ultra).
const uCloseRelief: N = follow(CLOSE_RELIEF);
// Which way the sun (or at night the moon) stands, for the relief of the roofs' tiles and seams.
const uSunDir: N = (() => {
  const u = uniform(SUN_DIR.value.clone()).setGroup(renderGroup);
  u.onRenderUpdate(() => { u.value.copy(SUN_DIR.value); return u.value; });
  return u;
})();
// What a row of tiles or a seam standing a little proud of the roof does to the light: its
// lower edge casts a line of shadow on the row below when the sun stands behind it up the
// slope, and catches the light when the sun stands in front. `n`: the roof's normal;
// `down`: the way down the slope on the map (x east, y north); `along`: 0 at a row's upper
// edge to 1 at its lower one. Returns what to multiply the colour by.
// `lip`: how far the edge stands out, as a share of the row's depth.
const rowRelief = (n: N, down: N, along: N, lip: number): N => {
  // (The way down the slope in the world: level along `down`, dropping by the slope.)
  const flat: N = vec3(down.x, 0, down.y.negate());
  const d3: N = normalize(flat.sub(n.mul(dot(flat, n))));
  const facing: N = dot(uSunDir, d3), onto: N = max(dot(uSunDir, n), 0.12);
  // The shadow's reach down the next row, and the lit edge.
  const reach: N = clamp(facing.negate().div(onto).mul(lip), 0, 0.6);
  const shadow: N = float(1).sub(smoothstep(reach.mul(0.6), reach.add(0.02), along)).mul(step(0.01, reach));
  const lit: N = smoothstep(0.82, 0.97, along).mul(max(facing, 0));
  // Tucked under the row above, the top of a row gets less of the sky whatever the sun
  // does: a dark line that keeps the rows on a slope facing the sun.
  const tucked: N = float(1).sub(smoothstep(0, 0.12, along)).mul(RELIEF.tucked);
  return float(1).sub(shadow.mul(RELIEF.shade)).add(lit.mul(RELIEF.light)).sub(tucked);
};
// rowRelief averaged down a row, for when the rows are too fine to draw: a slope with the
// sun behind it stays darker by its rows' shadows, and one facing it a little lighter, so
// zooming out doesn't bleach the roofs flat. (The shadow covers about reach × 0.8 + 0.01 of
// a row, the lit edge 0.105, the tucked line 0.06.)
const rowReliefMean = (n: N, down: N, lip: number): N => {
  const flat: N = vec3(down.x, 0, down.y.negate());
  const d3: N = normalize(flat.sub(n.mul(dot(flat, n))));
  const facing: N = dot(uSunDir, d3), onto: N = max(dot(uSunDir, n), 0.12);
  const reach: N = clamp(facing.negate().div(onto).mul(lip), 0, 0.6);
  const shadow: N = reach.mul(0.8).add(0.01).mul(step(0.01, reach));
  return float(1).sub(shadow.mul(RELIEF.shade)).add(max(facing, 0).mul(0.105 * RELIEF.light)).sub(0.06 * RELIEF.tucked);
};
// How dark a tile's edge shadow is and how bright its lit edge, at most, and the top of a
// row tucked under the one above.
const RELIEF = { shade: 0.42, light: 0.3, tucked: 0.2 };
// A line `width` m wide, `dist` m from the pixel, as a pixel `wpWidth` across sees it:
// one too thin to draw is drawn wider and fainter, keeping its share of the pixel, instead
// of dropped, so a roof's seams and laps stay as you zoom out. It fades out only when lines
// `period` m apart come too close to draw apart (they'd shimmer).
const thinLine = (dist: N, width: number, wpWidth: N, period: number): N => {
  const w: N = max(wpWidth.mul(0.75), width);
  return float(1).sub(smoothstep(w.mul(0.35), w, dist)).mul(float(width).div(w)).mul(float(1).sub(smoothstep(period * 0.3, period * 0.6, wpWidth)));
};
// Tiles of a roof aren't all alike: some patches newer, some more weathered, in streaks
// along the rows. Fixed to the roof (q: across and down the slope, m), and broad enough to
// stay when the tiles and rows are too fine to draw. The finer part fades by `rowMap`, a
// row's depth on the map.
const tileMottle = (q: N, wpWidth: N, rowMap: N): N => {
  const fine: N = vnoise(vec2(q.x.div(1.4), q.y.div(0.6)).add(3.7)).sub(0.5).mul(0.2);
  const broad: N = vnoise(vec2(q.x.div(4.5), q.y.div(1.8)).add(11.3)).sub(0.5).mul(0.16);
  const fineFade: N = float(1).sub(smoothstep(rowMap.mul(1.2), rowMap.mul(2.6), wpWidth));
  return float(1).add(fine.mul(fineFade)).add(broad);
};
// How much of a row of beaver tails, at `fy` down it, is the gap between the round ends
// above (beaverEnd), where the layer underneath shows, darker.
const beaverGap = (fy: N): N => {
  const a: N = clamp(float(1).sub(fy).div(0.32), 0, 1).oneMinus();
  return float(1).sub(sqrt(max(0, float(1).sub(a.mul(a)))));
};
const uSunLight: N = followColor(SUN_LIGHT);
const uStreetFacade = follow(STREET_FACADE);
const uFacadeOn = follow(FACADE_ON), uWindows = follow(WINDOWS), uRoofDetail = follow(ROOF_DETAIL), uRoofClutter = follow(ROOF_CLUTTER);

// The atlas loads after the first frames: a one-layer stand-in keeps the binding's type.
const standIn = new THREE.DataArrayTexture(new Uint8Array(4), 1, 1, 1);
standIn.colorSpace = THREE.SRGBColorSpace;
standIn.minFilter = THREE.LinearMipmapLinearFilter; // (filtered, as the atlas is: a nearest texture gets no sampler)
standIn.magFilter = THREE.LinearFilter;
standIn.needsUpdate = true;
const atlas = texture(standIn).onRenderUpdate(() => { atlas.value = FACADE_ATLAS.value ?? standIn; });

// The layer tables of FACADE_GLSL, as uniform arrays. (As arrays in the shader's own
// variables they were filled in again for every pixel of a wall, which on a phone's GPU
// (a Pixel 5's Adreno) cost more than everything else drawn put together.)
const ints = (v: number[]): N => { const a: N = uniformArray(v, 'float'); return { element: (i: N) => int(a.element(i)) }; };
const F_UP = ints(UP);
const F_DOOR = ints(DOOR);
const F_WALL = ints(WALL);
const floats = (v: number[]): N => uniformArray(v, 'float');
const F_BAY = floats(BAY_WIDTH);
const F_MOD = floats(MOD);
const elevation = ints(F_ELEVATION), streetWidth = floats(F_STREET_WIDTH);
const panelLayers = ints(F_PANEL);
const F_GROUND = floats(GROUND), F_STOREY = floats(STOREY);
// The facade attribute as the shaders take it, z being the wall's length alone; what rides
// on top of the length is how many rows of windows fit there, plus one (windowRows in facades.ts).
const facadeRaw: N = attribute('facade', 'vec4');
const facadeAttr = (): N => vec4(facadeRaw.xy, mod(facadeRaw.z, ROWS_STEP), facadeRaw.w);
const facadeRows: N = floor(facadeRaw.z.div(ROWS_STEP));
// Window bays across a wall: none on a party wall, one too short for a window, or above
// the rows of windows that fit under this part of the wall's top.
const fBays = (f: N) => {
  const style = floor(f.w), st = fStorey(f);
  const row = select(f.y.lessThan(st.x), float(0), floor(f.y.sub(st.x).div(st.y)).add(1));
  const none = style.greaterThanEqual(BLANK).or(facadeRows.greaterThan(0.5).and(row.greaterThan(facadeRows.sub(1.5))));
  return select(none, float(0), floor(f.z.div(select(fLook(f).equal(13), float(INTERWAR_BAY), F_BAY.element(min(style, 4).toInt()))).add(0.5)));
};

const fHash = (a: N, b: N) => fract(sin(a.mul(127.1).add(b.mul(311.7))).mul(43758.5453));
// The wall's ground floor and its other floors, m, and its building's look (finishWalls in facades.ts).
const fStorey = (f: N) => {
  const style = min(floor(f.w), 4).toInt(), fit = mod(floor(fract(f.w).mul(1024)), 32);
  return vec2(F_GROUND.element(style), F_STOREY.element(style).mul(fit.mul(STOREY_FIT[1] / 31).add(STOREY_FIT[0])));
};
const fLook = (f: N) => min(mod(floor(fract(f.w).mul(32768)), 16), MOD.length - 1).toInt();
const fComposition = (f: N) => floor(fract(f.w.mul(32768)).mul(8));
const fSeed = (f: N) => floor(fract(f.w).mul(32768)).add(.5).div(32768);
const fTwoTone = (f: N) => mod(floor(fract(f.w).mul(2048)), 2);
const LANDMARK_TILE = vec3(...R.rgb);
const luma = (c: N) => dot(c, vec3(0.299, 0.587, 0.114));
// detail() with the pixel's footprint worked out once, outside any branch (derivatives).
const fade = (width: N, cell: number) => float(1).sub(smoothstep(cell * 0.2, cell * 0.7, width));

// Beaver-tail tiles, laid double (beaverTiles in shading.ts): rows without offset, and
// the round ends of a second layer, half a tile over, in the gaps between theirs.
const beaverEnd = (x: N) => {
  const u = fract(x).mul(2).sub(1);
  return float(1).sub(float(1).sub(sqrt(max(0, float(1).sub(u.mul(u))))).mul(0.32));
};
function beaverTiles(c0: N, wp: N, n: N, wpWidth: N) {
  const down = normalize(vec2(n.x, n.z.negate()).add(vec2(0, 0.0001)));
  const q = vec2(dot(wp, vec2(down.y.negate(), down.x)), dot(wp, down).div(max(n.y, 0.3))).div(vec2(0.18, 0.3));
  const row = floor(q.y), fy = fract(q.y);
  const top = step(fy, beaverEnd(q.x)), under = top.oneMinus().mul(step(fy, beaverEnd(q.x.add(0.5))));
  const x = q.x.add(top.oneMinus().mul(0.5));
  const col = floor(x), fx = fract(x);
  const h = hash12(vec2(col, row.mul(2).add(top.oneMinus())));
  const patch = vnoise(vec2(col, row).mul(0.23));
  // (Single tiles differ more than patches of them do: a roof of one colour in broad
  // blotches read as camouflage from above.)
  // (A row of tiles laid together a shade of its own, from a repair or a batch.)
  const rowTone = hash12(vec2(row, 4.7)).mul(0.08).add(0.96);
  const t = c0.mul(h.mul(0.36).add(0.78)).mul(float(1.05).sub(smoothstep(0.55, 0.85, patch).mul(0.13))).toVar();
  t.mulAssign(mix(vec3(1.06, 0.97, 0.9), vec3(0.9, 0.94, 1), fract(h.mul(7.3))));
  t.mulAssign(smoothstep(0, 0.6, fy).mul(0.1).add(0.92));
  t.mulAssign(mix(float(1), mix(0.45, 0.72, under), top.oneMinus()));
  t.mulAssign(mix(0.7, 1, smoothstep(0, 0.05, min(fx, fx.oneMinus()))));
  // Each row stands proud of the one below it: lit and shaded by where the sun is.
  const relief = rowRelief(n, down, fy, 0.16);
  t.mulAssign(relief.mul(rowTone));
  // Further off, the tiles across a row are too fine to draw but the rows, deeper, aren't
  // yet: the row as its tiles average out (their colour, joints, and the gaps between the
  // round ends), with its shadow. Further still, all of that averaged.
  const mean = c0.mul(vec3(0.95, 0.925, 0.92));
  const rows = mean.mul(smoothstep(0, 0.6, fy).mul(0.1).add(0.92)).mul(float(1).sub(beaverGap(fy).mul(0.42))).mul(relief).mul(rowTone);
  const far = mean.mul(0.99 * 0.971).mul(rowReliefMean(n, down, 0.16));
  const rowMap = max(n.y, 0.3).mul(0.3);
  const tilesSeen = float(1).sub(smoothstep(0.045, 0.126, wpWidth));
  const rowsSeen = float(1).sub(smoothstep(rowMap.mul(0.3), rowMap.mul(0.7), wpWidth));
  const c = mix(far, mix(rows, t, tilesSeen), rowsSeen).mul(tileMottle(q.mul(vec2(0.18, 0.3)), wpWidth, rowMap)).toVar();
  c.mulAssign(fbm(wp.mul(0.22)).mul(0.14).add(0.93));
  return mix(c, c.mul(vec3(0.86, 0.9, 0.8)), smoothstep(0.62, 0.75, fbm(wp.mul(0.09).add(4))).mul(0.45));
}

// Clay tiles, or slate on grey roofs where the material isn't known (`slate` not given).
function roofTiles(c0: N, wp: N, n: N, wpWidth: N, slateGiven?: N) {
  const down = normalize(vec2(n.x, n.z.negate()).add(vec2(0, 0.0001))), across = vec2(down.y.negate(), down.x);
  const slate = slateGiven ?? step(max(c0.r, max(c0.g, c0.b)).sub(min(c0.r, min(c0.g, c0.b))), 0.08);
  const size = mix(vec2(0.26, 0.32), vec2(0.3, 0.22), slate);
  const q = vec2(dot(wp, across), dot(wp, down).div(max(n.y, 0.3)));
  const b = blocks(q, size.x, size.y);
  const row = fract(q.y.div(size.y));
  const rowTone = hash12(vec2(floor(q.y.div(size.y)), 4.7)).mul(0.08).add(0.96);
  const t = c0.mul(b.y.mul(0.2).add(0.9)).toVar();
  t.mulAssign(mix(vec3(1.07, 0.95, 0.86), vec3(0.95, 1, 1.05), fract(b.y.mul(7.3))));
  t.mulAssign(smoothstep(0, 0.4, row).mul(0.16).add(0.86));
  t.assign(mix(t.mul(0.76), t, smoothstep(0, 0.012, b.x)));
  const relief = rowRelief(n, down, row, 0.14);
  t.mulAssign(relief.mul(rowTone));
  // Further off, the rows without their tiles, then all of it averaged (as beaverTiles).
  const mean = c0.mul(vec3(1.0, 0.965, 0.945)).mul(0.98);
  const rows = mean.mul(smoothstep(0, 0.4, row).mul(0.16).add(0.86)).mul(relief).mul(rowTone);
  const far = mean.mul(0.988).mul(rowReliefMean(n, down, 0.14));
  const rowMap = max(n.y, 0.3).mul(size.y);
  const tilesSeen = float(1).sub(smoothstep(size.x.mul(0.25), size.x.mul(0.7), wpWidth));
  const rowsSeen = float(1).sub(smoothstep(rowMap.mul(0.3), rowMap.mul(0.7), wpWidth));
  const c = mix(far, mix(rows, t, tilesSeen), rowsSeen).mul(tileMottle(q, wpWidth, rowMap)).toVar();
  c.mulAssign(fbm(wp.mul(0.22)).mul(0.16).add(0.92));
  return mix(c, c.mul(vec3(0.86, 0.9, 0.8)), smoothstep(0.62, 0.75, fbm(wp.mul(0.09).add(4))).mul(0.45));
}
// Sheet metal and copper (sheetRoof in shading.ts): pans between thin standing seams,
// each pan a shade of its own and laid in sheets of about 2.4 m down the slope, now and
// then one replaced or gone rusty (not on copper), so that a roof of it reads as metal
// from the game's height and not as a bare grey plate; a broad soft sheen, verdigris on
// copper.
function sheetRoof(c0: N, wp: N, n: N, wpWidth: N, copper: N) {
  const down = normalize(vec2(n.x, n.z.negate()).add(vec2(0, 0.0001)));
  const a = dot(wp, vec2(down.y.negate(), down.x)).div(0.6);
  const b = dot(wp, down).div(2.4);
  const seam = fract(a);
  const pan = fract(sin(floor(a).mul(12.9898)).mul(43758.5453));
  const sheet = fract(sin(floor(a).mul(78.233).add(floor(b).mul(37.719))).mul(43758.5453));
  const tone = c0.mul(pan.mul(0.09).add(0.92)).toVar();
  const odd = float(1).sub(copper);
  tone.assign(mix(tone, tone.mul(1.12), step(0.93, sheet).mul(step(sheet, 0.97)).mul(odd)));
  tone.assign(mix(tone, tone.mul(vec3(1.02, 0.8, 0.62)), step(0.97, sheet).mul(odd)));
  // A standing seam is a rib 3 cm high: its side towards the sun is lit, and it lays a
  // thin shadow on the pan beyond it.
  const acrossMap: N = vec2(down.y.negate(), down.x), rib: N = dot(uSunDir, vec3(acrossMap.x, 0, acrossMap.y.negate()));
  const t = tone.mul(float(1).add(float(1).sub(smoothstep(0, 0.035, seam)).mul(0.07)).sub(smoothstep(0.94, 1, seam).mul(0.06))).toVar();
  t.mulAssign(float(1).add(float(1).sub(smoothstep(0.02, 0.07, seam)).mul(max(rib, 0)).mul(0.3)).sub(smoothstep(0.84, 0.97, seam).mul(max(rib, 0)).mul(0.28)));
  t.mulAssign(float(1).add(smoothstep(0.93, 0.98, seam).mul(max(rib.negate(), 0)).mul(0.3)).sub(float(1).sub(smoothstep(0.03, 0.16, seam)).mul(max(rib.negate(), 0)).mul(0.28)));
  t.assign(mix(t, t.mul(vec3(0.82, 1.1, 1.02)).add(vec3(0.02, 0.06, 0.05)), copper.mul(smoothstep(0.45, 0.8, fbm(wp.mul(0.25)))).mul(0.7)));
  const sheen = fbm(wp.mul(0.04)).mul(0.1).add(0.95);
  // Further off, each seam a thin dark line between the pans (their lit and shaded sides
  // run together), until the seams are too close to draw apart.
  const lines = mix(c0, tone, fade(wpWidth, 0.6)).mul(float(1).sub(thinLine(min(seam, seam.oneMinus()).mul(0.6), 0.03, wpWidth, 0.6).mul(0.25)));
  return mix(lines, t, fade(wpWidth, 0.3)).mul(sheen);
}
// A mansard's steep lower slope (mansardWindows in shading.ts): a window in every bay of
// about 3.2 m in a light frame.
function mansardGlass(f: N, grow: number) {
  const bays = max(1, floor(f.z.div(3.2).add(0.5)));
  const bay = fract(f.x.div(f.z).mul(bays)).mul(f.z).div(bays), half = f.z.div(bays).mul(0.5);
  return step(abs(bay.sub(half)), 0.45 + grow).mul(step(0.6 - grow, f.y)).mul(step(f.y, 1.9 + grow));
}
function mansardWindows(c: N, f: N) {
  return mix(mix(c, vec3(0.74, 0.72, 0.68), mansardGlass(f, 0.08)), vec3(0.16, 0.19, 0.23), mansardGlass(f, 0));
}
// A roof window (roofWindow in shading.ts): a grey metal frame round glass that shows
// more sky towards the top.
function roofGlass(f: N) {
  return step(0.1, min(min(f.x, f.x.oneMinus()), min(f.y, f.y.oneMinus())));
}
function roofWindow(f: N) {
  return mix(vec3(0.42, 0.4, 0.38), mix(vec3(0.12, 0.15, 0.19), vec3(0.3, 0.36, 0.43), f.y), roofGlass(f));
}
// A flat roof's own axes (roofAxes in shading.ts; map/roofEdges.ts puts its grain in w's
// fraction).
function roofAxes(wp: N, w: N) {
  const a = fract(w).mul(3.4906585), g = vec2(cos(a), sin(a));
  return vec2(dot(wp, g), dot(wp, vec2(g.y.negate(), g.x)));
}
// Sun-bleached patches, and the grime round each drain with its tide line (flatAge in
// shading.ts).
function flatAge(c: N, wp: N, q: N, wpWidth: N, seed: N) {
  const t = c.mul(fbm2(wp.mul(0.045).add(seed.mul(31))).mul(0.1).add(0.95)).toVar();
  const dq: N = q.div(14).add(seed.mul(5.3)), id: N = floor(dq);
  const off: N = fract(dq).sub(0.3).sub(vec2(hash12(id.add(3.1)), hash12(id.add(8.7))).mul(0.4)).mul(14);
  const has = step(0.3, hash12(id.add(1.3))), r = hash12(id.add(5.9)).mul(2.2).add(2);
  const d = length(off).div(r).add(fbm2(wp.mul(0.22).add(seed.mul(7))).sub(0.5).mul(1.3)).add(vnoise(wp.mul(0.9)).sub(0.5).mul(0.3));
  const grime = float(1).sub(smoothstep(0.15, 1, d)).mul(has);
  const tide = smoothstep(0.8, 0.97, d).mul(float(1).sub(smoothstep(0.97, 1.12, d))).mul(has);
  t.assign(mix(t, t.mul(vec3(0.74, 0.72, 0.69)), grime.mul(0.7)));
  t.mulAssign(float(1).sub(tide.mul(0.12).mul(fade(wpWidth, 0.3))));
  return mix(t, vec3(0.07), float(1).sub(smoothstep(0.12, 0.16, length(off))).mul(has).mul(0.85).mul(fade(wpWidth, 0.2)));
}
// Gravel, or not known (flatRoof in shading.ts).
function flatRoof(c: N, wp: N, q: N, wpWidth: N, seed: N) {
  const t = c.mul(fbm(wp.mul(0.5)).mul(0.22).add(0.86)).toVar();
  t.mulAssign(float(1).add(vnoise(wp.mul(7)).sub(0.5).mul(0.22).mul(fade(wpWidth, 0.15))).add(vnoise(wp.mul(23).add(5)).sub(0.5).mul(0.2).mul(fade(wpWidth, 0.05))));
  // (Gravel raked and trodden unevenly: a grain between the stones and the broad patches
  // that's still there when the stones are too small to draw.)
  t.mulAssign(float(1).add(vnoise(wp.mul(2.2).add(9.1)).sub(0.5).mul(0.12).mul(fade(wpWidth, 0.45))));
  return flatAge(t, wp, q, wpWidth, seed);
}
// Bitumen rolls with their laps, and patches over old repairs (bitumenRoof in shading.ts).
function bitumenRoof(c: N, wp: N, q: N, wpWidth: N, seed: N) {
  const row = floor(q.y), along = q.x.div(8).add(hash12(vec2(row, seed.mul(91))));
  const rollTone = hash12(vec2(row, floor(along)).add(seed.mul(13))).mul(0.18).add(0.91);
  const t = c.mul(rollTone).toVar();
  const s = fract(q.y), e = fract(along).mul(8);
  t.mulAssign(float(1).sub(float(1).sub(smoothstep(0.02, 0.08, s)).mul(0.3)).add(smoothstep(0.08, 0.14, s).mul(float(1).sub(smoothstep(0.14, 0.3, s))).mul(0.06)));
  t.mulAssign(float(1).sub(float(1).sub(smoothstep(0, 0.05, min(e, float(8).sub(e)))).mul(0.12)));
  // Further off, the rolls a shade each and their laps thin dark lines, a metre apart.
  const rolls = mix(c, c.mul(rollTone), fade(wpWidth, 1)).mul(float(1).sub(thinLine(min(s, s.oneMinus()), 0.05, wpWidth, 1).mul(0.3)));
  t.assign(mix(rolls, t, fade(wpWidth, 0.4)));
  const cq: N = q.div(vec2(5, 4)).add(seed.mul(3.7)), id: N = floor(cq), f: N = fract(cq);
  const hx = hash12(id), hy = hash12(id.add(7.3)), hz = hash12(id.add(19.1));
  const lo = vec2(hx, hy).mul(0.3).add(0.1), hi = min(lo.add(0.25).add(vec2(hy, hz).mul(0.3)), 0.95);
  const inside = step(lo.x, f.x).mul(step(lo.y, f.y)).mul(step(f.x, hi.x)).mul(step(f.y, hi.y)).mul(step(0.78, hz));
  const around = step(lo.x.sub(0.015), f.x).mul(step(lo.y.sub(0.015), f.y)).mul(step(f.x, hi.x.add(0.015))).mul(step(f.y, hi.y.add(0.015))).mul(step(0.78, hz)).sub(inside);
  t.assign(mix(t, mix(vec3(luma(c)), c, 0.6).mul(vnoise(wp.mul(3)).mul(0.08).add(0.84)), inside.mul(fade(wpWidth, 1))));
  t.assign(mix(t, c.mul(1.18), around.mul(0.7).mul(fade(wpWidth, 0.3))));
  t.mulAssign(float(1).add(vnoise(wp.mul(25)).sub(0.5).mul(0.1).mul(fade(wpWidth, 0.05))));
  return flatAge(t, wp, q, wpWidth, seed);
}
// A membrane in two-metre sheets with paler welds, and dirt (membraneRoof in shading.ts).
function membraneRoof(c: N, wp: N, q: N, wpWidth: N, seed: N) {
  const row = floor(q.y.div(2)), s = fract(q.y.div(2)).mul(2), along = q.x.div(18).add(hash12(vec2(row, seed.mul(37))));
  const e = fract(along).mul(18);
  const sheetTone = hash12(vec2(row, floor(along)).add(seed.mul(11))).mul(0.08).add(0.96);
  const t = c.mul(sheetTone).toVar();
  // The weld, the sheet's edge over it, and dirt caught along it.
  const weld = float(1).sub(smoothstep(0.015, 0.045, s)), edge = float(1).sub(smoothstep(0, 0.015, s));
  t.mulAssign(float(1).add(weld.mul(0.12)).sub(edge.mul(0.22)));
  // (Further off the sheets keep their shades; a weld and its edge even out.)
  t.assign(mix(mix(c, c.mul(sheetTone), fade(wpWidth, 2)), t, fade(wpWidth, 0.25)));
  t.mulAssign(float(1).sub(vnoise(wp.mul(2)).mul(0.06).add(0.12).mul(float(1).sub(smoothstep(0.04, 0.16, s))).mul(fade(wpWidth, 0.6))));
  t.mulAssign(float(1).sub(float(1).sub(smoothstep(0, 0.06, min(e, float(18).sub(e)))).mul(0.14).mul(fade(wpWidth, 0.4))));
  t.mulAssign(vnoise(wp.mul(1.3)).mul(0.06).add(0.97).add(vnoise(wp.mul(6).add(2)).sub(0.5).mul(0.05).mul(fade(wpWidth, 0.1))));
  return flatAge(t, wp, q, wpWidth, seed);
}
// Sedum mats (plantedRoof in shading.ts).
function plantedRoof(c: N, wp: N, wpWidth: N) {
  const d1 = fade(wpWidth, 0.3), d2 = fade(wpWidth, 0.1);
  const grow = smoothstep(0.35, 0.7, fbm2(wp.mul(0.12).add(3)));
  const t = mix(c.mul(vec3(1.1, 0.88, 0.7)), c.mul(vec3(0.95, 1.25, 0.72)), grow).toVar();
  t.mulAssign(fbm2(wp.mul(0.7).add(9)).mul(0.3).add(0.82));
  t.mulAssign(mix(0.5, vnoise(wp.mul(2.6)), d1).mul(0.3).add(0.85));
  t.mulAssign(float(1).add(vnoise(wp.mul(9).add(3.1)).sub(0.5).mul(0.25).mul(d2)));
  // Single plants: a round speck in some cells of 25 cm.
  const cq = wp.mul(4), id = floor(cq);
  const h = hash12(id.add(17)), rr = fract(h.mul(13)).mul(0.03).add(0.045).mul(4);
  const o = fract(cq).sub(0.5).sub(vec2(fract(h.mul(7)), fract(h.mul(31))).sub(0.5).mul(0.4));
  const speck = float(1).sub(smoothstep(rr.mul(0.7), rr, length(o))).mul(step(0.45, h)).mul(fade(wpWidth, 0.12));
  const tint = select(h.lessThan(0.65), c.mul(vec3(1.25, 1.45, 0.75)), select(h.lessThan(0.85), c.mul(vec3(1.4, 0.95, 0.72)), c.mul(vec3(1.7, 1.6, 1.3)).add(0.02)));
  t.assign(mix(t, tint, speck.mul(0.5)));
  return mix(t, c.mul(vec3(1.15, 1.3, 0.8)), smoothstep(0.72, 0.85, fbm2(wp.mul(1.1).add(19))).mul(0.35).mul(d1));
}
// Glass over an atrium (glassRoof in shading.ts).
function glassRoof(c: N, wp: N, q: N, wpWidth: N) {
  const cs = vec2(1.5, 3), cq: N = q.div(cs), f: N = fract(cq), e: N = min(f, f.oneMinus()).mul(cs);
  const pane = c.mul(hash12(floor(cq)).mul(0.3).add(0.85)).add(vec3(0.02, 0.03, 0.04).mul(f.y));
  const bar = float(1).sub(smoothstep(0.015, 0.035, min(e.x, e.y)));
  return mix(c, mix(pane, mix(c, vec3(0.3, 0.32, 0.34), 0.7), bar.mul(0.7)), fade(wpWidth, 0.5));
}
// An air-conditioning unit's fans (fanTop in shading.ts).
function fanTop(c: N, f: N, wpWidth: N) {
  const p = vec2(fract(f.x.div(f.z)).sub(0.5), f.y.div(f.z).sub(0.5)).mul(f.z);
  const r = length(p), R = f.z.mul(0.4);
  const grille = vec3(0.05, 0.055, 0.06).mul(float(1).add(sin(r.mul(70)).mul(0.5).add(0.5).mul(0.8).mul(fade(wpWidth, 0.15))));
  const t = mix(c, c.mul(1.08), float(1).sub(smoothstep(R, R.add(0.06), r))).toVar();
  t.assign(mix(t, grille, float(1).sub(smoothstep(R.sub(0.02), R, r))));
  return mix(t, vec3(0.2, 0.21, 0.22), float(1).sub(smoothstep(0.08, 0.1, r)));
}
// A solar panel's modules and cells (solarPanel in shading.ts).
function solarPanel(f: N, wpWidth: N) {
  const m = vec2(f.x, f.y.div(1.68)), id = floor(m), g: N = fract(m);
  const c = vec3(0.022, 0.03, 0.052).mul(hash12(id.add(3)).mul(0.2).add(0.9)).add(vec3(0.012, 0.016, 0.024).mul(g.y)).toVar();
  const cell: N = fract(g.mul(vec2(6, 10))), ce: N = min(cell, cell.oneMinus()).div(vec2(6, 10));
  c.assign(mix(c, vec3(0.06, 0.075, 0.1), float(1).sub(smoothstep(0.004, 0.01, min(ce.x, ce.y.mul(1.68)))).mul(fade(wpWidth, 0.08)).mul(0.7)));
  const edge = min(min(g.x, g.x.oneMinus()), min(g.y, g.y.oneMinus()).mul(1.68));
  return mix(c, vec3(0.33, 0.34, 0.35), float(1).sub(smoothstep(0.02, 0.035, edge)).mul(fade(wpWidth, 0.2)));
}
// darkRoofAs in shading.ts: 2 glass, 1 planted, 0 bitumen after all.
function darkRoofAs(c: N) {
  const hi = max(c.r, max(c.g, c.b)), sat = hi.sub(min(c.r, min(c.g, c.b))).div(max(hi, 1e-3));
  return select(sat.lessThan(0.4), float(0), select(c.b.greaterThan(c.r.mul(1.3)).and(c.b.greaterThanEqual(c.g)), float(2), float(1)));
}
function pavingRoof(c: N, wp: N, wpWidth: N) {
  const b = blocks(wp, float(0.5), float(0.5));
  const t = c.mul(b.y.mul(0.12).add(0.93)).toVar();
  t.assign(mix(t.mul(0.72), t, smoothstep(0, 0.02, b.x)));
  return mix(c, t, fade(wpWidth, 0.5)).mul(fbm(wp.mul(0.2)).mul(0.12).add(0.93));
}

// Age on top of any roof colour (roofWeather in shading.ts): moss in clumps, more on the
// shaded north slopes, dark streaks running down from the ridge, and stains. A building's
// number comes from its colour. Flat roofs get only a little.
// more: 0-1, thicker moss (ROOF_CLUTTER, on clay tiles).
function roofWeather(c: N, c0: N, wp: N, n: N, wpWidth: N, more: N = float(0)) {
  const seed = colourSeed(c0);
  const age = smoothstep(0.2, 0.9, fract(seed.mul(7.3).add(vnoise(wp.mul(0.02)).mul(0.35)))).mul(0.75).add(0.25);
  const flat = smoothstep(0.85, 0.97, n.y);
  const down = normalize(vec2(n.x, n.z.negate()));
  const s = vec2(dot(wp, vec2(down.y.negate(), down.x)), dot(wp, down));
  const north = down.y.mul(0.5).add(0.5);
  const d = fade(wpWidth, 0.3);
  const clump = fbm2(wp.mul(0.35).add(seed.mul(40)));
  const moss = smoothstep(float(0.5).sub(more.mul(0.13)), 0.72, clump.add(north.sub(0.5).mul(more.mul(0.12).add(0.18)))).mul(mix(age, 1, more.mul(0.4))).mul(mix(0.9, 0.2, flat)).mul(d);
  const m = mix(c, c.mul(vec3(0.62, 0.82, 0.42)).add(vec3(0.01, 0.03, 0)), moss.mul(more.mul(0.13).add(0.75)));
  const streak = smoothstep(0.5, 0.85, vnoise(vec2(s.x.mul(2.2).add(seed.mul(50)), s.y.mul(0.1))));
  const dark = float(1).sub(streak.mul(0.22).mul(age).mul(float(1).sub(flat)).mul(d));
  const stain = float(1).sub(flat.mul(0.1).mul(age).mul(smoothstep(0.5, 0.8, fbm2(wp.mul(0.12).add(seed.mul(9))))));
  return m.mul(dark).mul(stain);
}

// The edges of a roof's faces (map/roofEdges.ts: the facade attribute's x, y and z, each a
// distance from one edge of the triangle plus EDGE_STEP times what the edge is). On a pitched
// roof: a row of lighter ridge tiles bedded in mortar along ridges and hips, with the tiles
// below them a little lighter where rain washes them; valleys lined with sheet metal and
// darker either side, where leaves and moss gather; a gutter along the eaves; a metal trim up
// the verges; flashing and dirt where the roof meets a wall above it. On a flat roof: a kerb
// with a metal coping round it, and the dirt that collects inside it.
// `w`: metres a pixel. Each line fades by how much of the pixel it covers.
function roofLines(c0: N, f: N, n: N, w: N) {
  const kind: N = floor(f.xyz.add(0.01).div(EDGE_STEP)), d: N = max(f.xyz.sub(kind.mul(EDGE_STEP)), 0);
  const far = float(50);
  const near = (k: number): N => min(min(select(abs(kind.x.sub(k)).lessThan(0.5), d.x, far), select(abs(kind.y.sub(k)).lessThan(0.5), d.y, far)), select(abs(kind.z.sub(k)).lessThan(0.5), d.z, far));
  const aa: N = max(w, 0.02);
  const cover = (x: N, width: number): N => clamp(min(x.add(aa.mul(0.5)), width).sub(max(x.sub(aa.mul(0.5)), 0)).div(aa), 0, 1);
  const ridge = near(EDGE.ridge), valley = near(EDGE.valley), eave = near(EDGE.eave), verge = near(EDGE.verge), wall = near(EDGE.wall);
  const c = c0.toVar();
  If(n.y.greaterThan(0.97), () => {
    const kerb = min(eave, verge);
    c.mulAssign(mix(0.8, 1, smoothstep(0.3, 0.9, kerb)));
    c.assign(mix(c, mix(c, vec3(0.2, 0.2, 0.19), 0.75), cover(kerb, 0.3)));
    c.assign(mix(c, vec3(0.33, 0.33, 0.32), cover(kerb, 0.09).mul(0.6)));
    c.mulAssign(mix(0.66, 1, smoothstep(0, 0.9, wall)));
  }).Else(() => {
    c.mulAssign(float(1).add(float(1).sub(smoothstep(0.15, 1.1, ridge)).mul(0.07)));
    c.assign(mix(c, c.mul(1.28).add(0.02), cover(ridge, 0.15)));
    c.mulAssign(mix(0.72, 1, smoothstep(0, 0.85, valley)));
    c.assign(mix(c, vec3(0.1, 0.105, 0.11), cover(valley, 0.09).mul(0.7)));
    c.mulAssign(mix(0.84, 1, smoothstep(0.1, 0.65, eave)));
    c.assign(mix(c, vec3(0.085, 0.085, 0.09), cover(eave, 0.13).mul(0.85)));
    c.assign(mix(c, c.mul(0.5).add(vec3(0.11, 0.11, 0.115)), cover(verge, 0.12).mul(0.75)));
    c.mulAssign(mix(0.68, 1, smoothstep(0, 0.7, wall)));
    c.assign(mix(c, vec3(0.16, 0.165, 0.17), cover(wall, 0.1).mul(0.6)));
  });
  return c;
}

function facadeWalls(c: N, f: N, bayWidth: N, fWidth: N) {
  const along = f.x, h = f.y, st = fStorey(f);
  const bay = fract(along.div(bayWidth)), storey = fract(h.sub(st.x).div(st.y));
  const upper = step(st.x, h);
  const win = step(0.3, bay).mul(step(bay, 0.7)).mul(step(0.3, storey)).mul(step(storey, 0.78)).mul(upper);
  const shop = step(0.12, bay).mul(step(bay, 0.88)).mul(step(0.6, h)).mul(step(h, st.x.sub(0.7))).mul(float(1).sub(upper));
  const glass = vec3(0.16, 0.19, 0.23).add(vnoise(vec2(along, h).mul(0.7)).mul(0.06));
  const m = max(win, shop.mul(0.85)), d = fade(fWidth, 0.9);
  const w = mix(c, glass, m.mul(d));
  return mix(w, w.mul(1.08), float(1).sub(m).mul(step(0.92, storey)).mul(upper).mul(d));
}

// The plaster scan (street-plaster.webp, two metres square: r its shade, gb its slope) for
// the walls of buildings-procedural, a flat grey until it has loaded.
const plasterStandIn = new THREE.DataTexture(new Uint8Array([128, 128, 128, 255]), 1, 1);
plasterStandIn.wrapS = plasterStandIn.wrapT = THREE.RepeatWrapping; plasterStandIn.needsUpdate = true;
const plasterMap = texture(plasterStandIn).onRenderUpdate(() => { plasterMap.value = facadeFinishes.plaster ?? plasterStandIn; });

// A party wall or another wall without windows, seen from the street: the plaster's own
// grain, patches where it was mended in a smoother, paler coat (trowelled in rough
// rectangles), and near the foot, where the damp gets in, the odd place where it has come
// away and the brick shows. (High and Ultra; from further off, the plain plaster.) `fdx`,
// `fdy`: the facade attribute's derivatives, for the scan's mipmaps.
const BRICK = [.29, .077] as const, MEND = [1.3, .9] as const;
function bareWall(c0: N, f: N, fWidth: N, fdx: N, fdy: N) {
  const c = c0.mul(vnoise(f.xy.mul(vec2(0.9, 0.6))).mul(0.06).add(0.77)).toVar();
  If(uCloseRelief.greaterThan(.5).and(fWidth.lessThan(.11)), () => {
    const near = fade(fWidth, .15), seed = fract(f.w).mul(97);
    const scan = plasterMap.sample(f.xy.mul(.5)).grad(fdx.xy.mul(.5), fdy.xy.mul(.5)).r.sub(.5);
    // Mended patches: whole cells of a coarse grid picked by a broad noise, so their
    // edges run straight; the edge itself a fine dark line.
    // (Each course of cells shifted and stretched by its own amount, so they don't line up
    // in a grid; the scan roughens the edge.)
    const course = floor(f.y.div(MEND[1])), stretch = hash12(vec2(course, seed)).mul(1.4).add(.6);
    const cell: N = vec2(f.x.div(stretch.mul(MEND[0])).add(hash12(vec2(seed, course))), f.y.div(MEND[1])), inCell: N = fract(cell);
    const mended = step(.68, vnoise(floor(cell).mul(.61).add(seed)));
    const edge = min(min(inCell.x, inCell.x.oneMinus()).mul(stretch.mul(MEND[0])), min(inCell.y, inCell.y.oneMinus()).mul(MEND[1])).add(scan.mul(.25));
    const seam = float(1).sub(smoothstep(.004, fWidth.mul(.8).add(.008), edge)).mul(mended);
    c.mulAssign(float(1).add(scan.mul(mix(2.2, .9, mended)).mul(near)));
    c.assign(mix(c, vec3(luma(c)).mul(vec3(1.05, 1.06, 1.08)), mended.mul(.45).mul(near)));
    c.mulAssign(float(1).sub(seam.mul(.12).mul(near)));
    // (The bare places' noise changes about 1.2 of its units a metre; the scan roughens
    // their outline.)
    const bare = vnoise(f.xy.mul(vec2(1.1, 1.5)).add(seed.add(7))).add(scan.mul(2.5)), bareAa = fWidth.mul(1.2).add(.002);
    const at = mix(.8, 1.2, smoothstep(.5, 1.8, f.y));
    const shown = smoothstep(at.sub(bareAa), at.add(bareAa), bare).mul(near);
    // The broken edge of the coat: a dark rim where it is thick and dirty.
    const rim = smoothstep(at.sub(.04), at.sub(bareAa), bare).mul(float(1).sub(shown)).mul(near);
    const b = blocks(f.xy, float(BRICK[0]), float(BRICK[1]));
    const joint = float(1).sub(smoothstep(.004, fWidth.mul(.7).add(.008), b.x));
    const brick = mix(vec3(.37, .19, .12), vec3(.44, .27, .17), b.y).mul(scan.mul(1.6).add(1));
    const wall = mix(brick, vec3(.40, .38, .34), joint);
    c.assign(mix(c.mul(float(1).sub(rim.mul(.3))), wall, shown));
  });
  return c;
}

function grime(c0: N, f: N, fWidth: N) {
  const seed = fract(f.w).mul(97);
  const c = c0.mul(fbm2(vec2(f.x.mul(0.1).add(seed), f.y.mul(0.07))).mul(0.34).add(0.76)).toVar();
  // Rain streaks: narrow, a hand's width to a few dozen centimetres, each running a few
  // metres down from where the water spilled and fading out.
  const streak = vnoise(vec2(f.x.mul(3.4).add(seed), f.y.mul(0.09)));
  const run = smoothstep(0.35, 0.75, vnoise(vec2(f.x.mul(0.8).add(seed), f.y.mul(0.32))));
  c.mulAssign(float(1).sub(smoothstep(0.55, 0.8, streak).mul(run).mul(0.3).mul(fade(fWidth, 0.25))));
  c.mulAssign(mix(0.66, 1, smoothstep(0, 1.4, f.y)));
  return wallFoot(c, f, fWidth);
}

// What the street leaves on the bottom of a wall (wallFoot in shading.ts): the dirt that
// rain splashes up off the pavement, to an uneven height of a few dozen centimetres, the
// damp line just above the paving, and the dark where wall and pavement meet. And the
// plaster's own mottling and grain, seen from close by.
function wallFoot(c0: N, f: N, fWidth: N) {
  const seed = fract(f.w).mul(97), c = c0.toVar();
  // (The splash line is worked out only on the bottom of the wall, the grain only close by:
  // on every pixel of every wall the five noise reads cost 2 ms a frame from the street.)
  If(f.y.lessThan(0.75), () => {
    const edge = fbm2(vec2(f.x.mul(1.1).add(seed), 3.7)).mul(0.55).add(0.16);
    const splash = float(1).sub(smoothstep(edge.mul(0.35), edge, f.y)).mul(fade(fWidth, 0.5));
    c.assign(mix(c, c.mul(vec3(0.74, 0.71, 0.66)), splash.mul(0.75)).mul(mix(0.6, 1, smoothstep(0, 0.14, f.y))));
  });
  If(fWidth.lessThan(0.085), () => {
    const mottle = vnoise(f.xy.mul(vec2(0.9, 1.2)).add(seed)).sub(0.5).mul(0.2).mul(fade(fWidth, 0.12));
    const grain = vnoise(f.xy.mul(47)).sub(0.5).mul(0.09).mul(fade(fWidth, 0.04));
    c.mulAssign(float(1).add(mottle).add(grain));
  });
  return c;
}

// Graffiti on the bottom of a house front (street-tags.webp, flat black until it has
// loaded: tags in its top third, the throw-ups' outlines below and their fills at the bottom). Tags come at writing height, a cell of wall
// each, in a hand, size, slant, colour and age picked from the cell; here and there a
// bigger two-colour throw-up, and the pale rectangle where a janitor rolled paint over
// an older one. How much a wall gets goes by a broad noise over the town (whole streets
// are clean, others covered) and the wall's own luck. Where it goes is inferred: no map
// says which walls are tagged.
const tagStandIn = new THREE.DataTexture(new Uint8Array([0, 0, 0, 255]), 1, 1); tagStandIn.needsUpdate = true;
const tagMap = texture(tagStandIn).onRenderUpdate(() => { tagMap.value = facadeFinishes.tags ?? tagStandIn; });
const TAG_GRID = [8, 4] as const, THROW_GRID = [3, 2] as const;
const spray = (pick: N): N => select(pick.lessThan(.46), vec3(.012, .012, .014), select(pick.lessThan(.58), vec3(.50, .51, .52),
  select(pick.lessThan(.68), vec3(.74, .73, .70), select(pick.lessThan(.78), vec3(.36, .035, .03), select(pick.lessThan(.87), vec3(.03, .07, .30),
    select(pick.lessThan(.93), vec3(.04, .20, .09), vec3(.42, .08, .26)))))));
function wallTags(c0: N, f: N, dx: N, dy: N, footprint: N, more = 0) {
  const c = c0.toVar();
  If(f.y.lessThan(2.5).and(footprint.lessThan(.12)), () => {
    const seed = fSeed(f).mul(97), near = fade(footprint, .14);
    const hood = vnoise(positionWorld.xz.mul(.0045).add(17.3)), luck = hash12(vec2(seed, 3.1));
    // (`more`: a shop's roller shutter, which collects them faster than the wall beside it.)
    const rate = clamp(hood.sub(.3).mul(2.4), 0, 1).mul(mix(smoothstep(.2, .75, luck), float(1), more)).add(smoothstep(.93, 1, luck).mul(.25)).mul(1 + more).add(more * .12);
    const cellOf = (width: number, salt: number) => {
      const along = f.x.div(width).add(hash12(vec2(seed, salt)).mul(7)), id = floor(along);
      const r = hash12(vec2(id, seed.add(salt)));
      return { x: fract(along).mul(width), r, pick: (n: number): N => fract(r.mul(n)) };
    };
    const placed = (cell: ReturnType<typeof cellOf>, cellWidth: number, width: N, middle: N, slant: N) => {
      const at: N = vec2(cell.x.sub(mix(width.mul(.5), float(cellWidth).sub(width.mul(.5)), cell.pick(53.7))), f.y.sub(middle));
      const q: N = vec2(at.x.add(at.y.mul(slant)).negate(), at.x.mul(slant).sub(at.y)).div(vec2(width, width.mul(.5)));
      return { q, inside: step(abs(q.x), .5).mul(step(abs(q.y), .5)) };
    };
    // Painted over: a rolled rectangle in nearly the wall's colour, its top edge uneven.
    const buff = cellOf(2.9, 5);
    const buffWidth = mix(.9, 2.3, buff.pick(17.3)), buffTop = mix(1.1, 2.1, buff.pick(29.1)).add(vnoise(vec2(f.x.mul(7), seed)).mul(.05));
    const bx = abs(buff.x.sub(1.45)).sub(buffWidth.mul(.5)).add(vnoise(vec2(f.y.mul(9), seed)).mul(.03));
    const over = float(1).sub(smoothstep(0, footprint.add(.006), max(bx, max(f.y.sub(buffTop), float(.42).sub(f.y)))))
      .mul(step(buff.r, rate.mul(.25).add(.02))).mul(near);
    const paint = mix(c, vec3(luma(c)).mul(vec3(1.02, 1, .96)), buff.pick(71.9).mul(.6)).mul(mix(.93, 1.17, buff.pick(41.3)));
    c.assign(mix(c, paint, over.mul(.9)));
    // A throw-up: bubble letters two metres wide, filled pale and outlined dark.
    const big = cellOf(4.6, 9), bigWidth = mix(1.5, 2.5, big.pick(13.1));
    const bigAt = placed(big, 4.6, bigWidth, mix(.95, 1.45, big.pick(37.9)), big.pick(91.7).sub(.5).mul(.12));
    const bigTile: N = vec2(floor(big.pick(19.3).mul(THROW_GRID[0])), floor(big.pick(113.9).mul(THROW_GRID[1])));
    const bigTiles: N = vec2(1 / (THROW_GRID[0] + 1), 1 / (3 * THROW_GRID[1])), bigScale: N = bigTiles.div(vec2(bigWidth, bigWidth.mul(.5)));
    const bigUv: N = bigTile.add(bigAt.q).add(.5).mul(bigTiles);
    const thrown: N = vec2(tagMap.sample(bigUv.add(vec2(0, 1 / 3))).grad(dx.xy.mul(bigScale), dy.xy.mul(bigScale)).r,
      tagMap.sample(bigUv.add(vec2(0, 2 / 3))).grad(dx.xy.mul(bigScale), dy.xy.mul(bigScale)).r);
    const bigOn = bigAt.inside.mul(step(big.r, rate.mul(.22))).mul(near), bigAge = mix(.6, .95, big.pick(7.7));
    const fill = select(big.pick(61.3).lessThan(.5), vec3(.62, .63, .64), select(big.pick(61.3).lessThan(.75), vec3(.80, .78, .72), spray(big.pick(23.9).mul(.4).add(.6))));
    c.assign(mix(c, fill, thrown.y.mul(bigOn).mul(bigAge)));
    c.assign(mix(c, vec3(.014, .014, .016), thrown.x.mul(bigOn).mul(bigAge)));
    // Tags, in two overlapping rows of cells so that they crowd and cross where there are many.
    for (const [cellWidth, salt, share] of [[1.7, 1, 1], [2.3, 2, .55]] as const) {
      const tag = cellOf(cellWidth, salt), width = mix(.55, 1.5, tag.pick(13.1).mul(tag.pick(13.1).mul(.5).add(.5)));
      const at = placed(tag, cellWidth, width, mix(.95, 1.8, tag.pick(37.9)), tag.pick(91.7).sub(.5).mul(.34));
      const tile: N = vec2(floor(tag.pick(19.3).mul(TAG_GRID[0])), floor(tag.pick(113.9).mul(TAG_GRID[1])));
      const tiles: N = vec2(1 / TAG_GRID[0], 1 / (3 * TAG_GRID[1])), scale: N = tiles.div(vec2(width, width.mul(.5)));
      const ink = tagMap.sample(tile.add(at.q).add(.5).mul(tiles)).grad(dx.xy.mul(scale), dy.xy.mul(scale)).r;
      const on = at.inside.mul(step(tag.r, rate.mul(share))).mul(near);
      c.assign(mix(c, spray(tag.pick(23.9)), ink.mul(on).mul(mix(.45, .96, tag.pick(7.7)))));
    }
  });
  return c;
}

// The picture for a bay and storey, from the atlas's layer, with the wall's plaster
// colour; the module in the middle of the bay, its plaster edge drawn on across the piers.
const streetPick = (seed: N, column: N, salt: number) => {
  const n = mod(seed.mul(97).add(column.mul(53)).add(salt * 181), 997);
  return mod(n.mul(n.add(71)).add(241), 997).div(997);
};
// Under a window sill: the dirt that rain washes off its two ends runs down the wall
// (`marks`, the blue of the facade masks, openings.py). Two columns of windows in three
// or so have such runs, more on a house in a grimy part of town; they waver and break up on
// the way down.
function sillRuns(c: N, f: N, marks: N, bay: N, footprint: N) {
  const seed = mod(floor(fract(f.w).mul(32768)), 997);
  const column = hash12(vec2(floor(f.x.div(bay)).add(seed), seed.mul(.37).add(5)));
  const amount = smoothstep(.15, .6, column.add(vnoise(positionWorld.xz.mul(.0045).add(17.3)).sub(.5).mul(.6)))
    .mul(vnoise(vec2(f.x.mul(.9), f.y.mul(.45)).add(seed)).mul(.6).add(.6));
  const run = smoothstep(.12, .6, marks.mul(vnoise(vec2(f.x.mul(26), f.y.mul(1.6)).add(seed)).mul(.8).add(.6)));
  return mix(c, c.mul(vec3(.46, .43, .40)), run.mul(amount).mul(.8).mul(fade(footprint, .3)));
}
function facadeModules(wall: N, f: N, bays: N, fdx: N, fdy: N, explicit?: N) {
  const style = floor(f.w).toInt(), seed = fSeed(f).mul(97), st = fStorey(f);
  const look = fLook(f).toVar();
  // (toVar: declared here, before the branches below. Left to TSL, `q` was worked out inside the
  // upper floors' branch only, and a ground floor read it unset: every pixel of it took the module's
  // top left corner, plain plaster, so ground floors and whole low buildings had no doors or windows.)
  const q = vec2(f.x.div(f.z).mul(bays), select(f.y.lessThan(st.x), clamp(f.y.div(st.x), 0, 0.999), f.y.sub(st.x).div(st.y))).toVar();
  const cell = floor(q).toVar(), uv = fract(q);
  const bay: N = f.z.div(bays);
  const layer = int(0).toVar();

  const chooseStreet = () => {
    const seed = mod(floor(fract(f.w).mul(32768)), 997);
    If(f.y.lessThan(st.x), () => {
      const run = min(bays, 8), door = floor(streetPick(seed, float(0), 1).mul(run));
      const residential = style.lessThan(2).and(fComposition(f).greaterThanEqual(5));
      If(mod(cell.x, run).equal(door), () => {
        const portal = F_DOOR.element(look.mul(3).add(floor(streetPick(seed, floor(cell.x.div(run)), 2).mul(3)).toInt()));
        layer.assign(select(residential, F_DOOR.element(look.mul(3)), select(portal.equal(19), int(18), portal)));
      }).ElseIf(residential, () => {
        const plain = mod(cell.x, run).equal(mod(door.add(1), run));
        layer.assign(elevation.element(look.mul(10).add(select(plain, int(9), int(8)))));
      }).Else(() => { layer.assign(F_WALL.element(look.mul(4).add(floor(streetPick(seed, floor(cell.x.div(3)), 3).mul(4)).toInt()))); });
    }).Else(() => {
      If(look.equal(13), () => {
        const end = cell.x.equal(0).or(cell.x.equal(bays.sub(1)));
        layer.assign(select(bays.greaterThanEqual(4).and(end), int(113), int(77)));
      }).ElseIf(look.equal(4), () => {
        layer.assign(F_UP.element(look.mul(6).add(floor(streetPick(seed, cell.y.add(1), 4).mul(6)).toInt())));
      }).Else(() => {
        const composition = fComposition(f);
        const edge = min(cell.x, bays.sub(1).sub(cell.x)), rhythm = mod(composition, 3);
        const accent = bays.greaterThanEqual(3).and(select(rhythm.equal(0), edge.equal(0),
          select(rhythm.equal(1), edge.equal(floor(bays.sub(1).div(2))), mod(edge, 2).equal(1))));
        const role = select(cell.y.equal(0).or(look.equal(8)), select(accent, int(1), int(0)), select(cell.y.equal(1), int(2), int(3)));
        layer.assign(elevation.element(look.mul(10).add(mod(composition, 2).toInt().mul(4)).add(role)));
      });
    });
  };
  const choosePanel = () => {
    const renovated = look.equal(10), ground = f.y.lessThan(st.x);
    const offset = select(renovated, int(24), int(0)).add(select(fract(f.w).greaterThanEqual(.5), int(12), int(0))).add(select(ground, int(0), int(6)));
    const end = select(renovated, select(ground, int(127), int(120)), select(ground, int(33), int(27)));
    const part = panelLayers.element(offset.add(mod(cell.x, 6).toInt()));
    layer.assign(select(bays.lessThan(3), end, part));
    If(layer.equal(122).or(layer.equal(123)), () => {
      const seed = mod(floor(fract(f.w).mul(32768)), 997);
      If(streetPick(seed, cell.x.add(cell.y.add(1).mul(23)), 11).lessThan(.38), () => { layer.assign(int(125)); });
    });
  };
  if (explicit) If(explicit.greaterThanEqual(0), () => { layer.assign(explicit.toInt()); }).ElseIf(style.equal(3), choosePanel).Else(chooseStreet);
  else If(style.equal(3), choosePanel).ElseIf(uStreetFacade.greaterThan(.5).or(look.equal(13)), chooseStreet).Else(() => {
  If(f.y.lessThan(st.x), () => {
    const r = fHash(seed, cell.x);
    If(r.lessThan(0.18), () => { layer.assign(F_DOOR.element(look.mul(3).add(r.div(0.18).mul(3).toInt()))); })
      .Else(() => { layer.assign(F_WALL.element(look.mul(4).add(fHash(cell.x, seed).mul(4).toInt()))); });
  }).Else(() => {
    // Panel blocks by the column, the rest by the floor (FACADE_GLSL).
    const byColumn = look.equal(3).or(look.equal(10));
    layer.assign(F_UP.element(look.mul(6).add(fHash(seed, select(byColumn, cell.x.add(50), cell.y.add(7))).mul(6).toInt())));
  });
  });
  const mw = min(bay, select(uStreetFacade.greaterThan(.5).or(look.equal(13)), streetWidth.element(layer), F_MOD.element(look)));
  const edge = select(style.equal(3), float(.001), float(.016));
  const u: N = clamp(uv.x.sub(.5).mul(bay).div(mw).add(.5), edge, edge.oneMinus());
  const k = vec2(float(1).div(mw), float(1).div(select(uStreetFacade.greaterThan(.5).and(f.y.lessThan(st.x)), st.x, st.y)));
  const tm = atlas.sample(vec2(u, float(1).sub(uv.y))).depth(layer).grad(fdx.xy.mul(k), fdy.xy.mul(k));
  const t = tm.rgb;
  const plaster = mix(wall, mix(wall, vec3(0.85, 0.79, 0.67), 0.6), tm.a.mul(fTwoTone(f)));
  const hi = max(t.r, max(t.g, t.b)), sat = hi.sub(min(t.r, min(t.g, t.b))).div(max(hi, 1e-3));
  const result = mix(t, t.mul(plaster).div(0.55), float(1).sub(smoothstep(0.08, 0.2, sat))).toVar();
  If(style.equal(3), () => {
    const coat = mix(vec3(luma(wall)), vec3(.66,.65,.60), .55).toVar();
    If(look.equal(10).and(layer.greaterThanEqual(120)).and(layer.lessThanEqual(124)).and(layer.notEqual(122)).and(layer.notEqual(123)), () => {
      const tone = mod(fComposition(f), 4);
      const accent = select(tone.lessThan(1), vec3(.49,.17,.11), select(tone.lessThan(2), vec3(.69,.40,.11),
        select(tone.lessThan(3), vec3(.25,.43,.37), vec3(.23,.38,.53))));
      coat.assign(mix(wall, accent, .80));
    });
    result.assign(mix(t, t.mul(coat).div(.55), tm.a));
  });
  // (From the street, on the floors that are pictures only; where the windows are built,
  // streetWallColor draws the runs across the piers too.)
  if (explicit) If(explicit.lessThan(0).and(uDirt.greaterThan(.5)).and(f.y.greaterThanEqual(st.x)), () => {
    const marks = facadeMask(layer.toFloat(), uv.x.sub(.5).mul(bay).div(mw).add(.5), uv.y.oneMinus()).b;
    result.assign(sillRuns(result, f, marks, bay, length(abs(fdx.xy).add(abs(fdy.xy)))));
  });
  return result;
}

const buildingColor = Fn(() => {
  const w = positionWorld.toVar();
  If(w.y.greaterThan(uCut.y).and(distance(w.xz, uCut.xz).lessThan(uCut.w)), () => { Discard(); });
  const bn = normalWorld.normalize().toVar();
  const f: N = facadeAttr().toVar();
  // Derivatives are taken here, outside the branches below (WGSL wants that).
  const fdx: N = dFdx(f).toVar(), fdy: N = dFdy(f).toVar();
  const bwp = vec2(w.x, w.z.negate()).toVar();
  const wpWidth = length(abs(dFdx(bwp)).add(abs(dFdy(bwp)))).toVar();
  const fWidth = length(abs(fdx.xy).add(abs(fdy.xy))).toVar();
  const c = vec3(materialColor).mul(vertexColor().rgb).toVar();
  const base = c.toVar();
  // Flat roofs by their material (tileWorker.ts: the facade attribute's w on roofs;
  // 5-9 flat ones, 0 not known), unless it says it's a shallow roof of tiles or metal.
  const roofWin = abs(f.w.sub(10)).lessThan(0.5).and(bn.y.greaterThan(0.15));
  If(roofWin, () => { c.assign(roofWindow(f)); }).ElseIf(bn.y.greaterThan(0.97).and(f.w.lessThan(0.5).or(f.w.greaterThan(4.5))), () => {
    If(uRoofDetail.greaterThan(0.5), () => {
      const m = floor(f.w.add(0.001)).toVar();
      const seed = colourSeed(base);
      const q = roofAxes(bwp, f.w);
      const r = vec3(0).toVar();
      If(m.greaterThan(4.5).and(m.lessThan(5.5)), () => {
        const as = darkRoofAs(base);
        m.assign(select(as.greaterThan(1.5), float(10), select(as.greaterThan(0.5), float(8), m)));
      });
      // Membrane and gravel measured off the photos come out nearly white; real ones reflect less.
      If(m.greaterThan(5.5).and(m.lessThan(7.5)), () => { base.mulAssign(min(float(1), float(0.17).div(max(luma(base), 0.01)))); });
      // Photos make sheets and gravel more coloured than they are.
      If(m.lessThan(7.5), () => { base.assign(mix(vec3(luma(base)), base, 0.75)); });
      If(m.greaterThan(11.5).and(m.lessThan(12.5)), () => { r.assign(fanTop(base, f, wpWidth)); })
        .ElseIf(m.greaterThan(9.5), () => { r.assign(glassRoof(base, bwp, q, wpWidth)); })
        .ElseIf(m.greaterThan(8.5), () => { r.assign(pavingRoof(base, bwp, wpWidth)); })
        .ElseIf(m.greaterThan(7.5), () => { r.assign(plantedRoof(base, bwp, wpWidth)); })
        .ElseIf(m.greaterThan(5.5).and(m.lessThan(6.5)), () => { r.assign(membraneRoof(base, bwp, q, wpWidth, seed)); })
        .ElseIf(m.greaterThan(4.5).and(m.lessThan(5.5)), () => { r.assign(bitumenRoof(base, bwp, q, wpWidth, seed)); })
        .Else(() => { r.assign(flatRoof(base, bwp, q, wpWidth, seed)); });
      c.assign(roofLines(roofWeather(r, base, bwp, bn, wpWidth), f, bn, wpWidth));
    });
  }).ElseIf(bn.y.greaterThan(0.15), () => {
    If(uRoofDetail.greaterThan(0.5), () => {
      // The roof's material (tileWorker.ts: the facade attribute's w on roofs).
      const m = f.w;
      If(m.greaterThan(12.5).and(m.lessThan(13.5)), () => { c.assign(solarPanel(f, wpWidth)); })
        .ElseIf(m.greaterThan(2.5).and(m.lessThan(4.5)), () => { c.assign(roofWeather(sheetRoof(base, bwp, bn, wpWidth, step(3.5, m)), base, bwp, bn, wpWidth)); })
        .ElseIf(m.greaterThan(0.5).and(m.lessThan(1.5)), () => { c.assign(roofWeather(beaverTiles(base, bwp, bn, wpWidth), base, bwp, bn, wpWidth, uRoofClutter)); })
        .ElseIf(m.greaterThan(1.5).and(m.lessThan(2.5)), () => { c.assign(roofWeather(roofTiles(base, bwp, bn, wpWidth, float(1)), base, bwp, bn, wpWidth)); })
        .Else(() => {
          // Not known: slate where grey, else clay tiles.
          const grey = max(base.r, max(base.g, base.b)).sub(min(base.r, min(base.g, base.b))).lessThan(0.08);
          If(grey, () => { c.assign(roofWeather(roofTiles(base, bwp, bn, wpWidth, float(1)), base, bwp, bn, wpWidth)); })
            .Else(() => { c.assign(roofWeather(beaverTiles(base, bwp, bn, wpWidth), base, bwp, bn, wpWidth)); });
        });
      If(bn.y.lessThan(0.5), () => { If(f.z.greaterThan(0.1), () => { c.assign(mansardWindows(c, f)); }); })
        .ElseIf(m.lessThan(12.5), () => { c.assign(roofLines(c, f, bn, wpWidth)); });
    });
  }).Else(() => {
    const bays = fBays(f).toVar();
    If(bays.lessThan(0.5), () => {
      // A party wall: bare plaster, as bright as the modules' plaster (drawn about .45 grey).
      c.assign(bareWall(c, f, fWidth, fdx, fdy));
    }).ElseIf(uFacadeOn.greaterThan(0.5).and(f.z.greaterThan(0.1)), () => { c.assign(facadeModules(c, f, bays, fdx, fdy)); })
      .Else(() => { c.assign(facadeWalls(c, f.xy, f.z.div(bays), fWidth)); });
    If(uDirt.greaterThan(0.5), () => { c.assign(grime(c, f, fWidth)); });
  });
  // Rain darkens the walls and the roofs; snow lies on the roofs, less on steep ones.
  c.mulAssign(mix(1, select(bn.y.greaterThan(0.15), 0.72, 0.84), uWet));
  If(uSnow.greaterThan(0.01).and(bn.y.greaterThan(0.15)), () => {
    const cover = smoothstep(0, 0.25, uSnow.mul(smoothstep(0.25, 0.7, bn.y)).mul(1.2).sub(fbm2(bwp.mul(0.4)).mul(0.45)));
    c.assign(mix(c, vec3(0.8, 0.82, 0.86).mul(vnoise(bwp.mul(3)).mul(0.07).add(0.93)), cover));
  });
  return vec4(c, 1);
});

// A lit room behind a window, without any geometry: the pixel's ray is followed from the
// glass into a box as wide as the bay, as high as the storey and ROOM_DEPTH deep, and what
// it meets first is what shows: the ceiling with the lamp's glow on it, the walls, the back
// wall with a darker dado, or the floor. Looking along a street the rooms slide behind their
// windows; from above one sees down onto their floors by the sill. Some windows have a
// blind half down (`pick`, the window's own number). Returns how bright, round 1.
// `at`: where in the bay and storey (0-1); `size`: theirs in metres; `along`: the wall's
// direction in the world; `ray`: from the eye; `n`: the wall's normal.
const ROOM_DEPTH = 4.2;
const room = (at: N, size: N, along: N, ray: N, n: N, pick: N): N => {
  const d: N = vec3(dot(ray, along), ray.y, max(dot(ray, n).negate(), 0.02)).toVar();
  const p: N = at.mul(size);
  // (Distances to the side walls and to the floor or ceiling, divided by how fast the ray
  // goes that way, never by a sign-flipped stand-in: when the ray ran almost along a wall,
  // 1e-4 in place of a tiny negative turned the distance hugely negative, the room's far
  // end came out dozens of times brighter, and the bloom made that one window a lamp
  // flashing on and off as the view moved.)
  const tx: N = select(d.x.greaterThan(0), size.x.sub(p.x), p.x).div(max(abs(d.x), 1e-4));
  const ty: N = select(d.y.greaterThan(0), size.y.sub(p.y), p.y).div(max(abs(d.y), 1e-4));
  const tz: N = float(ROOM_DEPTH).div(d.z);
  const t: N = clamp(min(min(tx, ty), tz), 0, tz).toVar();
  const hit: N = vec3(p, 0).add(d.mul(t)).toVar();
  const deep: N = hit.z.div(ROOM_DEPTH);
  // The back wall (with a darker dado and a door or a picture on it, by the window's number),
  // a side wall, or the floor or ceiling, by which was met first; each in its own colour.
  const across: N = hit.x.div(size.x), up: N = hit.y.div(size.y);
  const thing: N = step(abs(across.sub(mix(0.25, 0.75, fract(pick.mul(5.7))))), 0.11).mul(step(up, mix(0.55, 0.78, fract(pick.mul(3.1))))).mul(step(mix(0.02, 0.4, step(0.5, fract(pick.mul(9.3)))), up));
  const back: N = vec3(0.8, 0.74, 0.62).mul(mix(0.6, 1, smoothstep(0.3, 0.34, up))).mul(mix(1, 0.45, thing));
  const side: N = vec3(0.6, 0.55, 0.46);
  const glow: N = float(1.5).sub(length(vec2(hit.x.sub(size.x.mul(0.5)), hit.z.sub(ROOM_DEPTH * 0.45))).mul(0.4)).max(0.7);
  const flat: N = select(d.y.greaterThan(0), vec3(0.95, 0.93, 0.88).mul(glow), vec3(0.36, 0.25, 0.16));
  const surface: N = select(tz.lessThanEqual(t.add(1e-3)), back, select(tx.lessThanEqual(t.add(1e-3)), side, flat));
  const lit: N = surface.mul(mix(1.1, 0.6, deep));
  // A blind half down: the upper part of the window a plain bright sheet.
  const blind: N = step(pick, 0.28).mul(step(mix(0.45, 0.75, fract(pick.mul(17.3))), at.y));
  return mix(lit, vec3(0.85, 0.8, 0.7), blind);
};

// Lit windows at night: dark glass above the ground floor, in a share of the windows by
// the time; shop windows at street level the same.
const windowGlow = Fn(() => {
  const g = vec3(0).toVar();
  const bn = normalWorld.normalize().toVar(), f = facadeAttr().toVar();
  const bays = fBays(f).toVar();
  // Which way along the wall its `x` grows, in the world, and the ray from the eye, for the
  // rooms behind lit windows. (Derivatives must be taken outside branches that differ from
  // pixel to pixel; a branch on a uniform is allowed, so by day none of this is worked out.)
  const along: N = vec3(1, 0, 0).toVar(), eye: N = vec3(0, -1, 0).toVar();
  If(uWindows.greaterThan(0.005), () => {
    const wall0: N = vec3(bn.z, 0, bn.x.negate());
    const dwx: N = dFdx(positionWorld), dwy: N = dFdy(positionWorld), dfx: N = dFdx(f.x), dfy: N = dFdy(f.x);
    const turned: N = (dot(wall0, dwx) as N).mul(dfx).add((dot(wall0, dwy) as N).mul(dfy));
    along.assign(wall0.mul(select(turned.lessThan(0), float(-1), float(1))));
    eye.assign(normalize(positionWorld.sub(cameraPosition)));
  });
  If(uWindows.greaterThan(0.005).and(bn.y.lessThan(0.15)).and(f.z.greaterThan(0.1)).and(bays.greaterThan(0.5)), () => {
    const st = fStorey(f);
    const cell = vec2(floor(f.x.div(f.z).mul(bays)), floor(f.y.sub(st.x).div(st.y)));
    const lit = step(fHash(cell.x.add(fSeed(f).mul(97)), cell.y), uWindows.mul(select(f.y.lessThan(st.x), 1.6, 1)));
    const dark = float(1).sub(smoothstep(0.13, 0.22, luma(diffuseColor.rgb).div(max(luma(vertexColor().rgb), 0.02))));
    // Upper floors: only the bluish glass, not the dark shadowed mouldings and sills round it.
    const glass = select(f.y.lessThan(st.x), dark, dark.mul(smoothstep(1.03, 1.12, diffuseColor.b.div(max(diffuseColor.r, 0.01)))));
    const lamp: N = mix(vec3(1, 0.62, 0.3), vec3(1, 0.8, 0.55), fHash(cell.y, cell.x));
    // The room behind the glass, where the detail is on (ROOF_DETAIL: not on Lowest).
    const ground: N = f.y.lessThan(st.x);
    const inBay: N = vec2(fract(f.x.div(f.z).mul(bays)), select(ground, clamp(f.y.div(st.x), 0, 1), fract(f.y.sub(st.x).div(st.y))));
    const seen: N = select(uRoofDetail.greaterThan(0.5), room(inBay, vec2(f.z.div(bays), select(ground, st.x, st.y)), along, eye, bn, fHash(cell.x.add(3.7), cell.y.add(fSeed(f).mul(31)))).mul(0.78), vec3(1));
    g.assign(lamp.mul(lit).mul(glass).mul(0.55).mul(seen));
  }).ElseIf(uWindows.greaterThan(0.005).and(abs(f.w.sub(10)).lessThan(0.5)).and(bn.y.greaterThan(0.15)), () => {
    // Roof windows (roofGlass).
    const w = positionWorld;
    const lit = step(fHash(floor(w.x.mul(0.7)), floor(w.z.mul(0.7))), uWindows.mul(0.6));
    g.assign(mix(vec3(1, 0.62, 0.3), vec3(1, 0.8, 0.55), fHash(floor(w.z), float(3))).mul(lit).mul(roofGlass(f)).mul(0.45));
  }).ElseIf(uWindows.greaterThan(0.005).and(bn.y.greaterThan(0.15)).and(bn.y.lessThan(0.5)).and(f.z.greaterThan(0.1)), () => {
    // A mansard's windows (mansardGlass).
    const cell = floor(f.x.div(f.z).mul(max(1, floor(f.z.div(3.2).add(0.5)))));
    // (The face's length rounded first, as in shading.ts, so windows don't switch on and off
    // as the camera moves.)
    const lit = step(fHash(cell.add(floor(f.z.mul(8).add(0.5)).mul(0.04625)), float(7)), uWindows);
    g.assign(mix(vec3(1, 0.62, 0.3), vec3(1, 0.8, 0.55), fHash(float(7), cell)).mul(lit).mul(mansardGlass(f, 0)).mul(0.55));
  });
  // Glints: a roof window's glass and a metal roof's pans flash the sun at you where they
  // happen to lean half-way between it and your eye, so as the view moves over the roofs
  // now one flashes, now another. (Not where a taller house shades them: the map of the
  // sun's shadows isn't asked here, and such roofs are few.)
  If(bn.y.greaterThan(0.15), () => {
    const m: N = f.w, glass: N = abs(m.sub(10)).lessThan(0.5), metal: N = m.greaterThan(2.5).and(m.lessThan(4.5));
    If(glass.or(metal), () => {
      const toEye: N = normalize(cameraPosition.sub(positionWorld));
      // (A metal roof isn't flat: each of its sheets leans a little its own way. The sheets are
      // sheetRoof's: pans 0.6 m wide between the standing seams, 2.4 m long down the slope, so
      // a glint is a long strip running with the seams, never a square across them.)
      const down: N = normalize(vec2(bn.x, bn.z.negate()).add(vec2(0, 0.0001))), wp: N = vec2(positionWorld.x, positionWorld.z.negate());
      const strip: N = floor(dot(wp, vec2(down.y.negate(), down.x)).div(0.6)), sheet: N = floor(dot(wp, down).div(2.4));
      const pan: N = fHash(strip, sheet.mul(0.37).add(strip.mul(1.7))).sub(0.5), turn: N = fHash(sheet, strip.add(5.3)).sub(0.5);
      const lean: N = normalize(bn.add(vec3(pan, 0, turn).mul(select(glass, 0.02, 0.09))));
      const flash: N = pow(max(dot(reflect(uSunDir.negate(), lean), toEye), 0), select(glass, 220, 70));
      g.addAssign(uSunLight.mul(flash).mul(select(glass, roofGlass(f).mul(1.6), float(0.22))));
    });
  });
  // The sky in the window panes, seen from the street: more of it the flatter you look along
  // the wall, each window a slightly different patch of it (no two panes are quite in one
  // plane), less where the street is narrow and the houses opposite fill the glass. From
  // above a pane mirrors the street below, which is dark: nothing is added.
  If(bn.y.lessThan(0.15).and(f.z.greaterThan(0.1)).and(bays.greaterThan(0.5)), () => {
    const st = fStorey(f);
    const cell = vec2(floor(f.x.div(f.z).mul(bays)), floor(f.y.sub(st.x).div(st.y)));
    const dark = float(1).sub(smoothstep(0.13, 0.22, luma(diffuseColor.rgb).div(max(luma(vertexColor().rgb), 0.02))));
    const glass = select(f.y.lessThan(st.x), dark, dark.mul(smoothstep(1.03, 1.12, diffuseColor.b.div(max(diffuseColor.r, 0.01)))));
    const view: N = normalize(cameraPosition.sub(positionWorld)), facing: N = max(dot(view, bn), 0);
    const up: N = reflect(view.negate(), bn).y.add(fHash(cell.x.add(fSeed(f).mul(53)), cell.y).sub(0.5).mul(0.22));
    const fresnel: N = pow(float(1).sub(facing), 4).mul(0.85).add(0.045);
    const sky: N = mix(uHorizon, uZenith, smoothstep(0, 1.2, up));
    g.addAssign(sky.mul(fresnel).mul(smoothstep(-0.04, 0.2, up)).mul(glass).mul(mix(0.3, 1, attribute('sky', 'float'))));
  });
  return g;
});

// These nodes describe the layout, not a tile. Material colour and the sky vertex
// attribute are resolved for each mesh when the shared graph is built.
const buildingGraph = {
  color: buildingColor(),
  glow: windowGlow(),
  ambient: skyAmbient(attribute('sky', 'float')),
};
const cutMask = positionWorld.y.greaterThan(uCut.y).and(distance(positionWorld.xz, uCut.xz).lessThan(uCut.w)).not();

// The plaster's grain in the light on walls without windows (High and Ultra), as on the
// street facades (streetWallNormal).
const bareWallNormal = Fn(() => {
  const n: N = normalWorldGeometry.toVar(), f: N = facadeAttr();
  const out: N = n.toVar();
  const fdx: N = dFdx(f.xy), fdy: N = dFdy(f.xy);
  If(uCloseRelief.greaterThan(.5).and(abs(n.y).lessThan(.15)).and(fBays(f).lessThan(.5)), () => {
    const slope = plasterMap.sample(f.xy.mul(.5)).grad(fdx.mul(.5), fdy.mul(.5)).gb.sub(.5).mul(.2);
    const tangent = vec3(n.z, 0, n.x.negate());
    out.assign(normalize(n.add(tangent.mul(slope.x)).add(tangent.cross(n).mul(slope.y))));
  });
  return transformNormalToView(out);
})();
addPort(/^buildings-procedural$/, (node) => {
  node.vertexColors = false; // the colour node multiplies the vertex colour in itself
  node.normalNode = bareWallNormal;
  node.colorNode = buildingGraph.color;
  node.emissiveNode = buildingGraph.glow;
  // Lower walls that look onto a narrow street or a courtyard get less of the sky's light, never less sun or lamplight.
  node.aoNode = buildingGraph.ambient;
  lampLit(node, positionWorld, true);
});

addPort(/^street-ironwork$/, node => lampLit(node));
// The Christmas trees and market stalls (christmasTree.ts): lit by the street lamps, and
// after dark by their own bulbs, which add some of whatever colour is there, warmed.
const uFestiveGlow = follow(FESTIVE_GLOW);
// Snow lies on what faces up: the stalls' roofs and counters, and in patches the upper
// sides of the boughs (never a whole bough: its card would show as a white cut-out).
const festiveColor = (boughs: boolean) => Fn(() => {
  const c = vec4(materialColor as N).toVar();
  c.rgb.mulAssign(vertexColor().rgb);
  if (!boughs) {
    // Sawn boards: fine streaks of grain along the upright and broader bands of lighter and
    // darker wood, on whatever is painted a wood colour or the roofs' red (more red than blue).
    const across: N = positionWorld.x.mul(47).add(positionWorld.z.mul(61));
    const grain: N = vnoise(vec2(across, positionWorld.y.mul(2.2))).mul(0.55).add(vnoise(vec2(across.mul(0.23), positionWorld.y.mul(0.6)).add(7.7)).mul(0.45));
    c.rgb.mulAssign(mix(float(1), grain.mul(0.36).add(0.82), smoothstep(0.04, 0.14, c.r.sub(c.b))));
  }
  If(uSnow.greaterThan(0.01), () => {
    const cover: N = smoothstep(boughs ? 0.5 : 0.3, boughs ? 0.9 : 0.8, normalWorldGeometry.y).mul(smoothstep(0.2, 0.8, uSnow)).toVar();
    if (boughs) cover.mulAssign(smoothstep(0.4, 0.62, vnoise(positionWorld.xz.mul(1.7).add(positionWorld.y.mul(0.9)))).mul(0.6));
    else cover.mulAssign(0.8);
    c.rgb.assign(mix(c.rgb, vec3(0.78, 0.8, 0.84), cover));
  });
  return c;
})();
const festiveBoughs = festiveColor(true), festiveBoards = festiveColor(false);
// The stalls' textured timber, shingles and goods (christmasMarket.ts): the map's colour
// times the stain, and snow on what faces up.
const stallColor = Fn(() => {
  const c = vec4(materialColor as N).toVar();
  c.rgb.mulAssign(vertexColor().rgb);
  If(uSnow.greaterThan(0.01), () => {
    const cover: N = smoothstep(0.3, 0.8, normalWorldGeometry.y).mul(smoothstep(0.2, 0.8, uSnow)).mul(0.85);
    c.rgb.assign(mix(c.rgb, vec3(0.78, 0.8, 0.84), cover));
  });
  return c;
})();
addPort(/^christmas-tree$/, (node, legacy) => {
  node.vertexColors = false; // the colour node multiplies the vertex colour in itself
  node.colorNode = (legacy as THREE.MeshLambertMaterial).map ? festiveBoughs : festiveBoards;
  node.emissiveNode = diffuseColor.rgb.mul(vec3(1, .75, .45)).mul(uFestiveGlow);
  lampLit(node);
});
addPort(/^market-(stall|goods)$/, (node, legacy) => {
  node.vertexColors = false;
  node.colorNode = stallColor;
  const boost = legacy.customProgramCacheKey() === 'market-goods' ? GOODS_GLOW : 1;
  node.emissiveNode = diffuseColor.rgb.mul(vec3(1, .75, .45)).mul(uFestiveGlow).mul(boost);
  lampLit(node);
});

const passageMap = texture(passageAtlas.value).onRenderUpdate(() => { passageMap.value = passageAtlas.value; });
addPort(/^passage-lining$/, node => {
  node.vertexColors = false;
  const tile = attribute('finish', 'float'), st = uv();
  const at = clamp(fract(st), .003, .997).add(vec2(mod(tile, 2), float(1).sub(floor(tile.mul(.5))))).mul(.5);
  const surface = passageMap.sample(at).grad(dFdx(st).mul(.5), dFdy(st).mul(.5)).rgb;
  const slot = tile.sub(5);
  const stock = shopStock(slot, st);
  node.colorNode = vec4(vertexColor().rgb.mul(select(tile.lessThan(3.5), surface, select(tile.greaterThan(4.5), stock, vec3(1)))), 1);
});

// These are actual return faces and recessed panels. Keep their original wall
// coordinates for the atlas, and their own normals for sunlight and reflections.
function plasterScan() {
  const uv = facadeAttr().xy.add(vec2(.71, .83).mul(attribute('detail', 'vec4').w));
  return texture(facadeFinishes.plaster!, uv.mul(.5));
}
function facadeMask(layer: N, u: N, v: N) {
  const uv = vec2(mod(layer, 6).add(clamp(u, .016, .984)), floor(layer.div(6)).add(clamp(v, .009, .991))).div(vec2(6, 24));
  return texture(facadeFinishes.masks!, uv);
}
const uShopReady = follow(shopReady);
const shopStandIn = new THREE.DataTexture(new Uint8Array([64, 52, 41, 255]), 1, 1);
shopStandIn.colorSpace = THREE.SRGBColorSpace;
shopStandIn.magFilter = THREE.LinearFilter; shopStandIn.minFilter = THREE.LinearMipmapLinearFilter;
shopStandIn.generateMipmaps = true; shopStandIn.needsUpdate = true;
const shopAtlas = texture(shopStandIn).onRenderUpdate(() => { shopAtlas.value = facadeFinishes.shops ?? shopStandIn; });
function shopStock(slot: N, st: N, lod?: N) {
  const tile = vec2(mod(slot, 2), float(SHOP_ROWS - 1).sub(floor(slot.mul(.5))));
  const section = vec2(float(1).sub(abs(mod(st.x, 2).sub(1))), st.y);
  const uv = tile.add(clamp(section, .012, .988)).div(vec2(2, SHOP_ROWS));
  const shelf = shopAtlas.sample(uv);
  return (lod ? shelf.level(lod) : shelf).rgb;
}

// A shallow display bay behind the real mullions. Trace to the first surface
// inside it. All panes in a bay look into the same room as the player walks by.
// After dark a shop that has closed (shopInterior's pick 10 below .33) has its roller
// shutter down three times in four: ribbed grey steel over the window. 1 where it is down.
// Whether a shop is open after dark: a mapped shop till the hour it closes (its sign's
// slot in shopSigns.ts's atlas, on its display glass too), any other two in three.
function shopOpen(f: N): N {
  const column = floor(f.x.div(f.z.div(fBays(f)).mul(2))), seed = floor(fract(f.w).mul(32768));
  const slot = signSlot(attribute('detail', 'vec4').w);
  const hour = select(uShopLights.z.lessThan(6), uShopLights.z.add(24), uShopLights.z);
  return select(slot.greaterThan(.5), step(hour, closesAt(slot)), step(.33, streetPick(seed, column, 10)));
}
function shopShutter(f: N): N {
  const column = floor(f.x.div(f.z.div(fBays(f)).mul(2))), seed = floor(fract(f.w).mul(32768));
  return smoothstep(.01, .09, uWindows).mul(float(1).sub(shopOpen(f))).mul(step(streetPick(seed, column, 24), .75));
}
// Film, paper and posters on a shop window. Where on the window the pixel is, in metres from
// its bay's middle (as seen from the street, x to the right) and up from the pavement, and
// their change across the pixel, taken where every pixel runs (WGSL).
function filmPlace(f: N) {
  const bay: N = f.z.div(fBays(f));
  const across: N = float(.5).sub(fract(f.x.div(bay))).mul(bay);
  const at: N = vec2(across, f.y).toVar();
  return { at, bay, index: floor(f.x.div(bay)), dx: dFdx(at).toVar(), dy: dFdy(at).toVar() };
}
// A box from `a` to `b` (metres), softened by the pixel's size.
const box = (at: N, a: N, b: N, aa: N) => smoothstep(a.x.sub(aa), a.x.add(aa), at.x).mul(smoothstep(b.x.add(aa), b.x.sub(aa), at.x))
  .mul(smoothstep(a.y.sub(aa), a.y.add(aa), at.y)).mul(smoothstep(b.y.add(aa), b.y.sub(aa), at.y));
// What covers the glass: `cover` how much (0 clear), `colour` its own colour by day, `frost`
// how much of the room's light shows through it after dark. Each window picks one of: none;
// a frosted band with the shop's own sign printed in it (or plain stripes); a frosted lower
// half; a banner (BANNERS); and, in a window no mapped shop looks out of, now and then
// brown paper with a banner to let. Many also have the card and hours stickers by the door.
function windowFilm(f: N, place: ReturnType<typeof filmPlace>) {
  const seed = floor(fract(f.w).mul(32768)), at = place.at, bay = place.bay;
  const slot = signSlot(attribute('detail', 'vec4').w);
  const aa = max(length(place.dx), length(place.dy)).max(.002);
  const pick = streetPick(seed, place.index, 31);
  const cover = float(0).toVar(), colour = vec3(0).toVar(), frost = float(0).toVar();
  // A banner or a sign, `w` metres wide (8 to 1), its middle `y` up.
  const printed = (s: N, w: N, y: N) => {
    const u = float(.5).add(at.x.div(w)), l = at.y.sub(y).div(w.div(8)).add(.5);
    const level = signLevel(place.dx.div(w), place.dy.div(w.div(8)));
    return { inside: box(vec2(u, l), vec2(0, 0), vec2(1, 1), aa.div(w)), colour: signSample(s, vec2(u, l), 0, level).rgb };
  };
  If(pick.greaterThan(.12).and(pick.lessThan(.37)), () => {
    // A frosted band, and in it the shop's own sign (else three clear lines).
    const band = box(at, vec2(bay.mul(-.5), .9), vec2(bay.mul(.5), 1.5), aa);
    cover.assign(band.mul(.93)); colour.assign(vec3(.84, .86, .88)); frost.assign(band);
    If(slot.greaterThan(.5), () => {
      const logo = printed(slot, min(bay.mul(.85), 2.2), float(1.2));
      colour.assign(mix(colour, logo.colour, logo.inside)); cover.assign(max(cover, logo.inside));
    }).Else(() => {
      const lines = step(.42, fract(at.y.sub(.95).mul(24))).mul(box(at, vec2(bay.mul(-.5), 1.08), vec2(bay.mul(.5), 1.32), aa));
      cover.mulAssign(float(1).sub(lines.mul(.7)));
    });
  }).ElseIf(pick.lessThan(.5), () => {
    // A frosted lower half, as offices and salons have.
    const lower = smoothstep(float(1.4).add(aa), float(1.4).sub(aa), at.y);
    cover.assign(lower.mul(.95)); colour.assign(vec3(.84, .86, .88)); frost.assign(lower);
  }).ElseIf(pick.lessThan(.7), () => {
    // A banner across the window, and below it sometimes a second.
    const which = floor(streetPick(seed, place.index, 32).mul(BANNERS.length - 1));
    const banner = printed(float(1).add(which), min(bay.mul(.92), 2.4), float(1.75));
    const second = printed(float(1).add(mod(which.add(1), BANNERS.length - 1)), min(bay.mul(.92), 2.4), float(1.35));
    const both = step(.5, streetPick(seed, place.index, 34)).mul(second.inside);
    cover.assign(max(banner.inside, both)); colour.assign(mix(mix(colour, second.colour, both), banner.colour, banner.inside));
  }).ElseIf(pick.lessThan(.84), () => {
    // A big printed poster in the window: the shop's sign blown up over a field of its
    // colour (or a sale banner's), from knee to head height.
    const s = select(slot.greaterThan(.5), slot, float(1).add(floor(streetPick(seed, place.index, 35).mul(BANNERS.length - 1))));
    const w = min(bay.mul(.62), 1.3);
    const poster = box(at, vec2(w.mul(-.5), .7), vec2(w.mul(.5), 1.95), aa);
    const field = signSample(s, vec2(.04 + INFO / SLOT[0] + .01, .5), 0, float(3)).rgb;
    const head = printed(s, w, float(1.7));
    cover.assign(poster); colour.assign(mix(mix(field, vec3(.96), smoothstep(1.45, 1.43, at.y).mul(smoothstep(.83, .85, at.y)).mul(.85)), head.colour, head.inside));
  }).ElseIf(pick.greaterThan(.92).and(slot.lessThan(.5)), () => {
    // Empty: brown paper over the glass, a banner to let.
    const banner = printed(float(LET_BANNER), min(bay.mul(.6), 1.4), float(1.45));
    cover.assign(.97); colour.assign(mix(vec3(.43, .33, .22), banner.colour, banner.inside));
  });
  // The trade's word in white vinyl letters across the top of the glass (as the fascia's
  // word mask has it), on about half the windows of shops the map doesn't know (whose word
  // is their room's).
  If(streetPick(seed, place.index, 36).lessThan(.5).and(slot.lessThan(.5)), () => {
    const stock = mod(floor(attribute('detail', 'vec4').w), SIGN_SLOT_STEP).sub(1);
    const word = float(STOCK_SIGNS[0]).toVar();
    STOCK_SIGNS.forEach((w, k) => { if (k) If(stock.equal(k), () => { word.assign(w); }); });
    const wide = min(bay.mul(.8), 1.9), tall = wide.div(8);
    const u = float(.5).add(at.x.div(wide)), l = at.y.sub(2.08).div(tall).add(.5);
    const v = float(SIGN_WORDS.length - 1).sub(word).add(clamp(l, 0, 1)).div(SIGN_WORDS.length);
    const k = vec2(float(1).div(wide), float(1).div(tall.mul(SIGN_WORDS.length)));
    const ink = texture(facadeFinishes.signs!, vec2(clamp(u, 0, 1), v)).grad(place.dx.mul(k), place.dy.mul(k)).r
      .mul(box(vec2(u, l), vec2(0, 0), vec2(1, 1), aa.div(wide)));
    colour.assign(mix(colour, vec3(.93), ink)); cover.assign(max(cover, ink.mul(.95)));
  });
  // Card and opening-hours stickers on the glass by the door, at eye height.
  If(streetPick(seed, place.index, 33).lessThan(.7), () => {
    const x0 = bay.mul(-.3), y0 = float(1.25);
    const visa = box(at, vec2(x0, y0), vec2(x0.add(.085), y0.add(.055)), aa);
    const card = box(at, vec2(x0.add(.1), y0), vec2(x0.add(.185), y0.add(.055)), aa);
    const ring = (cx: N, r: number) => smoothstep(r + .002, r - .002, length(at.sub(vec2(cx, y0.add(.0275)))));
    const hours = box(at, vec2(x0, y0.add(.08)), vec2(x0.add(.16), y0.add(.24)), aa);
    const lines = step(.5, fract(at.y.sub(y0).mul(55))).mul(box(at, vec2(x0.add(.015), y0.add(.1)), vec2(x0.add(.145), y0.add(.22)), aa));
    colour.assign(mix(colour, vec3(.08, .15, .45), visa));
    colour.assign(mix(colour, vec3(.92, .92, .9), card));
    colour.assign(mix(colour, vec3(.85, .1, .06), ring(x0.add(.13), .017).mul(card)));
    colour.assign(mix(colour, vec3(.95, .6, .05), ring(x0.add(.155), .017).mul(card)));
    colour.assign(mix(colour, mix(vec3(.9, .9, .88), vec3(.15), lines), hours));
    cover.assign(max(cover, max(max(visa, card), hours)));
  });
  return { cover, colour, frost };
}
function shopInterior(f: N, eye: N, normal: N) {
  // Two neighbouring bays share a room with continuous shelves behind the glass.
  const width: N = f.z.div(fBays(f)).mul(2), height = fStorey(f).x;
  const column = floor(f.x.div(width)), seed = floor(fract(f.w).mul(32768));
  const frontage = attribute('detail','vec4').w;
  // (Less the shop's sign slot over it: streetFacade.ts.)
  const design = mod(floor(frontage), SIGN_SLOT_STEP).sub(1);
  const depth = float(1.05);
  const fromLeft: N = width.mul(float(1).sub(fract(f.x.div(width))));
  const face = vec2(fromLeft, f.y);
  const ray = vec3(dot(eye, vec3(normal.z, 0, normal.x.negate())), eye.y, max(.001, dot(eye, normal).negate()));
  const tx = select(ray.x.greaterThan(0), width.sub(face.x), face.x).div(max(.001, abs(ray.x)));
  const ty = select(ray.y.greaterThan(0), height.sub(face.y), face.y).div(max(.001, abs(ray.y)));
  const tz = depth.div(ray.z), travel = max(0, min(tz, min(tx, ty)));
  const hit = vec3(face, 0).add(ray.mul(travel));
  const v = hit.y.div(height);
  const shelfX = hit.x.sub(width.mul(.25)).div(STOCK_METRES).add(.5);
  // Keep the merchandise at scale in the window. Only the toe kick and the
  // strip above the stock extend to meet the room's floor and ceiling.
  const shelfY = clamp(hit.y.sub(height.mul(.52)).div(STOCK_METRES).add(.5), v.mul(.28), v.mul(.2).add(.8));
  const lod = clamp(distance(cameraPosition, positionWorld).div(4).max(1).log2(), 0, 5);
  const stock = shopStock(design, vec2(shelfX, shelfY), lod);
  const trim = mix(vec3(.155, .115, .078), vec3(.30, .265, .213), smoothstep(.12, .16, v));
  const flat = select(ray.y.greaterThan(0), vec3(.39, .35, .28), vec3(.125, .081, .055));
  const lining = select(tx.lessThan(ty), trim, flat).mul(mix(1, .62, hit.z.div(depth)));
  const rear = step(tz, min(tx, ty).add(.0001));
  // After dark the open shops' displays stay lit, while the others close for the night.
  const open = shopOpen(f);
  const night = smoothstep(.01, .09, uWindows);
  return mix(lining, stock, rear).mul(mix(.68, mix(.07, .6, open), night));
}
const uBareBox = follow(BARE);
// A sign's lettering value (streetFacade.ts): the trade's word, and the slot of the shop's
// own sign in shopSigns.ts's atlas (0: none, lettered with the word).
const signWord = (w: N) => mod(floor(w), SIGN_SLOT_STEP);
const signSlot = (w: N) => floor(floor(w).div(SIGN_SLOT_STEP));
// Where in a sign the pixel is: `u` across it (0-1, as the word mask has it), `light` up
// it; and their change across the pixel, taken where every pixel runs (WGSL).
function signPlace(f: N, w: N) {
  const bay = f.z.div(fBays(f));
  const at: N = vec2(clamp(float(.5).sub(fract(f.x.div(bay))).mul(1.55).add(.5), .004, .996), fract(w)).toVar();
  return { at, dx: dFdx(at).toVar(), dy: dFdy(at).toVar() };
}
const signTexture = texture(signAtlas);
// The atlas's level for a sign seen this size, no finer than the slot's smallest copy;
// `blur` more levels for a glow.
const signLevel = (dx: N, dy: N, blur = 0) => {
  const gx = vec2(dx.x.mul(SLOT[0]), dx.y.mul(SLOT[1] / 2)), gy = vec2(dy.x.mul(SLOT[0]), dy.y.mul(SLOT[1] / 2));
  return clamp(max(length(gx), length(gy)).max(1e-6).log2().add(blur), 0, SIGN_LEVELS - 1);
};
// The sign in `slot` at `at`: its upper half (0) as by day, its lower half (1) what lights.
function signSample(slot: N, at: N, half: number, level: N) {
  const col = mod(slot, ATLAS / SLOT[0]), row = floor(slot.div(ATLAS / SLOT[0]));
  const x = col.mul(SLOT[0]).add(clamp(at.x, (INFO + 4) / SLOT[0], 1 - 2 / SLOT[0]).mul(SLOT[0]));
  const y = row.mul(SLOT[1]).add(half * SLOT[1] / 2).add(float(1).sub(clamp(at.y, .03, .97)).mul(SLOT[1] / 2));
  return signTexture.sample(vec2(x, y).div(ATLAS)).level(level);
}
// The hour the sign's shop closes (shopSigns.ts writes it times 5 in the slot's first
// columns, in sRGB).
function closesAt(slot: N) {
  const col = mod(slot, ATLAS / SLOT[0]), row = floor(slot.div(ATLAS / SLOT[0]));
  const r = signTexture.sample(vec2(col.mul(SLOT[0]).add(1.5), row.mul(SLOT[1]).add(SLOT[1] / 4)).div(ATLAS)).level(float(0)).r;
  const srgb = select(r.lessThan(.0031308), r.mul(12.92), pow(r, float(1 / 2.4)).mul(1.055).sub(.055));
  return srgb.mul(255 / 5);
}
const streetWallColor = Fn(() => {
  const f: N = facadeAttr().toVar(), info: N = attribute('detail', 'vec4');
  const kind = floor(info.z.add(.5)), layer = floor(info.x.add(.5));
  const dx: N = dFdx(f).toVar(), dy: N = dFdy(f).toVar();
  const lettered = signPlace(f, info.w), filmed = filmPlace(f);
  const footprint = length(abs(dx.xy).add(abs(dy.xy)));
  const base: N = vec3(materialColor).mul(vertexColor().rgb);
  const wall: N = facadeModules(base, f, fBays(f), dx, dy, layer).toVar();
  const stone = base.mul(.79).toVar();
  // The pictures cover the opening and its surround. Let the scan continue
  // across the masonry piers at its real two-metre scale instead of pulling
  // a single column of the facade picture across a metre of plaster.
  const bays = fBays(f), bay = f.z.div(bays);
  If(layer.greaterThanEqual(0).and(kind.equal(S.masonry)), () => {
    const mw = min(streetWidth.element(layer.toInt()), bay);
    const rawU = fract(f.x.div(bay)).sub(.5).mul(bay).div(mw).add(.5);
    const st = fStorey(f), ground = f.y.lessThan(st.x);
    const v = float(1).sub(fract(select(ground, clamp(f.y.div(st.x), 0, .999), f.y.sub(st.x).div(st.y))));
    const mask = facadeMask(layer, rawU, v).toVar();
    const seed = mod(floor(fract(f.w).mul(32768)), 997);
   If(floor(f.w).notEqual(3), () => {
    const local = mask.r.mul(float(1).sub(smoothstep(.47, .506, abs(rawU.sub(.5)))));
    const look = fLook(f), composition = fComposition(f);
    const residential = f.w.lessThan(2).and(composition.greaterThanEqual(5));
    const datum = select(residential, elevation.element(look.mul(10).add(8)),
      F_WALL.element(look.mul(4).add(floor(streetPick(seed, float(0), 3).mul(4)).toInt())));
    const row = facadeMask(select(ground, datum.toFloat(), layer), float(.5), v).g.mul(1.25).add(.25);
    const pier = stone.mul(row).toVar();
    // Pale facing brick and larger stone slabs on modern infill. The narrow
    // mortar lines dissolve before they can flicker along a receding street.
    If(look.equal(8).and(composition.lessThan(6)), () => {
      const brick = mod(composition, 2).equal(0);
      const size = select(brick, vec2(.25, .075), vec2(.92, .44));
      const block = blocks(f.xy, size.x, size.y);
      const joint = float(1).sub(smoothstep(.001, footprint.mul(.55).add(.006), block.x));
      const finish = block.y.sub(.5).mul(.15).sub(joint.mul(.25));
      const visible = float(1).sub(smoothstep(size.y.mul(.2), size.y.mul(.7), footprint));
      pier.mulAssign(float(1).add(finish.mul(visible)));
    });
    wall.assign(mix(pier, wall, local));
   });
    If(uDirt.greaterThan(.5).and(ground.not()), () => { wall.assign(sillRuns(wall, f, mask.b, bay, footprint)); });
  });
  If(kind.equal(S.infill), () => { wall.assign(stone); });
  If(kind.equal(S.precast), () => { wall.assign(mix(vec3(luma(base)), vec3(.66,.65,.60), .55)); });
  If(kind.equal(S.metalFrame), () => { wall.assign(vec3(.66,.69,.68)); });
  If(kind.equal(S.balconyGlass), () => { wall.assign(select(layer.equal(125), vec3(.16,.21,.24), vec3(.046,.070,.083))); });
  If(kind.equal(S.shopPaint).or(kind.equal(S.canvas)), () => { wall.assign(base); });
  // A window box's plants (FLOWERS) are gone to bare earth while the trees are bare.
  If(kind.equal(S.shopPaint).and(abs(info.w.sub(FLOWERS)).lessThan(.5)), () => { wall.assign(mix(wall, vec3(.20, .15, .11), uBareBox)); });
  If(kind.equal(S.shopSign), () => {
    const slot = signSlot(info.w);
    If(slot.greaterThan(.5), () => {
      wall.assign(signSample(slot, lettered.at, 0, signLevel(lettered.dx, lettered.dy)).rgb);
    }).Else(() => {
      const u = clamp(float(.5).sub(fract(f.x.div(bay))).mul(1.55).add(.5), .004, .996);
      const v = float(SIGN_WORDS.length - 1).sub(signWord(info.w)).add(fract(info.w)).div(SIGN_WORDS.length);
      const ink = texture(facadeFinishes.signs!, vec2(u, v)).r;
      wall.assign(mix(base, vec3(.81, .72, .53), ink));
    });
  });
  If(kind.equal(S.brass), () => { wall.assign(vec3(.131, .102, .064)); });
  If(kind.equal(S.display).and(uShopReady.greaterThan(.5)), () => {
    const steel = mix(vec3(.24, .25, .245), vec3(.38, .39, .385), smoothstep(.18, .32, abs(fract(f.y.mul(14)).sub(.5))));
    const film = windowFilm(f, filmed);
    const down = shopShutter(f);
    wall.assign(mix(mix(vec3(.010, .014, .016), film.colour, film.cover), steel, down));
    If(uDirt.greaterThan(.5).and(down.greaterThan(.5)), () => { wall.assign(wallTags(wall, f, dx, dy, footprint, .8)); });
  });
  If(kind.equal(S.grilleGlass), () => { wall.assign(vec3(.022, .032, .040)); });
  If(kind.equal(S.iron), () => { wall.assign(vec3(.031, .034, .033)); });
  If(kind.greaterThanEqual(S.reveal).and(kind.lessThanEqual(S.plinth)), () => {
    stone.assign(mix(stone, vec3(luma(stone)), select(kind.equal(S.plinth), .30, .10)));
    const dressed=mix(stone,vec3(.67,.61,.50),fTwoTone(f).mul(.24));
    wall.assign(select(kind.equal(S.dressedStone),dressed.mul(1.10),stone.mul(select(kind.equal(S.plinth),.76,1))));
  });
  const masonry = kind.equal(S.masonry).or(kind.greaterThanEqual(S.reveal).and(kind.lessThanEqual(S.plinth)));
  If(uDirt.greaterThan(.5).and(masonry.or(kind.equal(S.infill))), () => {
    wall.assign(mix(wall, grime(wall, f, footprint), mix(.90, .40, smoothstep(.2, 1.6, f.y))));
  });
  If(uDirt.greaterThan(.5).and(kind.equal(S.masonry).or(kind.equal(S.plinth)).or(kind.equal(S.dressedStone)).or(kind.equal(S.infill))), () => {
    wall.assign(wallTags(wall, f, dx, dy, footprint));
  });
  // A furnishing sits just inside a measured pane. Sample one continuous
  // piece across the sashes, displaced behind the glass as the eye moves.
  If(kind.equal(S.glass).and(info.w.greaterThan(0)).and(info.w.lessThan(.74)), () => {
    const n = normalWorldGeometry, eye = normalize(cameraPosition.sub(positionWorld));
    const shift = float(.12).div(max(.19, dot(eye, n)));
    const x: N = fract(f.x.div(bay)).sub(.5).mul(bay).sub(dot(eye, vec3(n.z.negate(), 0, n.x)).mul(shift));
    const st = fStorey(f), y = f.y.sub(eye.y.mul(shift));
    const h = select(f.y.lessThan(st.x), y.div(st.x), y.sub(st.x).div(st.y).sub(floor(f.y.sub(st.x).div(st.y))));
    const blind = info.w.lessThan(.35), pick = fract(info.w.mul(17.7));
    const covered = select(blind, smoothstep(.0, .012, h.sub(mix(.32, .71, pick))),
      smoothstep(.0, .025, abs(x).sub(mix(.12, .53, pick))));
    const fold: N = select(blind, float(.88), cos(x.mul(42)).mul(.15).add(.82));
    const cloth = mix(vec3(.24,.21,.16), vec3(.47,.45,.39), pick).mul(fold);
    wall.assign(mix(wall, cloth, covered.mul(.82)));
  });
  const grain = plasterScan().r.sub(.5);
  wall.mulAssign(select(masonry, grain.mul(.52).add(1), float(1)));
  const contact = select(kind.equal(S.reveal), clamp(info.w.mul(1.25).add(1), .60, 1), float(1));
  wall.mulAssign(info.y.mul(contact).mul(mix(1, .84, uWet)));
  return vec4(wall, 1);
})();
const reflectedStreet = texture(STRIPS.value);
onStrips(t => { reflectedStreet.value = t; });
const reflectStreetOn = follow(STRIPS_ON);
// How each trade's sign is lit after dark: 0 letters lit warm white, 1-5 neon (pink, red,
// blue, green, amber), 6 a pharmacy's green cross-green letters.
const NEON_WORDS: Record<string, number> = { BAR: 1, PIVNICE: 5, 'KAVÁRNA': 3, BISTRO: 4, RESTAURACE: 2, ZMRZLINA: 1, 'SMĚNÁRNA': 5, 'VINOTÉKA': 2, 'CUKRÁRNA': 1 };
// (Constants in the shader, not a uniform array: the street facade's fragment stage is at
// WebGPU's limit of 12 uniform buffers.)
const SIGN_STYLE = SIGN_WORDS.map(w => NEON_WORDS[w] ?? (w === 'LÉKÁRNA' ? 6 : 0));
const signStyle = (word: N) => {
  const style = float(0).toVar();
  SIGN_STYLE.forEach((k, i) => { if (k) If(word.equal(i), () => { style.assign(k); }); });
  return style;
};
const SIGN_COLOURS = [[1, .82, .58], [1, .16, .52], [1, .12, .07], [.22, .48, 1], [.18, 1, .42], [1, .58, .12], [.25, 1, .5]];
const uShopLights: N = followVec(SHOP_LIGHTS);
const streetGlassLight = Fn(() => {
  const result = vec3(0).toVar();
  const kind = floor(attribute('detail', 'vec4').z.add(.5));
  // Shop signs after dark (SHOP_LIGHTS): the lettering of the fascias and projecting boards
  // lit, warm white, with a little of its light on the board round it; the bars', pubs' and
  // cafés' signs neon instead, a bright tube in the trade's colour with a wide glow. Not the
  // chalkboards on the pavement. (Where the sign is lettered, as streetWallColor letters it;
  // its derivatives are taken here, outside the branch.)
  const info: N = attribute('detail', 'vec4'), sf: N = facadeAttr();
  const signBay = sf.z.div(fBays(sf));
  const signAt: N = vec2(clamp(float(.5).sub(fract(sf.x.div(signBay))).mul(1.55).add(.5), .004, .996),
    float(SIGN_WORDS.length - 1).sub(signWord(info.w)).add(fract(info.w)).div(SIGN_WORDS.length)).toVar();
  const signDx: N = dFdx(signAt).toVar(), signDy: N = dFdy(signAt).toVar();
  const own = signPlace(sf, info.w), filmed = filmPlace(sf);
  // A shop's own sign (shopSigns.ts) lights what its lower half says, while the shop is
  // open: till the hour it closes (after midnight counted on from 24).
  If(kind.equal(S.shopSign).and(sf.y.greaterThan(1.5)).and(signSlot(info.w).greaterThan(.5)).and(uShopLights.w.greaterThan(.001)), () => {
    const slot = signSlot(info.w), level = signLevel(own.dx, own.dy);
    const hour = select(uShopLights.z.lessThan(6), uShopLights.z.add(24), uShopLights.z);
    const open = uShopLights.w.mul(step(hour, closesAt(slot)));
    const day = signSample(slot, own.at, 0, level).rgb;
    const lit = signSample(slot, own.at, 1, level).r, glow = signSample(slot, own.at, 1, signLevel(own.dx, own.dy, 3.5)).r;
    result.assign(day.mul(lit.mul(2.2).add(glow.mul(1.0))).mul(open));
  }).ElseIf(kind.equal(S.shopSign).and(sf.y.greaterThan(1.5)).and(uShopLights.x.add(uShopLights.y).greaterThan(.001)), () => {
    const style = signStyle(signWord(info.w));
    const colour = vec3(SIGN_COLOURS[0][0], SIGN_COLOURS[0][1], SIGN_COLOURS[0][2]).toVar();
    for (let k = 1; k < SIGN_COLOURS.length; k++) If(style.equal(k), () => { colour.assign(vec3(SIGN_COLOURS[k][0], SIGN_COLOURS[k][1], SIGN_COLOURS[k][2])); });
    const neon = style.greaterThan(.5).and(style.lessThan(5.5));
    const letters = texture(facadeFinishes.signs!, signAt).grad(signDx, signDy).r;
    const glow = texture(facadeFinishes.signs!, signAt).grad(signDx.mul(24), signDy.mul(24)).r;
    const tube = mix(colour, vec3(1), .3).mul(letters).mul(4.5).add(colour.mul(glow).mul(2.4));
    const lettered = colour.mul(letters).mul(1.5).add(colour.mul(glow).mul(.22));
    result.assign(select(neon, tube.mul(uShopLights.y), lettered.mul(uShopLights.x)));
  });
  If(kind.equal(S.glass).or(kind.equal(S.grilleGlass)).or(kind.equal(S.display)).or(kind.equal(S.balconyGlass)), () => {
    const n = normalWorldGeometry, view = normalize(cameraPosition.sub(positionWorld)), ray = reflect(view.negate(), n);
    const style = floor(facadeAttr().w);
    const zone = select(style.equal(1), 0, select(style.equal(3), 2, select(style.equal(4), 3, 1)));
    const height = float(.806).mul(float(1).sub(ray.y.div(max(length(ray.xz), .001)).div(.7)));
    const street = reflectedStreet.sample(vec2(atan(ray.z, ray.x).div(2 * Math.PI).add(.5),
      float(1).sub(zone.add(clamp(height, .01, .99)).div(KINDS.length)))).level(float(1.5));
    const fresnel = pow(float(1).sub(abs(dot(view, n))), 4).mul(.48).add(.10);
    const reflection = street.rgb.mul(street.a).mul(fresnel).mul(reflectStreetOn)
      .mul(float(1).sub(smoothstep(.42, .77, ray.y))).mul(float(1).sub(uWindows.mul(.80)));
    If(kind.equal(S.display).and(uShopReady.greaterThan(.5)), () => {
      const stock = shopInterior(facadeAttr(), view.negate(), n);
      const sky = mix(uHorizon, uZenith, smoothstep(0, 1, ray.y))
        .mul(smoothstep(.01, .40, ray.y)).mul(fresnel).mul(attribute('sky', 'float'));
      // Film hides the room; frosted film glows with its light after dark.
      const film = windowFilm(facadeAttr(), filmed);
      const behind = stock.mul(float(1).sub(film.cover)).add(vec3(dot(stock, vec3(.3, .59, .11))).mul(film.frost).mul(.55).mul(smoothstep(.01, .09, uWindows)));
      result.assign(behind.mul(float(1).sub(fresnel)).add(reflection).add(sky).mul(float(1).sub(shopShutter(facadeAttr()))));
    }).Else(() => { result.assign(buildingGraph.glow.mul(.72).add(reflection)); });
  });
  return result;
})();
const streetWallNormal = Fn(() => {
  const n: N = normalWorldGeometry.toVar(), kind = floor(attribute('detail', 'vec4').z.add(.5));
  const stone = kind.equal(S.masonry).or(kind.greaterThanEqual(S.reveal).and(kind.lessThanEqual(S.plinth)));
  // Rendered walls have the plaster's own grain too, faint, which a low sun brings out (High and Ultra).
  const slope = plasterScan().gb.sub(.5).mul(select(stone, float(.41), uCloseRelief.mul(.16)));
  const tangent = vec3(n.z, 0, n.x.negate());
  return transformNormalToView(normalize(n.add(tangent.mul(slope.x)).add(tangent.cross(n).mul(slope.y))));
})();
addPort(/^street-facade$/, node => {
  node.vertexColors = false; node.colorNode = streetWallColor; node.maskNode = cutMask;
  node.emissiveNode = streetGlassLight;
  node.normalNode = streetWallNormal;
  node.aoNode = buildingGraph.ambient; lampLit(node, positionWorld, true);
});

// The billboard lamps and citylight lenses have their own emission. Start with it
// before the general cutaway port adds light reflected from the street.
addPort(/^cut-street-citylight$/, node => { node.emissiveNode = materialEmissive; });

// Street and sky on custom landmark windows. The following cutaway port
// adds the landmark floodlights to this, just as it does on the solid walls.
const glassKind: N = materialReference('userData.glassStreet', 'float');
const glassSky: N = followColor(SKY_REF), glassStreet: N = followColor(STREET_REF);
const landmarkGlassLight = Fn(() => {
  const result = vec3(0).toVar(), strength = attribute('landmarkGlass', 'float');
  If(strength.greaterThan(0), () => {
    const ray = cameraWorldMatrix.mul(vec4(reflect(positionViewDirection.negate(), normalView), 0)).xyz.toVar();
    const daylight = dot(glassSky, vec3(.3, .59, .11)).toVar();
    const haze = mix(glassSky, vec3(daylight), .64);
    const sky = mix(haze.mul(8), glassSky.mul(3.2), smoothstep(.05, .85, ray.y));
    const glaze = mix(glassStreet, sky, smoothstep(-.12, .14, ray.y)).toVar();
    const v = float(.806).mul(float(1).sub(ray.y.div(max(length(ray.xz), .001)).div(.7))).toVar();
    If(reflectStreetOn.greaterThan(.5).and(v.greaterThanEqual(0)).and(v.lessThanEqual(1)), () => {
      const st = vec2(atan(ray.z, ray.x).div(2 * Math.PI).add(.5),
        float(1).sub(v.clamp(.01, .99).add(glassKind).div(KINDS.length)));
      const strip = reflectedStreet.sample(st).level(float(2)).toVar();
      glaze.assign(mix(glaze, strip.rgb.mul(dot(glassStreet, vec3(.3, .59, .11))).mul(18), strip.a));
    });
    const sunward = dot(ray.xz, uSunDir.xz).div(max(length(ray.xz).mul(length(uSunDir.xz)), .001));
    const silver = smoothstep(.59, .97, sunward).mul(smoothstep(-.42, -.02, ray.y));
    glaze.addAssign(vec3(1, .99, .94).mul(daylight).mul(24).mul(silver).mul(smoothstep(.003, .018, daylight)));
    const slant = abs(dot(positionViewDirection, normalView)).clamp(0, 1).oneMinus();
    result.assign(glaze.mul(strength).mul(slant.mul(slant).mul(.74).add(.46)));
  });
  return result;
})();
addPort(/^cut-landmark-glass$/, node => { node.emissiveNode = landmarkGlassLight; });

// Metre-scale detail on the existing atlas, matching finishLandmark in WebGL.
const finishTexture = texture(finishMap.value).onRenderUpdate(() => { finishTexture.value = finishMap.value; });
const finishedLandmark = Fn(() => {
  const surface: N = attribute('landmarkFinish', 'vec4');
  const kind = floor(surface.z.mul(8).add(.5)).toVar();
  const metres = surface.xy.mul(512).toVar();
  const rate = select(kind.equal(3), vec2(.68, 1.22), select(kind.equal(4), vec2(1, .42),
    select(kind.equal(5), vec2(.5, 2), select(kind.equal(7), vec2(.86, .64), vec2(.24)))));
  const grain = finishTexture.sample(metres.mul(rate)).rgb.sub(.5).toVar();
  const wear = finishTexture.sample(metres.mul(vec2(.119, .073))).r.sub(.5).toVar();
  const finish = float(1).toVar();
  If(kind.equal(1).or(kind.equal(6)), () => {
    finish.addAssign(grain.r.mul(select(kind.equal(1), 1.28, .95)).add(wear.mul(.72)));
  });
  If(kind.equal(2).or(kind.equal(3)).or(kind.equal(7)), () => {
    finish.addAssign(grain.g.mul(1.62).add(wear.mul(.55)));
  });
  If(kind.equal(4), () => { finish.addAssign(grain.b.mul(1.72).add(wear.mul(.48))); });
  If(kind.equal(5), () => {
    const ray = cameraWorldMatrix.mul(vec4(reflect(positionViewDirection.negate(), normalView), 0)).xyz.toVar();
    const grazing = abs(dot(positionViewDirection, normalView)).clamp(0, 1).oneMinus().toVar();
    finish.addAssign(grain.b.mul(.64).add(grazing.mul(grazing).mul(.48)).add(smoothstep(.05, .46, ray.y).mul(.31)));
    finish.addAssign(smoothstep(.89, 1, dot(ray, uSunDir)).mul(1.15));
  });
  const shade = surface.w.mul(select(kind.equal(0), .15, .34)).oneMinus();
  const c = vec4(materialColor as N).toVar();
  c.rgb.mulAssign(max(.28, finish).mul(shade));
  return c;
})();
addPort(/^cut-landmark-(finish|glass)$/, node => { node.colorNode = finishedLandmark; });

// The same hole in the landmarks, trees and the ground's depth pass (cutAway in shading.ts).
addPort(/^cut-/, (node, legacy) => {
  node.maskNode = cutMask;
  // (A landmark is floodlit to its top: lampLight's `tall`.)
  lampLit(node, positionWorld, false, /landmark/.test(legacy.customProgramCacheKey()));
});

// Landmarks' roofs: where the photograph shows a red roof, the tile pattern of the other
// roofs, in their colour, at the brightness of the photograph (its shadows and dormers).
// The face's own normal comes from derivatives: the model's normals are all "up" for the light.
const landmarkColor = Fn(() => {
  const w = positionWorld.toVar();
  const c = vec3(materialColor).toVar();
  const fn = cross(dFdx(w), dFdy(w)).toVar();
  const up = normalize(fn.mul(select(fn.y.lessThan(0), -1, 1))).toVar();
  const bwp = vec2(w.x, w.z.negate()).toVar();
  const wpWidth = length(abs(dFdx(bwp)).add(abs(dFdy(bwp)))).toVar();
  const mx = max(c.r, max(c.g, c.b)), mn = min(c.r, min(c.g, c.b));
  const sat = mx.sub(mn).div(max(mx, 0.001));
  const hue = c.g.sub(c.b).div(max(mx.sub(mn), 0.001)).div(6);
  const roofFace = smoothstep(R.face[0], R.face[1], up.y).mul(float(1).sub(smoothstep(R.flat[0], R.flat[1], up.y)));
  const reddish = step(max(c.g, c.b), c.r.add(0.01));
  const warm = max(smoothstep(R.sat[0], R.sat[1], sat).mul(float(1).sub(smoothstep(R.hue[0], R.hue[1], hue))), float(1).sub(smoothstep(R.black[0], R.black[1], luma(c)))).mul(reddish).mul(roofFace);
  If(uRoofDetail.greaterThan(0.5), () => {
    const tile = roofTiles(LANDMARK_TILE.mul(clamp(luma(c).div(R.light), R.minLight, R.maxLight)), bwp, up, wpWidth);
    c.assign(mix(c, tile, warm));
  });
  return c;
});
const landmarkGraph = landmarkColor();
addPort(/^landmark-roof$/, (node) => {
  node.maskNode = cutMask;
  node.colorNode = landmarkGraph;
  lampLit(node, positionWorld, false, true);
});

addPort(/^lamp-pole(-worn)?$/, (node) => { lampLit(node); });
