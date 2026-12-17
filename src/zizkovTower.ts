import * as THREE from 'three';
import proj4 from 'proj4';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import city from '../assets/city-landmarks/placement.json' with { type: 'json' };
import { loadedLandmarks } from './customLandmark.ts';
import { FLOOD_ON } from './lamps.ts';
import type { Bounds } from './map/geo.ts';
import type { Sky } from './sky.ts';
import type { Conditions } from './weather.ts';

// The Žižkov TV tower as the rest of the city sees it. Its model (city-landmarks/zizkov.glb)
// is drawn with its tile, only within the street views' reach; beyond that the same model
// stands in on its own, with the haze of the distance, so it stays on the skyline. At night
// both are floodlit, and since December 2026 a "beam of peace" (twelve Kvant lasers) shines
// straight up from sunset to midnight every evening, ending in a glow on low cloud.
const SITE = city.find(s => s.name === 'zizkov')!;
const FILE = 'city-landmarks/zizkov.glb';

// Heights in the model (m above its foot), read from its mesh: the lower pod 66–78, the
// upper pods 96–120, the shafts' tops 124–138, the mast 138–216.
// The lasers stand on the tallest shaft that doesn't carry the mast (its top in the model's
// own east and south metres); which shaft holds them isn't published, photos show the beam
// beside the mast.
const LASER: [number, number, number] = [5.1, 138, 5.2];
const TALL = 222; // m, foot to the mast's tip
// Red obstruction lamps up the mast and on the shafts' tops (photos; positions approximate).
const AVIATION: [number, number, number][] = [[-5.6, 217, 1.9], [-5.6, 192, 1.9], [-5.6, 165, 1.9],
  [5.1, 138.5, 5.2], [-3, 124.5, -4.8], [-5.6, 140, 1.9]];

// The floodlighting, by height up the tower: blue at the feet, red up the shafts and round
// the pods, the white mast lit from below (photos of the tower at night; approximate).
const BLUE = new THREE.Color('#1f3cff'), RED = new THREE.Color('#ff2418'), WHITE = new THREE.Color('#dfe4ff');
const nightColour = (y: number, out: THREE.Color) => {
  if (y < 22) return out.copy(BLUE).multiplyScalar(.36);
  if (y < 40) return out.copy(BLUE).multiplyScalar(.36 * (1 - (y - 22) / 18));
  if (y > 64 && y < 80 || y > 94 && y < 122) return out.copy(RED).multiplyScalar(.5);
  if (y < 140) return out.copy(RED).multiplyScalar(y > 54 ? .14 : .06);
  return out.copy(WHITE).multiplyScalar(.32 * (1 - (y - 140) / 110));
};

const BEAM = new THREE.Color('#4a3dff');
const CLEAR_REACH = 2600; // m: how high the beam reads on a clear night
const step = THREE.MathUtils.smoothstep;
// How bright an additive glow is, set through its colour: the renderer doesn't always scale
// additive light by opacity.
const shine = (m: { color: THREE.Color; opacity: number }, base: THREE.Color, level: number) => {
  m.color.copy(base).multiplyScalar(level);
  m.opacity = 1;
};
const LAMP = new THREE.Color('#ff2a1a'), FULL = new THREE.Color(1, 1, 1);

// Across the beam: a narrow core in a soft scattered halo. Along it: brightest at the
// lasers, thinning out as the air does.
function beamTexture() {
  const canvas = document.createElement('canvas');
  canvas.width = 64; canvas.height = 256;
  const ctx = canvas.getContext('2d')!;
  const img = ctx.createImageData(64, 256);
  for (let y = 0; y < 256; y++) {
    const along = y / 255; // 0 at the top of the picture (the beam's far end), 1 at the lasers
    const fade = Math.min(1, along * 25) * (.3 + .7 * Math.pow(along, .8));
    for (let x = 0; x < 64; x++) {
      const u = (x + .5) / 32 - 1;
      const v = (Math.exp(-u * u * 10) * .75 + Math.exp(-u * u * 2.5) * .3) * fade;
      const i = (y * 64 + x) * 4;
      img.data[i] = img.data[i + 1] = img.data[i + 2] = Math.round(255 * Math.min(1, v));
      img.data[i + 3] = 255;
    }
  }
  ctx.putImageData(img, 0, 0);
  const map = new THREE.CanvasTexture(canvas);
  map.colorSpace = THREE.SRGBColorSpace;
  return map;
}

// The light on the cloud base: bright where the beam meets it, spreading through the cloud
// unevenly, brighter in the thicker parts (a few octaves of value noise over the falloff).
function cloudTexture(seed: number) {
  const N = 256, canvas = document.createElement('canvas');
  canvas.width = canvas.height = N;
  const ctx = canvas.getContext('2d')!, img = ctx.createImageData(N, N);
  const hash = (x: number, y: number) => {
    const s = Math.sin(x * 127.1 + y * 311.7 + seed * 74.7) * 43758.5453;
    return s - Math.floor(s);
  };
  const noise = (x: number, y: number, period: number) => {
    const xi = Math.floor(x), yi = Math.floor(y), fx = x - xi, fy = y - yi;
    const sx = fx * fx * (3 - 2 * fx), sy = fy * fy * (3 - 2 * fy);
    const h = (a: number, b: number) => hash(((a % period) + period) % period, ((b % period) + period) % period);
    return THREE.MathUtils.lerp(THREE.MathUtils.lerp(h(xi, yi), h(xi + 1, yi), sx), THREE.MathUtils.lerp(h(xi, yi + 1), h(xi + 1, yi + 1), sx), sy);
  };
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
    const u = x / N, v = y / N;
    let n = 0, amp = .5, f = 4;
    for (let o = 0; o < 5; o++, amp /= 2, f *= 2) n += amp * noise(u * f, v * f, f);
    const r = Math.hypot(u - .5, v - .5) * 2;
    const fall = Math.max(0, 1 - r) ** 1.6;
    const core = Math.exp(-r * r * 90);
    const value = Math.min(1, fall * (.25 + 1.5 * Math.max(0, n - .32)) + core * .9);
    const i = (y * N + x) * 4;
    img.data[i] = img.data[i + 1] = img.data[i + 2] = Math.round(255 * value);
    img.data[i + 3] = 255;
  }
  ctx.putImageData(img, 0, 0);
  const map = new THREE.CanvasTexture(canvas);
  map.colorSpace = THREE.SRGBColorSpace;
  return map;
}

function coronaTexture() {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 64;
  const ctx = canvas.getContext('2d')!;
  const g = ctx.createRadialGradient(32, 32, 0, 32, 32, 32);
  for (const [r, a] of [[0, 1], [.12, .85], [.3, .35], [.6, .08], [1, 0]]) g.addColorStop(r, `rgba(255,255,255,${a})`);
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 64, 64);
  const map = new THREE.CanvasTexture(canvas);
  map.colorSpace = THREE.SRGBColorSpace;
  return map;
}

const glowing = (map: THREE.Texture, colour: THREE.Color | null, extra: THREE.MeshBasicMaterialParameters = {}) => {
  const m = new THREE.MeshBasicMaterial({ map, color: colour ?? 0xffffff, fog: false, transparent: true, depthWrite: false,
    blending: THREE.AdditiveBlending, toneMapped: false, side: THREE.DoubleSide, ...extra });
  m.forceSinglePass = true;
  return m;
};

export class ZizkovTower {
  private place?: { x: number; z: number; y: number; turn: number };
  private laser = new THREE.Vector3();
  private beam?: THREE.Mesh<THREE.PlaneGeometry, THREE.MeshBasicMaterial>;
  private clouds: THREE.Mesh<THREE.PlaneGeometry, THREE.MeshBasicMaterial>[] = [];
  private far?: THREE.Group;
  private farMaterials: THREE.MeshLambertMaterial[] = [];
  private lights?: THREE.Group;
  private lightMaterials: [{ color: THREE.Color; opacity: number }, THREE.Color][] = [];
  private loading = false;
  private retryAt = 0;
  private haze = new THREE.Color();

  constructor(private scene: THREE.Scene, [west, south, east, north]: Bounds, datum: number) {
    const [lon, lat] = SITE.origin;
    if (east < lon - .05 || west > lon + .05 || north < lat - .03 || south > lat + .03) return;
    const crs = `+proj=tmerc +lat_0=${(south + north) / 2} +lon_0=${(west + east) / 2} +ellps=WGS84 +units=m`;
    const [x, y] = proj4('EPSG:4326', crs, SITE.origin);
    const [ex, ey] = proj4('EPSG:4326', crs, SITE.axis);
    this.place = { x, z: -y, y: SITE.elevation - datum, turn: Math.atan2(ey - y, ex - x) };
    this.laser.set(...LASER).applyAxisAngle(THREE.Object3D.DEFAULT_UP, this.place.turn).add(new THREE.Vector3(x, this.place.y, -y));
  }

  // The tower's model, loaded a second time for the far view and the floodlights (the
  // browser has the file already when its tile drew it).
  private async load() {
    if (!this.place) return;
    this.loading = true;
    try {
      const { scene: model } = await new GLTFLoader().loadAsync(import.meta.env.BASE_URL + FILE);
      const lights = model.clone(true);
      const colour = new THREE.Color();
      model.traverse(o => {
        if (!(o instanceof THREE.Mesh)) return;
        const original = o.material as THREE.MeshStandardMaterial;
        const m = new THREE.MeshLambertMaterial({ map: original.map, fog: false });
        this.farMaterials.push(m);
        o.material = m;
        o.castShadow = o.receiveShadow = false;
        o.frustumCulled = false;
      });
      // The floodlights' colours as a strip up the tower, looked up by height (the shafts
      // are single faces from foot to top: colours at their corners would blend all the way up).
      // Across the strip, how much a face looks up: the lamps light the walls, not the roofs.
      const strip = document.createElement('canvas');
      strip.width = 8; strip.height = 256;
      const sctx = strip.getContext('2d')!;
      for (let i = 0; i < 256; i++) for (let j = 0; j < 8; j++) {
        nightColour((255 - i) / 255 * TALL, colour).multiplyScalar((1 - j / 7) ** 2).convertLinearToSRGB();
        sctx.fillStyle = `rgb(${Math.round(Math.min(1, colour.r) * 255)},${Math.round(Math.min(1, colour.g) * 255)},${Math.round(Math.min(1, colour.b) * 255)})`;
        sctx.fillRect(j, i, 1, 1);
      }
      const map = new THREE.CanvasTexture(strip);
      map.colorSpace = THREE.SRGBColorSpace;
      map.magFilter = THREE.LinearFilter;
      lights.traverse(o => {
        if (!(o instanceof THREE.Mesh)) return;
        const g = (o.geometry as THREE.BufferGeometry).clone(), p = g.attributes.position, n = g.attributes.normal;
        const uv = new Float32Array(p.count * 2);
        for (let i = 0; i < p.count; i++) { uv[i * 2] = (.5 + 6.5 * Math.max(0, n.getY(i))) / 8; uv[i * 2 + 1] = p.getY(i) * o.scale.y / TALL; }
        g.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
        o.geometry = g;
        // (Just outside the walls it lights, so it never fights them for depth.)
        const m = glowing(map, null, { side: THREE.FrontSide, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -8 });
        this.lightMaterials.push([m, FULL]);
        o.material = m;
        o.scale.multiplyScalar(1.003);
        o.renderOrder = 6;
        o.frustumCulled = false;
      });
      const corona = coronaTexture();
      const lamp = new THREE.SpriteMaterial({ map: corona, color: LAMP, fog: false, transparent: true, depthWrite: false,
        blending: THREE.AdditiveBlending, toneMapped: false });
      for (const [e, up, s] of AVIATION) {
        const sprite = new THREE.Sprite(lamp);
        sprite.position.set(e, up, s);
        sprite.scale.setScalar(5);
        lights.add(sprite);
      }
      for (const [group, name] of [[model, 'Žižkov tower far off'], [lights, 'Žižkov tower floodlights']] as const) {
        group.name = name;
        group.position.set(this.place.x, this.place.y, this.place.z);
        group.rotation.y = this.place.turn;
        group.visible = false;
        this.scene.add(group);
      }
      this.lightMaterials.push([lamp, LAMP]);
      this.far = model;
      this.lights = lights;
    } catch { this.retryAt = performance.now() + 60000; }
    finally { this.loading = false; }
  }

  private makeBeam() {
    const plane = new THREE.PlaneGeometry(1, 1).translate(0, .5, 0);
    this.beam = new THREE.Mesh(plane, glowing(beamTexture(), BEAM));
    this.beam.name = 'Žižkov tower laser';
    // Two layers of lit cloud turning slowly against each other.
    for (const seed of [1, 2]) {
      const cloud = new THREE.Mesh(new THREE.PlaneGeometry(2, 2).rotateX(-Math.PI / 2), glowing(cloudTexture(seed), BEAM));
      cloud.name = 'Žižkov tower laser on the clouds';
      this.clouds.push(cloud);
    }
    for (const m of [this.beam, ...this.clouds]) {
      m.frustumCulled = false;
      m.renderOrder = 6;
      m.visible = false;
      this.scene.add(m);
    }
  }

  // Whether the tower's own model is drawn with its tile just now.
  private nearDrawn() {
    let o: THREE.Object3D | null | undefined = loadedLandmarks.get('zizkov');
    while (o) {
      if (!o.visible) return false;
      if (o === this.scene) return true;
      o = o.parent;
    }
    return false;
  }

  // `street`: the view is at street level (first or third person), not the overhead one.
  update(camera: THREE.Camera, sky: Sky, weather: Conditions, street: boolean) {
    if (!this.place) return;
    const dx = camera.position.x - this.place.x, dz = camera.position.z - this.place.z;
    const far = Math.hypot(dx, dz);
    const night = sky.dark * FLOOD_ON.value;
    const standIn = !this.nearDrawn();
    if ((standIn || night > .01) && !this.far && !this.loading && performance.now() >= this.retryAt) void this.load();

    if (this.far) {
      this.far.visible = standIn;
      if (standIn) {
        // The air between: the tower's colours give way to the haze's with distance, the
        // sooner the mistier it is (the fog itself would hide it as it hides the tiles').
        const k = Math.min(.92, far / 9000 + sky.murk * 1.4 * step(far, 300, 2500));
        this.haze.copy(sky.haze).multiplyScalar(k);
        for (const m of this.farMaterials) { m.color.setScalar(1 - k); m.emissive.copy(this.haze); }
      }
      this.lights!.visible = night > .01;
      const murk = 1 - step(sky.murk, .05, .5) * step(far, 600, 3000) * .8;
      // (From above, with the camera close to the shafts, their lit feet would cover the park round them: there they're dimmer.)
      for (const [m, base] of this.lightMaterials) shine(m, base, night * murk * (street ? 1 : .04));
    }

    if (night < .01) {
      if (this.beam) this.beam.visible = false;
      for (const c of this.clouds) c.visible = false;
      return;
    }
    if (!this.beam) this.makeBeam();
    const beam = this.beam!;
    // Low cloud stops the beam and catches its light: the more of it, the wider and
    // brighter the glow, and in rain or snow the cloud hangs lower.
    const cloud = step(weather.cloud, .2, .9);
    const low = Math.max(weather.rain, weather.snow, weather.mist * .8);
    const base = THREE.MathUtils.lerp(900, 480, low);
    const reach = THREE.MathUtils.lerp(CLEAR_REACH, base, step(weather.cloud, .2, .55));
    const bx = camera.position.x - this.laser.x, bz = camera.position.z - this.laser.z;
    const bfar = Math.hypot(bx, bz);
    // Wide enough to read from across the city: at least about five pixels.
    const width = Math.max(9, bfar * .005);
    beam.position.copy(this.laser);
    beam.rotation.set(0, Math.atan2(bx, bz), 0);
    beam.scale.set(width, reach, 1);
    // Mist and rain scatter it near the tower and swallow it far off.
    const murk = 1 - step(sky.murk, .05, .5) * step(bfar, 600, 3000) * .85;
    shine(beam.material, BEAM, night * murk * (1.4 + .4 * low));
    beam.visible = true;
    const t = performance.now() / 1000;
    this.clouds.forEach((c, i) => {
      c.position.set(this.laser.x, this.laser.y + reach - 6 - i * 10, this.laser.z);
      c.rotation.y = (i ? -1 : 1) * t * .012 + i * 1.7;
      c.scale.setScalar((240 + 520 * cloud) * (i ? 1.35 : 1));
      const level = night * murk * cloud * (.5 + .4 * cloud) * (i ? .55 : .8);
      shine(c.material, BEAM, level);
      c.visible = level > .01;
    });
  }
}
