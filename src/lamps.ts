import { byLevel, spanLevel } from './roadLevels.ts';
import type { CarSpec } from './car.ts';
import type { WallMount } from './terrain-banks.ts';
import { LAMP_POLE_WEAR, worn } from './wear.ts';
import { galvanised } from './zinc.ts';
import { dataUrl } from './data.ts';
import * as THREE from 'three';
import { bannerMeshes, bannerAt } from './lampBanners.ts';
import { nearestRailFoot, type RailSegment } from './bridgeStone.ts';
import { CloseLanterns } from './closeLanterns.ts';
import { mirrored, mirroredGlow, RIVER_MODEL_LAYER } from './mirror.ts';
import { fetchBinary } from './terrain.ts';
import { CLOUD, CLOUD_MAP, CLOUD_GLSL } from './clouds.ts';
import { posts, type Post } from './posts.ts';
import { looseFurniture } from './looseFurniture.ts';
import { armLamp, gasPair, gasSingle, wallLantern, globeLamp, hungLamp, parapetLantern } from './lampmodels.ts';
import { streetArm, streetGlobe, streetPendant } from './electricLampModels.ts';
import { PARAPET } from './ground.ts';
import { send, sendInstances } from './gpu.ts';
import { LightFx } from './lightfx.ts';

// Street lighting at night. The lamps come from IPR's utility map
// (pipeline/build_lamps.py, data/<area>_now/lamps.bin.gz); round the camera they get
// a pole and a glowing head. What they light is drawn into a light map: a square
// texture over the view, seen from above, into which every lamp, and every car's
// headlights, adds a pool of light. Materials read it by their position (LAMP_GLSL,
// lampLit), so lighting costs one texture read a pixel however many lamps there are.
// Its alpha holds the height of the ground the light falls on (each light's, weighted by
// its brightness: divide by the brightness to get the height), so the light stays on the
// ground and the lower walls and doesn't reach the roofs above. Everything is added up,
// so both the light and the height blend smoothly from texel to texel.
// There are two such maps: the second takes the lights up on a bridge, well above the
// ground under it, so a deck and the street or the island below each keep their own.

export const LAMP_MAP: { value: THREE.Texture | null } = { value: null };
export const LAMP_MAP_HIGH: { value: THREE.Texture | null } = { value: null };
// The first map's light again at a quarter of its size, in the way of each light only what
// stands taller than it: the map is flat, so the shadow a car casts on the street would also
// darken whatever is above it (a tree's crown over a parked car). What stands well above the
// ground a light falls on takes its light from here instead. A light lower than a car's
// roof (a headlight) throws its shadow up the wall behind the car, so that one stays: else
// a headlight lit the wall over a van in its way as if the van weren't there. Drawn only
// when the cars cast shadows (LAMP_REF.w).
export const LAMP_MAP_OPEN: { value: THREE.Texture | null } = { value: null };
// In first and third person, the ground's lights once more into a small map round where
// you look (NEAR), half the texels across of the first map over 40 m instead of the
// whole view: 4 cm a texel on Ultra instead of 16. The first map's texels showed in the
// shadows of people and cars beside you as a grid of big squares, the edge of a shadow
// a staircase of them. Materials read it there, fading to the first map at its edge.
// Its right half holds the light the nearest lamps' boxes keep off (CLOSE), each times how
// far it has faded in, over the same box. (One texture for the two: a lit material already
// reads up to sixteen, the most WebGPU promises, and three more had taken one past it.)
// (x, z of its centre, 1 / its half width, 1 while it is drawn)
export const LAMP_MAP_NEAR: { value: THREE.Texture | null } = { value: null };
export const LAMP_NEAR = { value: new THREE.Vector4(0, 0, 1, 0) };
// Its half width (m) and how far ahead of the eye its middle is (m): from 8 m behind you
// to 32 m in front. Drawn while the cars cast shadows (High and up: LAMP_SHADOWS 2);
// `on` false leaves it out (for comparing).
export const NEAR = { half: 20, ahead: 12, on: true };
// The street lamps that light you most, `count` of them (the brightest at a spot 6 m ahead of
// the eye, within `reach` m), cast their shadows as the sun does within `roi` m of that spot,
// in first and third person when the people cast shadows in lamplight (Ultra: LAMP_SHADOWS
// 3), on WebGPU. Each has a depth map of what stands on LAMP_CAST_LAYER (figures.ts: people
// as drawn, in their pose, cars as modelled), seen from its head and aimed at that circle,
// `size` texels across (webgpu/lampShadows.ts): about 1 cm a texel where you stand. There the
// light its boxes kept off (drawn once more into the right half of LAMP_MAP_NEAR, over the
// same box) is given back and the light its real shadows keep off is taken away, pixel by
// pixel (webgpu/lamps.ts, lampLight), so the shadow falls on the ground, the walls, the cars
// and the people too. Towards the circle's edge (its last quarter) the boxes' shadows come
// back, and a lamp fades in and out of the few over `fade` s. `on` false leaves it out.
// (Tried first: each map over its lamp's whole pool, the boxes left out of it. Seen from the
// head that is up to 150° across, and a car 10 m off the lamp stood on texels 15 cm wide.
// Then 1024 texels over a 12 m circle: 6 cm, and a person's legs ran into one column.)
export const CLOSE = { count: 3, size: 2048, reach: 30, roi: 8, fade: 0.5, on: true };
// Whether the lit materials' shaders are built with these shadows in them (Graphics sets it,
// for LAMP_SHADOWS 3, and rebuilds the materials when it changes). Three lamps' sixteen depth
// reads each are a lot of shader: in every lit material at every tier, a Pixel 5 took minutes
// to build them all at Medium, where a switch skips them anyway.
export const CLOSE_BUILT = { value: false };
const CLOSE_EVERY = 24; // ms between drawings of their maps (SHADOW_MS in main.ts, the sun's)
// Each slot's lamp: its pool (x, z of the middle in three.js's axes, length, width), which
// way the pool's length runs (x, z), its fall-off (vU in the pools' shader) and how far it
// has faded in (0..1); its light (colour times brightness); its head (x, height, z, and how
// wide a texel of its map is a metre away); and its shadow camera's projection times view.
export const CLOSE_SLOTS = Array.from({ length: CLOSE.count }, () => ({
  pool: { value: new THREE.Vector4() }, dir: { value: new THREE.Vector4() }, colour: { value: new THREE.Vector4() },
  head: { value: new THREE.Vector4() }, matrix: { value: new THREE.Matrix4() },
}));
// The maps (one depth texture, the slots side by side), and 1 while any slot is in use.
export const CLOSE_MAP: { value: THREE.Texture | null } = { value: null };
export const CLOSE_ON = { value: 0 };
// The circle the shadows are real in (x, z of its middle, its radius).
export const CLOSE_ROI = { value: new THREE.Vector4() };
// How far a surface is moved off itself along its normal before its shadow is looked up (m),
// so it doesn't shade itself: the cars' sides and people's backs were striped without it.
export const CLOSE_NORMAL = { value: 0.06 };
type CloseShadows = { texture: THREE.Texture; draw(cams: (THREE.Camera | null)[]): void };
let closeBy: ((renderer: THREE.WebGLRenderer, scene: THREE.Scene) => CloseShadows) | null = null;
export const setClose = (f: typeof closeBy) => { closeBy = f; };
// (x, z of the map's centre, 1 / its half width, 1 / its half depth)
export const LAMP_BOX = { value: new THREE.Vector4(0, 0, 1, 1) };
// (the height the map's heights are measured from, 1 when the second map has lights in it,
// the softest a shadow's edge may be (m): a texel and a half, 1 when LAMP_MAP_OPEN is drawn)
export const LAMP_REF = { value: new THREE.Vector4(0, 0, 0.3, 0) };
// How much the lamps are on: 0 by day, 1 at night.
export const LAMP_ON = { value: 0 };
// What gets in the way of the lamps' light: 0 nothing, 1 a soft darkening round each car
// (cheap), 2 the cars block it, casting shadows away from every lamp and headlight,
// 3 people, trams and posts do too. (Negative while LAMP_MAP_OPEN is drawn.)
export const LAMP_SHADOWS = { value: 0 };
// Texels across the light map (graphics.ts).
export const LAMP_SIZE = { value: 1024 };
// The lights' beams in the air and their glints on cars and wet ground (lightfx.ts): 0 or 1.
export const LIGHT_FX = { value: 0 };

// Over the ground a light falls on, from where the open map's light takes over (m): above
// a car's roof, below a tree's crown.
export const OPEN_ABOVE = [2.2, 3.4];
// What a car is to the lamps' light (cover, in the pools' shaders): not one box but its
// body up to `belt` of its height and a cabin on it from -cabin[0] to cabin[1] of its half
// length and `narrow` of its width, their corners rounded off by `corner` m in plan (the
// cabin's less), so its shadow has a car's shape instead of a crate's. Vans, lorries, buses,
// trams and posts stay boxes.
export const CAR_SHAPED = { belt: 0.62, cabin: [0.72, 0.38], narrow: 0.8, corner: 0.35 };
export const carShaped = (s: { H: number; heavy?: boolean; two?: string }) => !s.heavy && !s.two && s.H < 1.7;
// And a person (a negative half width): their body from the ground up to `shoulders` of
// their height, rounded off in plan by their half depth (so round at the front and back),
// and a round head on it, `head` of their half depth and half width. A crate's shadow from
// someone standing by a lamp gave them away in third person. A two-wheeler (both halves
// negative) is its frame: a thin box, `frame` of it keeping the light off, its rider a
// person on it (Lamps.stand).
export const PERSON_SHAPED = { shoulders: 0.83, head: [0.67, 0.42], frame: 0.5 };
// A standing person's half depth and half width to the lamps (m).
export const PERSON_HALF = [0.15, 0.22];
export const LAMP_GLSL = /* glsl */ `
#define OPEN_ABOVE vec2(${OPEN_ABOVE[0].toFixed(1)}, ${OPEN_ABOVE[1].toFixed(1)})
uniform sampler2D uLampMap; uniform sampler2D uLampOpen; uniform sampler2D uLampNearMap; uniform vec4 uLampBox; uniform vec4 uLampRef; uniform vec4 uLampNear; uniform float uLampOn;
// The lamps' light at a point in the world (0 by day and off the map). With a surface
// (n): what faces up and is well above the lamp (a bridge deck over the street, whose
// cars' lights would otherwise show through it) gets none.
vec3 lampLightOn(vec3 w, vec3 n) {
  if (uLampOn < .005) return vec3(0.);
  vec2 uv = (w.xz - uLampBox.xy) * uLampBox.zw * .5 + .5;
  if (uv.x < 0. || uv.y < 0. || uv.x > 1. || uv.y > 1.) return vec3(0.);
  vec4 l = texture2D(uLampMap, uv);
  // Round where you look, the sharp map (LAMP_MAP_NEAR), fading to this one at its edge.
  if (uLampNear.w > .5) {
    vec2 q = (w.xz - uLampNear.xy) * uLampNear.z;
    float k = 1. - smoothstep(.8, 1., max(abs(q.x), abs(q.y)));
    if (k > 0.) l = mix(l, texture2D(uLampNearMap, vec2(q.x * .25 + .25, q.y * .5 + .5)), k);
  }
  float dy = w.y - (l.a / max(dot(l.rgb, vec3(.3, .59, .11)), 1e-4) + uLampRef.x);
  if (uLampRef.w > .5) {
    // Above the cars, the light nothing stands in (LAMP_MAP_OPEN), which also knows the
    // ground under a car's shadow.
    vec4 o = texture2D(uLampOpen, uv);
    float oy = w.y - (o.a / max(dot(o.rgb, vec3(.3, .59, .11)), 1e-4) + uLampRef.x);
    l.rgb = mix(l.rgb, o.rgb, smoothstep(OPEN_ABOVE.x, OPEN_ABOVE.y, oy));
    dy = oy;
  }
  float up = smoothstep(.5, .8, dot(n, viewMatrix[1].xyz));
  // Not far below the lamp either: the street under a bridge isn't lit from the deck.
  return l.rgb * uLampOn * (1. - smoothstep(3., 11., dy)) * smoothstep(-5., -2.5, dy) * (1. - up * smoothstep(3.5, 5.5, dy));
}
vec3 lampLight(vec3 w) { return lampLightOn(w, vec3(0.)); }
`;

type Shader = THREE.WebGLProgramParametersWithUniforms;

// The WebGPU trial's own version of the pools (webgpu/lamps.ts), set before the lamps are made.
let poolsBy: ((view: { value: THREE.Vector4 }, cars: THREE.Texture, layer: number) => THREE.Material) | null = null;
export const setPools = (f: typeof poolsBy) => { poolsBy = f; };
// And of the heads' glows (webgpu/glows.ts).
let glowsBy: (() => THREE.Material) | null = null;
export const setGlows = (f: typeof glowsBy) => { glowsBy = f; };

// Lamp light on a Lambert material, inside its onBeforeCompile (after the other
// replacements). `world`: a varying with the world position the shader already has.
const CLOUDS = !location.search.includes('nocloud');

export function lampLit(sh: Shader, world?: string) {
  sh.uniforms.uLampMap = LAMP_MAP;
  sh.uniforms.uLampOpen = LAMP_MAP_OPEN;
  sh.uniforms.uLampNearMap = LAMP_MAP_NEAR;
  sh.uniforms.uLampNear = LAMP_NEAR;
  sh.uniforms.uLampBox = LAMP_BOX;
  sh.uniforms.uLampRef = LAMP_REF;
  sh.uniforms.uLampOn = LAMP_ON;
  sh.uniforms.uCloudMap = CLOUD_MAP;
  sh.uniforms.uCloud = CLOUD;
  let w = world;
  if (!w) {
    w = 'vLampW';
    // The world position from the view position (the view matrix is a rotation and a move).
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vLampW;')
      .replace('#include <project_vertex>', '#include <project_vertex>\n  vLampW = transpose(mat3(viewMatrix)) * (mvPosition.xyz - viewMatrix[3].xyz);');
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vLampW;');
  }
  sh.fragmentShader = sh.fragmentShader
    .replace('#include <common>', `#include <common>\n${LAMP_GLSL}\n${CLOUD_GLSL}`)
    // Only the sun is in directDiffuse at this point: the clouds dim it before the lamps' light is added.
    .replace('#include <lights_fragment_end>', `#include <lights_fragment_end>\n${CLOUDS ? `  reflectedLight.directDiffuse *= cloudLit(${w});\n` : ''}  reflectedLight.directDiffuse += diffuseColor.rgb * lampLightOn(${w}, normal);`);
}

// A street lamp's pool falls off as the light of a point at the head's height would (the
// cube of the cosine over the distance squared), but as if the head were lower (`height`
// of it), since a lamp throws most of its light down beneath it, and so brighter there
// (`peak`): a hot spot under each lamp, darker between them. Lamps on arms and walls
// throw it further along their street than across it (`along`, `across`, times the reach),
// from the end of the arm (`arm`, m, for the two kinds).
export const POOL = { height: 0.6, peak: 1.8, along: 1.25, across: 0.75, arm: [1.68, 0.55] };
// How wide a lamp head's glow is (m): enough to show where the light comes from, from above.
const GLOW = 4;

// Kinds of lamp (pipeline/build_lamps.py): the height of the head, the pole under it,
// how far its light reaches and how bright it is. Floodlights on monuments light the
// walls higher up (`raise`: they count as standing that much higher).
const KINDS = [
  { head: 7.5, pole: true, r: 15, i: 1.0, raise: 0, glow: 0.55 }, // on a pole
  { head: 4.5, pole: false, r: 10, i: 0.8, raise: 0, glow: 0.4 }, // on a wall
  { head: 4.2, pole: true, r: 10, i: 0.8, raise: 0, glow: 0.45 }, // gas lamp
  { head: 5.5, pole: true, r: 11, i: 0.9, raise: 0, glow: 0.45 }, // festive, on a pole
  { head: 1.0, pole: false, r: 5.5, i: 1.6, raise: 14, glow: 0 }, // floodlight on a monument (lights its walls, not the square)
  { head: 0, pole: false, r: 7, i: 0.8, raise: 0, glow: 0 }, // in a tunnel or underpass
  { head: 0, pole: false, r: 3, i: 0.4, raise: 0, glow: 0 }, // set into the ground
  { head: 6.3, pole: false, r: 14, i: 0.9, raise: 0, glow: 0.5 }, // added: hung over a street on cables (see fill)
  { head: PARAPET + 3.1, pole: false, r: 10, i: 0.8, raise: 0, glow: 0.45 }, // a gas lantern on a bridge's parapet (place)
];
const HUNG = 7, ON_BRIDGE = 3, ON_PARAPET = 8;
const LAMP_MASS = 150; // kg, a steel or cast-iron pole with its lantern, knocked loose
const PAIRED_CABLE = 9; // two adjacent survey records, both rendered as ordinary hung heads
// The models (lampmodels.ts) and where their lights are (x along the arm, y, z across it).
// A kind's lamps take one by hash: the Old Town has big two-lantern gas posts and small
// single lanterns both.
type LampModel = () => THREE.BufferGeometry;
const MODELS: { make: LampModel; detailed: LampModel; electric?: boolean; sodium?: LampModel; glows: number[][] }[] = [
  { make: () => armLamp(7.5), detailed: () => streetArm(7.5,false), sodium: () => streetArm(7.5,true), electric: true, glows: [[1.68, 7.62, 0]] },
  { make: gasPair, detailed: () => gasPair(true), glows: [[0, 3.7, 0.6], [0, 3.7, -0.6]] },
  { make: gasSingle, detailed: () => gasSingle(true), glows: [[0, 3.5, 0]] },
  { make: wallLantern, detailed: () => wallLantern(true), glows: [[0.55, 4.7, 0]] },
  { make: () => globeLamp(5.5), detailed: () => streetGlobe(5.5), electric: true, glows: [[0, 5.5, 0]] },
  { make: () => hungLamp(6.3), detailed: () => streetPendant(6.3), electric: true, glows: [[0, 6.25, 0]] },
  { make: () => parapetLantern(PARAPET), detailed: () => parapetLantern(PARAPET,true), glows: [[0, PARAPET + 3.1, 0]] },
];
const modelOf = (kind: number, i: number) => kind === 0 ? 0 : kind === 2 ? (hash(i + 7) < 0.5 ? 1 : 2) : kind === 1 ? 3 : kind === 3 ? 4 : kind === HUNG ? 5 : kind === ON_PARAPET ? 6 : -1;
// Streets to turn lamps towards: their segments in a grid (x0, y0, x1, y1 each).
const STREET_CELL = 50, REACH_ARM = 30;
// Many side streets' lamps hang on cables between the houses or sit on their walls,
// and the utility map has few of those: a street with no lamp within REACH gets one
// hung over it every SPACING metres, but only where a building stands on each side
// within WALL of it to take the cables (elsewhere a lamp would hang from nothing).
// Which streets: the lit ones of lit.bin.gz (pipeline/build_lamps.py and
// street_lighting.py): those OSM tags as lit, and untagged ones with a lamp near them,
// with buildings along them, or on the way from such a stretch to the next lit street.
// A street tagged dark gets none, nor does a road between fields.
// (A map built before that file: every street, as it was.)
// A lit street with none of the map's lamps near is a gap in the survey (a neighbourhood
// it missed, the villages past the city's border): it gets lamps on poles along one side.
// Over a street lit only by those rules a lamp is hung where the houses stand close
// (SPAN_INFERRED); between houses set back in their gardens it would look invented.
const SPACING = 30, REACH = 20, WALL = 18;
const HANG_REACH = 8; // m: how far from a street's centre line one of the map's hung lamps may be
const SPAN = 26, SPAN_INFERRED = 18; // m: the widest street a lamp is hung over, wall to wall
const UNSURVEYED = 40; // m: with none of the map's own lamps this near, the survey has a gap here
const LIT_CELL = 50, LIT_MATCH = 4, LIT_UNIT = 0.25; // m: the lit streets' grid, how near one must run, the file's unit
const ANCHOR = 7.4, SLACK = 0.3; // m: where a cable meets a wall above the street, how much it sags
const MAX_HUNG = 800, HALVES = 5; // (cable pieces from a wall to the lamp)
const UNLIT = new Set(['motorway', 'motorway_link', 'track', 'service']);
// The footpaths that get lamps of the game's own, and their kind (a globe on a short post).
const PATHS = new Set(['footway', 'path', 'pedestrian', 'steps', 'cycleway']), PATH_LAMP = 3;
// Warm LED, old sodium, neutral LED; gas; floodlights.
const WARM = new THREE.Color('#ffcf8f'), SODIUM = new THREE.Color('#ffa850'), NEUTRAL = new THREE.Color('#f1ece0');
const GAS = new THREE.Color('#ffbb6e'), FLOOD = new THREE.Color('#ffe0b0');
// How much of the monuments' festive lighting is on (kind 4): Prague switches it off at
// midnight, and it comes on again with the street lamps the next evening. `secOfDay`: the
// game's clock. It fades over ten minutes, not in a blink.
export const FLOOD_ON = { value: 1 };
export function floodlightsAt(secOfDay: number) {
  const h = secOfDay / 3600;
  FLOOD_ON.value = h >= 12 ? 1 : Math.min(1, Math.max(0, 1 - h * 6));
}
const BEACON = new THREE.Color(0.12, 0.38, 1), AMBER_BEACON = new THREE.Color(1, 0.55, 0.1), RED_BEACON = new THREE.Color(1, .045, .065);
const HEAD = new THREE.Color('#fff4df'), TAIL = new THREE.Color('#ff2a1a'), CABIN = new THREE.Color('#fff0d8');
const TRAM_SECTION = 10.2; // m (trams.ts)

const hash = (i: number) => { const s = Math.sin(i * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s); };
function colourOf(kind: number, i: number) {
  if (kind === 2 || kind === ON_PARAPET) return GAS;
  if (kind === 4) return FLOOD;
  if (kind === HUNG) return hash(i) < 0.7 ? WARM : SODIUM;
  const r = hash(i);
  return r < 0.55 ? WARM : r < 0.85 ? SODIUM : NEUTRAL;
}

const CELL = 100; // m, the lamps' grid
const MAX_LIGHTS = 6000;
const MAX_POLES = 4000;

// lit.bin.gz (pipeline/build_lamps.py) as a grid of its streets' segments.
export function litStreets(buf: ArrayBuffer) {
  const grid = new Map<number, number[]>(), view = new DataView(buf);
  let o = 4;
  for (let w = view.getUint32(0, true); w > 0; w--) {
    const lit = view.getUint8(o), n = view.getUint16(o + 1, true);
    let ax = view.getInt32(o + 3, true), ay = view.getInt32(o + 7, true);
    o += 11;
    for (let i = 1; i < n; i++, o += 4) {
      const bx = ax + view.getInt16(o, true), by = ay + view.getInt16(o + 2, true);
      const x0 = ax * LIT_UNIT, y0 = ay * LIT_UNIT, x1 = bx * LIT_UNIT, y1 = by * LIT_UNIT;
      for (let cx = Math.floor((Math.min(x0, x1) - LIT_MATCH) / LIT_CELL); cx <= Math.floor((Math.max(x0, x1) + LIT_MATCH) / LIT_CELL); cx++) {
        for (let cy = Math.floor((Math.min(y0, y1) - LIT_MATCH) / LIT_CELL); cy <= Math.floor((Math.max(y0, y1) + LIT_MATCH) / LIT_CELL); cy++) {
          const k = (cx + 4096) * 8192 + cy + 4096, list = grid.get(k);
          if (list) list.push(x0, y0, x1, y1, lit); else grid.set(k, [x0, y0, x1, y1, lit]);
        }
      }
      ax = bx; ay = by;
    }
  }
  return grid;
}

// The street through a point: 1 and more lit (1 by its tag in OSM, more by the rules of
// pipeline/street_lighting.py), 0 tagged dark, -1 not in the file (dark).
export function litAt(grid: Map<number, number[]>, x: number, y: number) {
  let best = LIT_MATCH, lit = -1;
  for (let cx = Math.floor((x - LIT_MATCH) / LIT_CELL); cx <= Math.floor((x + LIT_MATCH) / LIT_CELL); cx++) {
    for (let cy = Math.floor((y - LIT_MATCH) / LIT_CELL); cy <= Math.floor((y + LIT_MATCH) / LIT_CELL); cy++) {
      const list = grid.get((cx + 4096) * 8192 + cy + 4096);
      if (!list) continue;
      for (let j = 0; j < list.length; j += 5) {
        const ax = list[j], ay = list[j + 1], ex = list[j + 2] - ax, ey = list[j + 3] - ay;
        const t = Math.max(0, Math.min(1, ((x - ax) * ex + (y - ay) * ey) / (ex * ex + ey * ey || 1)));
        const d = Math.hypot(ax + ex * t - x, ay + ey * t - y);
        if (d < best) { best = d; lit = list[j + 4]; }
      }
    }
  }
  return lit;
}

interface Seg { ax: number; ay: number; bx: number; by: number }
// Where the ray from (px, py) along (dx, dy) first crosses one of the segments, as the
// distance along it (Infinity if none within max).
function cast(segs: Seg[], px: number, py: number, dx: number, dy: number, max: number) {
  let best = Infinity;
  for (const s of segs) {
    const ex = s.bx - s.ax, ey = s.by - s.ay, den = dx * ey - dy * ex;
    if (Math.abs(den) < 1e-9) continue;
    const qx = s.ax - px, qy = s.ay - py;
    const t = (qx * ey - qy * ex) / den, u = (qx * dy - qy * dx) / den;
    if (t > 0 && t < max && t < best && u >= 0 && u <= 1) best = t;
  }
  return best;
}

interface Street { hw: string; pts: [number, number][]; width?: number; tunnel?: boolean; bridge?: boolean; level?: number; levels?: [number, number][] }
interface LampTile { cells: Set<number>; lamps: Set<number>; hung: Set<number> }
interface BridgeSpot { x: number; y: number; nx: number; ny: number; tile: LampTile; level?: number }
const tramLeft = new THREE.Vector3(), tramRight = new THREE.Vector3();
interface LitTram { parts: { x: number; y: number; ang: number }[]; look: {
  street?: { heading: number; lampOrigin(side: number, out: THREE.Vector3): boolean }
} | null; levels?: { gz?: number }[] }
// `broken`: which of its lamps are smashed (LAMP in car.ts: 1 and 2 the headlamps left and right, 4 and 8 the tail lamps).
export interface LitCar { streetHeadlights?: CarSpec['headlights']; x: number; y: number; h: number; spec: Pick<CarSpec, 'L' | 'W' | 'H' | 'headlights'>; mode: string; two?: string; speed: number; broken?: number; braking?: boolean }

// What gets in the lamps' way, as boxes: the cars, and with LAMP_SHADOWS at 3 the people,
// the riders, the trams' sections and the posts. A texel each, two rows in a float
// texture (x, z, forward x, forward z / half length, half width, top, ground; the halves'
// signs give the shape: CAR_SHAPED, PERSON_SHAPED), and for every light the few nearest
// ones (never the car the light is on).
const MAX_CARS = 1024;
const CAR_CELL = 12;
const NEAR_CARS = 12; // (8 of them used below LAMP_SHADOWS 3)
// Above this over the ground under it, a light is on a bridge: it goes in the second map.
const DECK = 4;
const LUMA = [0.3, 0.59, 0.11];

// Something standing in the light: where, which way it faces (radians), half its length
// and width (the width negative for a person), the ground under it and how tall it is.
export type Block = (x: number, y: number, h: number, halfL: number, halfW: number, ground: number, tall: number) => void;
// The flashing lights on the roof of an emergency vehicle: their light reaches `reach` m, `rate` cycles a second.
// A searchlight on something in the air (a police helicopter): where it is (x, y, height)
// and the spot on the ground it shines on.
export interface Spot { x: number; y: number; z: number; tx: number; ty: number }
const SEARCH = new THREE.Color('#fff3d6');
const SEARCH_R = 9; // m: how wide its pool of light is

export interface Flashing<T extends LitCar = LitCar> { car: T; reach: number; rate: number; amber?: boolean; redLeft?: boolean }
// How lit each side of a light bar is at `time` (0..1 each), `rate` cycles a second: two
// short flashes on the left, then two on the right.
export function strobe(time: number, rate: number): [number, number] {
  const p = (time * rate) % 1;
  const flash = (q: number) => (q >= 0 && q < 0.5 && (q % 0.25) < 0.13 ? 1 : 0);
  return [flash(p), flash(p - 0.5)];
}

export class Lamps {
  private xy: number[] = [];
  private kind: number[] = [];
  private loaded = false;
  private surveyed = 0; // how many of the lamps came with the map (the first ones)
  // OSM's lit and dark streets, their segments in a grid (x0, y0, x1, y1, lit); null: the map has none.
  private lit: Map<number, number[]> | null = null;
  private waiting = new Map<string, [Street[], [number, number][][], Street[], [number, number][][]]>();
  private tiles = new Map<string, LampTile>();
  private free: number[] = []; // generated lamps reuse retired slots; survey indices stay fixed
  private generatedOwners = new Map<number, Set<LampTile>>();
  private seeds: number[] = [];
  private hung = new Map<number, number[]>(); // a hung lamp → the two wall points its cables run to (x, y, x, y)
  private cablePairs = new Map<number, number>(); // first head → second head; second head → -1
  // A survey lamp can have valid walls in several overlapping tiles. Keep their
  // anchors separately so forgetting one tile preserves the others' cables.
  private surveyCables = new Map<number, Map<LampTile, number[]>>();
  private cables: THREE.LineSegments;
  private grid = new Map<number, number[]>();
  private renderer: THREE.WebGLRenderer;
  private height: (x: number, y: number) => number;
  private deck: (x: number, y: number, within: number) => number | null;
  private target: THREE.WebGLRenderTarget;
  private targetHigh: THREE.WebGLRenderTarget;
  private targetOpen: THREE.WebGLRenderTarget;
  private targetNear: THREE.WebGLRenderTarget;
  private highScene = new THREE.Scene();
  // Each lamp near the camera: how far over the ground its light falls (on a bridge's deck,
  // or a floodlight's up the walls), and whether it's on a bridge.
  private spots: BridgeSpot[] = [];
  private poleScale: number[] = [];
  private rise: number[] = [];
  private high: boolean[] = [];
  readonly fx: LightFx;
  // Set before the survey loads: where a surveyed lamp really stands, if not where the
  // survey has it ([x, y]: a lantern on a bridge's parapet; null: left out). See bridgeLamp.
  place?: (x: number, y: number, flood: boolean) => [number, number] | null | undefined;
  wallMount?: (x: number, y: number) => WallMount | undefined;
  private mounts = new Map<number, WallMount>();
  private bridgeRails = new Map<string, RailSegment[]>();
  private parapetLamps = new Map<number, { x: number; y: number; deck?: number }>();

  // The survey and the tile workers can finish in either order. A lamp at a
  // tile seam can pick the neighbouring tile's nearer cap when that arrives.
  alignBridgeRails(key: string, rails: RailSegment[]) {
    this.bridgeRails.set(key, rails);
    this.alignParapetLamps();
  }

  private alignParapetLamps() {
    for (const [i,lamp] of this.parapetLamps) {
      const at = nearestRailFoot(lamp.x, lamp.y, this.bridgeRails.values());
      if (!at) continue;
      const [x,y,h] = at, ox = this.xy[i*2], oy = this.xy[i*2+1];
      if (x === ox && y === oy && h === lamp.deck) continue;
      const oldKey = this.key(ox,oy), newKey = this.key(x,y);
      if (oldKey !== newKey) {
        const old = this.grid.get(oldKey);
        if (old) {
          const n = old.indexOf(i);
          if (n >= 0) old.splice(n, 1);
          if (!old.length) this.grid.delete(oldKey);
        }
        const next = this.grid.get(newKey);
        if (next) next.push(i); else this.grid.set(newKey, [i]);
      }
      this.xy[i*2] = x; this.xy[i*2+1] = y; lamp.deck = h;
      this.nearAt.x = Infinity;
    }
  }
  private lightScene = new THREE.Scene();
  private lightCam = new THREE.Camera();
  private lights: THREE.InstancedBufferGeometry;
  private carData = new Float32Array(MAX_CARS * 8);
  private carMap = new THREE.DataTexture(this.carData, MAX_CARS, 2, THREE.RGBAFormat, THREE.FloatType);
  private carGrid = new Map<number, number[]>();
  private carZ: number[] = [];
  private carIndex = new Map<LitCar, number>();
  private postIndex = new Map<Post, number>();
  // The boxes in the way (cars first, in their order): x, y, and how far one reaches from its middle.
  private blocks = 0;
  private blockAt = new Float32Array(MAX_CARS * 3);
  private pickIds = new Float32Array(NEAR_CARS);
  private pickD = new Float32Array(NEAR_CARS);
  private carsA: THREE.InstancedBufferAttribute; // the boxes near it (indices, -1 for none)
  private carsB: THREE.InstancedBufferAttribute;
  private carsC: THREE.InstancedBufferAttribute;
  private at: THREE.InstancedBufferAttribute; // x, z, ground height, 0 round / 1 beam (+ 2 in the second map)
  private shape: THREE.InstancedBufferAttribute; // direction x, z, length (or radius), width
  private colour: THREE.InstancedBufferAttribute; // (and the height of the light over the ground)
  private view = { value: new THREE.Vector4() };
  private nearSaved = new THREE.Vector4(); // (the first map's view, while the near one is drawn)
  // The lamps with shadows of their own (CLOSE): each slot's lamp (-1 for none), how far it
  // has faded in, and its shadow camera; their pools again, by themselves, for the light
  // their boxes keep off (the right half of LAMP_MAP_NEAR: `kept`, its instances' data the
  // same as theirs).
  private close: CloseShadows | null = null;
  private slots = Array.from({ length: CLOSE.count }, () => ({ lamp: -1, weight: 0, cam: new THREE.PerspectiveCamera(120, 1, 0.2, 12) }));
  private closeAt = 0;
  private closeDrawn = -Infinity;
  private closeLamps = '';
  private slotAt = new Int32Array(CLOSE.count);
  private roiAt: [number, number] = [0, 0]; // (the circle's middle, the game's x and y)
  private kept:THREE.InstancedBufferGeometry | null = null;
  private keptScene = new THREE.Scene();
  private models: THREE.InstancedMesh[] = [];
  private banners: THREE.InstancedMesh[] = []; // (lampBanners.ts: one a design)
  private closeLanterns = new CloseLanterns();
  street(on: boolean) {
    if (this.closeLanterns.street === on) return;
    this.closeLanterns.street = on; this.nearAt.x = Infinity;
  }
  private streets = new Map<number, Map<string, number[]>>();
  // A generated lamp stays on its named deck, even above another deck.
  support?: (x: number, y: number, level: number) => number;
  // Each tile's streets on bridges: a lamp where one's carriageway is belongs to the street under it (onBridgeRoad).
  private bridgeWays = new Map<string, Street[]>();
  private facing = new Map<number, number>(); // a lamp → the way (radians) its arm points
  glows: THREE.InstancedMesh; // (read by the streaks, streaks.ts)
  private near: number[] = []; // the lamps round the camera
  private nearAt = { x: Infinity, y: Infinity, r: 0, asked: 0, t: 0 }; // r: the radius gathered, asked: the one asked for
  private dummy = new THREE.Object3D();
  private c = new THREE.Color();
  // The lamps on poles are posts a car can knock over (posts.ts): each one's, and until
  // when one is falling (performance.now), which has it drawn afresh every frame.
  private posts: (Post | undefined)[] = [];
  private falling = 0;
  private tilt = new THREE.Quaternion();
  private axis = new THREE.Vector3();

  // `deck(x, y, within)`: the height of a bridge's deck at a point or within so many metres of it, null where there's none.
  constructor(scene: THREE.Scene, renderer: THREE.WebGLRenderer, area: string, height: (x: number, y: number) => number, deck: (x: number, y: number, within: number) => number | null = () => null) {
    this.renderer = renderer;
    this.height = height;
    this.deck = deck;
    this.fx = new LightFx(scene);
    const size = LAMP_SIZE.value;
    const target = (n = size) => new THREE.WebGLRenderTarget(n, n, { type: THREE.HalfFloatType, depthBuffer: false, magFilter: THREE.LinearFilter, minFilter: THREE.LinearFilter });
    this.target = target();
    this.targetHigh = target();
    this.targetOpen = target(size / 4);
    this.targetNear = new THREE.WebGLRenderTarget(size, size / 2, { type: THREE.HalfFloatType, depthBuffer: false, magFilter: THREE.LinearFilter, minFilter: THREE.LinearFilter });
    LAMP_MAP.value = this.target.texture;
    LAMP_MAP_HIGH.value = this.targetHigh.texture;
    LAMP_MAP_OPEN.value = this.targetOpen.texture;
    LAMP_MAP_NEAR.value = this.targetNear.texture;
    // By day nothing draws into the maps, so the materials would bind them as plain textures.
    // When the lamps first come on, WebGPU sets the target up and replaces that texture,
    // the materials keep pointing at the destroyed one, and every frame after fails.
    // Setting the targets up now, before anything binds them, avoids that.
    this.wipe();

    // The pools of light, one instanced quad each.
    const quad = new THREE.InstancedBufferGeometry();
    quad.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0]), 3));
    quad.setIndex([0, 1, 2, 0, 2, 3]);
    // (No DynamicDrawUsage: three.js's WebGPU renderer sends such a buffer whole every frame, needed or not.)
    this.at = new THREE.InstancedBufferAttribute(new Float32Array(MAX_LIGHTS * 4), 4);
    this.shape = new THREE.InstancedBufferAttribute(new Float32Array(MAX_LIGHTS * 4), 4);
    this.colour = new THREE.InstancedBufferAttribute(new Float32Array(MAX_LIGHTS * 4), 4);
    this.carsA = new THREE.InstancedBufferAttribute(new Float32Array(MAX_LIGHTS * 4), 4);
    this.carsB = new THREE.InstancedBufferAttribute(new Float32Array(MAX_LIGHTS * 4), 4);
    this.carsC = new THREE.InstancedBufferAttribute(new Float32Array(MAX_LIGHTS * 4), 4);
    this.carMap.minFilter = this.carMap.magFilter = THREE.NearestFilter;
    quad.setAttribute('iCarsA', this.carsA);
    quad.setAttribute('iCarsB', this.carsB);
    quad.setAttribute('iCarsC', this.carsC);
    quad.setAttribute('iAt', this.at);
    quad.setAttribute('iShape', this.shape);
    quad.setAttribute('iColour', this.colour);
    quad.instanceCount = 0;
    this.lights = quad;
    // (The legacy renderer's pools: one map for every light, and the first eight boxes.)
    const pools = new THREE.Mesh(quad, poolsBy ? poolsBy(this.view, this.carMap, 0) : new THREE.ShaderMaterial({
      uniforms: { uView: this.view, uCars: { value: this.carMap }, uShadow: LAMP_SHADOWS, uRef: LAMP_REF },
      vertexShader: /* glsl */ `
        attribute vec4 iAt; attribute vec4 iShape; attribute vec4 iColour;
        attribute vec4 iCarsA; attribute vec4 iCarsB;
        uniform vec4 uView;
        varying vec2 vL; varying vec3 vC; varying float vH; varying float vBeam;
        varying vec2 vP; varying vec3 vLamp; varying vec4 vCa; varying vec4 vCb; varying float vU;
        void main() {
          vec2 dir = iShape.xy, side = vec2(-dir.y, dir.x), q = position.xy, off;
          // (4 added: a spot, a round pool whose light comes from the point dir away from its centre.)
          float spot = step(3.5, iAt.w), beam = mod(iAt.w - 4. * spot, 2.);
          if (spot > .5) { vL = q; off = q * iShape.z; }
          else if (beam > .5) { vL = vec2(q.x * .5 + .5, q.y); off = dir * vL.x * iShape.z + side * q.y * iShape.w; }
          else { vL = q; off = dir * q.x * iShape.z + side * q.y * iShape.w; }
          // A street lamp's pool (one up on a head, see POOL): its reach over the head's height.
          vU = spot + beam < .5 && iColour.a > 2.9 ? sqrt(iShape.z * iShape.w) / (iColour.a * ${POOL.height.toFixed(2)}) : 0.;
          vC = iColour.rgb; vH = iAt.z; vBeam = beam + 2. * spot;
          vP = iAt.xy + off; vLamp = vec3(iAt.x + spot * dir.x, iAt.z + iColour.a, iAt.y + spot * dir.y); vCa = iCarsA; vCb = iCarsB;
          gl_Position = vec4((iAt.xy + off - uView.xy) * uView.zw, 0., 1.);
        }`,
      fragmentShader: /* glsl */ `
        varying vec2 vL; varying vec3 vC; varying float vH; varying float vBeam;
        varying vec2 vP; varying vec3 vLamp; varying vec4 vCa; varying vec4 vCb; varying float vU;
        uniform sampler2D uCars; uniform float uShadow; uniform vec4 uRef;
        // How much box i keeps the light from the ground point p (0..1): the ray from the
        // lamp to the point through the box, the edge softer the further the shadow falls
        // behind it; or, for the cheap version, closeness to the box's outline.
        // How far the ray O + D t runs through a box from lo to hi (the car's own axes), its
        // corners in plan rounded off by r (where the stretch is centred in a corner the
        // rounding cuts away it counts for nothing), and in y where it leaves the box.
        vec2 through(vec3 O, vec3 D, vec3 lo, vec3 hi, float r) {
          vec3 t1 = (lo - O) / D, t2 = (hi - O) / D;
          vec3 tn = min(t1, t2), tf = max(t1, t2);
          float t0 = max(max(max(tn.x, tn.y), tn.z), 0.), t3 = min(min(min(tf.x, tf.y), tf.z), 1.);
          vec3 m = O + D * (t0 + t3) * .5;
          vec2 half_ = (hi.xz - lo.xz) * .5, c = abs(m.xz - (hi.xz + lo.xz) * .5);
          float keep = r > 0. ? 1. - smoothstep(-.06, .06, length(max(c - half_ + r, 0.)) - r) : 1.;
          return vec2(max(t3 - t0, 0.) * length(D) * keep, t3);
        }
        // The light kept off by a stretch that long, the edge softer the further the shadow
        // falls behind (t3 where the ray leaves).
        float blocked(vec2 s, float len) { return .92 * smoothstep(0., max(uRef.z, .2 + .06 * (1. - s.y) * len), s.x); }
        float cover(float id, vec2 p) {
          if (id < -.5) return 0.;
          int i = int(id + .5);
          vec4 a = texelFetch(uCars, ivec2(i, 0), 0), b = texelFetch(uCars, ivec2(i, 1), 0);
          vec2 sd = vec2(-a.w, a.z);
          // (A car's box comes with its half length negative: CAR_SHAPED; a person's with its
          // half width, and a two-wheeler's frame with both: PERSON_SHAPED.)
          float frame = step(b.x, 0.) * step(b.y, 0.), car = step(b.x, 0.) - frame, person = step(b.y, 0.) - frame;
          float hl = abs(b.x), hw = abs(b.y), r = car * ${CAR_SHAPED.corner.toFixed(2)} + person * min(hl, hw);
          // (The open map: only what stands taller than the light, see LAMP_MAP_OPEN.)
          if (uShadow < -1.5 && vLamp.y >= b.z) return 0.;
          if (abs(uShadow) < 1.5) {
            vec2 o = p - a.xy, l = vec2(dot(o, a.zw), dot(o, sd));
            float d = length(max(abs(l) - vec2(hl, hw) + r, 0.)) - r;
            return .55 * (1. - smoothstep(0., 1.2, d)) * (1. - smoothstep(1.5, 3., abs(vH - b.w)));
          }
          vec2 o = vLamp.xz - a.xy, e = p - a.xy;
          vec3 O = vec3(dot(o, a.zw), vLamp.y - b.w, dot(o, sd));
          vec3 D = vec3(dot(e, a.zw), vH - b.w, dot(e, sd)) - O;
          D += vec3(1e-4) * (step(0., D) * 2. - 1.);
          float H = b.z - b.w, len = length(D);
          if (car + person < .5) return (1. - ${(1 - PERSON_SHAPED.frame).toFixed(2)} * frame) * blocked(through(O, D, vec3(-hl, .12, -hw), vec3(hl, H, hw), 0.), len);
          // A car: the body up to the windows, and the cabin on it, shorter and narrower; a
          // person: the body up to the shoulders, and the head. The ray's stretches through
          // the two add up, as through one solid car or person.
          float belt = H * (person > .5 ? ${PERSON_SHAPED.shoulders.toFixed(2)} : ${CAR_SHAPED.belt.toFixed(2)});
          vec2 body = through(O, D, vec3(-hl, .12 * car, -hw), vec3(hl, belt, hw), r);
          vec2 top = person > .5
            ? through(O, D, vec3(-hl * ${PERSON_SHAPED.head[0].toFixed(2)}, belt, -hw * ${PERSON_SHAPED.head[1].toFixed(2)}), vec3(hl * ${PERSON_SHAPED.head[0].toFixed(2)}, H, hw * ${PERSON_SHAPED.head[1].toFixed(2)}), min(hl * ${PERSON_SHAPED.head[0].toFixed(2)}, hw * ${PERSON_SHAPED.head[1].toFixed(2)}))
            : through(O, D, vec3(-hl * ${CAR_SHAPED.cabin[0].toFixed(2)}, belt, -hw * ${CAR_SHAPED.narrow.toFixed(2)}), vec3(hl * ${CAR_SHAPED.cabin[1].toFixed(2)}, H, hw * ${CAR_SHAPED.narrow.toFixed(2)}), r * .6);
          return blocked(vec2(body.x + top.x, max(body.y, top.y)), len);
        }
        void main() {
          float f;
          if (vBeam > 1.5) {
            f = 1. - smoothstep(.45, 1., length(vL));
            f *= f;
          } else if (vBeam > .5) {
            float t = vL.x, a = abs(vL.y) / (.25 + .75 * t);
            f = (1. - t) * (1. - t) * smoothstep(1., .35, a) * smoothstep(0., .1, t);
          } else {
            float d = dot(vL, vL);
            if (vU > 0.) {
              float e = 1. + d * vU * vU;
              f = ${POOL.peak.toFixed(2)} * inversesqrt(e) / e * (1. - smoothstep(.5, 1., d));
            } else f = d < 1. ? (1. - d) * (1. - d) : 0.;
          }
          if (f < .002) discard;
          if ((uShadow > .5 || uShadow < -1.5) && vCa.x > -.5) {
            float c = 0.;
            for (int k = 0; k < 4; k++) c = max(c, max(cover(vCa[k], vP), cover(vCb[k], vP)));
            f *= 1. - c;
          }
          gl_FragColor = vec4(vC * f, (vH - uRef.x) * dot(vC, vec3(.3, .59, .11)) * f);
        }`,
      blending: THREE.CustomBlending, blendEquation: THREE.AddEquation, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor,
      depthTest: false, depthWrite: false,
    }));
    pools.frustumCulled = false;
    this.lightScene.add(pools);
    // The same lights again for the second map (a material of its own: which map a light
    // belongs in is decided in its shader).
    if (poolsBy) {
      const high = new THREE.Mesh(quad, poolsBy(this.view, this.carMap, 1));
      high.frustumCulled = false;
      this.highScene.add(high);
    }
    if (closeBy && poolsBy) {
      this.close = closeBy(renderer, scene);
      CLOSE_MAP.value = this.close.texture;
      // The slots' lamps' pools by themselves, giving the light their boxes keep off (layer 2).
      const kept = this.kept = new THREE.InstancedBufferGeometry();
      kept.setAttribute('position', quad.getAttribute('position'));
      kept.setIndex(quad.getIndex());
      for (const name of ['iAt', 'iShape', 'iColour', 'iCarsA', 'iCarsB', 'iCarsC']) kept.setAttribute(name, new THREE.InstancedBufferAttribute(new Float32Array(CLOSE.count * 4), 4));
      kept.instanceCount = 0;
      const pools = new THREE.Mesh(kept, poolsBy(this.view, this.carMap, 2));
      pools.frustumCulled = false;
      this.keptScene.add(pools);
    }

    // Poles with a head, and the heads' glow at night.
    const poleMaterial = new THREE.MeshLambertMaterial({ vertexColors: true });
    poleMaterial.onBeforeCompile = (sh) => lampLit(sh);
    // (Its own key: banners, terraces and umbrellas share lamp-pole's program, unworn.)
    poleMaterial.customProgramCacheKey = () => 'lamp-pole-worn';
    worn(galvanised(poleMaterial), LAMP_POLE_WEAR);
    this.models = MODELS.map((m, index) => {
      const mesh = mirrored(new THREE.InstancedMesh(m.make(), poleMaterial, MAX_POLES));
      if (index === modelOf(ON_PARAPET,0)) mesh.layers.enable(RIVER_MODEL_LAYER);
      mesh.count = 0;
      mesh.frustumCulled = false;
      return mesh;
    });
    const glow = new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2);
    this.glows = new THREE.InstancedMesh(glow, glowsBy ? glowsBy() : new THREE.ShaderMaterial({
      uniforms: { uOn: LAMP_ON },
      vertexShader: /* glsl */ `
        varying vec2 vUv; varying vec3 vC;
        void main() { vUv = uv * 2. - 1.; vC = instanceColor; gl_Position = projectionMatrix * modelViewMatrix * instanceMatrix * vec4(position, 1.); }`,
      fragmentShader: /* glsl */ `
        uniform float uOn; varying vec2 vUv; varying vec3 vC;
        void main() {
          float d = length(vUv);
          float f = smoothstep(1., .0, d); f = f * f * .5 + smoothstep(.16, .08, d);
          gl_FragColor = vec4(vC * f * uOn, 1.);
        }`,
      blending: THREE.AdditiveBlending, depthWrite: false, transparent: true,
    }), MAX_POLES * 2);
    this.glows.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(MAX_POLES * 2 * 3), 3);
    this.glows.count = 0;
    this.glows.frustumCulled = false;
    this.glows.renderOrder = 5;
    mirroredGlow(this.glows);
    // The cables of the hung lamps near the camera: HALVES lines a side, two sides each.
    const cableGeometry = new THREE.BufferGeometry();
    cableGeometry.setAttribute('position', new THREE.BufferAttribute(new Float32Array(MAX_HUNG * 2 * HALVES * 2 * 3), 3));
    cableGeometry.setDrawRange(0, 0);
    this.cables = new THREE.LineSegments(cableGeometry, new THREE.LineBasicMaterial({ color: '#1d1f20', transparent: true, opacity: 0.85 }));
    this.cables.frustumCulled = false;
    this.banners = bannerMeshes(MAX_POLES, lampLit);
    scene.add(...this.models, ...this.banners, this.glows, this.cables);

    const lamps = fetchBinary(dataUrl(area, 'lamps.bin.gz'), true).then((buf) => {
      if (!buf) return;
      const n = new DataView(buf).getUint32(0, true);
      const xy = new Float32Array(buf.slice(4, 4 + n * 8)), kind = new Uint8Array(buf, 4 + n * 8, n);
      for (let i = 0; i < n; i++) {
        const k = kind[i] === PAIRED_CABLE ? HUNG : kind[i], x = xy[i * 2], y = xy[i * 2 + 1];
        if (kind[i] === PAIRED_CABLE && !this.cablePairs.has(i) && kind[i + 1] === PAIRED_CABLE) {
          this.cablePairs.set(i, i + 1);
          this.cablePairs.set(i + 1, -1);
        }
        const at = this.place && (k === 4 || KINDS[k].head) ? this.place(x, y, k === 4) : undefined;
        // A lamp left out keeps its index (an empty slot), so the survey's indices still line up.
        if (at === null) { const j = this.kind.length; this.kind[j] = -1; this.xy[j * 2] = this.xy[j * 2 + 1] = NaN; }
        else if (at) this.parapetLamps.set(this.add(at[0], at[1], ON_PARAPET), { x: at[0], y: at[1] });
        else this.add(x, y, k);
      }
      this.surveyed = n;
      this.alignParapetLamps();
    }).catch(() => {});
    const lit = fetchBinary(dataUrl(area, 'lit.bin.gz'), true).then((buf) => { if (buf) this.lit = litStreets(buf); }).catch(() => {});
    void Promise.all([lamps, lit]).finally(() => {
      this.loaded = true;
      for (const [key, [edges, walls, paths, tracks]] of this.waiting) this.fill(key, edges, walls, paths, tracks);
      this.waiting.clear();
      this.nearAt.x = Infinity;
    });
  }

  // The maps cleared (and made on the GPU, at their size).
  private wipe() {
    const renderer = this.renderer, before = renderer.getRenderTarget(), clear = renderer.getClearColor(this.c).getHex(), alpha = renderer.getClearAlpha();
    renderer.setClearColor(0x000000, 0);
    for (const t of [this.target, this.targetHigh, this.targetOpen, this.targetNear]) {
      renderer.setRenderTarget(t);
      renderer.clear(true, false, false);
    }
    renderer.setRenderTarget(before);
    renderer.setClearColor(clear, alpha);
  }

  // `z`: the height it stands at, where that's known and matters (on a bridge).
  private add(x: number, y: number, kind: number, z = NaN, tile?: LampTile) {
    const i = this.free.pop() ?? this.kind.length;
    const k = this.key(x, y);
    let list = this.grid.get(k);
    if (!list) this.grid.set(k, list = []);
    if (KINDS[kind].pole) {
      // Knocked over, a loose body (looseFurniture.launch): a pole of its height, thrown,
      // tumbling and coming to rest however it lands; its light goes out.
      const post: Post = { x, y, z, r: 0.15, tough: 5, give: 0.2, down: null, knocked: (p, speed) => {
        const ground = Number.isNaN(p.z) ? this.height(x, y) : p.z, tall = KINDS[kind].head;
        looseFurniture.launch({
          tile: 'lamp:' + i, from: [x, y], middle: new THREE.Vector3(x, ground + tall / 2, -y), half: new THREE.Vector3(0.18, tall / 2, 0.18),
          mass: LAMP_MASS, sound: 'post', ground, ang: p.down!.ang, speed, keep: 0.5,
          put: (moved) => { (p.moved ??= new THREE.Matrix4()).copy(moved); this.falling = performance.now() + 300; this.nearAt.x = Infinity; },
        });
      } };
      this.posts[i] = post;
      posts.add(post);
    }
    list.push(i);
    this.xy[i * 2] = x; this.xy[i * 2 + 1] = y;
    this.kind[i] = kind;
    // Generated lamps have the same model/colour after a return, even if another
    // tile used their old slots. The survey retains its original index-based look.
    this.seeds[i] = tile ? x * 0.754877666 + y * 0.569840296 : i;
    tile?.lamps.add(i);
    if (tile) this.generatedOwners.set(i, new Set([tile]));
    return i;
  }

  private refreshPairedCable(i: number, anchors: Iterable<number[]>) {
    // The street can run along a tile seam, with only one wall in each tile.
    const combined = [NaN, NaN, NaN, NaN];
    for (const points of anchors) {
      for (let side = 0; side < 4; side += 2) {
        if (!Number.isFinite(combined[side]) && Number.isFinite(points[side])) {
          combined[side] = points[side];
          combined[side + 1] = points[side + 1];
        }
      }
    }
    if (Number.isFinite(combined[0]) && Number.isFinite(combined[2])) this.hung.set(i, combined);
    else this.hung.delete(i);
  }

  // Whether a point is on the carriageway of a street on a bridge (half a metre in from its edge).
  private onBridgeRoad(x: number, y: number) {
    for (const ways of this.bridgeWays.values()) for (const e of ways) {
      const reach = (e.width ?? 7) / 2 - 0.5;
      for (let i = 1; i < e.pts.length; i++) {
        const [ax, ay] = e.pts[i - 1], [bx, by] = e.pts[i], dx = bx - ax, dy = by - ay;
        const u = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy || 1)));
        if (Math.hypot(x - ax - dx * u, y - ay - dy * u) < reach) return true;
      }
    }
    return false;
  }

  // Retire the same tiles as the street graphs, including work waiting on lamp data.
  forget(keys: string[]) {
    const gone = new Set<LampTile>();
    for (const key of keys) {
      this.waiting.delete(key);
      this.bridgeWays.delete(key);
      const tile = this.tiles.get(key);
      if (!tile) continue;
      gone.add(tile);
      this.tiles.delete(key);
      for (const cell of tile.cells) {
        const list = this.streets.get(cell)!;
        list.delete(key);
        if (!list.size) this.streets.delete(cell);
      }
      for (const i of tile.hung) {
        const owners = this.surveyCables.get(i)!;
        owners.delete(tile);
        if (!owners.size) { this.surveyCables.delete(i); this.hung.delete(i); }
        else if (this.cablePairs.has(i)) this.refreshPairedCable(i, owners.values());
        else this.hung.set(i, owners.values().next().value!);
      }
      for (const i of tile.lamps) {
        const owners = this.generatedOwners.get(i)!;
        owners.delete(tile);
        if (owners.size) continue;
        this.generatedOwners.delete(i);
        const key = this.key(this.xy[i * 2], this.xy[i * 2 + 1]);
        const list = this.grid.get(key)!;
        list.splice(list.indexOf(i), 1);
        if (!list.length) this.grid.delete(key);
        const post = this.posts[i];
        if (post) { posts.remove(post); looseFurniture.dropBodies('lamp:' + i); }
        this.posts[i] = undefined;
        this.hung.delete(i);
        this.kind[i] = -1;
        this.xy[i * 2] = this.xy[i * 2 + 1] = NaN;
        this.rise[i] = 0; this.high[i] = false;
        this.free.push(i);
      }
    }
    this.spots = this.spots.filter((spot) => !gone.has(spot.tile));
    this.facing.clear();
    this.nearAt.x = Infinity;
  }

  // `below`: only the lamps before this one (the map's own: `surveyed`).
  private lampWithin(x: number, y: number, r: number, below = Infinity, tile?: LampTile) {
    for (let cx = Math.floor((x - r) / CELL); cx <= Math.floor((x + r) / CELL); cx++) {
      for (let cy = Math.floor((y - r) / CELL); cy <= Math.floor((y + r) / CELL); cy++) {
        const list = this.grid.get((cx + 2048) * 4096 + cy + 2048);
        if (list) for (const i of list) if (i < below && Math.hypot(this.xy[i * 2] - x, this.xy[i * 2 + 1] - y) < r) {
          // Overlapping street tiles may both rely on one generated lamp. Retain
          // it until the last such tile leaves, including its post and cables.
          if (tile && i >= this.surveyed) {
            this.generatedOwners.get(i)!.add(tile);
            tile.lamps.add(i);
          }
          return true;
        }
      }
    }
    return false;
  }

  // Streets as their tiles load: lamps hung over the unlit stretches, on cables to the
  // buildings either side (`buildings`: their outlines; a stretch with none is left dark).
  // `paths`: the footpaths that came with them; `tracks`: the tram tracks, which the
  // map's hung lamps follow too where no car may drive (Lidická).
  fill(key: string, edges: Street[], buildings: [number, number][][], paths: Street[] = [], tracks: [number, number][][] = []) {
    if (!this.loaded) { this.waiting.set(key, [edges, buildings, paths, tracks]); return; }
    if (this.tiles.has(key)) return;
    this.bridgeWays.set(key, edges.flatMap(e => byLevel(e)
      .filter(p => (p.level === undefined ? e.bridge : p.level > 0) && p.pts.length > 1)
      .map(p => ({ ...e, pts: p.pts }))));
    const tile: LampTile = { cells: new Set(), lamps: new Set(), hung: new Set() };
    this.tiles.set(key, tile);
    const cells = new Map<number, Seg[]>();
    for (const ring of buildings) {
      for (let i = 0; i < ring.length; i++) {
        const [ax, ay] = ring[i], [bx, by] = ring[(i + 1) % ring.length];
        const s = { ax, ay, bx, by };
        for (let cx = Math.floor(Math.min(ax, bx) / CELL); cx <= Math.floor(Math.max(ax, bx) / CELL); cx++) {
          for (let cy = Math.floor(Math.min(ay, by) / CELL); cy <= Math.floor(Math.max(ay, by) / CELL); cy++) {
            const k = this.key(cx * CELL, cy * CELL);
            const list = cells.get(k);
            if (list) list.push(s); else cells.set(k, [s]);
          }
        }
      }
    }
    const near = (x: number, y: number) => {
      const out = new Set<Seg>();
      for (let cx = Math.floor((x - WALL) / CELL); cx <= Math.floor((x + WALL) / CELL); cx++) {
        for (let cy = Math.floor((y - WALL) / CELL); cy <= Math.floor((y + WALL) / CELL); cy++) {
          for (const s of cells.get(this.key(cx * CELL, cy * CELL)) ?? []) out.add(s);
        }
      }
      return [...out];
    };
    for (const e of edges) {
      if (e.tunnel) continue;
      for (let i = 1; i < e.pts.length; i++) {
        const [ax, ay] = e.pts[i - 1], [bx, by] = e.pts[i];
        for (let cx = Math.floor((Math.min(ax, bx) - REACH_ARM) / STREET_CELL); cx <= Math.floor((Math.max(ax, bx) + REACH_ARM) / STREET_CELL); cx++) {
          for (let cy = Math.floor((Math.min(ay, by) - REACH_ARM) / STREET_CELL); cy <= Math.floor((Math.max(ay, by) + REACH_ARM) / STREET_CELL); cy++) {
            const k = (cx + 4096) * 8192 + cy + 4096;
            let owners = this.streets.get(k);
            if (!owners) this.streets.set(k, owners = new Map());
            const list = owners.get(key);
            if (list) list.push(ax, ay, bx, by); else owners.set(key, [ax, ay, bx, by]);
            tile.cells.add(k);
          }
        }
      }
    }
    // The map's hung lamps by these streets: cables across the street to the first wall each way.
    for (const e of [...edges, ...tracks.map((pts) => ({ pts }))]) {
      for (let i = 1; i < e.pts.length; i++) {
        const [ax, ay] = e.pts[i - 1], [bx, by] = e.pts[i], ex = bx - ax, ey = by - ay, len = Math.hypot(ex, ey) || 1;
        for (let cx = Math.floor((Math.min(ax, bx) - HANG_REACH) / CELL); cx <= Math.floor((Math.max(ax, bx) + HANG_REACH) / CELL); cx++) {
          for (let cy = Math.floor((Math.min(ay, by) - HANG_REACH) / CELL); cy <= Math.floor((Math.max(ay, by) + HANG_REACH) / CELL); cy++) {
            for (const j of this.grid.get((cx + 2048) * 4096 + cy + 2048) ?? []) {
              if (j >= this.surveyed || this.kind[j] !== HUNG || tile.hung.has(j)) continue;
              const partner = this.cablePairs.get(j);
              if (partner === -1) continue;
              const lx = this.xy[j * 2], ly = this.xy[j * 2 + 1];
              const x = partner === undefined ? lx : (lx + this.xy[partner * 2]) / 2;
              const y = partner === undefined ? ly : (ly + this.xy[partner * 2 + 1]) / 2;
              const t = ((x - ax) * ex + (y - ay) * ey) / (len * len);
              if (t < 0 || t > 1 || Math.abs((x - ax) * ey - (y - ay) * ex) / len > HANG_REACH) continue;
              const across = partner === undefined ? len : Math.hypot(lx - x, ly - y);
              const nx = partner === undefined ? -ey / len : (lx - x) / across;
              const ny = partner === undefined ? ex / len : (ly - y) / across;
              const walls = near(x, y);
              const l = cast(walls, x, y, nx, ny, WALL), r = cast(walls, x, y, -nx, -ny, WALL);
              if (partner === undefined ? !Number.isFinite(l) || !Number.isFinite(r) : !Number.isFinite(l) && !Number.isFinite(r)) continue;
              const anchors = [
                Number.isFinite(l) ? x + nx * l : NaN, Number.isFinite(l) ? y + ny * l : NaN,
                Number.isFinite(r) ? x - nx * r : NaN, Number.isFinite(r) ? y - ny * r : NaN,
              ];
              let owners = this.surveyCables.get(j);
              if (!owners) this.surveyCables.set(j, owners = new Map());
              owners.set(tile, anchors);
              if (partner !== undefined) this.refreshPairedCable(j, owners.values());
              else if (!this.hung.has(j)) this.hung.set(j, anchors);
              tile.hung.add(j);
            }
          }
        }
      }
    }
    for (const e of edges) {
      if (UNLIT.has(e.hw)) continue;
      let next = SPACING / 2;
      for (let i = 1, s = 0, side = 1; i < e.pts.length; i++) {
        const [ax, ay] = e.pts[i - 1], [bx, by] = e.pts[i], len = Math.hypot(bx - ax, by - ay);
        for (; next <= s + len; next += SPACING) {
          const t = (next - s) / len, x = ax + (bx - ax) * t, y = ay + (by - ay) * t;
          if (this.lampWithin(x, y, REACH, Infinity, tile)) continue;
          const nx = -(by - ay) / len, ny = (bx - ax) / len;
          // On a bridge the utility map often has none either: lamps on posts along its
          // edges, one side then the other.
          // (Put up once the deck there has loaded: see gather.)
          const level = spanLevel(e.levels, next) ?? e.level;
          if (level === undefined ? e.tunnel : level < 0) continue;
          if (level === undefined ? e.bridge : level > 0) {
            if (this.lit && litAt(this.lit, x, y) === 0) continue;
            this.spots.push({ x, y, nx: nx * side, ny: ny * side, tile, level });
            side = -side;
            continue;
          }
          // Across the street, to the first wall each way.
          const walls = near(x, y);
          const l = cast(walls, x, y, nx, ny, WALL), r = cast(walls, x, y, -nx, -ny, WALL);
          if (!this.lit) {
            if (!Number.isFinite(l) || !Number.isFinite(r)) continue;
          } else {
            const lit = litAt(this.lit, x, y); // (1: by its tag; more: by the rules)
            if (lit < 1) continue;
            if (!(l + r <= (lit > 1 ? SPAN_INFERRED : SPAN))) {
              // Too wide to hang one over, or open on a side: lamps on poles where the survey
              // has none, on the kerb of the side with more room.
              if (this.lampWithin(x, y, UNSURVEYED, this.surveyed)) continue;
              const out = Math.max(e.width ?? 0, 4) / 2 + 1, s = l < out + 1 && r >= out + 1 ? -1 : 1;
              if (Math.min(s > 0 ? l : r, WALL) < out + 1) continue;
              this.add(x + nx * out * s, y + ny * out * s, 0, NaN, tile);
              continue;
            }
          }
          const j = this.add(x, y, HUNG, NaN, tile);
          this.hung.set(j, [x + nx * l, y + ny * l, x - nx * r, y - ny * r]);
        }
        s += len;
      }
    }
    // Paths (an estate's, a park's): lit ones the survey has no lamps on get small lamps
    // on posts beside them.
    if (this.lit) for (const e of paths) {
      if (e.tunnel || e.bridge || !PATHS.has(e.hw)) continue;
      let next = SPACING / 2;
      for (let i = 1, s = 0; i < e.pts.length; i++) {
        const [ax, ay] = e.pts[i - 1], [bx, by] = e.pts[i], len = Math.hypot(bx - ax, by - ay);
        for (; next <= s + len; next += SPACING) {
          const t = (next - s) / len, x = ax + (bx - ax) * t, y = ay + (by - ay) * t;
          if (this.lampWithin(x, y, REACH, Infinity, tile) || this.lampWithin(x, y, UNSURVEYED, this.surveyed) || litAt(this.lit, x, y) < 1) continue;
          const nx = -(by - ay) / len, ny = (bx - ax) / len, out = Math.max(e.width ?? 0, 2) / 2 + 0.6;
          const walls = near(x, y);
          const side = cast(walls, x, y, nx, ny, WALL) >= out + 1 ? 1 : cast(walls, x, y, -nx, -ny, WALL) >= out + 1 ? -1 : 0;
          if (side) this.add(x + nx * out * side, y + ny * out * side, PATH_LAMP, NaN, tile);
        }
        s += len;
      }
    }
    this.facing.clear();
    this.nearAt.x = Infinity;
  }

  // The way from a lamp to the nearest street within reach (radians, the map's x and y),
  // once a street is known; until then whichever way.
  private face(i: number, x: number, y: number) {
    const known = this.facing.get(i);
    if (known !== undefined) return known;
    const list = this.streets.get((Math.floor(x / STREET_CELL) + 4096) * 8192 + Math.floor(y / STREET_CELL) + 4096);
    let best = REACH_ARM, ang: number | undefined;
    if (list) for (const segments of list.values()) {
      for (let j = 0; j < segments.length; j += 4) {
        const ax = segments[j], ay = segments[j + 1], ex = segments[j + 2] - ax, ey = segments[j + 3] - ay;
        const t = Math.max(0, Math.min(1, ((x - ax) * ex + (y - ay) * ey) / (ex * ex + ey * ey || 1)));
        const dx = ax + ex * t - x, dy = ay + ey * t - y, d = Math.hypot(dx, dy);
        if (d < best) { best = d; ang = Math.atan2(dy, dx); }
      }
    }
    if (ang === undefined) return hash(this.seeds[i]) * Math.PI * 2;
    this.facing.set(i, ang);
    return ang;
  }

  private key(x: number, y: number) { return (Math.floor(x / CELL) + 2048) * 4096 + Math.floor(y / CELL) + 2048; }

  // The lamps within r of (x, y), again once the camera has moved on, and every few
  // seconds for the heights of tiles that have loaded since.
  private gather(x: number, y: number, r: number, now: number) {
    const a = this.nearAt;
    if (Math.hypot(x - a.x, y - a.y) < 25 && r + 25 <= a.r && r > a.asked * 0.6 && now - a.t < 3000 && performance.now() > this.falling) return;
    const R = r * 1.25 + 40;
    Object.assign(a, { x, y, r: R, asked: r, t: now });
    // The bridges' lamps whose deck is there now: at its edge, on the side chosen.
    const spots = this.spots;
    for (let j = spots.length - 1; j >= 0; j--) {
      const { x: sx, y: sy, nx, ny, tile, level } = spots[j];
      if (Math.abs(sx - x) > R || Math.abs(sy - y) > R) continue;
      const at = (x: number, y: number) => {
        if (level === undefined || !this.support) return this.deck(x, y, 0);
        const h = this.support(x, y, level);
        return Number.isFinite(h) ? h : null;
      };
      const h = at(sx, sy);
      if (h === null) continue;
      spots.splice(j, 1);
      if (this.lampWithin(sx, sy, REACH, Infinity, tile)) continue;
      let out = 0;
      while (out < 16 && at(sx + nx * (out + 0.5), sy + ny * (out + 0.5)) !== null) out += 0.5;
      out = Math.max(0, out - 0.6);
      const xPost = sx + nx * out, yPost = sy + ny * out;
      this.add(xPost, yPost, ON_BRIDGE, at(xPost, yPost) ?? h, tile);
    }
    this.near.length = 0;
    for (let cx = Math.floor((x - R) / CELL); cx <= Math.floor((x + R) / CELL); cx++) {
      for (let cy = Math.floor((y - R) / CELL); cy <= Math.floor((y + R) / CELL); cy++) {
        const list = this.grid.get((cx + 2048) * 4096 + cy + 2048);
        if (list) for (const i of list) if (Math.abs(this.xy[i * 2] - x) < R && Math.abs(this.xy[i * 2 + 1] - y) < R) this.near.push(i);
      }
    }
    if (this.near.length > MAX_LIGHTS - 400) this.near.length = MAX_LIGHTS - 400;
    // Poles and heads: they stay put until the next gathering.
    const d = this.dummy;
    const used = this.models.map(() => 0), shown = this.models.map(() => 0), flown = this.banners.map(() => 0);
    this.closeLanterns.begin();
    let g = 0, c = 0;
    const cable = this.cables.geometry.getAttribute('position') as THREE.BufferAttribute;
    this.mounts.clear();
    for (const i of this.near) {
      const mount = this.kind[i] === 1 ? this.wallMount?.(this.xy[i * 2], this.xy[i * 2 + 1]) : undefined;
      if (mount) this.mounts.set(i, mount);
      const k = KINDS[this.kind[i]], lx = mount?.x ?? this.xy[i * 2], ly = mount?.y ?? this.xy[i * 2 + 1];
      // A lamp with a head where a bridge is stands on its deck, not on the ground below.
      // (A floodlight under or beside one lights what's down there, not the walls higher up.)
      const rail = this.kind[i] === ON_PARAPET ? this.parapetLamps.get(i)?.deck : undefined;
      // (Nor one where the deck's carriageway is: it's the lamp of the street underneath. Under
      // the flyover at 50.10577, 14.48132 one stood in the middle of the flyover's lanes.)
      const pole = this.posts[i];
      const support = i >= this.surveyed && this.kind[i] === ON_BRIDGE && pole && Number.isFinite(pole.z) ? pole.z : rail;
      const below = this.height(lx, ly), deck = support ?? (k.raise ? this.deck(lx, ly, 8) : k.head >= 3 && !this.onBridgeRoad(lx, ly) ? this.deck(lx, ly, 2) : null);
      const z = mount?.z ?? (k.raise || deck === null ? below : deck);
      // Collide on the same level as the visible base. NaN makes a
      // pole solid on every level, including the flyover above it.
      if (pole && !pole.down) pole.z = z;
      this.rise[i] = k.raise ? (deck === null ? k.raise : 0) : z - below;
      this.high[i] = z - below > DECK;
      // The street below owns the pole. Keep its luminaire below the soffit.
      const roof = pole && !mount && deck === null && k.head >= 3 && !k.raise ? this.deck(lx,ly,0) : null;
      const scale = this.poleScale[i] = roof !== null && roof-z > 2 ? Math.min(1,(roof-z-1.2)/k.head) : 1;
      if (!k.head) continue;
      const walls = this.hung.get(i);
      const partner = this.cablePairs.get(i);
      const spans = partner === undefined ? 2 : 3;
      if (walls && c + spans * HALVES <= MAX_HUNG * 2 * HALVES) {
        const px = partner === undefined ? lx : this.xy[partner * 2];
        const py = partner === undefined ? ly : this.xy[partner * 2 + 1];
        const head = z + k.head + 0.1;
        const otherHead = partner === undefined ? head : this.height(px, py) + k.head + 0.1;
        const addSpan = (ax: number, ay: number, az: number, bx: number, by: number, bz: number) => {
          const at = (u: number): [number, number, number] => [ax + (bx - ax) * u, az + (bz - az) * u - SLACK * 4 * u * (1 - u), -(ay + (by - ay) * u)];
          for (let h = 0; h < HALVES; h++) {
            const a = at(h / HALVES), b = at((h + 1) / HALVES);
            cable.setXYZ(c * 2, a[0], a[1], a[2]);
            cable.setXYZ(c * 2 + 1, b[0], b[1], b[2]);
            c++;
          }
        };
        addSpan(walls[0], walls[1], z + ANCHOR, lx, ly, head);
        if (partner !== undefined) addSpan(lx, ly, head, px, py, otherHead);
        addSpan(walls[2], walls[3], z + ANCHOR, px, py, otherHead);
      }
      const m = modelOf(this.kind[i], this.seeds[i]);
      if (m >= 0 && shown[m] < MAX_POLES) {
        shown[m]++;
        const ang = mount?.angle ?? this.face(i, lx, ly), co = Math.cos(ang), si = Math.sin(ang);
        d.position.set(lx, z, -ly);
        d.rotation.set(0, ang, 0);
        d.scale.set(1, scale, 1);
        // Knocked over: where its body has taken it (looseFurniture.launch).
        const post = this.posts[i];
        d.updateMatrix();
        if (post?.down && post.moved) d.matrix.premultiply(post.moved);
        const model = MODELS[m], colour = colourOf(this.kind[i], this.seeds[i]);
        const build = model.sodium && colour === SODIUM ? model.sodium : model.detailed;
        const close = !post?.down && this.closeLanterns.add(m, build, d.matrix, this.models[m],
          (lx - x)**2 + (ly - y)**2, model.electric ? colour : undefined);
        if (!close) this.models[m].setMatrixAt(used[m]++, d.matrix);
        // A main road's arm lamp may fly a banner (lampBanners.ts), not one knocked over.
        const design = scale === 1 && m === 0 && !post?.down ? bannerAt(lx, ly) : -1;
        if (design >= 0) this.banners[design].setMatrixAt(flown[design]++, d.matrix);
        d.rotation.set(0, 0, 0);
        if (post?.down) continue; // (and its light is out)
        for (const [gx, gy, gz] of model.glows) {
          if (g >= this.glows.instanceMatrix.count) break;
          // (a local x along the arm is (cos, -sin) in world x, z; z across it, (sin, cos).)
          d.position.set(lx + gx * co + gz * si, z + gy*scale, -ly - gx * si + gz * co);
          // A close fixture has its own luminous optics. Keep the halo small
          // enough to see the housing and the unlit edges from below.
          const halo = close ? GLOW*.56 : GLOW;
          d.scale.set(halo, 1, halo);
          d.updateMatrix();
          this.glows.setMatrixAt(g, d.matrix);
          this.glows.setColorAt(g++, this.c.copy(colour).multiplyScalar(k.glow * (close ? 1.05 : 2)));
        }
      } else if (k.glow && g < this.glows.instanceMatrix.count) {
        d.position.set(lx, z + k.head, -ly);
        d.scale.set(GLOW, 1, GLOW);
        d.updateMatrix();
        this.glows.setMatrixAt(g, d.matrix);
        this.glows.setColorAt(g++, this.c.copy(colourOf(this.kind[i], this.seeds[i])).multiplyScalar(k.glow * 2));
      }
    }
    this.models.forEach((mesh, m) => { mesh.count = used[m]; sendInstances(mesh); });
    this.banners.forEach((mesh, k) => { mesh.count = flown[k]; sendInstances(mesh); });
    this.closeLanterns.finish();
    send(cable, c * 2);
    this.cables.geometry.setDrawRange(0, c * 2);
    this.heads = g;
    this.glows.count = g;
    sendInstances(this.glows);
  }
  private heads = 0;

  // The cars into the texture the pools read, and a grid to find the near ones by; then,
  // with LAMP_SHADOWS at 3, whatever else stands in the light (`more`, the trams, the posts).
  private stand(cars: LitCar[], carHeight: (x: number, y: number, car: never) => number, on: boolean, x: number, y: number, r: number, trams: LitTram[], more?: (put: Block) => void) {
    this.carGrid.clear();
    this.carIndex.clear();
    this.postIndex.clear();
    this.blocks = 0;
    const data = this.carData, at = this.blockAt;
    const put = (bx: number, by: number, h: number, halfL: number, halfW: number, ground: number, tall: number) => {
      const i = this.blocks;
      if (i >= MAX_CARS) return -1;
      this.blocks++;
      data[i * 4] = bx; data[i * 4 + 1] = -by; data[i * 4 + 2] = Math.cos(h); data[i * 4 + 3] = -Math.sin(h);
      const o = MAX_CARS * 4 + i * 4;
      data[o] = halfL; data[o + 1] = halfW; data[o + 2] = ground + tall; data[o + 3] = ground;
      at[i * 3] = bx; at[i * 3 + 1] = by; at[i * 3 + 2] = Math.max(Math.abs(halfL), Math.abs(halfW));
      const k = Math.floor(bx / CAR_CELL) * 4096 + Math.floor(by / CAR_CELL);
      const list = this.carGrid.get(k);
      if (list) list.push(i); else this.carGrid.set(k, [i]);
      return i;
    };
    // (One box each, in the cars' order: lightfx.ts finds a car by its box. A two-wheeler's
    // is its frame, as long as its wheelbase and as high as its handlebars: PERSON_SHAPED.)
    for (let i = 0; i < cars.length; i++) {
      const c = cars[i], z = carHeight(c.x, c.y, c as never);
      this.carZ[i] = z;
      if (on && c.two) this.carIndex.set(c, put(c.x, c.y, c.h, -0.38 * c.spec.L, -0.1 * c.spec.W, z, Math.min(1.1, c.spec.H * 0.7)));
      else if (on) this.carIndex.set(c, put(c.x, c.y, c.h, (carShaped(c.spec) ? -1 : 1) * c.spec.L / 2, c.spec.W / 2, z, c.spec.H));
    }
    if (on && LAMP_SHADOWS.value > 2.5) {
      more?.(put);
      // Whoever rides a two-wheeler, sitting on it (a loose one has nobody on it).
      for (let i = 0; i < cars.length; i++) {
        const c = cars[i];
        if (c.two && c.mode !== 'loose') put(c.x - Math.cos(c.h) * 0.15, c.y - Math.sin(c.h) * 0.15, c.h, PERSON_HALF[0] * 1.3, -PERSON_HALF[1], this.carZ[i] + 0.75, 0.9);
      }
      for (const v of trams) {
        if (!v.look) continue;
        v.parts.forEach((p, i) => {
          if (Math.abs(p.x - x) < r + 30 && Math.abs(p.y - y) < r + 30) put(p.x, p.y, p.ang, TRAM_SECTION / 2, 1.2, v.levels?.[i]?.gz ?? this.height(p.x, p.y), 3.2);
        });
      }
      for (const p of posts.near(x, y, r)) if (p.shades !== false) this.postIndex.set(p, put(p.x, p.y, 0, p.r, p.r, Number.isNaN(p.z) ? this.height(p.x, p.y) : p.z, 6));
    }
    if (on) {
      this.carMap.needsUpdate = true;
    }
  }

  // The nearest boxes within reach of a spot, closest first, into pickIds (`most` of them).
  private pick(x: number, y: number, reach: number, skip: number, most: number) {
    const ids = this.pickIds, ds = this.pickD, at = this.blockAt;
    ids.fill(-1);
    const R = reach + 3;
    for (let cx = Math.floor((x - R) / CAR_CELL); cx <= Math.floor((x + R) / CAR_CELL); cx++) {
      for (let cy = Math.floor((y - R) / CAR_CELL); cy <= Math.floor((y + R) / CAR_CELL); cy++) {
        const list = this.carGrid.get(cx * 4096 + cy);
        if (!list) continue;
        for (const i of list) {
          if (i === skip) continue;
          const d = Math.hypot(at[i * 3] - x, at[i * 3 + 1] - y);
          if (d > reach + at[i * 3 + 2]) continue;
          let k = most - 1;
          if (ids[k] >= 0 && ds[k] <= d) continue;
          for (; k > 0 && (ids[k - 1] < 0 || ds[k - 1] > d); k--) { ids[k] = ids[k - 1]; ds[k] = ds[k - 1]; }
          ids[k] = i;
          ds[k] = d;
        }
      }
    }
  }

  // How far a beam in the air from (x, y) at height z, along (dx, dy), runs before the first
  // car, van or tram in its way (`len` if none; `own`: the box it starts on). People, posts
  // and two-wheelers are too narrow to cut it short. Only the boxes already in the texture:
  // the cars cast shadows on every tier that draws the beams.
  private reach(x: number, y: number, z: number, dx: number, dy: number, len: number, own: number) {
    const data = this.carData, at = this.blockAt;
    let best = len;
    const x1 = x + dx * len, y1 = y + dy * len;
    for (let cx = Math.floor((Math.min(x, x1) - 6) / CAR_CELL); cx <= Math.floor((Math.max(x, x1) + 6) / CAR_CELL); cx++) {
      for (let cy = Math.floor((Math.min(y, y1) - 6) / CAR_CELL); cy <= Math.floor((Math.max(y, y1) + 6) / CAR_CELL); cy++) {
        const list = this.carGrid.get(cx * 4096 + cy);
        if (!list) continue;
        for (const i of list) {
          const o = MAX_CARS * 4 + i * 4, halfW = data[o + 1];
          if (i === own || halfW < 0.6 || data[o + 3] > z || data[o + 2] < z) continue;
          // The ray against the box in its own axes.
          const fx = data[i * 4 + 2], fy = -data[i * 4 + 3], ox = x - at[i * 3], oy = y - at[i * 3 + 1];
          const u = ox * fx + oy * fy, v = -ox * fy + oy * fx, du = dx * fx + dy * fy, dv = -dx * fy + dy * fx;
          let t0 = 0, t1 = best;
          for (const [p, d, h] of [[u, du, Math.abs(data[o])], [v, dv, halfW]]) {
            if (Math.abs(d) < 1e-6) { if (Math.abs(p) > h) t0 = Infinity; continue; }
            const a = (-h - p) / d, b = (h - p) / d;
            t0 = Math.max(t0, Math.min(a, b));
            t1 = Math.min(t1, Math.max(a, b));
          }
          if (t0 < t1) best = t0;
        }
      }
    }
    return best;
  }

  // Once a frame before the scene is drawn. `on`: how dark it is (Sky.dark); `cars`:
  // the cars in view, lit when they're driving; `carHeight(x, y, car)` the ground
  // under them; `trams`, the ones drawn (with a look) light the street round them.
  // `opt.box`: half the width and depth of what the camera sees on the ground, when it
  // looks straight down (the map then covers just that, not the whole circle of radius r);
  // `opt.flashing`: the emergency vehicles with their lights going, `opt.time` the game's
  // clock for them (s); `opt.blocks`: the people in view, as boxes; `opt.eye`: where the
  // camera is (three.js's coordinates), `opt.ahead`: in first and third person, which way it
  // looks along the ground (a unit vector in the game's x and y; LAMP_MAP_NEAR), `opt.wet`
  // and `opt.murk` how wet the ground is and how hazy the air (0..1), for the beams and glints.
  update<C extends LitCar>(x: number, y: number, r: number, on: number, cars: C[], carHeight: (x: number, y: number, car: C) => number, now: number, trams: LitTram[] = [], opt: {
    box?: [number, number]; streetView?: boolean; flashing?: Flashing[]; spots?: Spot[]; time?: number; blocks?: (put: Block) => void; eye?: THREE.Vector3; ahead?: [number, number]; wet?: number; murk?: number;
  } = {}) {
    LAMP_ON.value = on;
    LAMP_NEAR.value.w = 0;
    CLOSE_ON.value = 0;
    this.closeLanterns.lit(on);
    if (this.target.width !== LAMP_SIZE.value) {
      this.target.setSize(LAMP_SIZE.value, LAMP_SIZE.value);
      this.targetHigh.setSize(LAMP_SIZE.value, LAMP_SIZE.value);
      this.targetOpen.setSize(LAMP_SIZE.value / 4, LAMP_SIZE.value / 4);
      this.targetNear.setSize(LAMP_SIZE.value, LAMP_SIZE.value / 2);
      this.wipe();
    }
    this.gather(x, y, r, now);
    const fx = LIGHT_FX.value > 0 && on > 0.005 && opt.eye ? this.fx : null;
    this.fx.begin(fx ? opt.eye! : null, on, opt.wet ?? 0, opt.murk ?? 0);
    // By day nothing glows or lights the street: only the poles (gathered above) show.
    if (on <= 0.005) {
      this.glows.count = 0;
      this.lights.instanceCount = 0;
      return;
    }
    // The map: a box over the view, its centre on a texel so the pools don't shimmer.
    const size = this.target.width;
    const halfX = (opt.box ? opt.box[0] : r) + 20, halfZ = (opt.box ? opt.box[1] : r) + 20;
    const texelX = (2 * halfX) / size, texelZ = (2 * halfZ) / size;
    const cx = Math.round(x / texelX) * texelX, cz = Math.round(-y / texelZ) * texelZ;
    this.view.value.set(cx, cz, 1 / halfX, 1 / halfZ);
    LAMP_BOX.value.copy(this.view.value);
    const ref = this.height(x, y);
    LAMP_REF.value.set(ref, 0, 1.5 * Math.max(texelX, texelZ), 0);

    // The cars' own lights glow too (after the lamps' heads in the same instances).
    let g = this.heads, n = 0, raised = 0;
    const at = this.at.array as Float32Array, sh = this.shape.array as Float32Array, col = this.colour.array as Float32Array;
    const shading = LAMP_SHADOWS.value > 0, most = LAMP_SHADOWS.value > 2.5 ? NEAR_CARS : 8;
    this.stand(cars, carHeight, shading, x, y, r, trams, opt.blocks);
    // The lamps nearest you, with shadows of their own (CLOSE).
    this.chooseClose(this.close && CLOSE.on && LAMP_SHADOWS.value > 2.5 && opt.ahead && opt.eye ? [opt.eye, opt.ahead] : null);
    // (Each aimed slot's lamp's pool: its index among the instances.)
    let aimed = 0;
    const slotAt = this.slotAt;
    const ca = this.carsA.array as Float32Array, cb = this.carsB.array as Float32Array, cc = this.carsC.array as Float32Array;
    // `up`: how high the light is over the ground (0: nothing gets in its way); `own`: the
    // car it is on, which it doesn't shine through; `high`: on a bridge (unknown: by its height).
    const add = (lx: number, ly: number, z: number, beam: number, dx: number, dy: number, len: number, wid: number, c: THREE.Color, i: number, up = 0, own = -1, high?: boolean) => {
      if (n >= MAX_LIGHTS) return;
      const layer = high ?? z - this.height(lx, ly) > DECK;
      if (layer) raised++;
      at.set([lx, -ly, z, beam + (layer ? 2 : 0)], n * 4);
      sh.set([dx, -dy, len, wid], n * 4);
      col.set([c.r * i, c.g * i, c.b * i, up], n * 4);
      const ids = this.pickIds;
      if (shading && up > 0) {
        if (beam === 1) this.pick(lx + dx * len / 2, ly + dy * len / 2, len / 2 + wid, own, most);
        else this.pick(lx, ly, Math.max(len, wid), own, most);
      } else ids.fill(-1);
      for (let k = 0; k < 4; k++) { ca[n * 4 + k] = ids[k]; cb[n * 4 + k] = ids[4 + k]; cc[n * 4 + k] = ids[8 + k]; }
      n++;
    };
    for (const i of this.near) {
      const mount = this.kind[i] === 1 ? this.mounts.get(i) : undefined;
      const k = KINDS[this.kind[i]], lx = mount?.x ?? this.xy[i * 2], ly = mount?.y ?? this.xy[i * 2 + 1];
      if (Math.abs(lx - x) > r + k.r || Math.abs(ly - y) > r + k.r || this.posts[i]?.down) continue;
      const colour = colourOf(this.kind[i], this.seeds[i]);
      // (Only the lamps up on poles and walls: not the floodlights or those in tunnels.)
      const post = this.posts[i];
      const z = mount?.z ?? this.height(lx, ly) + (this.rise[i] ?? 0);
      const head = k.head * (this.poleScale[i] ?? 1);
      // Facing its street (once the street is known), a lamp on an arm or a wall lights the
      // street from the end of its arm, more of it along than across.
      const towards = mount?.angle ?? ((this.kind[i] === 0 || this.kind[i] === 1) && this.facing.has(i) ? this.facing.get(i)! : null);
      // (The monuments' festive lighting goes off at midnight: FLOOD_ON.)
      if (this.kind[i] === 4 && FLOOD_ON.value <= 0.01) continue;
      const slot = this.slots.findIndex((s) => s.lamp === i);
      if (towards === null) {
        add(lx, ly, z, 0, 1, 0, k.r, k.r, colour, this.kind[i] === 4 ? k.i * FLOOD_ON.value : k.i, k.raise || head < 3 ? 0 : head, (post && this.postIndex.get(post)) ?? -1, this.high[i]);
        if (slot >= 0 && n > 0) { this.aim(slot, lx, ly, z, 1, 0, k.r, k.r, colour, k.i, head); aimed |= 1 << slot; slotAt[slot] = n - 1; }
      } else {
        const dx = Math.cos(towards), dy = Math.sin(towards), arm = POOL.arm[this.kind[i]];
        add(lx + dx * arm, ly + dy * arm, z, 0, dx, dy, k.r * POOL.across, k.r * POOL.along, colour, k.i, head, (post && this.postIndex.get(post)) ?? -1, this.high[i]);
        if (slot >= 0 && n > 0) { this.aim(slot, lx + dx * arm, ly + dy * arm, z, dx, dy, k.r * POOL.across, k.r * POOL.along, colour, k.i, head); aimed |= 1 << slot; slotAt[slot] = n - 1; }
      }
      if (fx && head >= 3) fx.lamp(lx, ly, z, head, colour, k.i, this.carGrid, this.blockAt, cars, this.carZ);
    }
    const d = this.dummy;
    cars.forEach((c, ci) => {
      if (c.mode === 'loose' && c.speed < 0.5) return; // parked: lights off
      const fx0 = Math.cos(c.h), fy = Math.sin(c.h), L = c.spec.L / 2, W = c.spec.W / 2;
      const z = this.carZ[ci], own = this.carIndex.get(c) ?? -1;
      const mount = c.streetHeadlights ?? c.spec.headlights, headHeight = mount?.height ?? 0.75, headAcross = mount?.across ?? W - 0.3;
      const beamOrigin = mount?.forward ?? L, headForward = mount?.forward ?? L - 0.05;
      // A smashed lamp is dark: with one headlamp left the beam is narrower and to its side.
      const broken = c.two ? 0 : c.broken ?? 0, heads = broken & 3, brake = c.braking ? 2.4 : 1;
      if (!heads) add(c.x + fx0 * beamOrigin, c.y + fy * beamOrigin, z, 1, fx0, fy, c.two ? 16 : 24, c.two ? 3 : 5, HEAD, c.two ? 1.2 : 2.2, headHeight, own);
      else if (heads < 3) {
        const across = (heads === 1 ? -1 : 1) * headAcross;
        add(c.x + fx0 * beamOrigin - fy * across, c.y + fy * beamOrigin + fx0 * across, z, 1, fx0, fy, 22, 3.2, HEAD, 1.3, headHeight, own);
      }
      // The rear lights shine backwards onto the road from the bumper, a short beam from
      // each (not a round pool on the car, which would redden its roof and bonnet).
      for (const s of c.two ? [0] : [-1, 1]) {
        const across = s * (W - 0.3);
        if (!(broken & (s > 0 ? 4 : 8))) add(c.x - fx0 * L - fy * across, c.y - fy * L + fx0 * across, z, 1, -fx0, -fy, c.two ? 2 : 3.5, c.two ? 0.6 : 1.2, TAIL, (c.two ? 0.3 : 0.22) * brake, 0.75, own);
        if (fx && !(broken & (s > 0 ? 1 : 2))) {
          const hx = c.x + fx0 * headForward - fy * s * headAcross, hy = c.y + fy * headForward + fx0 * s * headAcross, len = c.two ? 11 : 16;
          fx.beam(hx, hy, z + headHeight, fx0, fy, len, c.two ? 1.3 : 1.9, HEAD, 1, undefined, this.reach(hx, hy, z + headHeight, fx0, fy, len, own));
        }
      }
      // Two headlights and two rear lights (one each on a bike).
      for (const [along, colour, size, left] of [[headForward, HEAD, mount?.glow ?? 0.9, 1], [-L - 0.05, TAIL, c.braking ? 0.8 : 0.5, 4]] as [number, THREE.Color, number, number][]) {
        // The inset optics supply their own bloom at street level. A horizontal
        // marker there reads as an extra light floating in front of the van.
        // (Only while the car is drawn with its close body: CarPool.render sets streetHeadlights then.)
        if (mount && opt.streetView && (mount.streetReach === undefined ? left === 1 : mount === c.streetHeadlights)) continue;
        for (const s of c.two ? [0] : [-1, 1]) {
          if (g >= this.glows.instanceMatrix.count) break;
          if (broken & (s > 0 ? left : left * 2)) continue;
          const across = s * (left === 1 ? headAcross : W - 0.3);
          d.position.set(c.x + fx0 * along - fy * across, z + (left === 1 ? headHeight : 0.75), -(c.y + fy * along + fx0 * across));
          d.scale.set(size, 1, size);
          d.updateMatrix();
          this.glows.setMatrixAt(g, d.matrix);
          this.glows.setColorAt(g++, this.c.copy(colour).multiplyScalar(0.8));
        }
      }
    });
    // Emergency vehicles: the light bar flashes one side, then the other, a double flash
    // each. Each side's light falls round the car from its own end of the bar, so the
    // shadows of what stands near jump from side to side with it.
    for (const f of opt.flashing ?? []) {
      const c = f.car, ci = cars.indexOf(c as C);
      if (ci < 0) continue;
      const z = this.carZ[ci], own = this.carIndex.get(c) ?? -1, up = c.spec.H + 0.25;
      const [left, right] = strobe(opt.time ?? 0, f.rate);
      const sx = -Math.sin(c.h), sy = Math.cos(c.h), half = c.spec.W / 2;
      for (const [side, lit] of [[1, left], [-1, right]] as [number, number][]) {
        // (A little always shows between the flashes: the bar's glow.)
        add(c.x + sx * side * half, c.y + sy * side * half, z, 0, 1, 0, f.reach, f.reach, f.amber ? AMBER_BEACON : f.redLeft && side > 0 ? RED_BEACON : BEACON, 0.12 + 1.9 * lit, up, own);
      }
    }
    for (const v of trams) {
      if (!v.look || !v.parts.length) continue;
      v.parts.forEach((p, i) => {
        if (Math.abs(p.x - x) > r + 30 || Math.abs(p.y - y) > r + 30) return;
        add(p.x, p.y, v.levels?.[i]?.gz ?? this.height(p.x, p.y), 0, 1, 0, 6, 6, CABIN, 0.3);
      });
      const f = v.parts[v.parts.length - 1], b = v.parts[0], half = TRAM_SECTION / 2;
      const fit = v.look.street;
      const fitted = fit?.lampOrigin(1, tramRight) && fit.lampOrigin(-1, tramLeft);
      const angle = fitted && fit ? fit.heading : f.ang;
      const fx0 = Math.cos(angle), fy = Math.sin(angle), bx = Math.cos(b.ang), by = Math.sin(b.ang);
      const z = v.levels?.[v.parts.length - 1]?.gz ?? this.height(f.x, f.y);
      const frontX = fitted ? (tramRight.x + tramLeft.x) / 2 : f.x + fx0 * half;
      const frontY = fitted ? -(tramRight.z + tramLeft.z) / 2 : f.y + fy * half;
      const lampHeight = fitted ? (tramRight.y + tramLeft.y) / 2 - z : .9;
      add(frontX, frontY, z, 1, fx0, fy, 28, 5, HEAD, 1.8, LAMP_SHADOWS.value > 2.5 ? lampHeight : 0);
      add(b.x - bx * half, b.y - by * half, v.levels?.[0]?.gz ?? this.height(b.x, b.y), 0, 1, 0, 2.6, 2.6, TAIL, 0.5);
      for (const s of [-1, 1]) {
        const lens = s > 0 ? tramRight : tramLeft;
        const hx = fitted ? lens.x : f.x + fx0 * (half + .1) - fy * s * .9;
        const hy = fitted ? -lens.z : f.y + fy * (half + .1) + fx0 * s * .9, hz = fitted ? lens.y : z + .9;
        if (fx) fx.beam(hx, hy, hz, fx0, fy, 18, 2, HEAD, 1, undefined, this.reach(hx, hy, hz, fx0, fy, 18, -1));
        if (g >= this.glows.instanceMatrix.count) break;
        d.position.set(hx, hz, -hy);
        d.scale.set(1, 1, 1);
        d.updateMatrix();
        this.glows.setMatrixAt(g, d.matrix);
        this.glows.setColorAt(g++, this.c.copy(HEAD).multiplyScalar(0.8));
      }
    }
    // Searchlights from the air: a pool on the ground whose shadows fall away from the light itself.
    for (const sp of opt.spots ?? []) {
      if (Math.abs(sp.tx - x) > r + SEARCH_R || Math.abs(sp.ty - y) > r + SEARCH_R) continue;
      const ground = this.height(sp.tx, sp.ty), up = Math.max(sp.z - ground, 1);
      add(sp.tx, sp.ty, ground, 4, sp.x - sp.tx, sp.y - sp.ty, SEARCH_R, SEARCH_R, SEARCH, 2.4, up, -1, false);
      if (fx) {
        const dx = sp.tx - sp.x, dy = sp.ty - sp.y, run = Math.hypot(dx, dy) || 1;
        const len = Math.hypot(run, up);
        fx.beam(sp.x, sp.y, sp.z, dx / run, dy / run, len, SEARCH_R, SEARCH, 1.2, Math.atan2(up, run), len, true);
      }
    }
    this.fx.commit();
    this.glows.count = g;
    sendInstances(this.glows);
    this.lights.instanceCount = n;
    if (!n) return;
    for (const a of [this.at, this.shape, this.colour, this.carsA, this.carsB, this.carsC]) send(a, n);
    // The second map only where something is up on a bridge (the legacy renderer draws every light into the first).
    const layers = poolsBy && raised ? 2 : 1;
    LAMP_REF.value.y = layers - 1;

    const renderer = this.renderer, before = renderer.getRenderTarget(), clear = renderer.getClearColor(this.c).getHex(), alpha = renderer.getClearAlpha();
    const shadows = renderer.shadowMap.autoUpdate;
    renderer.shadowMap.autoUpdate = false;
    renderer.setClearColor(0x000000, 0);
    for (let l = 0; l < layers; l++) {
      renderer.setRenderTarget(l ? this.targetHigh : this.target);
      renderer.clear(true, false, false);
      renderer.render(l ? this.highScene : this.lightScene, this.lightCam);
    }
    // The ground's lights once more, in the way of each only what stands taller than it
    // (LAMP_MAP_OPEN): a negative LAMP_SHADOWS to the pools.
    const blocking = LAMP_SHADOWS.value;
    LAMP_REF.value.w = blocking > 0 ? 1 : 0;
    if (blocking > 0) {
      LAMP_SHADOWS.value = -blocking;
      renderer.setRenderTarget(this.targetOpen);
      renderer.clear(true, false, false);
      renderer.render(this.lightScene, this.lightCam);
      LAMP_SHADOWS.value = blocking;
    }
    // The sharp map round where you look (LAMP_MAP_NEAR): the same pools over a small box,
    // its centre on a texel, the softest shadow edge a texel and a half of its own.
    if (NEAR.on && opt.ahead && opt.eye && blocking > 1.5) {
      const near = this.targetNear, side = near.height, texel = (2 * NEAR.half) / side;
      const nx = Math.round((opt.eye.x + opt.ahead[0] * NEAR.ahead) / texel) * texel;
      const nz = Math.round((opt.eye.z - opt.ahead[1] * NEAR.ahead) / texel) * texel;
      const main = this.nearSaved.copy(this.view.value), softest = LAMP_REF.value.z;
      this.view.value.set(nx, nz, 1 / NEAR.half, 1 / NEAR.half);
      LAMP_REF.value.z = 1.5 * texel;
      // (Each half by its viewport, the target cleared once for both.)
      const autoClear = renderer.autoClear;
      renderer.setRenderTarget(near);
      renderer.clear(true, false, false);
      renderer.autoClear = false;
      near.viewport.set(0, 0, side, side);
      near.scissor.set(0, 0, side, side);
      near.scissorTest = true;
      renderer.setRenderTarget(near);
      renderer.render(this.lightScene, this.lightCam);
      LAMP_NEAR.value.set(nx, nz, 1 / NEAR.half, 1);
      // The light the nearest lamps' boxes keep off, over the same box (the right half): their
      // pools as added above, each times how far it has faded in.
      if (this.kept && aimed) {
        const attr = (name: string) => this.kept!.getAttribute(name) as THREE.InstancedBufferAttribute;
        const from = [this.at, this.shape, this.colour, this.carsA, this.carsB, this.carsC];
        const to = ['iAt', 'iShape', 'iColour', 'iCarsA', 'iCarsB', 'iCarsC'].map(attr);
        for (let s = 0; s < CLOSE.count; s++) {
          const j = aimed & (1 << s) ? slotAt[s] : -1;
          to.forEach((a, m) => {
            const dst = a.array as Float32Array;
            if (j < 0) dst.fill(0, s * 4, s * 4 + 4);
            else dst.set((from[m].array as Float32Array).subarray(j * 4, j * 4 + 4), s * 4);
          });
          if (j >= 0) for (let c = 0; c < 3; c++) (to[2].array as Float32Array)[s * 4 + c] *= this.slots[s].weight;
        }
        for (const a of to) send(a, CLOSE.count);
        this.kept.instanceCount = CLOSE.count;
        near.viewport.set(side, 0, side, side);
        near.scissor.set(side, 0, side, side);
        renderer.setRenderTarget(near);
        renderer.render(this.keptScene, this.lightCam);
      }
      near.viewport.set(0, 0, side * 2, side);
      near.scissor.set(0, 0, side * 2, side);
      near.scissorTest = false;
      renderer.autoClear = autoClear;
      this.view.value.copy(main);
      LAMP_REF.value.z = softest;
    } else aimed = 0; // (the boxes' light given back needs the near map's box)
    renderer.setRenderTarget(before);
    renderer.setClearColor(clear, alpha);
    renderer.shadowMap.autoUpdate = shadows;
    // The nearest lamps' shadow maps (CLOSE), and where each map lies (after the drawing,
    // which gives the cameras WebGPU's depth range).
    for (let s = 0; s < CLOSE.count; s++) if (!(aimed & (1 << s))) CLOSE_SLOTS[s].dir.value.w = 0;
    if (this.close && aimed) {
      // (Drawn as the sun's is, once CLOSE_EVERY ms have passed, the frames between keeping
      // the maps and where they lie: at 60 fps every other frame. The three passes took 2.3
      // ms of the main thread a frame on Újezd at night. At once when a slot changes lamps.)
      const t = performance.now(), lamps = this.slots.map((s, j) => (aimed & (1 << j) ? s.lamp : -1)).join();
      if (t - this.closeDrawn >= CLOSE_EVERY || lamps !== this.closeLamps) {
        this.closeDrawn = t;
        this.closeLamps = lamps;
        const cams = this.slots.map((s, j) => (aimed & (1 << j) ? s.cam : null));
        this.close.draw(cams);
        cams.forEach((cam, j) => { if (cam) CLOSE_SLOTS[j].matrix.value.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse); });
      }
      CLOSE_ON.value = 1;
    }
  }

  // Which lamps have shadows of their own (CLOSE): the brightest at a spot 6 m ahead of the
  // eye, on poles, arms and walls, not on bridges; `at` null for none. A lamp keeps its slot
  // while it fades out, and a new one waits for a free slot.
  private chooseClose(at: [THREE.Vector3, [number, number]] | null) {
    const t = performance.now(), dt = Math.min(0.1, Math.max(0, (t - this.closeAt) / 1000));
    this.closeAt = t;
    const want: number[] = [], ds: number[] = [];
    if (at) {
      const [eye, ahead] = at, sx = eye.x + ahead[0] * 6, sy = -eye.z + ahead[1] * 6;
      this.roiAt = [sx, sy];
      CLOSE_ROI.value.set(sx, -sy, CLOSE.roi, 0);
      for (const i of this.near) {
        const kind = this.kind[i], k = KINDS[kind];
        if (kind < 0 || k.head < 3 || k.raise || this.posts[i]?.down || this.high[i]) continue;
        // (The brightest there, roughly: its pool's fall-off, its longest way. A lamp
        // behind you lights you as much as one ahead, and its shadows fall where you look.)
        const d = Math.hypot(this.xy[i * 2] - sx, this.xy[i * 2 + 1] - sy), R = k.r * POOL.along;
        if (d > CLOSE.reach || d > R) continue;
        const lit = -k.i * (1 - (d / R) ** 2) ** 2; // (smallest first, as distances were)
        let j = want.length;
        while (j > 0 && ds[j - 1] > lit) j--;
        want.splice(j, 0, i);
        ds.splice(j, 0, lit);
        if (want.length > CLOSE.count) { want.pop(); ds.pop(); }
      }
    }
    for (const s of this.slots) {
      if (s.lamp < 0) continue;
      s.weight = want.includes(s.lamp) ? Math.min(1, s.weight + dt / CLOSE.fade) : s.weight - dt / CLOSE.fade;
      if (s.weight <= 0) { s.lamp = -1; s.weight = 0; }
    }
    for (const i of want) {
      if (this.slots.some((s) => s.lamp === i)) continue;
      const free = this.slots.find((s) => s.lamp < 0);
      if (free) { free.lamp = i; free.weight = 0; }
    }
  }

  // A slot's lamp, as its pool was added (the same numbers: the light lampLight takes off
  // where the shadows fall is that pool's) and its shadow camera at its head, aimed at the
  // circle the shadows are real in (CLOSE_ROI), wide enough for all of it up to a person's
  // height and a little over.
  private aim(s: number, cx: number, cy: number, z: number, dx: number, dy: number, len: number, wid: number, c: THREE.Color, i: number, head: number) {
    const S = CLOSE_SLOTS[s], slot = this.slots[s], cam = slot.cam;
    S.pool.value.set(cx, -cy, len, wid);
    S.dir.value.set(dx, -dy, Math.sqrt(len * wid) / (head * POOL.height), slot.weight);
    S.colour.value.set(c.r * i, c.g * i, c.b * i, 0);
    const [sx, sy] = this.roiAt, gz = this.height(sx, sy), eye = this.aimFrom.set(cx, z + head, -cy);
    const look = this.aimLook.set(sx, gz, -sy).sub(eye).normalize();
    let widest = 0;
    for (let k = 0; k < 8; k++) {
      const a = (k * Math.PI) / 4;
      for (const up of [0, 2.2]) {
        const p = this.aimP.set(sx + Math.cos(a) * CLOSE.roi, gz + up, -(sy + Math.sin(a) * CLOSE.roi)).sub(eye).normalize();
        widest = Math.max(widest, Math.acos(Math.min(1, p.dot(look))));
      }
    }
    cam.fov = Math.min(150, 2 * THREE.MathUtils.radToDeg(widest) * 1.04);
    cam.near = 0.2;
    cam.far = eye.distanceTo(this.aimP.set(sx, gz, -sy)) + CLOSE.roi + 4;
    cam.position.copy(eye);
    if (Math.abs(look.y) > 0.7) cam.up.set(0, 0, -1);
    else cam.up.set(0, 1, 0);
    cam.lookAt(sx, gz, -sy);
    cam.updateProjectionMatrix();
    cam.updateMatrixWorld();
    // (How wide a texel is a metre from the head: for how far a surface is moved towards
    // the lamp before it is looked up, so it doesn't shade itself.)
    S.head.value.set(cx, z + head, -cy, (2 * Math.tan(THREE.MathUtils.degToRad(cam.fov / 2))) / CLOSE.size);
  }
  private aimFrom = new THREE.Vector3();
  private aimLook = new THREE.Vector3();
  private aimP = new THREE.Vector3();
}
