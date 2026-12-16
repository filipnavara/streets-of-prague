import { project } from './assist.ts';
import type { Point2 } from './map/geo.ts';
import type { MissionWorld } from './missions.ts';
import { Polyline } from './network.ts';
import type { Guide } from './satnav.ts';

// Zátopkova ends in the drive graph at the stadium. Take the west
// opening, cross the forecourt and turn left off Atletická.
export function snowRoute(w: MissionWorld): Guide | undefined {
  const pts: Point2[] = [];
  for (const [lon, lat] of [
    [14.385073, 50.082325], [14.385124, 50.081904], [14.385194, 50.080446],
    [14.385263, 50.079329], [14.385323, 50.079248], [14.385403, 50.079170],
    [14.385428, 50.079104], [14.385322, 50.079044], [14.385205, 50.078954],
    [14.385155, 50.078832], [14.385105, 50.078783], [14.384880, 50.078806],
  ]) {
    const p = w.location('Strahov', lon, lat);
    if (!p) return;
    pts.push([p.x, p.y]);
  }
  const line = new Polyline(pts);
  return {
    line, arrival: 20,
    turns: [
      { at: line.cum[5], kind: 'keep-right', onto: null },
      { at: line.cum[9], kind: 'right', onto: 'Atletická' },
      { at: line.length, kind: 'left', onto: 'Motoristická' },
    ],
    // Keep only the exit clear of generated parking.
    clear: (x, y) => project(line, x, y, line.cum[6]).d < 3.5,
    // Directed junctions. Use live lanes for curves, bridge levels and assist.
    nodes: [
      30959901, 345356559, 345356562, 345356568, // Motoristická
      30960003, 30960007, 30960014, 30960015, // Turistická, Pod Stadiony
      9436996343, 352727009, 30960049, 30960050, 1245372516, 60792305, 1272554211, // Na Hřebenkách
      30960059, 30960060, 9436996342, 1272554242, 30960064, // Švédská
      30960067, 9816416882, 9816416881, 1272554214, 12393364870, 1272554226,
      1272554177, 8913948274, 1272554269, 13107599068, // Zapova
      1071668198, // eastbound on Holečkova
    ],
  };
}
