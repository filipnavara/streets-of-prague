import * as THREE from 'three';
import { concreteMap, masonryMap, sandstoneMap } from './wallTextures.ts';
import { LAID_PATTERNS } from './laying.ts';
import { RIVER_MIRROR, RIVER_MODEL_LAYER } from './mirror.ts';
import { tunnelFinish, isTunnelFinish } from './tunnelFinish.ts';
import { CUTAWAY, PATTERN, patterned, held, DIG, roadRasterEnabled, cutAway } from './shading.ts';
import type { RoadRaster } from './roadRaster.ts';

// A tile's ground as meshes, from the layers ground.ts worked out (in a tile worker):
// procedural shaders for the surfaces, soft shading at shores and round buildings,
// and the bridges above the ground and tunnels below it (`masks`: { texture, box }
// per level, where it is).
export interface GroundLayer {
  order: number;
  // `hold`: thin paint that keeps a width in pixels from high up (see held in shading.ts).
  // `lay`: which way setts, mosaic, slabs and concrete are laid there (laying.ts).
  // `kerbAt`: on a kerb stone, metres from its street edge: back across the top, or down
  // the face as a negative (kerbStones in ground.ts).
  geometry: { position: Float32Array; normal: Float32Array; index: Uint32Array; uv?: Float32Array; alpha?: Float32Array; hold?: Float32Array; trackCoord?: Float32Array; lay?: Float32Array; kerbAt?: Float32Array };
  color?: string;
  pattern?: string;
  blend?: number | null;
  shade?: number;
  stair?: boolean;
  solid?: boolean; // raised railway geometry, depth-tested in both views
  slab?: boolean;
  cut?: boolean; // with a hole round the player under it, as a slab has (CUTAWAY): water over solved ground
  parapetStart?: number; // first vertex of the plain parapet's outside, inside and cap quads
  charlesStone?: boolean;
  charlesSetts?: number; // indices on the historic pedestrian deck, before other structures at this level
  deck?: boolean;
  exact?: boolean; // on a deck, already cut to the deck's outline: drawn without its level's mask
  outsideTunnel?: number; // visible indices when seen from inside a road tunnel
  topOnly?: boolean;
  tunnel?: boolean;
  walkLining?: boolean; // solid floor, walls and soffit of a pedestrian passage
  tunnelFinish?: 'wall' | 'soffit';
  level?: number;
  base?: boolean; // the plain ground under everything (see `photo`)
  raster?: RoadRaster;
  wall?: boolean; // the walls at the ground's steps: upright, drawn from their lower side only
  oneSided?: boolean; // each triangle shows from its front only (the kerbs' faces, ground.ts)
  depthOnly?: boolean; // only into the depth, with the ground's (ground.ts's deck ends)
  aboveOnly?: boolean; // drawn only in the views from above (an underpass's opening, ground.ts)
}

interface SurfaceTexture { texture: THREE.DataTexture; box: number[]; sky?: { texture: THREE.Texture; box: number[] } | null }
// `photo`: prototype (?ortho): the tile's painted aerial photograph on the plain ground.
interface SurfaceOptions {
  time?: { value: number }; relief?: SurfaceTexture | null; masks?: Map<number, SurfaceTexture>;
  photo?: { texture: THREE.Texture; box: number[] } | null;
}

// The ground in depth alone, for first person (main.ts turns it on there). The layers
// write no depth (see below), which from above costs nothing: nothing is ever behind the
// ground. From street level everything behind a crest or down a slope would be drawn
// over the ground in front of it, and a road far off over the grass at your feet. So
// before the layers, each tile's plain ground (which covers all of it, cut at the steps
// like the rest) goes into the depth, a little lower than it is: the layers lie on it,
// triangulated differently, and must stay in front. The hole round you in a tunnel is
// cut in it too.
export const GROUND_DEPTH = cutAway(new THREE.MeshBasicMaterial({ colorWrite: false, side: THREE.DoubleSide }), 'ground-depth');
// A deck end's curtain (ground.ts's deckSlab), seen from outside only.
const ONE_SIDED_DEPTH = cutAway(new THREE.MeshBasicMaterial({ colorWrite: false, side: THREE.FrontSide }), 'ground-depth');
const TUNNEL_TOP_DEPTH = cutAway(new THREE.MeshBasicMaterial({ colorWrite: false, side: THREE.FrontSide }), 'ground-depth');
// Moving a tunnel opening back shrinks it in perspective, leaving a rim
// of sky. Offset its depth only, preserving the silhouette of the face.
const TUNNEL_WALL_DEPTH = cutAway(new THREE.MeshBasicMaterial({ colorWrite: false, side: THREE.DoubleSide,
  polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 4 }), 'ground-depth');
// The walls' backs, in depth alone (see below). From inside a tunnel they and the ground's
// depth are the earth round you, and drawn in depth alone they let the sky through where
// you look past a mouth's edge at the back of a wall or under the ground beside it
// (Žižkovský tunel's mouths): there both are drawn in the tunnel's dark.
const WALL_BACK = new THREE.MeshBasicMaterial({ colorWrite: false, side: THREE.BackSide });
const EARTH = new THREE.Color('#1e1f21');
const earthMaterials = [GROUND_DEPTH, TUNNEL_TOP_DEPTH, TUNNEL_WALL_DEPTH, WALL_BACK];
for (const m of earthMaterials) m.color.copy(EARTH);
function earthView(inside: boolean) {
  for (const m of earthMaterials) m.colorWrite = inside;
}
export function groundDepthView(visible: boolean) {
  GROUND_DEPTH.visible = TUNNEL_TOP_DEPTH.visible = TUNNEL_WALL_DEPTH.visible = visible;
}
groundDepthView(false);
const tunnelRanges = new Map<THREE.BufferGeometry, number>();
const coarseDepth = new Set<THREE.Mesh>();
const streetDepth = new Set<THREE.Mesh>();
const walkLinings = new Map<THREE.Mesh, number>();
let insideTunnel = false, fromStreet = false;
export function tunnelDepthMesh(mesh: THREE.Mesh) {
  coarseDepth.add(mesh);
  mesh.visible = !fromStreet;
  mesh.geometry.addEventListener('dispose', () => coarseDepth.delete(mesh));
}
// `inside`: seen from inside a road tunnel, the earth in its bore is left out. `street`:
// seen from street level, where the ground's own depth hides what is under it
// (GROUND_DEPTH). The tiles' coarse depth (TileWorld's depth-only ground) is for the
// view from above and has no steps: it lay as a slope across an underpass's mouth,
// and the tunnel behind the opening in the wall there was a hole to the sky.
export function tunnelEarthView(inside: boolean, street = inside) {
  if (street !== fromStreet || inside !== insideTunnel) {
    for (const m of streetDepth) m.visible = street && !inside;
    for (const [m, order] of walkLinings) m.renderOrder = street && !inside ? -3002 : order;
  }
  if (street !== fromStreet) {
    fromStreet = street;
    for (const m of coarseDepth) m.visible = !street;
    for (const m of tubeEnds) m.visible = !street;
  }
  if (inside === insideTunnel) return;
  insideTunnel = inside;
  earthView(inside);
  for (const m of tubes) m.visible = !inside;
  for (const m of fronts) frontSide(m);
  for (const [g, outside] of tunnelRanges) g.setDrawRange(0, inside ? outside : Infinity);
}
// A landmark's tube into a tunnel's mouth (Žižkovský tunel's portal, customLandmark.ts)
// and its black end. From inside the tunnel the tube is left out: the tunnel's own lining
// is there, and the tube's walls stood in it, ending in a black wall you walked through.
// From street level only its end is: the lining carries on past it, lit. From above,
// where the lining isn't drawn, the end keeps the hill behind it out of the opening.
// From inside, the portal's front shows its back too: the headwall round the arch, so the
// mouth is the arch's shape and not the wall and sky behind the model.
const tubes = new Set<THREE.Object3D>(), tubeEnds = new Set<THREE.Object3D>(), fronts = new Set<THREE.Mesh>();
const frontSide = (m: THREE.Mesh) => { (m.material as THREE.Material).side = insideTunnel ? THREE.DoubleSide : THREE.FrontSide; };
export function landmarkTube(tube: THREE.Object3D, end: THREE.Object3D, front: THREE.Mesh) {
  tubes.add(tube); tubeEnds.add(end); fronts.add(front);
  tube.visible = !insideTunnel; end.visible = !fromStreet; frontSide(front);
}
function tunnelRange(g: THREE.BufferGeometry, count: number | undefined) {
  if (count === undefined) return;
  tunnelRanges.set(g, count);
  if (insideTunnel) g.setDrawRange(0, count);
  g.addEventListener('dispose', () => tunnelRanges.delete(g));
}
const GROUND_DEPTH_DROP = 0.3; // m
const WALL_DEPTH_BACK = 0.05; // m: a step's wall in the depth, behind its face

let keepTileMaterial: ((material: THREE.Material) => boolean) | null = null;

// WebGL drops a program when its last material is disposed. Keep one material
// per encountered static-tile program variant, so streaming cannot undo warm-up.
// Geometries and tile textures still retire; retained programs end with the renderer.
export function retainTilePrograms(renderer: THREE.WebGLRenderer) {
  const programs = new Set<object>(), materials = new Set<THREE.Material>();
  const previous = keepTileMaterial;
  const keep = (material: THREE.Material) => {
    if (materials.has(material)) return true;
    if (materials.size >= 128) return false;
    const compiled = (renderer.properties.get(material) as { programs?: Map<unknown, object> }).programs;
    if (!compiled || ![...compiled.values()].some(p => !programs.has(p))) return false;
    for (const p of compiled.values()) programs.add(p);
    materials.add(material);
    return true;
  };
  keepTileMaterial = keep;
  const release = () => {
    if (keepTileMaterial === keep) keepTileMaterial = previous;
    for (const material of materials) material.dispose();
    materials.clear(); programs.clear();
  };
  const dispose = renderer.dispose.bind(renderer);
  renderer.dispose = () => { release(); dispose(); };
  return { keep, release, get size() { return materials.size; } };
}

export function disposeTileMaterial(material: THREE.Material) {
  if (!keepTileMaterial?.(material)) material.dispose();
}

export class Surfaces {
  group: THREE.Group;
  masks: THREE.DataTexture[];
  private bridgeWalls: { mesh: THREE.Mesh; original: THREE.Material; street?: THREE.Material;
    mixed?: THREE.Material[]; split: boolean; make: () => THREE.Material }[] = [];

  bridgeView(street: boolean) {
    for (const wall of this.bridgeWalls) {
      if (!street) { wall.mesh.material = wall.original; continue; }
      wall.street ??= wall.make();
      wall.mesh.material = wall.split ? wall.mixed ??= [wall.street, wall.original] : wall.street;
    }
  }

  constructor(layers: GroundLayer[], { time = { value: 0 }, relief = null, masks = new Map(), photo = null }: SurfaceOptions = {}) {
    this.group = new THREE.Group();
    this.masks = [...masks.values()].map((m) => m.texture);
    const hasTunnel = [...masks.keys()].some(level => level < 0);
    const groundDepth = hasTunnel ? TUNNEL_TOP_DEPTH : GROUND_DEPTH;
    for (const l of layers) {
      const g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.BufferAttribute(l.geometry.position, 3));
      g.setAttribute('normal', new THREE.BufferAttribute(l.geometry.normal, 3));
      if (l.geometry.uv) g.setAttribute('uv', new THREE.BufferAttribute(l.geometry.uv, 2));
      if (l.geometry.trackCoord) g.setAttribute('trackCoord', new THREE.BufferAttribute(l.geometry.trackCoord, 1));
      if (l.geometry.kerbAt) g.setAttribute('kerbAt', new THREE.BufferAttribute(l.geometry.kerbAt, 1));
      if (l.geometry.alpha) g.setAttribute('alpha', new THREE.BufferAttribute(l.geometry.alpha, 1));
      // (Laid the map's way where nothing said otherwise: the shader reads it either way.)
      if (l.geometry.lay || l.charlesSetts || (!l.wall && LAID_PATTERNS.has(l.pattern ?? ''))) g.setAttribute('lay', new THREE.BufferAttribute(l.geometry.lay ?? new Float32Array(l.geometry.position.length / 3), 1));
      g.setIndex(new THREE.BufferAttribute(l.geometry.index, 1));
      tunnelRange(g, l.outsideTunnel);
      if (l.depthOnly) {
        const depth = new THREE.Mesh(g, ONE_SIDED_DEPTH);
        depth.renderOrder = l.aboveOnly ? l.order : -3001;
        if (l.aboveOnly) tunnelDepthMesh(depth);
        depth.name = l.aboveOnly ? 'subway-cover-depth' : 'deck-end-depth';
        this.group.add(depth);
        continue;
      }
      const raster = l.raster ? this.coverageTexture(l.raster) : null;
      const mat = surfaceMaterial(l, time, relief, l.level === undefined ? null : masks.get(l.level) ?? null, l.base ? photo : null, raster);
      const m = new THREE.Mesh(g, mat);
      if (l.pattern === 'water') m.onBeforeRender = () => { RIVER_MIRROR.waterDrawn = true; };
      if (l.slab) m.layers.enable(RIVER_MODEL_LAYER);
      if (l.charlesStone || l.charlesSetts) {
        m.name = l.charlesStone ? 'Charles Bridge parapet' : 'Charles Bridge paving';
        const split = !!l.charlesSetts && l.charlesSetts < l.geometry.index.length;
        if (split) {
          g.addGroup(0, l.charlesSetts!, 0);
          g.addGroup(l.charlesSetts!, l.geometry.index.length - l.charlesSetts!, 1);
        }
        this.bridgeWalls.push({ mesh: m, original: mat, split, make: () => surfaceMaterial(
          l.charlesSetts ? { ...l, color: '#807b70', pattern: 'setts' } : l,
          time, relief, l.level === undefined ? null : masks.get(l.level) ?? null, null, null, !!l.charlesStone) });
      }
      if (l.tunnelFinish) m.name = 'Tunnel ' + l.tunnelFinish;
      // (Shown and hidden with the coarse depth that hides the tunnel behind it.)
      if (l.aboveOnly) tunnelDepthMesh(m);
      if (l.geometry.hold) {
        g.setAttribute('hold', new THREE.BufferAttribute(l.geometry.hold, 3));
        held(mat as THREE.MeshLambertMaterial, m);
      }
      m.renderOrder = l.order;
      if (l.walkLining) {
        // Looking into a passage, the lowered, colourless ground depth
        // can hide the lining without a corresponding surface in front
        // of it. Draw the solid lining first. Nearer earth still covers
        // it, and from above it stays behind the normal tunnel mask.
        walkLinings.set(m, l.order);
        if (fromStreet && !insideTunnel) m.renderOrder = -3002;
        g.addEventListener('dispose', () => walkLinings.delete(m));
      }
      // The ground's layers cover each other in their order, not by depth, and write
      // none. But looking over a wall from above it, the ground at its foot is behind
      // it: the walls' backs go into the depth first, and the layers are tested against
      // that (so is everything else: a boat by the quay is hidden from the street).
      if (!l.slab && !l.deck && !l.tunnel) mat.depthTest = true;
      if (l.base) {
        const depth = new THREE.Mesh(g, groundDepth);
        depth.position.y = -GROUND_DEPTH_DROP;
        depth.renderOrder = -3001;
        this.group.add(depth);
        // After paving, paint and solid objects (0), but before grass and trees
        // (1). Earlier would clip feet and recessed manhole covers. Inside a
        // tunnel groundDepth writes earth colour, so never replay it there.
        const cover = new THREE.Mesh(g, groundDepth);
        cover.position.y = -0.015;
        cover.renderOrder = 0.5;
        cover.visible = fromStreet && !insideTunnel;
        streetDepth.add(cover);
        g.addEventListener('dispose', () => streetDepth.delete(cover));
        this.group.add(cover);
      }
      if (l.wall && !l.tunnel) {
        const back = new THREE.Mesh(g, WALL_BACK);
        back.renderOrder = -3000;
        this.group.add(back);
        // From street level a wall's face hides what stands behind it too: trees on the
        // terrace above and the city beyond were drawn over it. Its depth goes in with
        // the plain ground's, a little behind the face so the face stays in front.
        let dg = g;
        if (!hasTunnel) {
          const p = l.geometry.position, nrm = l.geometry.normal, behind = new Float32Array(p.length);
          for (let i = 0; i < p.length; i++) behind[i] = p[i] - nrm[i] * WALL_DEPTH_BACK;
          // The ground's depth is lower than its colour. Continue each
          // wall down to it too, or scenery shows through the kerb.
          // stepWalls emits two bottom vertices first per quad.
          for (let i = 0; i < p.length; i += 12) {
            behind[i + 1] -= GROUND_DEPTH_DROP + WALL_DEPTH_BACK;
            behind[i + 4] -= GROUND_DEPTH_DROP + WALL_DEPTH_BACK;
          }
          dg = new THREE.BufferGeometry();
          dg.setAttribute('position', new THREE.BufferAttribute(behind, 3));
          dg.setIndex(g.index);
        }
        const depth = new THREE.Mesh(dg, hasTunnel ? TUNNEL_WALL_DEPTH : GROUND_DEPTH);
        depth.renderOrder = -3001;
        this.group.add(depth);
      }
      // A tread and the riser behind it share a rank. The stencil would keep
      // whichever triangle came first. Let depth pick the nearest stone instead.
      if (l.stair) {
        mat.depthWrite = true;
        // After the close ground depth pass (.5), before vegetation (1).
        // The earlier depth pass leaves 30 cm of buried stone visible.
        m.renderOrder = l.pattern === 'stairStone' ? .6 : .7;
      } else if (!l.solid && !l.slab && !l.deck && !l.tunnel && l.order >= -1000 && l.order < -800) onceAPixel(m, l);
      if (l.shade === undefined && !l.tunnel) m.receiveShadow = true;
      if (l.slab) m.castShadow = true;
      this.group.add(m);
    }
  }

  private coverageTexture({ cells, w, h }: RoadRaster) {
    const texture = new THREE.DataTexture(cells, w, h, THREE.RedFormat, THREE.UnsignedByteType);
    texture.unpackAlignment = 1;
    texture.minFilter = texture.magFilter = THREE.LinearFilter;
    texture.needsUpdate = true;
    this.masks.push(texture);
    return texture;
  }

  dispose() {
    for (const wall of this.bridgeWalls) {
      wall.mesh.material = wall.original;
      if (wall.street) disposeTileMaterial(wall.street);
    }
    this.bridgeWalls.length = 0;
    this.group.traverse(o => {
      if (!(o instanceof THREE.Mesh)) return;
      // WebGPU keeps per-object draws on shared depth, lighting and shadow
      // materials. Freeing the vertex buffers alone leaves the mesh reachable.
      o.dispose();
      o.geometry.dispose();
      if (!earthMaterials.includes(o.material) && !isTunnelFinish(o.material)) disposeTileMaterial(o.material);
    });
    this.group.clear();
    for (const m of this.masks) m.dispose();
  }
}

// The ground's layers (numbered from -1000 up, see ground.ts) cover each other, and
// their patterns are the costliest part of a frame, so each pixel is shaded once, by
// the top layer there, on GPUs that would otherwise shade every layer drawn over it
// (most outside Apple's, which skip what's drawn over on their own). The stencil keeps
// the rank of the layer that drew a pixel: the solid layers are drawn from the top
// down, each only where nothing above it has been (where its rank is greater than the
// one there, which is 0 until one has). Then the see-through ones (soft shading, the
// bridges' shadows) go over them from the bottom up, each only where the solid layer
// underneath is lower than it. (Needs a renderer with a stencil buffer, see main.ts.)
function onceAPixel(m: THREE.Mesh, l: GroundLayer) {
  const rank = l.order + 1001;
  const solid = l.shade === undefined && (l.blend === null || l.blend === undefined);
  m.renderOrder = solid ? -1000 - rank : -900 + rank;
  Object.assign(m.material as THREE.Material, {
    stencilWrite: true, stencilRef: rank, stencilFunc: THREE.GreaterStencilFunc,
    stencilZPass: solid ? THREE.ReplaceStencilOp : THREE.KeepStencilOp, stencilWriteMask: solid ? 0xff : 0,
  });
}

// The WebGPU trial's own version of the soft shading's material (webgpu/soft.ts).
let softShadeBy: ((opacity: number, deck?: SurfaceTexture) => THREE.Material) | null = null;
export const setSoftShade = (f: (opacity: number, deck?: SurfaceTexture) => THREE.Material) => { softShadeBy = f; };
// The same soft dark shading for something that isn't a ground layer (the cars' contact shade), where there is one.
export const softShade = (opacity: number) => softShadeBy?.(opacity) ?? null;

function surfaceMaterial(l: GroundLayer, time: { value: number }, relief: SurfaceTexture | null, mask: SurfaceTexture | null, photo: { texture: THREE.Texture; box: number[] } | null = null, raster: THREE.Texture | null = null, streetStone = false) {
  if (l.solid) return patterned(new THREE.MeshLambertMaterial({ color: l.color, side: THREE.DoubleSide }),
    PATTERN[l.pattern ?? 'flat'], time, null);
  if (l.tunnelFinish) return tunnelFinish(l.tunnelFinish);
  // A bridge deck's slab is solid: drawn with depth, so what's under it is hidden
  // (except round the player, see CUTAWAY), and it casts a shadow.
  if (l.slab) {
    const map = l.pattern === 'masonry' ? masonryMap() : streetStone ? sandstoneMap() : null;
    const base = new THREE.MeshLambertMaterial({ color: map ? '#ffffff' : l.color, map, side: THREE.DoubleSide });
    if (l.pattern === 'masonry') return patterned(base, PATTERN.flat, time, null, { mask: null });
    return patterned(base, PATTERN[l.pattern ?? 'flat'], time, null, { mask: null });
  }
  // What's on a deck is drawn over its slab, only where there is a deck, and hidden
  // behind anything in front of it (a higher deck, a parapet).
  // A tunnel is solid too, and under the ground (see TileWorld's depth-only ground):
  // it shows only round you, when you're in it. Its paint lies on its floor.
  if (l.tunnel && l.wall) return new THREE.MeshLambertMaterial({ map: concreteMap(), side: THREE.DoubleSide });
  if (l.tunnel) {
    const paint = l.pattern === 'flat' || l.pattern === 'paint';
    const mat = patterned(new THREE.MeshLambertMaterial({ color: l.color, side: THREE.DoubleSide, depthWrite: !paint }), PATTERN[l.pattern ?? 'flat'], time, null, null, false, null, true);
    if (paint) Object.assign(mat, { polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -8 });
    return mat;
  }
  if (l.deck) {
    if (!mask) throw new Error('Deck surface requires a mask');
    // Keep wear in the deck pass. The ground shade pass ignores depth and
    // would darken the street below when the bridge is cut away.
    if (l.shade !== undefined && softShadeBy) return softShadeBy(l.shade, mask);
    if (l.shade !== undefined) return new THREE.ShaderMaterial({
      blending: THREE.CustomBlending, depthWrite: false, side: THREE.DoubleSide,
      polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -8,
      uniforms: { opacity: { value: l.shade }, cut: CUTAWAY, deck: { value: mask.texture }, box: { value: mask.box } },
      vertexShader: `attribute float alpha; varying float strength; varying vec3 world;
        void main() {
          strength = alpha;
          world = (modelMatrix * vec4(position, 1.)).xyz;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.);
        }`,
      fragmentShader: `uniform float opacity; uniform vec4 cut, box; uniform sampler2D deck;
        varying float strength; varying vec3 world;
        void main() {
          if (world.y > cut.y && distance(world.xz, cut.xz) < cut.w) discard;
          vec2 uv = (vec2(world.x, -world.z) - box.xy) / (box.zw - box.xy);
          if (texture2D(deck, uv).r < .5) discard;
          gl_FragColor = vec4(.08, .07, .06, strength * strength * opacity);
        }`,
    });
    const mat = patterned(new THREE.MeshLambertMaterial({ color: l.color, side: l.topOnly ? THREE.FrontSide : THREE.DoubleSide, depthWrite: false }), PATTERN[l.pattern ?? 'flat'], time, null, { mask: l.exact ? null : mask.texture, box: mask.box });
    Object.assign(mat, { polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -8 });
    return mat;
  }
  if (l.shade !== undefined) {
    if (softShadeBy) return softShadeBy(l.shade);
    // Custom blending keeps it in the ordered ground pass, under buildings and cars.
    return new THREE.ShaderMaterial({
      blending: THREE.CustomBlending, depthWrite: false, depthTest: false,
      // (Not on the bare earth round you in a tunnel: see DIG.)
      uniforms: { opacity: { value: l.shade }, uDig: DIG },
      vertexShader: 'attribute float alpha; varying float vA; varying vec2 vXZ; void main() { vA = alpha; vXZ = (modelMatrix * vec4(position, 1.0)).xz; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
      fragmentShader: 'uniform float opacity; uniform vec4 uDig; varying float vA; varying vec2 vXZ; void main() { if (distance(vXZ, uDig.xy) < uDig.z) discard; gl_FragColor = vec4(0.08, 0.07, 0.06, vA * vA * opacity); }',
    });
  }
  // A ground relief texel covers the whole height of a vertical face,
  // producing dark columns. Use the face normal and its own UVs instead.
  const map = !l.wall ? null : l.pattern === 'slabs' ? sandstoneMap() :
    l.pattern === 'masonry' ? masonryMap() : concreteMap();
  const base = new THREE.MeshLambertMaterial({ color: map ? '#ffffff' : l.color, map, side: THREE.DoubleSide, depthWrite: false, depthTest: false });
  const mat = patterned(base, map ? PATTERN.flat : PATTERN[l.pattern ?? 'flat'], time, l.wall ? null : relief, l.cut ? { mask: null } : null, true, photo, false, true,
    raster && l.raster ? { texture: raster, box: l.raster.box } : null, !!l.wall);
  if (l.blend !== null && l.blend !== undefined) { mat.blending = THREE.CustomBlending; mat.opacity = l.blend; }
  // Seen from behind, a wall would be drawn over the ground above it.
  if (l.wall || l.oneSided) mat.side = THREE.FrontSide;
  return mat;
}

// A mesh of every kind of ground, with and without hill shading: added to the scene
// while the game loads, to have all their shaders compiled up front (compiling one the
// first time a tile has, say, water would hold up that frame).
export function groundSamples(time: { value: number }) {
  const plane = (pattern?: string) => {
    const position = new Float32Array([0, 0, 0, 1, 0, 0, 0, 0, -1]);
    return { position, ...(['groovedRail', 'graniteKerb', 'stairStone', 'pathBorder'].includes(pattern ?? '') ? { trackCoord: new Float32Array(3) } : {}),
      ...(pattern === 'graniteKerb' || pattern === 'pathBorder' ? { kerbAt: new Float32Array(3) } : {}),
      normal: new Float32Array([0, 1, 0, 0, 1, 0, 0, 1, 0]), alpha: new Float32Array(3), ...(LAID_PATTERNS.has(pattern ?? '') || pattern === 'paint' ? { lay: new Float32Array(3) } : {}), index: new Uint32Array([0, 1, 2]) };
  };
  const texture = new THREE.DataTexture(new Uint16Array([THREE.DataUtils.toHalfFloat(1)]), 1, 1, THREE.RedFormat, THREE.HalfFloatType);
  const relief = { texture, box: [0, 0, 1, 1] };
  const layers: GroundLayer[] = Object.keys(PATTERN).map((pattern, order) => ({ order, geometry: plane(pattern), color: '#ffffff', pattern, blend: null }));
  layers.push({ order: layers.length, geometry: plane(), shade: 0.5 });
  // The walls at the steps (ground.ts, stepWalls).
  const wallPlane = () => ({ ...plane(), uv: new Float32Array(6) });
  for (const pattern of ['slabs', 'concrete']) layers.push({ order: layers.length, geometry: wallPlane(), color: '#ffffff', pattern, blend: null, wall: true });
  if (roadRasterEnabled()) {
    const raster: RoadRaster = { box: [0, 1, 1, 0], w: 1, h: 1, cells: new Uint8Array([255]) };
    layers.push({ order: layers.length, geometry: plane(), color: '#ffffff', pattern: 'asphalt', raster });
  }
  // And the bridge decks' kinds.
  const decks: GroundLayer[] = [
    ...Object.keys(PATTERN).map((pattern, order) => ({ order, geometry: plane(pattern), color: '#ffffff', pattern, blend: null, deck: true, level: 1 })),
    { order: 0, geometry: plane(), color: '#ffffff', pattern: 'concrete', blend: null, slab: true, level: 1 },
  ];
  const mask = { texture: new THREE.DataTexture(new Uint8Array([255]), 1, 1, THREE.RedFormat, THREE.UnsignedByteType), box: [0, 1, 1, 0] };
  mask.texture.needsUpdate = true;
  const flat = new Surfaces(layers, {}), shaded = new Surfaces(layers.filter(l => !l.wall).map(l => ({ ...l, geometry: plane(l.pattern) })), { relief });
  const decked = new Surfaces(decks, { masks: new Map([[1, mask]]) });
  const group = new THREE.Group();
  group.add(flat.group, shaded.group, decked.group);
  return { group, dispose: () => { flat.dispose(); shaded.dispose(); decked.dispose(); texture.dispose(); } };
}
