// Close wheel assemblies for civilian cars. The hub face lies towards +z.
// Radial dimensions are fractions of the tyre radius, axial ones fractions
// of its width. The Blender body supplies the actual measurements per model.
import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';

type Rim = 'steel' | 'truck' | 'classic' | 'city' | 'alloy' | 'split' | 'blade' | 'touring' | 'cab' | 'family';
const templates = new Map<Rim | 'coupe', THREE.BufferGeometry>();
const rimByModel: Partial<Record<string, Rim>> = {
  van: 'steel', smallvan: 'steel', pickup: 'truck', classic: 'classic', mini: 'city',
  hatch: 'alloy', estate: 'split', suv: 'blade', police: 'split', 'sport-sedan': 'touring', coupe: 'touring',
  taxi: 'cab', mpv: 'family', police_city: 'steel',
};

function wheel(rim: Rim) {
  const parts: THREE.BufferGeometry[] = [];
  const part = (g: THREE.BufferGeometry, colour: string) => {
    g.deleteAttribute('uv');
    const c = new THREE.Color(colour), rgb = new Float32Array(g.attributes.position.count * 3);
    for (let i = 0; i < rgb.length; i += 3) rgb.set([c.r, c.g, c.b], i);
    g.setAttribute('color', new THREE.BufferAttribute(rgb, 3));
    parts.push(g);
  };
  // Paint successive rings in the profile itself. The shoulder, bead and lip can
  // share vertices, with no overlapping shells or separate draw for a highlight.
  const turn = (colour: string, profile: [number, number, string?][], n = rim === 'touring' ? 48 : 32) => {
    const g = new THREE.LatheGeometry(profile.map(([r, z]) => new THREE.Vector2(r, z)), n).rotateX(Math.PI / 2);
    part(g, colour);
    for (const [j, [, , shade]] of profile.entries()) {
      if (!shade) continue;
      const c = new THREE.Color(shade);
      for (let i = j; i < g.attributes.color.count; i += profile.length) g.attributes.color.setXYZ(i, c.r, c.g, c.b);
    }
  };
  // Two grooves in the tread, a rounded shoulder, then a raised mould line.
  turn('#191c1e', [[.65, -.41], [.86, -.485], [.966, -.366], [1, -.146],
    [.982, -.126, '#101112'], [1, -.11], [1, .11], [.982, .126, '#101112'], [1, .146],
    [.995, .275], [.954, .395, '#202325'], [.862, .476], [.841, .487, '#343738'], [.818, .482],
    [.719, .469, '#202326'], [.692, .461, '#0f1213'], [.645, .394, '#171819']]);
  const steel = rim === 'steel' || rim === 'truck' || rim === 'classic';
  const recess = rim === 'classic' ? .105 : 0;
  // A single rolled rim, from the dark inside of the barrel to the turned face.
  turn('#383c3d', [[.65, -.41], [.666, .395], [.651, .455, steel ? '#757d80' : '#c9ced0'],
    [.618, .453, steel ? '#62696b' : '#a9afb2'], [.598, .396 - recess, '#52585a'], [.593, -.36]]);
  const disc = (colour: string, radius: number, z: number, segments = 24) =>
    part(new THREE.CircleGeometry(radius, segments).translate(0, 0, z), colour);
  // A bright swept track and a darker hub, visible through the gaps in the casting.
  const rotor = rim === 'touring' ? .561 : steel ? .49 : .505;
  turn('#797c7c', [[rotor, .047, '#393c3e'], [rotor, .115, '#515659'], [rotor - .024, .116],
    [.317, .116], [.288, .133, '#373a3c']], 24);
  disc('#393b3c', .29, .133);
  if (rim === 'touring') {
    // A machined face on a darker casting. Each of the five arms forks near
    // the bolt circle. The flanks continue down into the barrel.
    for (let i = 0; i < 5; i++) for (const side of [-1, 1]) {
      const angle = i * Math.PI * 2 / 5, pos: number[] = [], indices: number[] = [], rgb: number[] = [];
      // Radius, sweep, half width, and outward offset of the cut face.
      const stations = [[.19, .013, .064, .336], [.32, .021, .043, .377], [.41, .071, .028, .402], [.54, .137, .024, .434], [.655, .188, .043, .446]];
      for (const [r, bend, w, z] of stations) {
        for (const [across, depth, tone] of [[-1, -.084, .27], [-.76, -.010, .54], [-.52, .002, .82], [.63, .002, .84], [1, -.022, .45], [.96, -.086, .24]]) {
          const a = angle + .11 * r, off = side * bend + across * w;
          pos.push(Math.cos(a) * r - Math.sin(a) * off, Math.sin(a) * r + Math.cos(a) * off, z + depth);
          rgb.push(tone * .85, tone * .89, tone * .91);
        }
      }
      for (let j = 0; j < stations.length - 1; j++) for (let k = 0; k < 5; k++) {
        const v = j * 6 + k; indices.push(v, v + 6, v + 7, v, v + 7, v + 1);
      }
      const g = new THREE.BufferGeometry(); g.setIndex(indices);
      g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
      g.setAttribute('color', new THREE.Float32BufferAttribute(rgb, 3)); g.computeVertexNormals(); parts.push(g);
    }
    // Tread shoulders, mould lines and valve. Actual gaps remain between spokes.
    const marks: number[] = [], triangles: number[] = [];
    for (let i = 0; i < 56; i++) for (const side of [-1, 1]) {
      const a = i * Math.PI * 2 / 56, first = marks.length / 3;
      for (const [da, r, z] of [[0, .992, .272], [.010, .992, .272], [.041, .951, .403], [.030, .951, .403]]) {
        marks.push(Math.cos(a + side * da) * r, Math.sin(a + side * da) * r, side * z);
      }
      triangles.push(first, first + 1, first + 2, first, first + 2, first + 3);
    }
    const grooves = new THREE.BufferGeometry(); grooves.setIndex(triangles);
    grooves.setAttribute('position', new THREE.Float32BufferAttribute(marks, 3)); grooves.computeVertexNormals(); part(grooves, '#191b1c');
    part(new THREE.CylinderGeometry(.015, .026, .066, 8).rotateX(Math.PI / 2).translate(.47, -.38, .423), '#292d30');
  } else if (steel) {
    // Form each sector of the pressed dish round an oval ventilation hole.
    const truck = rim === 'truck';
    const period = rim === 'classic';
    const count = period ? 12 : truck ? 6 : 10, delta = Math.PI / count;
    for (let i = 0; i < count; i++) {
      const shape = new THREE.Shape();
      const x = Math.cos(delta), y = Math.sin(delta);
      shape.moveTo(0.27 * x, -0.27 * y); shape.lineTo(0.62 * x, -0.62 * y);
      shape.absarc(0, 0, 0.62, -delta, delta, false);
      shape.lineTo(0.27 * x, 0.27 * y); shape.closePath();
      const hole = new THREE.Path();
      hole.absellipse(0.477, 0, period ? .048 : truck ? .091 : .085, period ? .079 : truck ? .137 : .088, 0, Math.PI * 2, true, 0);
      shape.holes.push(hole);
      const g = new THREE.ShapeGeometry(shape, 4), pos = g.attributes.position;
      for (let j = 0; j < pos.count; j++) {
        const r = Math.hypot(pos.getX(j), pos.getY(j));
        pos.setZ(j, (period ? .18 : .24) + .12 * ((r - .46) / .23) ** 2);
      }
      g.computeVertexNormals();
      part(g.rotateZ(i * 2 * delta), period ? '#b8b8b3' : truck ? '#b7bdbe' : '#737b7d');
    }
    if (period) {
      turn('#a8a8a4', [[.301,.21], [.347,.268], [.329,.305], [.308,.317]], 24);
      turn('#4b4d4d', [[.314,.306], [.306,.354], [.283,.39], [.207,.403], [.013,.414]], 24);
      disc('#36383a', .209, .413);
      return mergeGeometries(parts)!;
    }
  } else {
    // Each row describes a cross section (radius, offset, half width, depth).
    // The estate's pairs fan apart at the rim. The SUV has longer, two-tone
    // forks while the fleet and family cars have different one-piece castings.
    // A dark return behind the cut face gives each arm thickness in profile.
    type Section = [number, number, number, number];
    const designs: Record<typeof rim, [number, Section[]]> = {
      split: [5, [[.198, .049, .052, .338], [.32, .056, .054, .391], [.47, .093, .045, .427], [.614, .15, .057, .446]]],
      blade: [5, [[.19, .053, .062, .312], [.30, .071, .068, .387], [.476, .123, .046, .436], [.594, .202, .06, .45]]],
      cab: [7, [[.191, 0, .066, .318], [.31, .024, .061, .375], [.515, .038, .038, .434], [.63, .029, .054, .44]]],
      family: [8, [[.19, 0, .068, .325], [.352, .004, .048, .41], [.624, .067, .076, .442]]],
      city: [6, [[.19, 0, .068, .36], [.36, .016, .062, .398], [.61, .043, .115, .436]]],
      alloy: [5, [[.18, 0, .096, .294], [.282, .014, .093, .363], [.443, .045, .066, .431], [.62, .096, .053, .443]]],
    };
    const [count, rows] = designs[rim];
    const pos: number[] = [], rgb: number[] = [], indices: number[] = [];
    const bevel = rim === 'blade' ? -.16 : -.62;
    const profile = [[-1, -.097, .042], [-1, -.023, .115], [bevel, 0, .68], [.71, 0, .76], [1, -.032, .22], [1, -.095, .044]];
    for (let i = 0; i < count; i++) for (const fork of rim === 'split' || rim === 'blade' ? [-1, 1] : [1]) {
      const a = i * 2 * Math.PI / count, c = Math.cos(a), s = Math.sin(a);
      const first = pos.length / 3, stride = profile.length;
      for (const [r, sweep, w, z] of rows) for (const [offset, depth, tone] of profile) {
        const y = fork * sweep + w * offset;
        pos.push(c * r - s * y, s * r + c * y, z + depth);
        rgb.push(tone * .93, tone * .96, tone);
      }
      for (let row = 1; row < rows.length; row++) for (let col = 1; col < stride; col++) {
        const v = first + (row - 1) * stride + col - 1;
        indices.push(v, v + stride, v + stride + 1, v, v + stride + 1, v + 1);
      }
    }
    const casting = new THREE.BufferGeometry();
    casting.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    casting.setAttribute('color', new THREE.Float32BufferAttribute(rgb, 3));
    casting.setIndex(indices); casting.computeVertexNormals(); parts.push(casting);
  }
  // The face is pierced around each nut. Keeping the bevel and the return
  // on the same vertices makes the recess legible from an oblique angle.
  const bolts = rim === 'truck' ? 6 : rim === 'city' ? 4 : 5;
  turn('#909799', [[steel ? .29 : .242, .235, '#393e40'], [.233, .329], [.222, .382, '#c5cace']], bolts * 4);
  turn('#bec4c7', [[.09, .382], [.082, .404], [.072, .404, '#676e72']], bolts * 2);
  disc('#353b3e', .073, .404, bolts * 2);
  const holes: number[] = [], cells: number[] = [], tones: number[] = [];
  const sector = [[.222, 0], [.222, .5], [.222, 1], [.153, 1], [.09, 1],
    [.09, 0], [.09, -1], [.153, -1], [.222, -1], [.222, -.5]];
  for (let i = 0; i < bolts; i++) {
    const a = (i + .5) * 2 * Math.PI / bolts, x = .154 * Math.cos(a), y = .154 * Math.sin(a);
    const base = holes.length / 3;
    for (const [j, [radius, angle]] of sector.entries()) {
      const b = a + angle * Math.PI / bolts, c = a + j * 2 * Math.PI / sector.length;
      holes.push(radius * Math.cos(b), radius * Math.sin(b), .382,
        x + .047 * Math.cos(c), y + .047 * Math.sin(c), .378,
        x + .037 * Math.cos(c), y + .037 * Math.sin(c), .333);
      tones.push(.42,.45,.47, .22,.25,.26, .014,.016,.018);
      const v = base + j * 3, w = base + (j + 1) % sector.length * 3;
      cells.push(v,w,w+1, v,w+1,v+1, v+1,w+1,w+2, v+1,w+2,v+2);
    }
    part(new THREE.CircleGeometry(.039, 10).translate(x, y, .333), '#171a1c');
    part(new THREE.CircleGeometry(.026, 6).rotateZ(a).translate(x, y, .347), '#90989c');
  }
  const hub = new THREE.BufferGeometry();
  hub.setAttribute('position', new THREE.Float32BufferAttribute(holes, 3));
  hub.setAttribute('color', new THREE.Float32BufferAttribute(tones, 3));
  hub.setIndex(cells); hub.computeVertexNormals(); parts.push(hub);
  return mergeGeometries(parts)!;
}

// The dark tub behind the tyre stays on the body. Without the back of the
// wheel well, daylight and pavement show through the gap above the shoulder.
function wheelWell(x: number, radius: number, z: number, width: number) {
  const pos: number[] = [], indices: number[] = [], side = Math.sign(z);
  const depth = z - side * (width * 0.52 + 0.045);
  pos.push(x, radius - 0.12, depth);
  const segments = 20;
  for (let i = 0; i <= segments; i++) {
    const a = i / segments * Math.PI;
    const px = x + (radius + 0.058) * Math.cos(a), y = radius + (radius + 0.058) * Math.sin(a);
    pos.push(px, y, depth, px, y, z + side * width * 0.43);
    if (!i) continue;
    const back = 1 + i * 2, lip = back + 1;
    indices.push(0, back - 2, back, back - 2, lip, back, back - 2, lip - 2, lip);
  }
  if (side < 0) indices.reverse();
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setIndex(indices);
  g.computeVertexNormals();
  const n = g.attributes.position.count;
  g.setAttribute('color', new THREE.BufferAttribute(new Float32Array(n * 3).fill(0.009), 3));
  g.setAttribute('hinge', new THREE.BufferAttribute(new Float32Array(n * 3), 3));
  g.setAttribute('painted', new THREE.BufferAttribute(new Float32Array(n), 1));
  return g;
}

export function buildStreetWheels(type: string, mounts: readonly number[]) {
  const rim = rimByModel[type] ?? 'alloy';
  const key = type === 'coupe' ? 'coupe' : rim;
  let original = templates.get(key);
  if (!original) {
    original = wheel(rim);
    // Broader all-terrain shoulders, keeping the inboard edge clear of the liner.
    if (rim === 'truck') original.scale(1, 1, 1.12).translate(0, 0, .049);
    const gain = key === 'coupe' ? .14 : rim === 'classic' ? -.119 : rim === 'split' ? .085 : rim === 'blade' ? .064 : rim === 'alloy' ? .036 : 0;
    if (gain) {
      // Change rim diameter without moving the contact patch or the hub.
      const pos = original.attributes.position;
      for (let i = 0; i < pos.count; i++) {
        const x = pos.getX(i), y = pos.getY(i), r = Math.hypot(x, y);
        const scale = r <= .68 ? 1 + gain : 1 + gain * .68 * Math.max(0, 1 - r) / (.32 * r);
        pos.setXY(i, x * scale, y * scale);
      }
    }
    templates.set(key, original);
  }
  const wheels: THREE.BufferGeometry[] = [];
  for (let i = 0; i < mounts.length; i += 4) {
    const [x, radius, z, width] = mounts.slice(i, i + 4);
    const g = original.clone().scale(radius, radius, width);
    if (z < 0) g.rotateY(Math.PI);
    g.translate(x, radius, z);
    const n = g.attributes.position.count, hinge = new Float32Array(n * 3);
    // Negative hinge.z identifies a wheel to the close-body shader. The
    // magnitude holds its radius; the steering axle is ahead of the middle.
    for (let j = 0; j < hinge.length; j += 3) hinge.set([x, z, -radius], j);
    g.setAttribute('hinge', new THREE.BufferAttribute(hinge, 3));
    g.setAttribute('painted', new THREE.BufferAttribute(new Float32Array(n), 1));
    wheels.push(g, wheelWell(x, radius, z, width));
    if (rim !== 'steel' && rim !== 'truck') {
      // The caliper follows steering but stays put as the disc turns.
      const caliper = new THREE.CapsuleGeometry(1, 2, 1, 6).scale(radius * .082, radius * .093, width * .064);
      caliper.deleteAttribute('uv');
      caliper.rotateZ(.26).translate(x - radius * .43, radius * 1.10, z + Math.sign(z) * width * .19);
      const n = caliper.attributes.position.count, pivots = new Float32Array(n * 3), rgb = new Float32Array(n * 3);
      const coat = new THREE.Color(type === 'coupe' ? '#a93227' : '#62625c');
      for (let k = 0; k < n; k++) { pivots.set([x, z, -radius - 2], k * 3); coat.toArray(rgb, k * 3); }
      caliper.setAttribute('color', new THREE.BufferAttribute(rgb, 3)); caliper.setAttribute('hinge', new THREE.BufferAttribute(pivots, 3));
      caliper.setAttribute('painted', new THREE.BufferAttribute(new Float32Array(n), 1)); wheels.push(caliper);
    }
  }
  return wheels;
}
