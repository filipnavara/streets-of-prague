import * as THREE from 'three';
import { worn, POLE_WEAR, GALVANISED } from './wear.ts';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import type { Point2 } from './map/geo.ts';
import { segDist } from './network.ts';
import type { Post } from './posts.ts';
import { looseFurniture } from './looseFurniture.ts';

// The trams' overhead wires, built with each tile from its tram tracks and buildings.
// A contact wire runs over every track at WIRE above the rails (where the trams'
// pantographs reach, assets/trams/build.py). Every SPAN metres or so a span wire
// crosses the street over the tracks there.
// Each end of it is held as in Prague: anchored to the front of a building when there
// is one close enough (in the old town's narrow streets most are), otherwise on a
// steel pole beside the outermost track. A pole is one of the posts a car can knock
// over (posts.ts): its span wire comes down with it, and the pole is thrown as a loose
// body (looseFurniture.launch) that tumbles and lands however it falls.

const WIRE = 5.6; // m above the rails
const SPAN = 30; // m between supports along a track
const ACROSS = 8; // m either side of a track to look for the tracks beside it
const REACH = 11; // m from the outermost track to a building front it may be anchored to
const POLE_OUT = 3.3, POLE_H = 8.2; // a pole: how far out from the outermost track, how tall
const TRACK_CLEAR = 2.2; // m from a tram centre line, including on the inside of a bend
const POLE_MAX_OUT = 40; // m from the outermost track a pole may be moved to get off the carriageway; beyond it the span wire is left out
const ISLAND = 4; // m: a strip of pavement narrower than this between road and tracks is an island, no place for a pole
const KERB_SET = 0.8; // m a pole stands back from the kerb
const SLIDE = [0, 3, -3, 6, -6, 9, -9]; // m along the track a span may move to find room for its poles
const ANCHOR_H = 7; // m up a building front
const SAG = 0.35; // m the span wire sags in the middle
// How wide a wire is drawn: a little wider than it is, or from up where the camera is it
// would thin out to nothing between the pixels.
const THICK = 0.06;
const POLE_R = 0.18, TOUGH = 9, GIVE = 0.5; // a pole: its radius at the foot, how hard a hit knocks it over, how much it slows the car
const POLE_MASS = 400; // kg, a steel traction pole
let thrown = 0; // the bodies of the poles knocked over, numbered

const WIRE_POLE = worn(new THREE.MeshLambertMaterial({ color: GALVANISED }), { ...POLE_WEAR, heightAttr: true });
WIRE_POLE.customProgramCacheKey = () => 'wire-pole';
// A pole standing on its foot at the origin, for one that is falling.
let fallen: THREE.BufferGeometry | null = null;
// (`wearH`: the height above its foot, for the grime once it's merged in place: wear.ts.)
const footHeight = (g: THREE.BufferGeometry, at?: number) => {
  const p = g.attributes.position, h = new Float32Array(p.count);
  for (let i = 0; i < p.count; i++) h[i] = at ?? p.getY(i);
  return g.setAttribute('wearH', new THREE.BufferAttribute(h, 1));
};
const poleGeometry = () => fallen ||= footHeight(mergeGeometries([
  new THREE.CylinderGeometry(0.12, POLE_R, POLE_H, 8).translate(0, POLE_H / 2, 0).toNonIndexed(),
  new THREE.SphereGeometry(0.18, 8, 4).translate(0, POLE_H, 0).toNonIndexed(),
]));

type HeightAt = (x: number, y: number) => number;
interface Seg { ax: number; ay: number; bx: number; by: number }

// Where the ray from (px, py) along (dx, dy) first crosses a segment, as the distance
// along it (Infinity if it doesn't within `max`).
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

function segments(lines: Point2[][]): Seg[] {
  const out: Seg[] = [];
  for (const pts of lines) for (let i = 0; i < pts.length - 1; i++) out.push({ ax: pts[i][0], ay: pts[i][1], bx: pts[i + 1][0], by: pts[i + 1][1] });
  return out;
}

// `rails`: the tile's tram tracks; `buildings`: the outer rings of the buildings in and
// round it; `ground`: the height a track is at (on a bridge deck where there is one).
// Only the tile's own tracks get wire. The neighbouring tracks also count when
// finding the outside of a pair and checking a pole's clearance at a tile edge.
export function overheadWires(rails: Point2[][], buildings: Point2[][], ground: HeightAt, terrain: HeightAt, onRoad: (x: number, y: number) => boolean = () => false,
  own: (x: number, y: number) => boolean = () => true, nearby: Point2[][] = [], roof?: (x: number, y: number, z: number) => number) {
  // A tram under a bridge hangs its wire below the soffit. A pole
  // supporting the span here would stand through the upper road.
  const contact = (x: number, y: number) => {
    const z = ground(x, y);
    return Math.min(z + WIRE, (roof?.(x, y, z) ?? Infinity) - .1);
  };
  // Each wire a flat ribbon facing up, THICK wide.
  const lines: number[] = [];
  const poles: THREE.BufferGeometry[] = [];
  let vertices = 0; // in `poles` so far
  const add = (g: THREE.BufferGeometry) => { poles.push(g); vertices += g.attributes.position.count; };
  // Each pole: where it is, its vertices in the poles' mesh, and its span wire's in the wires'.
  const standing: { post: Post; x: number; y: number; z: number; from: number; to: number; span: [number, number] }[] = [];
  const line = (ax: number, ay: number, az: number, bx: number, by: number, bz: number) => {
    const l = Math.hypot(bx - ax, by - ay);
    if (l < 1e-3) return;
    const ox = (-(by - ay) / l) * THICK / 2, oy = ((bx - ax) / l) * THICK / 2;
    lines.push(ax + ox, az, -(ay + oy), ax - ox, az, -(ay - oy), bx + ox, bz, -(by + oy));
    lines.push(bx + ox, bz, -(by + oy), ax - ox, az, -(ay - oy), bx - ox, bz, -(by - oy));
  };

  // The contact wires, a point every 10 m or less so they follow the ground.
  for (const pts of rails) {
    for (let i = 0; i < pts.length - 1; i++) {
      const [ax, ay] = pts[i], [bx, by] = pts[i + 1], n = Math.max(1, Math.ceil(Math.hypot(bx - ax, by - ay) / 10));
      for (let k = 0; k < n; k++) {
        const x0 = ax + ((bx - ax) * k) / n, y0 = ay + ((by - ay) * k) / n;
        const x1 = ax + ((bx - ax) * (k + 1)) / n, y1 = ay + ((by - ay) * (k + 1)) / n;
        line(x0, y0, contact(x0, y0), x1, y1, contact(x1, y1));
      }
    }
  }

  if (!rails.length) return { meshes: [], posts: [] };
  const routes = [...rails, ...nearby];
  const tracks = segments(routes);
  // A perpendicular ray can miss a branch, a curve or the end of a track.
  const onTrack = (x: number, y: number) => routes.some(pts =>
    pts.some((p, i) => i > 0 && segDist(x, y, pts[i - 1], p) < TRACK_CLEAR));
  const walls = segments(buildings);
  const placed: Point2[] = [];
  const pole = (x: number, y: number) => {
    const z = terrain(x, y), from = vertices;
    add(poleGeometry().clone().translate(x, z, -y));
    const post: Post = { x, y, z, r: POLE_R, tough: TOUGH, give: GIVE, down: null };
    standing.push({ post, x, y, z, from, to: vertices, span: [0, 0] });
  };
  // Part of the pole mesh so a knocked-down support loses its arm too.
  const brace = (a: THREE.Vector3, b: THREE.Vector3, radius: number) => {
    const axis = b.clone().sub(a);
    const tube = new THREE.CylinderGeometry(radius, radius, axis.length(), 6).toNonIndexed();
    tube.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), axis.normalize()));
    tube.translate((a.x + b.x) / 2, (a.y + b.y) / 2, (a.z + b.z) / 2);
    add(footHeight(tube, POLE_H));
  };
  const rosette = (x: number, y: number, z: number) => {
    add(footHeight(new THREE.BoxGeometry(0.3, 0.3, 0.3).translate(x, z, -y).toNonIndexed(), 9));
  };

  for (const pts of rails) {
    let next = SPAN / 2;
    let along = 0;
    for (let i = 0; i < pts.length - 1; i++) {
      const [ax, ay] = pts[i], [bx, by] = pts[i + 1], len = Math.hypot(bx - ax, by - ay);
      if (len < 1e-6) continue;
      const dx = (bx - ax) / len, dy = (by - ay) / len, nx = -dy, ny = dx;
      while (next <= along + len) {
        const f = next - along, px = ax + dx * f, py = ay + dy * f;
        next += SPAN;
        // One span wire for the tracks side by side: not again for the track beside.
        if (placed.some(([qx, qy]) => Math.hypot(qx - px, qy - py) < SPAN * 0.45)) continue;
        placed.push([px, py]);
        // The span's two ends at a point on the track: a building front within reach, or a
        // pole beside the outermost track it crosses; null where a pole has nowhere to stand.
        let arm: (() => void) | undefined;
        const span = (px: number, py: number) => {
          // The tracks this span crosses, as distances along the normal.
          const at = [0];
          for (const s of [1, -1]) {
            let from = 0;
            for (;;) {
              const t = cast(tracks, px + nx * s * (from + 0.5), py + ny * s * (from + 0.5), nx * s, ny * s, ACROSS - from);
              if (!Number.isFinite(t)) break;
              from += 0.5 + t;
              at.push(s * from);
            }
          }
          const lo = Math.min(...at), hi = Math.max(...at), z = ground(px, py);
          if (roof && roof(px, py, z) < z + POLE_H) return null;
          const ends = [-1, 1].map((s) => {
            const edge = s > 0 ? hi : lo, ox = px + nx * edge, oy = py + ny * edge;
            const wall = cast(walls, ox, oy, nx * s, ny * s, REACH);
            if (Number.isFinite(wall)) {
              const x = ox + nx * s * wall, y = oy + ny * s * wall, h = Math.max(terrain(x, y) + ANCHOR_H, z + WIRE + 0.8);
              return { x, y, z: h, build: () => rosette(x, y, h) };
            }
            // Beside the tracks, but not in the carriageway: out to the pavement when the street is wide.
            // A narrow island between the tracks and the road (a tram stop's platform) has no poles in
            // Prague; they stand on the pavement beyond, set back from its kerb.
            const at = (out: number) => [ox + nx * s * out, oy + ny * s * out] as const;
            const clear = (out: number) => { const [x, y] = at(out); return !onRoad(x, y) && !onTrack(x, y); };
            for (let out = POLE_OUT; out <= POLE_MAX_OUT; out += .25) {
              const [x0, y0] = at(out);
              if (!own(x0, y0) || (roof && roof(x0, y0, z) < terrain(x0, y0) + POLE_H)) break;
              if (!clear(out)) continue;
              // How wide this strip is: to the next road or track, a building, the tile's edge or out of reach.
              const wall = cast(walls, x0, y0, nx * s, ny * s, POLE_MAX_OUT);
              let w = 0;
              while (out + w + .25 <= POLE_MAX_OUT && w + .25 < wall) {
                const [x, y] = at(out + w + .25);
                if (!own(x, y) || !clear(out + w + .25)) break;
                w += .25;
              }
              const [ex, ey] = at(out + w + .25);
              const pavement = !own(ex, ey) || w + .25 >= wall || out + w + .25 > POLE_MAX_OUT || w >= ISLAND;
              if (!pavement) { out += w; continue; }
              const set = Math.min(KERB_SET, w / 2), [x, y] = at(out + set);
              return { x, y, z: Math.max(terrain(x, y) + POLE_H - 0.6, z + WIRE + 0.6), build: () => pole(x, y) };
            }
            return null;
          });
          // A tile seam can follow the reservation for a long way. If the
          // opposite pavement is outside this tile, keep a short braced arm
          // from a single post beside the tracks rather than losing all support.
          if (!arm && ends.includes(null) && hi - lo < 5) {
            for (const sign of [-1, 1]) {
              const edge = sign > 0 ? hi : lo, far = sign > 0 ? lo : hi;
              const x = px + nx * (edge + sign * 2.5), y = py + ny * (edge + sign * 2.5);
              if (!own(x, y) || onRoad(x, y) || onTrack(x, y)) continue;
              const h = terrain(x, y);
              if ((roof && roof(x, y, z) < h + POLE_H) || Math.abs(h - z) > 1 || cast(walls, px, py, nx * sign, ny * sign, Math.abs(edge) + 2.5) < Infinity) continue;
              const bx = px + nx * (far - sign * .45), by = py + ny * (far - sign * .45);
              arm = () => {
                pole(x, y);
                const top = z + WIRE + .5, tip = new THREE.Vector3(bx, top, -by);
                brace(new THREE.Vector3(x, top, -y), tip, .052);
                brace(new THREE.Vector3(x, h + POLE_H - .35, -y), tip, .03);
                for (const d of at) {
                  const contact = new THREE.Vector3(px + nx * d, z + WIRE, -(py + ny * d));
                  brace(contact, contact.clone().setY(top), .025);
                }
                standing[standing.length - 1].to = vertices;
              };
              break;
            }
          }
          return ends.every((e) => e) ? ends as NonNullable<(typeof ends)[number]>[] : null;
        };
        // Where a pole would stand past the tile's edge (a track along it), a few metres
        // up or down the track may have room for both; else no span wire here.
        let ends: ReturnType<typeof span> = null;
        for (const o of SLIDE) {
          if (f + o < 0 || f + o > len) continue;
          ends = span(px + dx * o, py + dy * o);
          if (ends) break;
        }
        if (!ends) { arm?.(); continue; }
        const held = standing.length;
        for (const e of ends) e.build();
        // The span wire, sagging a little.
        const [a, b] = ends, n = 6, pt = (k: number) => {
          const u = k / n;
          return [a.x + (b.x - a.x) * u, a.y + (b.y - a.y) * u, a.z + (b.z - a.z) * u - SAG * 4 * u * (1 - u)];
        };
        const first = lines.length;
        for (let k = 0; k < n; k++) {
          const [x0, y0, z0] = pt(k), [x1, y1, z1] = pt(k + 1);
          line(x0, y0, z0, x1, y1, z1);
        }
        for (let k = held; k < standing.length; k++) standing[k].span = [first / 3, lines.length / 3];
      }
      along += len;
    }
  }

  const out: THREE.Mesh[] = [];
  let wireMesh: THREE.Mesh | null = null, poleMesh: THREE.Mesh | null = null;
  if (lines.length) {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(lines, 3));
    g.computeVertexNormals();
    wireMesh = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ color: '#202223', side: THREE.DoubleSide }));
    wireMesh.castShadow = true;
    out.push(wireMesh);
  }
  if (poles.length) {
    poleMesh = new THREE.Mesh(mergeGeometries(poles), WIRE_POLE);
    poleMesh.castShadow = true;
    out.push(poleMesh);
  }
  // Knocked over: the pole and its span wire gone from the tile's meshes, and in its
  // place one drawn where its body has taken it (drawn with the tile, so gone with it).
  const collapse = (mesh: THREE.Mesh | null, from: number, to: number) => {
    if (!mesh || to <= from) return;
    const pos = mesh.geometry.attributes.position as THREE.BufferAttribute;
    for (let v = from; v < to; v++) pos.setXYZ(v, pos.getX(from), pos.getY(from), pos.getZ(from));
    pos.needsUpdate = true;
  };
  for (const s of standing) {
    s.post.knocked = (p, speed) => {
      collapse(poleMesh, s.from, s.to);
      collapse(wireMesh, s.span[0], s.span[1]);
      const parent = poleMesh?.parent;
      if (!poleMesh || !parent) return;
      const m = new THREE.Mesh(poleGeometry(), poleMesh.material);
      m.castShadow = true;
      m.frustumCulled = false;
      m.matrixAutoUpdate = false;
      const rest = new THREE.Matrix4().makeTranslation(s.x, s.z, -s.y);
      m.matrix.copy(rest);
      m.matrixWorld.copy(rest); // (the tile's group is where the world is, and never moves)
      p.loose = 'wire:' + thrown++;
      looseFurniture.launch({
        tile: p.loose, from: [s.x, s.y], middle: new THREE.Vector3(s.x, s.z + POLE_H / 2, -s.y), half: new THREE.Vector3(POLE_R, POLE_H / 2, POLE_R),
        mass: POLE_MASS, sound: 'post', ground: s.z, ang: p.down?.ang ?? 0, speed, keep: 0.5,
        put: (moved) => { m.matrix.multiplyMatrices(moved, rest); m.matrixWorld.copy(m.matrix); },
      });
      m.onBeforeRender = () => m.matrixWorld.copy(m.matrix);
      parent.add(m);
    };
  }
  return { meshes: out, posts: standing.map((s) => s.post) };
}
