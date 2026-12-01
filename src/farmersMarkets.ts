import * as THREE from 'three';
import type { Grid } from './map/geo.ts';
import { marketStallModels } from './marketStall.ts';

// Opening hours and season from the organisers' 2026 programmes. The game's
// weekday cycles independently of its date, so use the season and weekly hours.
// https://www.farmarsketrziste.cz/trh/naplavka
// https://www.trhynakulataku.cz/seznam-farmaru-kulatak/
// https://prague.eu/cs/akce/farmarske-trhy-na-kulataku/
type Coords = [lon: number, lat: number];
interface Row { from: Coords; to: Coords; count: number; reverse?: boolean }
interface Market { name: string; first: number; rows: Row[] }
const MARKETS: Market[] = [
  { name: 'Náplavka', first: 31, rows: [
    // The lower quay, set back from the water. Leave gaps at the access ramps.
    { from: [14.4142363, 50.0693626], to: [14.4140354, 50.0705132], count: 25 },
    { from: [14.4139834, 50.0707739], to: [14.4139159, 50.0711875], count: 10 },
  ] },
  { name: 'Kulaťák', first: 66, rows: [
    // Opposing counters on the plaza west of the Vítězné náměstí roundabout.
    { from: [14.3929466, 50.1019282], to: [14.3933103, 50.1017306], count: 7 },
    { from: [14.3935062, 50.1016228], to: [14.3937440, 50.1014971], count: 5 },
    { from: [14.3928908, 50.1018472], to: [14.3932545, 50.1016497], count: 7, reverse: true },
    { from: [14.3934364, 50.1015509], to: [14.3936742, 50.1014252], count: 5, reverse: true },
  ] },
];

type MarketTile = { grid: Grid };
interface MarketWorld {
  tileAt(x: number, y: number): MarketTile | undefined;
  terrainAt(x: number, y: number): number;
  waterAt(x: number, y: number): boolean | null;
  onRoad(x: number, y: number): boolean;
}
interface Stall {
  x: number; y: number; angle: number; kind: number;
  tile?: MarketTile; cells: number[]; height: number | null;
}
interface Site { market: Market; stalls: Stall[]; meshes: THREE.InstancedMesh[] }

export function marketOpen(first: number, weekday: number, hour: number, date: number) {
  return weekday === 5 && hour >= 8 && hour < 14 && date >= first && date <= 353;
}

// The physical counter and rear tent feet occupy ground cells. The canopy
// projects out over the counter and you can walk behind it in the stall.
function pitch(s: Stall, tile: MarketTile, world: MarketWorld) {
  const { grid } = tile, c = Math.cos(s.angle), t = Math.sin(s.angle);
  const height = world.terrainAt(s.x, s.y);
  if (!Number.isFinite(height)) return;
  for (const a of [-1.47, 0, 1.47]) for (const b of [-1, 0, 1]) {
    const x = s.x + a*c + b*t, y = s.y + a*t - b*c;
    if (world.tileAt(x, y) !== tile || grid.at(x,y) !== 0 || world.waterAt(x,y) || world.onRoad(x,y) ||
        Math.abs(world.terrainAt(x,y) - height) > .3) return;
  }
  const cells = new Set<number>();
  // Sample the top of the counter down to a quarter of a raster cell. Include
  // its four corners even when these fall just over a grid line.
  const sample = (a: number, b: number) => {
    const i = grid.indexAt(s.x + a*c + b*t, s.y + a*t - b*c);
    if (i >= 0) cells.add(i);
  };
  for (let i = 0; i <= 24; i++) for (let j = 0; j <= 6; j++) sample(-1.39 + 2.78*i/24, .26 + .73*j/6);
  for (const a of [-1.41, 1.41]) sample(a, -.91);
  for (const i of cells) if (grid.cells[i]) return;
  for (const i of cells) { grid.cells[i] = 255; s.cells.push(i); }
  s.height = height;
}

export class FarmersMarkets {
  private scene: THREE.Scene;
  private world: MarketWorld;
  private sites: Site[];
  private models?: ReturnType<typeof marketStallModels>;
  private schedule = -1;
  private wait = 0;
  private street = false;

  constructor(scene: THREE.Scene, toLocal: (lon: number, lat: number) => [number, number], world: MarketWorld) {
    this.scene = scene;
    this.world = world;
    this.sites = MARKETS.map(market => {
      const stalls: Stall[] = [];
      for (const row of market.rows) {
        const [ax,ay] = toLocal(...row.from), [bx,by] = toLocal(...row.to);
        const angle = Math.atan2(by-ay, bx-ax) + (row.reverse ? Math.PI : 0);
        for (let i = 0; i < row.count; i++) {
          const u = i / (row.count - 1), id = stalls.length;
          stalls.push({ x: ax+(bx-ax)*u, y: ay+(by-ay)*u, angle,
            kind: [0,1,2,0,3,1,0,2,3][id % 9], cells: [], height: null });
        }
      }
      return { market, stalls, meshes: [] };
    });
  }

  update(dt: number, weekday: number, hour: number, date: number, street: boolean) {
    const mask = +marketOpen(MARKETS[0].first, weekday, hour, date)
      | (+marketOpen(MARKETS[1].first, weekday, hour, date) << 1);
    if (this.street !== street) {
      this.street = street;
      if (mask && this.models) for (const site of this.sites) {
        if (site.meshes.some(mesh => mesh.visible)) this.setView(site);
      }
    }
    // Closed/offsite markets allocate no meshes. Check streamed tiles twice a
    // second on trading days and rebuild only when a tile or the schedule changes.
    if (this.schedule === mask && (!mask || (this.wait -= dt) > 0)) return;
    this.wait = .5;
    this.schedule = mask;
    for (let i = 0; i < this.sites.length; i++) {
      const site = this.sites[i];
      let changed = false;
      for (const s of site.stalls) {
        const tile = mask & (1 << i) ? this.world.tileAt(s.x, s.y) : undefined;
        if (s.tile === tile) continue;
        if (s.height !== null) {
          for (const cell of s.cells) s.tile!.grid.cells[cell] = 0;
          s.cells.length = 0; s.height = null;
          changed = true;
        }
        s.tile = tile;
        if (tile) { pitch(s, tile, this.world); changed ||= s.height !== null; }
      }
      if (changed) this.draw(site);
    }
  }

  private setView(site: Site) {
    // Both forms have the same outer roof and pole dimensions for culling.
    // The existing instance matrices also serve the new view.
    const geometries = this.models!.geometries(this.street);
    site.meshes.forEach((mesh, kind) => { mesh.geometry = geometries[kind]; });
  }

  private draw(site: Site) {
    if (!site.meshes.length) {
      this.models ??= marketStallModels();
      site.meshes = this.models.geometries(this.street).map((g, kind) => {
        const mesh = new THREE.InstancedMesh(g, this.models!.material, site.stalls.filter(s => s.kind === kind).length);
        mesh.name = site.market.name + ' · ' + ['Zelenina', 'Pečivo', 'Květiny', 'Ovoce'][kind];
        mesh.castShadow = mesh.receiveShadow = true;
        this.scene.add(mesh);
        return mesh;
      });
    } else if (site.stalls.some(s => s.height !== null)) this.setView(site);
    const transform = new THREE.Matrix4();
    for (const mesh of site.meshes) mesh.count = 0;
    for (const s of site.stalls) if (s.height !== null) {
      const mesh = site.meshes[s.kind];
      transform.makeRotationY(s.angle).setPosition(s.x, s.height, -s.y);
      mesh.setMatrixAt(mesh.count++, transform);
    }
    for (const mesh of site.meshes) {
      mesh.visible = mesh.count > 0;
      if (mesh.visible) { mesh.instanceMatrix.needsUpdate = true; mesh.computeBoundingSphere(); }
    }
  }
}
