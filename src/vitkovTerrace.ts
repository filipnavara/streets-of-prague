import type { Group } from 'three';
import { fillPolys, Grid, type Geo, type Point2, type Rings } from './map/geo.ts';

interface Terrace {
  outline: Rings;
  start: number;
  end: number;
  halfTribune: number;
  height: number;
  treads: number;
}

// A separate walking level lets a visitor cross under the same landing that
// another reaches from the stairs. The GLB supplies its outline and tread sizes.
export function vitkovTerrace(model: Group, geo: Geo, resolution: number) {
  const terrace = model.children[0]?.userData.vitkovTerrace as Terrace | undefined;
  if (!terrace) return;
  const { x, y: base, z } = model.position, c = Math.cos(model.rotation.y), s = Math.sin(model.rotation.y);
  const outline = terrace.outline.map(ring => ring.map(([u, v]): Point2 => [x + c*u - s*v, -z + s*u + c*v]));
  const grid = new Grid(geo, resolution, (ctx, scale) => {
    ctx.fillStyle = '#fff';
    fillPolys(ctx, geo, [outline], scale);
  });
  const sample = (east: number, north: number) => {
    const dx = east - x, dy = north + z, along = c*dx + s*dy, across = c*dy - s*dx;
    if (along >= terrace.end || Math.abs(across) <= terrace.halfTribune) return base + terrace.height;
    const tread = Math.floor((along - terrace.start) * terrace.treads / (terrace.end - terrace.start)) + 1;
    return base + terrace.height * Math.max(0, Math.min(terrace.treads, tread)) / terrace.treads;
  };
  return { level: 2, grid, sample };
}
