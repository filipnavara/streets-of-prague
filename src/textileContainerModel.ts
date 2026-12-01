import * as THREE from 'three';
import { box, finish, join, rod, type Swatch } from './furnitureParts.ts';

const casing = '#5c6564', door = '#65706e', roof = '#78817f';
const seam = '#303a39', steel = '#9ba6a2';
const paint: Swatch = [378, 350, 506, 418];
const frontLabel: Swatch = [4, 4, 508, 332];
const sideLabel: Swatch = [4, 349, 364, 443];
const pullLabel: Swatch = [4, 468, 297, 508];

// A folded profile given as (depth, height) pairs, swept along the width of
// the bin. The recess in the casing leaves space behind the rotating hopper.
function folded(width: number, profile: [number, number][], tone: string, weathered = false) {
  const shape = new THREE.Shape(profile.map(([z, y]) => new THREE.Vector2(-z, y)));
  const g = new THREE.ExtrudeGeometry(shape, { depth: width, bevelEnabled: false });
  g.rotateY(Math.PI / 2).translate(-width / 2, 0, 0);
  if (weathered) {
    const { position, normal, uv } = g.attributes;
    for (let i = 0; i < position.count; i++) {
      const u = Math.abs(normal.getX(i)) > .5 ? position.getZ(i) : position.getX(i);
      uv.setXY(i, .5 + u / 1.14, position.getY(i) / 2);
    }
  }
  return finish(g, tone, weathered ? paint : undefined);
}

function decal(w: number, h: number, swatch: Swatch) {
  return finish(new THREE.PlaneGeometry(w, h), '#ffffff', swatch);
}

export function textileContainerModel(detail: boolean) {
  const parts = [
    box(1.03, .072, .92, 0, .036, -.015, '#454c4a'),
    folded(1.09, [[-.52, .065], [.468, .065], [.468, 1.19], [.275, 1.23],
      [.275, 1.73], [.483, 1.76], [.483, 1.82], [0, 1.94], [-.52, 1.87]], casing, detail),
    folded(1.14, [[-.55, 1.862], [0, 1.935], [.55, 1.797], [.55, 1.843],
      [.025, 1.982], [-.055, 1.982], [-.55, 1.91]], roof),
    // The lip and the two folds above it catch the light independently. A real
    // slot is visible below the rain hood when viewed from the pavement.
    folded(.90, [[.285, 1.22], [.387, 1.226], [.466, 1.32], [.487, 1.477],
      [.47, 1.515], [.375, 1.594], [.285, 1.623]], '#919e97'),
    box(.91, .50, .018, 0, 1.48, .29, seam),
  ];
  for (const x of [-.50, .50]) {
    parts.push(box(.09, .58, .215, x, 1.475, .378, casing));
  }
  if (!detail) {
    parts.push(box(.80, .49, .006, 0, .754, .472, '#dadfce'));
    return join(parts);
  }

  parts.push(box(1.018, 1.060, .019, 0, .639, .470, seam),
    box(.991, 1.035, .022, 0, .639, .480, door, paint),
    decal(.805, .524, frontLabel).translate(0, .754, .493),
    box(.946, .033, .045, 0, 1.182, .473, steel),
    box(.908, .021, .034, 0, 1.505, .473, '#b7c1ba'));
  // An inset keyed escutcheon opposite the two lift-off hinges. Raised folds
  // stiffen the empty lower section of the retrieval door.
  parts.push(box(.051, .112, .020, .445, .825, .497, seam),
    box(.032, .077, .012, .445, .829, .509, steel),
    box(.007, .019, .003, .445, .836, .516, seam));
  for (const y of [.215, .28]) {
    parts.push(box(.77, .014, .014, 0, y, .49, '#78837f'));
  }
  for (const y of [.284, .976]) {
    parts.push(box(.068, .077, .011, -.473, y, .494, '#79847f'),
      rod([-.484, y - .052, .506], [-.484, y + .052, .506], .014, 8, steel));
  }
  // The hand grip stands clear of the hopper, supported by two short elbows.
  for (const x of [-.22, .22]) {
    parts.push(rod([x, 1.429, .474], [x, 1.40, .532], .012, 8, steel));
  }
  parts.push(rod([-.226, 1.4, .532], [.226, 1.4, .532], .015, 10, steel),
    decal(.276, .038, pullLabel).rotateX(.134).translate(0, 1.456, .486));
  for (const side of [-1, 1]) {
    parts.push(rod([side * .542, 1.32, .402], [side * .558, 1.32, .402], .038, 10, steel),
      decal(.65, .171, sideLabel).rotateY(side * Math.PI / 2).translate(side * .547, 1.40, -.025));
    for (const z of [-.473, .412]) {
      parts.push(box(.015, 1.67, .027, side * .546, .94, z, '#707a77'));
    }
  }
  return join(parts);
}

let material: THREE.MeshStandardMaterial | undefined;
export function textileContainerMaterial() {
  if (!material) {
    const map = new THREE.TextureLoader().load(import.meta.env.BASE_URL + 'textile-container.webp');
    map.colorSpace = THREE.SRGBColorSpace;
    map.anisotropy = 4;
    material = new THREE.MeshStandardMaterial({ map, vertexColors: true, roughness: .74, metalness: .08 });
  }
  return material;
}
