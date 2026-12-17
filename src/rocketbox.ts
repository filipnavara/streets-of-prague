import * as THREE from 'three';
import type { ModelCompiler } from './modelWarmup.ts';
import { AVATARS, CLIPS, avatarIndex, inPlace, readClips } from './rocketboxClips.ts';
import { StreetCrowd } from './streetCrowd.ts';
import { PlayerGaze } from './avatarGaze.ts';
import { PlayerFooting, type FootGround } from './playerFooting.ts';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { KTX2Loader } from 'three/examples/jsm/loaders/KTX2Loader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import * as SkeletonUtils from 'three/examples/jsm/utils/SkeletonUtils.js';
import { CAST_LAYER, LIFE_SIZE, LAMP_CAST_LAYER, WARDROBE } from './figures.ts';
import { MOST_AVATARS, STREET_QUALITY, STREET_TIERS } from './streetQuality.ts';
import { AvatarBatches, AVATAR_BATCHING } from './avatarBatches.ts';
import { cutAway } from './shading.ts';
import { fireGear } from './responderGear.ts';
import { bagMaterial, bagOn, courierBag, type Torso } from './courierBag.ts';
import { DYES, dyeMaterial, dress, type DyeState } from './avatarDyes.ts';
import type { Anim, Figures, UniformRole } from './figures.ts';
import { shape as umbrellaShape, material as umbrellaMaterial, colour as umbrellaColour, chance } from './umbrellas.ts';

// First person: the passers-by near you are life-size people from the Microsoft Rocketbox
// avatar library (MIT), walking, jogging, running and standing about with their own
// motion-captured clips (public/rocketbox/, built by assets/rocketbox/build.sh). From above
// they'd be a few pixels, so this is only for the street-level view; everyone further off
// stays the usual instanced figure. Special actions use the figure clips fitted to Bip01.
//
// Each frame the crowd offers its people as it draws them (LIFE_SIZE.claim in figures.ts);
// one near enough is taken and their instance drawn at zero size, and frame() then poses the
// avatars taken this frame and lets go of the rest.
//
// Standing, each takes turns with a few ways of waiting (shifting their weight, looking
// round, a text or a call on the phone). In the rain anyone with their umbrella up holds it
// in the left hand: standing, with Rocketbox's umbrella clip, walking, with that clip's
// left arm over the walk.

// Uniform variants keep each donor’s rig, head, mesh and normal maps.
const UNIFORM_AVATARS: Record<UniformRole, string[]> = {
  dustman: ['male-adult-10', 'male-adult-17'],
  police: ['male-adult-10', 'female-adult-05'],
  medic: ['male-adult-10', 'female-adult-05'],
  fire: ['male-adult-10', 'male-adult-17'],
};
type Move = keyof typeof CLIPS;
const GAITS: Move[] = ['walk', 'jog', 'run'];
// Ways of standing about, taken in turns; in those with "phone" they have one in hand.
const STANDING = {
  f: ['idle_neutral_01', 'idle_neutral_02', 'idle_neutral_09', 'idle_look_around_01', 'cell_phone_textmessage'],
  m: ['idle_neutral_01', 'idle_neutral_02', 'idle_neutral_09', 'idle_look_around_01', 'cell_phone_textmessage', 'cell_phone_talk_01'],
};
const UMBRELLA = { f: 'umbrella_idle_01', m: 'umbrella_idle_02' };
const LEFT_ARM = /^Bip01_L_(Clavicle|UpperArm|Forearm|Hand|Finger)/;
const OVER = 50; // how much more the umbrella arm counts than the walk's own
// Taken within STREET_QUALITY.avatarReach of the camera (less in a crowd, see frame())…
const SLACK = 6; // …and given back this much further off
const MOST = MOST_AVATARS; // avatars at once (Ultra's; each tier has its own budget)
// Lower tiers keep the instanced people further away, including their animations.
// The player's own avatar always keeps its slot.
const TURN = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), Math.PI / 2); // their front is +z, the figures' +x

// The clips by name: the gaits, the ways of standing, 'umbrella' (standing with one) and
// 'arm' (just its left arm).
interface Kind { name: string; seatedHips: THREE.Vector3; template: THREE.Object3D; clips: Record<string, THREE.AnimationClip>; stride: Record<Move, number>; contactPhase: number; standing: string[]; uniform?: THREE.MeshStandardMaterial; role?: UniformRole }
interface Person {
  kind: number;
  root: THREE.Object3D;
  mixer: THREE.AnimationMixer;
  actions: Record<string, THREE.AnimationAction>;
  w: Record<string, number>; // how much of each clip shows
  want: Record<string, number>;
  t: Record<string, number>; // seconds into each clip that isn't a gait
  phase: number; // through a stride, 0 to 1
  strideSign: number;
  strideYaw: number; // player's body relative to the direction of the street camera
  gaze?: PlayerGaze;
  footing?: PlayerFooting;
  exit?: Anim['driverExit'];
  rest: string; // the way they're standing about now
  umbrella: number; // the serial number of the umbrella they have up, or -1
  hand: THREE.Object3D; // the left, for the umbrella
  phone: THREE.Mesh; // in the right
  pos: THREE.Vector3;
  last: THREE.Vector3;
  turn: THREE.Quaternion;
  speed: number;
  seen: boolean;
  self: boolean;
  headHidden?: boolean;
  mounted: boolean;
  yieldSlot: boolean;
  nozzle?: THREE.Mesh;
  bag?: THREE.Mesh; // a courier's backpack: yours, or a courier rider's
  wear?: string; // the colour of the bag their two-wheeler's courier wears
  dye?: THREE.MeshStandardMaterial; // their own body material, in their colourway (avatarDyes.ts)
}

// Same two donors as assets/cars/build.py. Keep the identity after the
// doorway handoff and through later changes of renderer detail.
const DRIVER_KINDS=['male-adult-13','female-adult-05'].map(name=>AVATARS.findIndex(([model])=>model===name));
// In the cold months nobody is out in shorts, a strappy top, a T-shirt or rolled sleeves: the
// four who wear them come as someone dressed for the weather (WARDROBE.cold, as the small figures'
// coats). The player keeps the character they chose, and a rider who gets off stays the
// person who rode.
const WINTER: Record<string, string> = { 'male-adult-01': 'male-adult-04', 'female-adult-01': 'female-adult-11', 'female-adult-03': 'female-adult-14',
  'female-adult-08': 'female-adult-05' };
const DRESSED = AVATARS.map(([name], i) => name in WINTER ? AVATARS.findIndex(([model]) => model === WINTER[name]) : i);
function appearance(fig: Figures, anim: Anim, group: number, id: number) {
  if (anim.driverDonor !== undefined) return DRIVER_KINDS[anim.driverDonor];
  const kind = avatarIndex(anim.riderSeed ?? fig.avatarSeed, group, id);
  return WARDROBE.cold > .5 && anim.riderSeed === undefined && fig.avatarSeed === undefined ? DRESSED[kind] : kind;
}

export class LifeSize {
  group = new THREE.Group();
  readonly middle = new StreetCrowd(this.group);
  enabled = true;
  private kinds: Kind[] = [];
  // An avatar keeps its catalogue identity as individual models finish loading.
  private baseKinds: (number | undefined)[] = [];
  private uniforms = new Map<string, number | null>();
  private uniformLoader?: KTX2Loader;
  private pendingUniforms = 0;
  private gear?: ReturnType<typeof fireGear>;
  private figureActions: Record<string, THREE.AnimationClip> = {};
  private state: 'idle' | 'loading' | 'ready' | 'failed' = 'idle';
  private live = new Map<string, Person>();
  private spare: Person[][] = [];
  private ids = new WeakMap<Figures, number>();
  private on = false;
  private cam = new THREE.Vector3();
  private reach = STREET_QUALITY.avatarReach;
  private waitingPriority = 0;
  private nearestWaiting?: { key: string; distance: number };
  private nextCivilian?: string;
  private nextSeen = false;
  private reserved = 0;
  private offered: number[] = []; // how far off this frame's candidates were
  private renderer: unknown;
  private readonly batches: AvatarBatches;
  private batchReady = new Set<number>();
  private batchQueued = new Set<number>();
  private batchFailed = new Map<number, string>();
  private batchWarming = new Map<THREE.Object3D, number>();
  private warming = 0;
  // The colour of the courier's bag on your back (main.ts, bags.ts), or null; and whether
  // your avatar wore it in the last frame (otherwise the overhead figure's is drawn).
  carrying: string | null = null;
  chairGrip?: (hand: THREE.Vector3) => void;
  wearing = false;
  private umbrellas = new THREE.InstancedMesh(gripped(umbrellaShape()), umbrellaMaterial(), MOST);

  constructor(scene: THREE.Scene, renderer: unknown, private playerSeed?: number) {
    this.renderer = renderer;
    const supportsBatches = (renderer as { backend?: { isWebGPUBackend?: boolean } } | null)?.backend?.isWebGPUBackend === true;
    this.batches = new AvatarBatches(this.group, false, supportsBatches);
    this.group.name = 'rocketbox';
    scene.add(this.group);
    this.umbrellas.frustumCulled = false;
    this.umbrellas.count = 0;
    this.umbrellas.setColorAt(0, new THREE.Color());
    this.umbrellas.castShadow = true;
    this.group.add(this.umbrellas);
    LIFE_SIZE.claim = (fig, id, matrix, anim, umbrella) => {
      if (this.claim(fig, id, matrix, anim, umbrella)) return true;
      // The middle-distance atlas has no seated pose. A driver waiting for
      // a full rig uses the door-aware instanced figure drawn by the crowd.
      if (fig.self || anim.driverExit || fig.lifeSize !== true || umbrella >= 0) return false;
      const gid = this.ids.get(fig);
      return gid !== undefined && this.middle.offer(appearance(fig,anim,gid,id), id, matrix, anim, anim.driverDonor === undefined ? fig.colours(id) : undefined);
    };
  }

  // Settles once the player's own avatar and the clips are in (or couldn't load).
  private playerIn!: () => void;
  readonly playerReady = new Promise<void>((done) => { this.playerIn = done; });

  // Starts loading before the game opens in a street view (lifesize.ts): your own avatar
  // and the clips first, the crowd's avatars once `crowdAfter` settles, so they don't
  // hold up the map's tiles.
  preload(crowdAfter: Promise<unknown>) {
    if (this.state === 'idle') void this.load(crowdAfter);
    return this.playerReady;
  }

  // Compiles each avatar's shaders before anyone else is shown in it life size, so a person
  // stepping up close doesn't stall a frame: the avatars are warmed one after another as
  // they load (yours first, behind the loading screen when the game opens in a street view),
  // and the crowd draws a passer-by meanwhile. The avatars share their shaders (the dye,
  // avatarDyes.ts, and the shadow, webgpu.ts), so most of this finds them built already; it
  // catches the few variants that differ between avatars. Each is a copy of the avatar and
  // a passer-by in it, dyed: compiled out of the scene, then drawn for a couple of frames
  // shrunk to nothing where you are, for the sun's shadow pass, which compile leaves out.
  // The passer-by then waits among the spares.
  compile?: ModelCompiler;
  private warmed: boolean[] = []; // by kind: false while it's warming
  private compiled = new Map<number, Promise<void>>();
  private warmQueue: Promise<unknown> = Promise.resolve();
  private waiting: (() => void)[] = []; // (called at the next frame)
  private disposed = false;
  // Settles once your own avatar's shaders are compiled (lifesize.ts, after preload; its
  // shadow's follow in the first frames).
  warm() {
    const player = this.playerSeed === undefined ? undefined : this.baseKinds[this.playerSeed % AVATARS.length];
    return this.warmKind(player ?? 0);
  }
  // Someone else picked to be you (characters.ts) after your avatar was in: the old one
  // goes back among the spares and the next frame dresses you as the new one.
  setPlayer(seed: number) {
    this.playerSeed = seed;
    for (const [key, p] of this.live) {
      if (!p.self) continue;
      p.gaze?.release();
      p.footing?.release();
      p.root.visible = false;
      this.live.delete(key);
      this.spare[p.kind].push(p);
    }
    void this.warm();
  }
  private warmKind(kind: number) {
    let w = this.compiled.get(kind);
    if (!w && this.kinds[kind]) {
      this.warmed[kind] = false;
      let compiled!: () => void;
      this.compiled.set(kind, w = new Promise<void>((done) => { compiled = done; }));
      this.warmQueue = this.warmQueue.then(() => this.warmUp(kind, compiled))
        .catch((e) => console.warn('Life-size people', e)).finally(() => { compiled(); this.warmed[kind] = true; });
    }
    return w;
  }
  private async warmUp(kind: number, compiled: () => void) {
    const k = this.kinds[kind];
    if (!this.compile || this.disposed) return;
    const copy = new THREE.Group();
    copy.add(SkeletonUtils.clone(k.template));
    const batching = this.wantsBatches(), passer = batching || (!k.role && DYES[k.name]) ? this.take(kind) : undefined;
    if (passer) copy.add(passer.root);
    this.warming++;
    try {
      if (batching && passer) {
        // Compile and draw the actual retained batches, with a tiny warm-up rig.
        // A later passer-by then changes only the palette and instance count.
        copy.scale.setScalar(1e-4); copy.position.copy(this.cam);
        this.group.add(copy); copy.updateMatrixWorld(true);
        this.batchWarming.set(passer.root, kind);
        this.syncBatches(); this.batches.updateVisible();
      }
      await (batching && passer ? this.compile(this.group, compile => this.batches.compileOriginal(passer.root, compile)) : this.compile(copy));
      compiled();
      copy.scale.setScalar(1e-4);
      copy.position.copy(this.cam);
      this.group.add(copy);
      await this.frames(2);
      if (batching && this.wantsBatches()) this.batchReady.add(kind);
    } finally {
      this.warming--;
      if (passer) this.batchWarming.delete(passer.root);
      copy.removeFromParent();
      if (passer) { passer.root.visible = false; this.group.add(passer.root); this.spare[kind].push(passer); }
    }
  }

  private wantsBatches() {
    return this.batches.available && AVATAR_BATCHING.value && STREET_QUALITY.avatars >= STREET_TIERS.high.avatars;
  }

  private queueBatchWarm(kind: number) {
    if (this.batchReady.has(kind) || this.batchQueued.has(kind) || this.batchFailed.has(kind)) return;
    this.batchQueued.add(kind);
    this.warmQueue = this.warmQueue.then(async () => {
      if (this.wantsBatches() && !this.batchReady.has(kind)) await this.warmUp(kind, () => {});
    }).catch(e => { this.batchFailed.set(kind, String(e?.stack ?? e)); console.warn('Avatar batches could not warm', e); })
      .finally(() => { this.batchQueued.delete(kind); });
  }

  // Also used by the benchmark when turning batching on after an original-only load.
  async warmBatches() {
    await this.warmQueue;
    if (!this.wantsBatches()) return;
    for (let kind = 0; kind < this.kinds.length; kind++) this.queueBatchWarm(kind);
    await this.warmQueue;
  }

  private syncBatches() {
    const wanted = this.wantsBatches();
    this.batches.setEnabled(wanted);
    if (!wanted) return;
    const ready: { root: THREE.Object3D; kind: number }[] = [];
    for (const p of this.live.values()) {
      if (this.batchReady.has(p.kind)) ready.push(p);
      else if (this.warmed[p.kind]) this.queueBatchWarm(p.kind);
    }
    for (const [root, kind] of this.batchWarming) ready.push({ root, kind });
    this.batches.frame(ready, kind => this.kinds[kind].template);
  }

  // Keep the original rigs as the culler's guides, then copy its colour visibility.
  culled() { this.batches.updateVisible(); }
  private frames(n: number) {
    return new Promise<void>((done) => {
      const tick = () => { if (--n > 0) this.waiting.push(tick); else done(); };
      this.waiting.push(tick);
    });
  }

  private async load(crowdAfter: Promise<unknown> = Promise.resolve()) {
    this.state = 'loading';
    let ktx2: KTX2Loader | undefined;
    try {
      ktx2 = new KTX2Loader().setTranscoderPath('rocketbox/');
      ktx2.detectSupport(this.renderer as never);
      const loader = new GLTFLoader().setKTX2Loader(ktx2).setMeshoptDecoder(MeshoptDecoder);
      const animations = Promise.all(['clips', 'actions'].map(async (file) =>
        readClips(await (await fetch(`rocketbox/${file}.bin`)).arrayBuffer()))).then(([clips, actions]) => {
        this.figureActions = actions;
        return clips;
      });
      // Fetch the player's mesh alongside the clips. In the over-the-shoulder
      // view it fills the foreground while the crowd is still coming in.
      const player = this.playerSeed === undefined ? -1 : this.playerSeed % AVATARS.length;
      const loads = AVATARS.map(async ([name, sex], avatar) => {
        const fetchModel = () => loader.loadAsync(`rocketbox/${name}.glb`);
        const [byName, g] = await Promise.all([animations, avatar === player ? fetchModel()
          : Promise.all([animations, crowdAfter.catch(() => {})]).then(fetchModel)]);
        g.scene.traverse((o) => {
          if (!(o instanceof THREE.SkinnedMesh)) return;
          // (175 face shapes we never use: each would cost every vertex every frame.)
          o.geometry.morphAttributes = {};
          o.morphTargetInfluences = undefined;
          o.morphTargetDictionary = undefined;
          o.castShadow = o.receiveShadow = true;
          o.layers.enable(LAMP_CAST_LAYER);
          // Identify hair, glasses and the face before batching replaces their materials.
          o.userData.head = /_(head|opacity|glasses)$/.test(o.material.name);
          // (Lit by the street lamps at night, like the rest of the street.)
          for (const m of Array.isArray(o.material) ? o.material : [o.material]) cutAway(m, 'rocketbox');
          o.frustumCulled = false; // (their bounds are of the bind pose)
          o.userData.cullRadius = 1.3; // (round the hips, for leaving out those the buildings hide: occlusion.ts)
        });
        const hips = g.scene.getObjectByName('Bip01')?.position.y ?? 0.9;
        const kind: Kind = { name, seatedHips:new THREE.Vector3(), template: g.scene, clips: {}, stride: {} as Kind['stride'], contactPhase: sex === 'm' ? .97 : .425, standing: STANDING[sex] };
        for (const move of GAITS) [kind.clips[move], kind.stride[move]] = inPlace(byName[`${sex}_${CLIPS[move]}`], hips);
        for (const name of STANDING[sex]) kind.clips[name] = inPlace(byName[`${sex}_${name}`], hips)[0];
        const umbrella = (kind.clips.umbrella = inPlace(byName[`${sex}_${UMBRELLA[sex]}`], hips)[0]);
        kind.clips.arm = new THREE.AnimationClip('arm', umbrella.duration, umbrella.tracks.filter((t) => LEFT_ARM.test(t.name)));
        for (const [name, base] of Object.entries(this.figureActions)) {
          if (name.endsWith('Male')) continue;
          const riding = name === 'bike' || name === 'moto' || name === 'bikeStand' || name === 'motoStand';
          const clip = riding && sex === 'm' ? this.figureActions[name+'Male'] ?? base : base;
          // actions.mjs stores travel in units of the reference avatar's hip height.
          const position = clip.tracks[0].clone();
          for (let i = 0; i < position.values.length; i++) position.values[i] *= hips;
          kind.clips[name] = new THREE.AnimationClip(name, clip.duration, [position, ...clip.tracks.slice(1)]);
        }
        const seated=kind.clips.getin?.tracks[0];
        if (seated) {
          kind.seatedHips.fromArray(seated.values,seated.values.length-3);
          const parent=g.scene.getObjectByName('Bip01')?.parent;
          if (parent) { parent.updateWorldMatrix(true,false); kind.seatedHips.applyMatrix4(parent.matrixWorld); }
        }
        this.baseKinds[avatar] = this.kinds.push(kind) - 1;
        this.spare.push([]);
        if (avatar === player) this.playerIn();
        void this.warmKind(this.baseKinds[avatar]!);
      });
      if (player < 0) void animations.then(() => this.playerIn(), () => this.playerIn());
      void loads[player]?.catch(() => this.playerIn());
      // Keep the shared decoder alive until the last request settles, even if
      // one model fails. Each ready character can already be drawn meanwhile.
      const results = await Promise.allSettled(loads);
      results.forEach((result, i) => {
        if (result.status === 'rejected') console.warn('Avatar could not load', AVATARS[i][0], result.reason);
      });
      this.state = this.kinds.length ? 'ready' : 'failed';
    } catch (e) {
      console.warn('Life-size people could not load', e);
      this.state = 'failed';
    } finally {
      this.playerIn();
      ktx2?.dispose(); // (its decoding workers: everything's decoded by now)
    }
  }

  // The person can keep their instanced outfit while this particular texture
  // loads. The first crew to appear shares one decoder across concurrent loads.
  private uniformKind(role: UniformRole, id: number) {
    const donors = UNIFORM_AVATARS[role], name = donors[id % donors.length], key = role + '-' + name;
    if (!this.uniforms.has(key)) {
      const base = this.baseKinds[AVATARS.findIndex(([avatar]) => avatar === name)];
      if (base === undefined) return null;
      this.uniforms.set(key, null);
      void this.loadUniform(key, this.kinds[base], role);
    }
    return this.uniforms.get(key);
  }

  private async loadUniform(key: string, base: Kind, role: UniformRole) {
    let body: THREE.MeshStandardMaterial | undefined;
    base.template.traverse((o) => {
      if (o instanceof THREE.SkinnedMesh && o.material instanceof THREE.MeshStandardMaterial && o.material.name.endsWith('_body')) body = o.material;
    });
    if (!body) return;
    this.pendingUniforms++;
    try {
      this.uniformLoader ??= new KTX2Loader().setTranscoderPath('rocketbox/').detectSupport(this.renderer as never);
      const map = await this.uniformLoader.loadAsync(`rocketbox/${key}.ktx2`);
      map.colorSpace = THREE.SRGBColorSpace;
      const uniform = body.clone();
      uniform.map = map;
      cutAway(uniform, 'rocketbox');
      const index = this.kinds.push({ ...base, role, uniform, standing: ['idle_neutral_01', 'idle_neutral_02'] }) - 1;
      this.spare[index] = [];
      this.uniforms.set(key, index);
    } catch (e) { console.warn('Crew uniform could not load', key, e); }
    finally {
      if (--this.pendingUniforms === 0) {
        this.uniformLoader?.dispose();
        this.uniformLoader = undefined;
      }
    }
  }

  // Do not retire the manager's buffers while shader preparation is using them.
  get idle() { return this.state !== 'loading' && this.pendingUniforms === 0 && this.warming === 0; }

  // Lets go of the avatars, their clips and textures, and stops offering to draw anyone.
  dispose() {
    this.disposed = true;
    this.batches.dispose();
    this.middle.dispose();
    if (LIFE_SIZE.claim) LIFE_SIZE.claim = null;
    this.group.removeFromParent();
    const textures = new Set<THREE.Texture>();
    const seen = new Set<object>();
    const free = (o: THREE.Object3D) => o.traverse((m) => {
      if (!(m instanceof THREE.Mesh)) return;
      if (m.geometry !== PHONE && !seen.has(m.geometry)) { seen.add(m.geometry); m.geometry.dispose(); }
      for (const mat of Array.isArray(m.material) ? m.material : [m.material]) {
        if (mat === PHONE_LOOK || seen.has(mat)) continue;
        seen.add(mat);
        for (const v of Object.values(mat)) if (v instanceof THREE.Texture) textures.add(v);
        mat.dispose();
      }
    });
    for (const k of this.kinds) {
      if (!k.uniform) { free(k.template); continue; }
      if (k.uniform.map) textures.add(k.uniform.map);
      k.uniform.dispose();
    }
    if (this.gear) { free(this.gear.helmet); free(this.gear.nozzle); }
    for (const t of textures) t.dispose();
    for (const p of [...this.live.values(), ...this.spare.flat()]) {
      p.dye?.dispose();
      p.mixer.uncacheRoot(p.root);
      p.root.traverse((m) => { if (m instanceof THREE.SkinnedMesh) m.skeleton.dispose(); });
    }
    this.umbrellas.dispose();
    this.umbrellas.geometry.dispose();
    (this.umbrellas.material as THREE.Material).dispose();
    this.kinds = [];
    this.baseKinds = [];
    this.live.clear();
    this.spare = [];
  }

  // A person in the crowd, as they're drawn: true if they're shown life size instead.
  private claim(fig: Figures, id: number, matrix: THREE.Matrix4, anim: Anim, umbrella: number) {
    if (!this.on) return false;
    if (anim.name !== 'idle' && !GAITS.includes(anim.name as Move) && !this.figureActions[anim.name]) return false;
    const pos = _p.setFromMatrixPosition(matrix);
    const d = Math.hypot(pos.x - this.cam.x, pos.z - this.cam.z);
    if (d < STREET_QUALITY.avatarReach + SLACK && !fig.self) this.offered.push(d);
    let gid = this.ids.get(fig);
    if (gid === undefined) this.ids.set(fig, (gid = this.ids_++));
    const key = anim.driverDonor===undefined ? `${gid}:${id}` : `${gid}:${id}:driver${anim.driverDonor}`;
    let p = this.live.get(key);
    if (p?.yieldSlot) return false;
    if (!p) {
      // (Not someone the camera is inside; you, though, always: see Figures.self.)
      if (!fig.self && (d > (anim.driverExit ? STREET_QUALITY.avatarReach : this.reach) || d < .30)) return false;
      const role = typeof fig.lifeSize === 'string' ? fig.lifeSize : undefined;
      const kind = role ? this.uniformKind(role, id) : this.baseKinds[appearance(fig,anim,gid,id)];
      if (kind == null || (this.warmed[kind] === false && !fig.self)) return false; // (still warming: the crowd draws them)
      const next = key === this.nextCivilian;
      if (next) this.nextSeen = true;
      const hold = fig.self || role || anim.driverExit ? 0 : this.reserved + (this.nextCivilian && !next ? 1 : 0);
      if (!fig.self && this.live.size >= STREET_QUALITY.avatars - hold) {
        if (fig.self || role || anim.driverExit) this.waitingPriority++;
        else if (!this.nearestWaiting || d < this.nearestWaiting.distance) this.nearestWaiting = { key, distance: d };
        return false;
      }
      if (next) this.nextCivilian = undefined;
      p = this.take(kind);
      // (Drivers keep the outfit their seated figure in the car has.)
      if (p.dye) dress(p.dye.userData.dye as DyeState, anim.driverDonor === undefined ? fig.colours(id) : undefined);
      p.self = fig.self;
      p.mounted = false;
      p.yieldSlot = false;
      p.pos.copy(pos);
      p.last.copy(pos);
      p.speed = 0;
      p.strideSign = 1;
      p.strideYaw = 0;
      p.phase = anim.phase;
      const k = this.kinds[p.kind];
      p.rest = k.standing[(gid * 31 + id * 17) % k.standing.length];
      for (const c in p.t) p.t[c] = 0;
      p.t[p.rest] = chance(id, 9) * k.clips[p.rest].duration;
      p.t.umbrella = p.t.arm = chance(id, 10) * k.clips.umbrella.duration;
      p.umbrella = umbrella;
      this.live.set(key, p);
      this.pose(p, anim);
      for (const c in p.w) p.w[c] = p.want[c] ?? 0;
    } else if (!fig.self && (d > (anim.driverExit ? STREET_QUALITY.avatarReach : this.reach) + SLACK ||
      (this.live.size > STREET_QUALITY.avatars && !this.kinds[p.kind].role && !anim.driverExit))) return false;
    // Keep the full shadow. Restore the head on a view change or reuse by a pedestrian.
    if (!!p.headHidden !== fig.firstPerson) {
      p.headHidden = fig.firstPerson;
      p.root.traverse((part) => {
        if (!part.userData.head) return;
        if (fig.firstPerson) { part.layers.disable(0); part.layers.enable(CAST_LAYER); }
        else { part.layers.enable(0); part.layers.disable(CAST_LAYER); }
      });
    }
    p.pos.copy(pos);
    p.wear = anim.bag;
    matrix.decompose(_v, p.turn, _s);
    p.umbrella = umbrella;
    this.pose(p, anim);
    const mounted = anim.name === 'bike' || anim.name === 'moto';
    if (mounted !== p.mounted) {
      p.mounted = mounted;
      p.strideYaw = 0; p.speed = 0;
      p.gaze?.release(); p.footing?.release();
      // Mounting changes the contact points immediately. A walking leg
      // blended into this pose for a few frames would pass through the frame.
      for (const c in p.w) p.w[c] = p.want[c] ?? 0;
    }
    if (anim.driverExit) { p.gaze?.release(); p.footing?.release(); p.strideYaw = 0; }
    p.seen = true;
    return true;
  }
  private ids_ = 0;

  // Gameplay can hold, restart or scrub an action, including the jump apex.
  private setActionTime(p: Person, anim: Anim, name: string, time: number, clock = name) {
    const clip = this.kinds[p.kind].clips[name];
    if (!p.actions[name]) {
      p.actions[name] = p.mixer.clipAction(clip).play();
      p.w[name] = p.want[name] = 0;
    }
    const len = clip.duration;
    p.t[name] = anim.clips[clock].loop ? ((time % len) + len) % len : Math.max(0, Math.min(time, len));
  }

  // Which clips should show, from the figure's own animation.
  private pose(p: Person, anim: Anim) {
    this.targets(p,anim);
    p.exit=anim.driverExit;
    if (!p.exit || !this.figureActions.getin) return;
    const takeover=p.exit.standingWeight;
    for (const c in p.want) p.want[c]*=takeover;
    const clip=this.kinds[p.kind].clips.getin;
    this.setActionTime(p,anim,'getin',clip.duration*p.exit.seatedPhase);
    p.want.getin=1-takeover;
  }

  private targets(p: Person, anim: Anim) {
    for (const c in p.want) p.want[c] = 0;
    // Reuse the left-hand grip while walking with the chair by its top rail.
    const up = p.umbrella >= 0 || (p.self && !!this.chairGrip);
    if (anim.from && anim.w > 0 && this.figureActions[anim.from] && anim.from !== anim.name) {
      this.setActionTime(p, anim, anim.from, anim.ft);
    }
    if (this.figureActions[anim.name]) {
      this.setActionTime(p, anim, anim.name, anim.t);
      p.want[anim.name] = 1;
      if (anim.name==='bike' || anim.name==='moto') {
        const standing = anim.name+'Stand';
        if (this.kinds[p.kind].clips[standing] && (anim.footDown>0 || p.w[standing]>0)) {
          this.setActionTime(p,anim,standing,anim.t,anim.name);
          p.want[standing]=anim.footDown;
          p.want[anim.name]=1-anim.footDown;
        }
      }
      return;
    }
    if (anim.name === 'idle') { p.want[up ? 'umbrella' : p.rest] = 1; return; }
    const g = anim.blend ? anim.gait : GAITS.indexOf(anim.name as Move);
    const lo = Math.min(Math.floor(g), GAITS.length - 2), mix = Math.min(1, Math.max(0, g - lo));
    p.want[GAITS[lo]] = 1 - mix;
    p.want[GAITS[lo + 1]] = mix;
    if (up) p.want.arm = 1;
  }

  private take(kind: number): Person {
    const reuse = this.spare[kind].pop();
    if (reuse) { reuse.root.visible = true; return reuse; }
    const k = this.kinds[kind], root = SkeletonUtils.clone(k.template);
    const uniform = k.uniform;
    if (uniform) root.traverse((o) => {
      if (o instanceof THREE.SkinnedMesh && o.material.name === uniform.name) o.material = uniform;
    });
    let dye: THREE.MeshStandardMaterial | undefined;
    if (!k.role && DYES[k.name]) root.traverse((o) => {
      if (o instanceof THREE.SkinnedMesh && o.material instanceof THREE.MeshStandardMaterial && o.material.name.endsWith('_body')) o.material = dye = dyeMaterial(o.material, k.name, o);
    });
    let nozzle: THREE.Mesh | undefined;
    if (k.role === 'fire') {
      this.gear ??= fireGear();
      const head = root.getObjectByName('Bip01_Head')!, helmet = this.gear.helmet.clone();
      head.getWorldPosition(helmet.position);
      // attach preserves the upright orientation and metre scale on the cm rig.
      head.attach(helmet);
      nozzle = this.gear.nozzle.clone();
      nozzle.visible = false;
      root.add(nozzle);
    }
    const mixer = new THREE.AnimationMixer(root);
    const actions: Person['actions'] = {}, w: Person['w'] = {}, want: Person['want'] = {}, t: Person['t'] = {};
    for (const c in k.clips) {
      if (this.figureActions[c]) continue; // bound on the first use of this action
      actions[c] = mixer.clipAction(k.clips[c]);
      actions[c].play();
      w[c] = want[c] = t[c] = 0;
    }
    const phone = new THREE.Mesh(PHONE, PHONE_LOOK);
    phone.visible = false;
    const right = root.getObjectByName('Bip01_R_Hand');
    if (right) {
      // (The skeleton is in centimetres under Bip01: the phone is sized back up to metres.)
      root.updateMatrixWorld(true);
      const cm = 1 / right.getWorldScale(_s).x;
      phone.scale.setScalar(cm);
      phone.position.set(0.06, 0.022, 0.012).multiplyScalar(cm);
      right.add(phone);
    }
    this.group.add(root);
    return {
      kind, root, mixer, actions, w, want, t, nozzle, dye, phase: 0, strideSign: 1, strideYaw: 0, rest: k.standing[0], umbrella: -1,
      hand: root.getObjectByName('Bip01_L_Hand') ?? root, phone,
      pos: new THREE.Vector3(), last: new THREE.Vector3(), turn: new THREE.Quaternion(), speed: 0, seen: false, self: false, mounted: false, yieldSlot: false,
    };
  }

  // Once a frame, after the crowd is drawn and before the picture: `eyes` is whether the
  // view is first person.
  frame(dt: number, eyes: boolean, camera: THREE.Camera, ground?: FootGround) {
    eyes &&= this.enabled;
    if (this.waiting.length) { const waiting = this.waiting; this.waiting = []; for (const f of waiting) f(); }
    this.middle.frame(dt, eyes, camera);
    if (eyes && this.state === 'idle') void this.load();
    this.on = eyes && this.kinds.length > 0;
    this.cam.copy(camera.position);
    // In a crowd there are more people near than avatars: the reach draws in to the
    // nearest tier budget of them (those beyond it are let go), widening as the crowd thins.
    const o = this.offered.sort((a, b) => a - b);
    const limit = STREET_QUALITY.avatars;
    this.reach = o.length > limit ? Math.min(STREET_QUALITY.avatarReach, o[limit - 1]) : STREET_QUALITY.avatarReach;
    o.length = 0;
    // A nearby responder can arrive after all slots are held by civilians.
    // Give the farthest civilians back to their instanced figures on the next
    // claim, reserving the released slots until the waiting crew can take them.
    this.reserved = this.waitingPriority;
    if (this.waitingPriority) {
      const present = [...this.live.values()].filter(p => p.seen);
      const need = Math.max(0, present.length + this.waitingPriority - limit);
      const civilians = present.filter(p => !p.self && !p.exit && !this.kinds[p.kind].role)
        .sort((a, b) => b.pos.distanceToSquared(this.cam) - a.pos.distanceToSquared(this.cam));
      for (let i = 0; i < Math.min(need, civilians.length); i++) civilians[i].yieldSlot = true;
      this.waitingPriority = 0;
    }
    if (this.reserved || !this.nextSeen) this.nextCivilian = undefined;
    this.nextSeen = false;
    if (this.nearestWaiting && !this.nextCivilian && !this.reserved) {
      // Draw order follows the crowd storage, so a six-metre walker can arrive
      // after all slots were taken by people across the square. Hold the slot
      // for this particular walker until the old avatar is released next frame.
      let free = this.live.size < limit, farthest: Person | undefined;
      let beyond = (this.nearestWaiting.distance + 1.75) ** 2;
      for (const p of this.live.values()) {
        if (!p.seen || p.yieldSlot) { free = true; continue; }
        if (p.self || p.exit || this.kinds[p.kind].role) continue;
        const d2 = (p.pos.x - this.cam.x) ** 2 + (p.pos.z - this.cam.z) ** 2;
        if (d2 > beyond) { beyond = d2; farthest = p; }
      }
      if (free || farthest) {
        if (!free && farthest) farthest.yieldSlot = true;
        this.nextCivilian = this.nearestWaiting.key;
      }
    }
    this.nearestWaiting = undefined;
    let held = 0;
    this.wearing = false;
    for (const [key, p] of this.live) {
      if (!p.seen || !this.on) {
        p.gaze?.release();
        p.footing?.release();
        p.root.visible = false;
        if (p.bag) p.bag.visible = false;
        this.live.delete(key);
        this.spare[p.kind].push(p);
        continue;
      }
      p.gaze?.restore();
      p.footing?.restore();
      p.seen = false;
      const k = this.kinds[p.kind];
      // How fast they're going, from how far they moved: the feet keep pace with the ground.
      if (dt > 0) {
        const dx = p.pos.x - p.last.x, dz = p.pos.z - p.last.z;
        const v = Math.hypot(dx, dz) / dt;
        const measured = Math.min(v,12);
        if (p.self && !p.mounted) {
          // Feet brake with the body. Carrying the old forward cadence
          // through zero made the first backward step play much too fast.
          p.speed = Math.min(measured,p.speed+(measured-p.speed)*(1-Math.exp(-12*dt)));

          // On A/D the camera still looks ahead, but the player's feet must
          // step along the pavement. On S the feet track the ground backwards.
          // Hysteresis keeps a near-sideways diagonal from reversing each frame.
          // At rest keep the stance that just landed. Rotating a stationary
          // pair of feet back towards the camera slid them across the paving.
          let yaw = p.strideYaw;
          if (p.want.walk + p.want.jog + p.want.run > 0) {
            if (p.w.walk+p.w.jog+p.w.run < .01) p.phase=(k.contactPhase+.17)%1;
            if (!p.rest.startsWith('idle_neutral')) p.rest=k.standing[0];
            if (v > .12) {
              const step = _v.set(dx, 0, dz).applyQuaternion(_q.copy(p.turn).invert());
              const forward = step.x / (v * dt);
              if (forward < -.32) p.strideSign = -1;
              else if (forward > -.10) p.strideSign = 1;
              yaw = Math.atan2(-step.z * p.strideSign, step.x * p.strideSign);
            }
            // Shift weight out of the stance as the first step gathers speed,
            // and back onto both feet as actual ground travel ends.
            const moving=THREE.MathUtils.smoothstep(measured,.06,.72);
            p.want.walk*=moving; p.want.jog*=moving; p.want.run*=moving;
            p.want[p.rest]=1-moving;
          } else if (!p.want[p.rest] && !p.want.umbrella) {
            // A jump, fall or door action is posed in the gameplay heading.
            yaw = 0;
          }
          const turn=Math.atan2(Math.sin(yaw-p.strideYaw),Math.cos(yaw-p.strideYaw));
          p.strideYaw += THREE.MathUtils.clamp(turn*(1-Math.exp(-13*dt)),-9*dt,9*dt);
        } else p.speed += (measured-p.speed)*Math.min(1,dt*8);
      }
      p.last.copy(p.pos);
      // Done with one way of standing, they go on to another (the last fades out as it ends).
      if (p.want[p.rest] > 0 && p.t[p.rest] >= k.clips[p.rest].duration - 0.3) {
        const others = k.standing.filter((c) => c !== p.rest && p.w[c] === 0);
        if (others.length) {
          p.rest = others[Math.floor(Math.random() * others.length)];
          p.t[p.rest] = 0;
          p.want[p.rest] = 1;
        }
      }
      let stride = 0, sum = 0;
      for (const c in p.w) {
        p.w[c] += (p.want[c] - p.w[c]) * Math.min(1, dt * 8);
        if (p.w[c] < 0.01 && p.want[c] === 0) p.w[c] = 0; // (a clip at no weight isn't worked out at all)
        if (c in k.stride) { stride += k.stride[c as Move] * p.w[c]; sum += p.w[c]; }
      }
      let sampledPhase = p.phase;
      let plant = 0;
      if (sum > .01 && stride > 0) {
        // The captures cover about two metres per running cycle. Playing that
        // distance literally at the game's sprint speed gave 426 steps/minute.
        // Spend more of a fast stride in flight while the sole still sweeps
        // rapidly backwards through ground contact, twice per complete cycle.
        const captureRate = p.speed * sum / stride;
        const cadence = Math.min(captureRate, (1.46*p.w.walk + 1.58*p.w.jog + 1.89*p.w.run)/sum);
        const phase = p.phase + p.strideSign * cadence * dt;
        p.phase = phase - Math.floor(phase);
        const stretch = cadence > 0 ? Math.min(.78, captureRate/cadence-1) : 0;
        plant = Math.min(1,stretch*3)*Math.min(1,sum);
        sampledPhase = p.phase + stretch*Math.sin(4*Math.PI*(p.phase-k.contactPhase))/(4*Math.PI);
        sampledPhase -= Math.floor(sampledPhase);
      }
      let phone = 0;
      for (const c in p.w) {
        const a = p.actions[c], len = a.getClip().duration;
        a.setEffectiveWeight(c === 'arm' ? p.w[c] * OVER : p.w[c]);
        if (p.w[c] === 0) continue;
        if (c in k.stride) { a.time = sampledPhase * len; continue; }
        if (this.figureActions[c]) { a.time = p.t[c]; continue; }
        p.t[c] += dt;
        // (The umbrella's clips go round; a way of standing is held at its end as it fades.)
        a.time = c === 'umbrella' || c === 'arm' ? p.t[c] % len : Math.min(p.t[c], len);
        if (c.includes('phone')) phone += p.w[c];
      }
      p.phone.visible = phone > 0.5;
      // On foot, yours; riding, the courier's whose two-wheeler it is (car.ts draws it without its box).
      const bag = p.exit ? null : p.mounted ? p.wear : p.self ? this.carrying : null;
      if (bag) {
        const mesh = p.bag ??= wornBag(p.root);
        if (mesh.userData.colour !== bag) { mesh.geometry = bagShape(bag, mesh.userData.torso); mesh.userData.colour = bag; }
        mesh.visible = true;
        if (p.self && !p.mounted) this.wearing = true;
      } else if (p.bag) p.bag.visible = false;
      if (p.nozzle) p.nozzle.visible = (p.w.hose ?? 0) + (p.w.hosewalk ?? 0) > 0.5;
      p.mixer.update(0);
      p.root.position.copy(p.pos);
      p.root.quaternion.copy(p.turn);
      if (p.exit) p.exit.place(p.root,k.seatedHips,TURN);
      else if (p.root.scale.x!==1) p.root.scale.setScalar(1);
      if (p.self && p.strideYaw) p.root.quaternion.multiply(_q.setFromAxisAngle(UP, p.strideYaw));
      p.root.quaternion.multiply(TURN);
      if (p.exit) (p.footing ??= new PlayerFooting(p.root)).sit(p.exit.seatMatrix,1-p.exit.standingWeight);
      // (Not in a seat: no looking round or finding the ground with their feet.)
      if (p.self && !p.mounted && !p.exit) {
        const neutral = p.rest.startsWith('idle_neutral') ? p.w[p.rest] : 0;
        const freedom = Math.min(1, neutral + p.w.walk + p.w.jog + p.w.run);
        (p.gaze ??= new PlayerGaze(p.root)).apply(dt,camera,p.root,freedom);
        const grounded = Math.min(1,p.w[p.rest]+p.w.walk+p.w.jog+p.w.run+(p.w.umbrella ?? 0));
        if (ground && grounded>.01) (p.footing ??= new PlayerFooting(p.root)).apply(dt,ground,p.pos.y,grounded,sampledPhase-k.contactPhase,plant);
        else p.footing?.release();
      }
      if (p.self && this.chairGrip && !p.mounted && !p.exit) {
        this.chairGrip(p.hand.getWorldPosition(_v));
      } else if (p.umbrella >= 0 && held < MOST) {
        // In the left hand, leant in over the head, each a little their own way.
        p.root.updateMatrixWorld(true);
        p.hand.getWorldPosition(_v);
        _q.copy(p.turn).multiply(_tilt.setFromAxisAngle(AHEAD, 0.16 + 0.12 * chance(p.umbrella, 5)));
        this.umbrellas.setMatrixAt(held, _m.compose(_v, _q, _s.setScalar(0.96 + 0.1 * chance(p.umbrella, 3))));
        this.umbrellas.setColorAt(held, umbrellaColour(p.umbrella));
        held++;
      }
    }
    this.umbrellas.count = held;
    this.umbrellas.visible = held > 0;
    this.umbrellas.instanceMatrix.needsUpdate = true;
    if (this.umbrellas.instanceColor) this.umbrellas.instanceColor.needsUpdate = true;
    this.syncBatches();
  }
}

const _p = new THREE.Vector3(), _v = new THREE.Vector3(), _s = new THREE.Vector3();
const _q = new THREE.Quaternion(), _tilt = new THREE.Quaternion(), _m = new THREE.Matrix4();
const AHEAD = new THREE.Vector3(1, 0, 0);
const UP = new THREE.Vector3(0, 1, 0);
// A phone: 7 by 14.5 cm, dark glass. In the hand's own axes the fingers point along +x and
// the palm faces +y.
const PHONE = new THREE.BoxGeometry(0.145, 0.008, 0.07);
const PHONE_LOOK = new THREE.MeshLambertMaterial({ color: '#15161a' });

// A courier's backpack, strapped to the upper spine (Bip01_Spine2) so it rides with the
// walk's sway and lean, and fitted to the wearer's own back, chest and shoulders. That
// bone's axes, in every Rocketbox rig: x up the spine, y forward, z to the left.
const bagShapes = new Map<string, THREE.BufferGeometry>();
const bagShape = (colour: string, torso: Torso) => {
  const key = `${colour}|${torso.back.toFixed(3)}|${torso.top.toFixed(3)}`;
  let g = bagShapes.get(key);
  if (!g) bagShapes.set(key, g = courierBag(colour, torso));
  return g;
};
const BAG_AXES = new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(
  new THREE.Vector3(0, 1, 0), new THREE.Vector3(1, 0, 0), new THREE.Vector3(0, 0, -1)));
// A typical adult's, when the rig won't say.
const TORSO: Torso = { back: -0.13, top: 0.12 };
// The wearer's back and shoulders, from the rest pose of the skin that follows the spine
// and collar bones: the back within 9 cm of the middle, from 14 cm below that bone to 4
// above (below the collar); the top of the shoulders where the straps run, 6 to 11 cm out.
function torsoOf(root: THREE.Object3D): Torso {
  let back = Infinity, top = -Infinity;
  root.traverse((o) => {
    if (!(o instanceof THREE.SkinnedMesh)) return;
    const bones = o.skeleton.bones, at = bones.findIndex((b) => b.name === 'Bip01_Spine2');
    const index = o.geometry.getAttribute('skinIndex'), weight = o.geometry.getAttribute('skinWeight');
    if (at < 0 || !index || !weight) return;
    // (The bone's inverse is scaled to the rig's centimetres: the skin is put in its units.)
    const inverse = o.skeleton.boneInverses[at], unit = 1 / _v.setFromMatrixColumn(inverse, 0).length();
    for (let i = 0; i < index.count; i++) {
      let most = 0, bone = 0;
      for (let k = 0; k < 4; k++) if (weight.getComponent(i, k) > most) { most = weight.getComponent(i, k); bone = index.getComponent(i, k); }
      if (!/^Bip01_(Spine|L_Clavicle|R_Clavicle)/.test(bones[bone].name)) continue;
      o.getVertexPosition(i, _v).multiplyScalar(unit).applyMatrix4(inverse).multiplyScalar(0.01);
      const side = Math.abs(_v.z);
      if (side < 0.09 && _v.x > -0.14 && _v.x < 0.04) back = Math.min(back, _v.y);
      if (side > 0.06 && side < 0.11) top = Math.max(top, _v.x);
    }
  });
  // (Anything far off a person's shape means the rig wasn't read right.)
  const fits = back > -0.25 && back < -0.06 && top > 0.04 && top < 0.25;
  return fits ? { back, top } : TORSO;
}
function wornBag(root: THREE.Object3D) {
  const spine = root.getObjectByName('Bip01_Spine2');
  const torso = spine ? torsoOf(root) : TORSO;
  const mesh = new THREE.Mesh(bagShape('#d70f64', torso), bagMaterial);
  mesh.castShadow = true;
  mesh.visible = false;
  mesh.userData.torso = torso;
  if (!spine) { root.add(mesh); return mesh; }
  // (The skeleton is in centimetres under Bip01: the bag is sized back up to metres.)
  root.updateMatrixWorld(true);
  const cm = 1 / spine.getWorldScale(_s).x, at = bagOn(torso);
  mesh.scale.setScalar(cm);
  mesh.quaternion.copy(BAG_AXES);
  mesh.position.set(at.up, at.forward, 0).multiplyScalar(cm);
  spine.add(mesh);
  return mesh;
}

// The crowd's umbrella moved so that the hand holds it 7 cm up the stick.
function gripped(g: THREE.BufferGeometry) {
  return g.translate(-0.1, -1.22, 0);
}
