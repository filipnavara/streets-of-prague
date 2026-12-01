import { intersection } from 'polyclip-ts';
import { boxOf, meet } from '../countrysideJoin.ts';
import type { TileBuilding, TileJSON } from '../contracts.ts';
import { clipLine, onPolygons, signedArea, type Bounds, type Point2, type Polygons } from './geo.ts';
import { FURNITURE_SIZE, KIND, type FurnitureSpot } from './furniture.ts';
import { shedCorners } from './sheds.ts';

// A newsagent POI can be a shop inside a block. Only an unoccupied site or a
// small, rectangular shop building extruded by the game gets a freestanding model.
function fitBooth(b: TileBuilding, facing: number) {
  if (!b.own || b.part || b.shelter || b.rings.length !== 1 || b.minh > .3 || b.h > 4.6 ||
      !['yes', 'kiosk', 'retail', 'commercial', 'shed'].includes(b.kind)) return null;
  const ring = b.rings[0];
  let longest = 0, angle = 0;
  for (let i = 0; i < ring.length; i++) {
    const [x, y] = ring[i], [u, v] = ring[(i + 1) % ring.length], len = Math.hypot(u - x, v - y);
    if (len > longest) { longest = len; angle = Math.atan2(v - y, u - x); }
  }
  if (Math.cos(angle - facing) < 0) angle += Math.PI;
  const c = Math.cos(angle), s = Math.sin(angle);
  const [u0, v0, u1, v1] = boxOf(ring.map(([x, y]) => [x * c + y * s, -x * s + y * c]));
  const w = u1 - u0, d = v1 - v0;
  if (w < 2.4 || w > 6.4 || d < 1.6 || d > 4.1 || Math.abs(signedArea(ring)) < w * d * .89) return null;
  return { x: (c * (u0 + u1) - s * (v0 + v1)) / 2, y: (s * (u0 + u1) + c * (v0 + v1)) / 2, angle, w, d };
}

export function placeNewsstands(t: TileJSON, candidates: number[], mapped: number[], reserved: number[],
  hide: Polygons, withIpr: boolean, height: (x: number, y: number) => number) {
  const spots: FurnitureSpot[] = [], replaced = new Set<string>(), footprints: { rings: Point2[][] }[] = [];
  if (!candidates.length) return { spots, replaced, footprints };
  const walls = t.buildings;
  const obstacles = [...(t.solid ?? []), ...hide, ...(t.roads.road ?? []), ...(t.roads.sett ?? []),
    ...(t.roads.dirt ?? []), ...(t.roads.trambed ?? []), ...(t.areas.water ?? []), ...(t.areas.parking ?? []),
    ...(t.structures ?? []).filter(s => s.kind === 'bridge').flatMap(s => s.polys),
    ...(t.sheds ?? []).map(shed => [shedCorners(shed, .15)])].filter(r => r[0]?.length >= 3);
  const bounds = obstacles.map(rs => boxOf(rs[0]));
  for (let i = 0; i < candidates.length; i += 3) {
    const [px, py, facing] = candidates.slice(i, i + 3);
    const hosts = walls.filter(b => onPolygons([b.rings])(px, py)), host = hosts[0];
    if (hosts.length > 1 || (host && (withIpr && !host.noIpr || replaced.has(host.id)))) continue;
    const site = host ? fitBooth(host, facing) : { x: px, y: py, angle: facing, w: 3.2, d: 2.04 };
    if (!site) continue;
    const { x, y, angle, w, d } = site, c = Math.cos(angle), s = Math.sin(angle);
    const local = (ax: number, ay: number): Point2 => [(ax - x) * c + (ay - y) * s, (ax - x) * s - (ay - y) * c];
    const room: Bounds = [-w * .54 - .15, -d * .56 - .15, w * .54 + .15, d * .86 + .15];
    const corners: Point2[] = [[room[0], room[1]], [room[2], room[1]], [room[2], room[3]], [room[0], room[3]]];
    const ring: Point2[] = corners.map(([u, v]) => [x + c * u + s * v, y + s * u - c * v]);
    const box = boxOf(ring);
    if (box[0] < t.box[0] || box[1] < t.box[1] || box[2] >= t.box[2] || box[3] >= t.box[3]) continue;
    const overlaps = (rs: Point2[][], bbox: Bounds) => meet(box, bbox) && intersection([ring], rs).length > 0;
    if (walls.some(b => b !== host && overlaps(b.rings, boxOf(b.rings[0]))) || obstacles.some((rs, k) => overlaps(rs, bounds[k]))) continue;
    const crosses = (pts: Point2[]) => meet(box, boxOf(pts)) && clipLine(pts.map(([ax, ay]) => local(ax, ay)), room).length > 0;
    if ([...t.walls, ...(t.fences ?? []), ...t.rails, ...(t.passages ?? [])].some(line => crosses(line.pts)) ||
        (t.crossings ?? []).some(crosses) || (t.walk ?? []).some(e => ['steps', 'footway', 'cycleway'].includes(e.hw) && !e.bridge && !e.tunnel && crosses(e.pts))) continue;
    const inRoom = (ax: number, ay: number, pad: number) => {
      const [u, v] = local(ax, ay);
      return u >= room[0] - pad && u <= room[2] + pad && v >= room[1] - pad && v <= room[3] + pad;
    };
    if (t.trees.some(([ax, ay]) => inRoom(ax, ay, .2)) || spots.some(p => inRoom(p.x, p.y, 2))) continue;
    let occupied = false;
    for (let n = 0; n < reserved.length && !occupied; n += 2) occupied = inRoom(reserved[n], reserved[n + 1], .15);
    for (let n = 0; n < mapped.length && !occupied; n += 4) {
      const kind = mapped[n];
      if (kind !== KIND.treeGrate && kind !== KIND.stolperstein) occupied = inRoom(mapped[n + 1], mapped[n + 2], Math.hypot(...FURNITURE_SIZE[kind]));
    }
    const z = height(x, y);
    if (occupied || !Number.isFinite(z) || !ring.every(([ax, ay]) => Math.abs(height(ax, ay) - z) <= .27)) continue;
    spots.push({ kind: KIND.newsstand, x, y, z, angle, size: [w / 2, d / 2] });
    footprints.push({ rings: [shedCorners([x, y, angle, w, d])] });
    if (host) replaced.add(host.id);
  }
  return { spots, replaced, footprints };
}
