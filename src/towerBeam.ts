import * as THREE from 'three';
import proj4 from 'proj4';
import { FLOOD_ON } from './lamps.ts';
import type { Bounds } from './map/geo.ts';
import type { Sky } from './sky.ts';
import type { Conditions } from './weather.ts';

// The blue laser over the Žižkov TV tower: since December 2026 a "beam of peace" (twelve
// Kvant lasers) shines straight up from sunset to midnight every evening. In low cloud it
// ends in a wide blue glow on the cloud base. The tower's axis and the top of its concrete
// (122 m up, where the white mast starts) are measured from the map; which column carries
// the lasers isn't published, so the beam stands just off the mast, as photos show it.
const AXIS: [number, number] = [14.45106, 50.08102];
const TOP = 380; // m above sea level
const OFF = 4.5; // m from the mast's axis
const CLEAR_REACH = 2600, CLOUD_BASE = 650; // m above the top
const COLOUR = new THREE.Color('#4a3dff');
const step = THREE.MathUtils.smoothstep;

// Across the beam: a narrow core in a soft scattered halo. Along it: lit from the
// lasers' head, fading as the air thins and the beam spreads.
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
      const v = (Math.exp(-u * u * 60) * .85 + Math.exp(-u * u * 7) * .25) * fade;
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

function glowTexture() {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 128;
  const ctx = canvas.getContext('2d')!;
  const g = ctx.createRadialGradient(64, 64, 0, 64, 64, 64);
  for (const [r, a] of [[0, 1], [.05, .8], [.15, .38], [.35, .16], [.65, .05], [1, 0]]) g.addColorStop(r, `rgba(255,255,255,${a})`);
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 128, 128);
  const map = new THREE.CanvasTexture(canvas);
  map.colorSpace = THREE.SRGBColorSpace;
  return map;
}

export class TowerBeam {
  private beam?: THREE.Mesh<THREE.PlaneGeometry, THREE.MeshBasicMaterial>;
  private glow?: THREE.Mesh<THREE.CircleGeometry, THREE.MeshBasicMaterial>;
  private at?: THREE.Vector3;

  constructor(private scene: THREE.Scene, [west, south, east, north]: Bounds, private datum: number) {
    if (east < AXIS[0] - .05 || west > AXIS[0] + .05 || north < AXIS[1] - .03 || south > AXIS[1] + .03) return;
    const projection = `+proj=tmerc +lat_0=${(south + north) / 2} +lon_0=${(west + east) / 2} +ellps=WGS84 +units=m`;
    const [x, y] = proj4('EPSG:4326', projection, AXIS);
    this.at = new THREE.Vector3(x - OFF, TOP - datum, -y);
  }

  private make() {
    const material = (map: THREE.Texture) => {
      const m = new THREE.MeshBasicMaterial({ map, color: COLOUR, fog: false, transparent: true, depthWrite: false,
        blending: THREE.AdditiveBlending, toneMapped: false, side: THREE.DoubleSide });
      m.forceSinglePass = true;
      return m;
    };
    // A unit plane standing on its bottom edge, turned to the camera round its upright axis.
    const plane = new THREE.PlaneGeometry(1, 1).translate(0, .5, 0);
    this.beam = new THREE.Mesh(plane, material(beamTexture()));
    this.beam.name = 'Žižkov tower laser';
    this.glow = new THREE.Mesh(new THREE.CircleGeometry(1, 48).rotateX(Math.PI / 2), material(glowTexture()));
    this.glow.name = 'Žižkov tower laser on the clouds';
    for (const m of [this.beam, this.glow]) {
      m.frustumCulled = false;
      m.renderOrder = 6;
      m.visible = false;
      this.scene.add(m);
    }
  }

  update(camera: THREE.Camera, sky: Sky, weather: Conditions) {
    if (!this.at) return;
    const on = sky.dark * FLOOD_ON.value;
    if (on < .01) {
      if (this.beam) this.beam.visible = this.glow!.visible = false;
      return;
    }
    if (!this.beam) this.make();
    const beam = this.beam!, glow = this.glow!;
    // Low cloud stops the beam and catches its light; on a clear night it thins out up high.
    const cloud = step(weather.cloud, .3, .55);
    const reach = THREE.MathUtils.lerp(CLEAR_REACH, CLOUD_BASE, cloud);
    const dx = camera.position.x - this.at.x, dz = camera.position.z - this.at.z;
    const far = Math.hypot(dx, dz);
    // Not thinner than about two pixels far away (the scattered light reads wider than the beam).
    const width = Math.max(3, far * .003);
    beam.position.copy(this.at);
    beam.rotation.set(0, Math.atan2(dx, dz), 0);
    beam.scale.set(width, reach, 1);
    // Mist and rain scatter it near the tower and swallow it far off.
    const murk = 1 - step(sky.murk, .05, .5) * step(far, 600, 3000) * .85;
    beam.material.opacity = on * murk * (1.5 - .3 * cloud);
    beam.visible = true;
    glow.position.set(this.at.x, this.at.y + reach - 8, this.at.z);
    glow.scale.setScalar(380);
    glow.material.opacity = on * cloud * murk * .9;
    glow.visible = glow.material.opacity > .01;
  }
}
