import * as THREE from 'three';
import { forCityPlus, plusEnd, plusWidth } from './forCityPlus.ts';
import { kt8Body, kt8End, kt8Width } from './kt8Body.ts';
import { skoda14Body, skoda14End, skoda14Width } from './skoda14T.ts';
import { lowFloorChassis, tramDesk } from './tramPanels.ts';
import { alfaEnd, alfaWidth, forCityAlfa } from './forCityAlfa.ts';
import { tatraBody, tatraEnd, tatraWidth } from './tatraBody.ts';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';

type Pair = [number, number];
type XYZ = [number, number, number];
type End = [string, number, [number, number, number, number]];
export interface TramLayout {
  width: number; roof: number; eave: number; bottom: number; tumble: number; glass: Pair;
  windows: Pair[]; doors: Pair[]; doorTop: number; both: boolean; ends: [End, End];
  levels: number[]; endGlass: (Pair | [])[];
  bogies: number[]; lamps: [number, number, number, boolean][]; mirrors: Pair[]; joint: number;
}
export type TramSources = THREE.BufferGeometry[];
export interface TramFittings {
  body: THREE.BufferGeometry; glass: THREE.BufferGeometry; displays: THREE.BufferGeometry[];
  driver?: XYZ; headlamp?: XYZ; numbers?: THREE.BufferGeometry;
}
// Representative Prague series for the livery being modelled. They are
// markings on pooled vehicles, not an assignment from the live timetable.
const fleetSeries: Record<string, Pair> = {
  T3: [8300, 8579], '14T': [9114, 9172], '15T': [9326, 9450], KT8: [9051, 9110], '52T': [9501, 9540],
};

// A shallow curved sheet, sampled across the actual end profile. Each column's
// UV stays in reading order even on the rear or opposite side.
function sheet(at: (u: number, v: number) => XYZ, steps = 6) {
  const g = new THREE.PlaneGeometry(1, 1, steps, 1), pos = g.attributes.position, uv = g.attributes.uv;
  for (let i = 0; i < pos.count; i++) pos.setXYZ(i, ...at(uv.getX(i), uv.getY(i)));
  g.computeVertexNormals(); return g;
}
const up = new THREE.Vector3(0, 1, 0);

export function tramFittings(kind: string, index: number, length: number, l: TramLayout, source: TramSources): TramFittings {
  const body: THREE.BufferGeometry[] = [], glass: THREE.BufferGeometry[] = [], displays: THREE.BufferGeometry[] = [];
  const digits: THREE.BufferGeometry[] = [];
  const n = length / 2, w = l.width / 2, classic = kind === 'T3', old = classic || kind === 'KT8';
  const kt8 = kind === 'KT8', plus = kind === '52T';
  const alfa = kind === '15T', skoda14 = kind === '14T', lowFloor = alfa || skoda14 || plus;
  const floor = classic ? .86 : kt8 ? index === 1 ? .386 : .78 : l.bottom + .11;
  const highStep = classic || (kt8 && index !== 1);
  const black = '#262a2a', cream = classic ? '#d7c9ae' : '#c9cbc6';
  let doorMove: ((x: number, z: number, y: number) => Pair) | undefined;
  function add(g: THREE.BufferGeometry, color?: string, glow = 0, pane = false) {
    const geo = g.index ? g.toNonIndexed() : g.clone();
    geo.deleteAttribute('uv'); const p = geo.attributes.position;
    const offsets = new Float32Array(p.count * 3);
    if (doorMove) for (let i = 0; i < p.count; i++) {
      const x = p.getX(i), z = p.getZ(i), [dx, dz] = doorMove(x, z, p.getY(i));
      offsets[3 * i] = dx - x; offsets[3 * i + 2] = dz - z;
    }
    geo.morphAttributes.position = [new THREE.BufferAttribute(offsets, 3)];
    geo.morphTargetsRelative = true;
    if (pane) { geo.deleteAttribute('color'); glass.push(geo); return; }
    if (color) {
      const c = new THREE.Color(color), colors = new Float32Array(p.count * 3);
      for (let i = 0; i < colors.length; i += 3) c.toArray(colors, i);
      geo.setAttribute('color', new THREE.BufferAttribute(colors, 3));
    }
    geo.setAttribute('streetGlow', new THREE.BufferAttribute(new Float32Array(p.count).fill(glow), 1));
    body.push(geo);
  }
  function box(x: number, y: number, z: number, a: number, b: number, c: number, colour: string, glow = 0) {
    add(new THREE.BoxGeometry(a, b, c).translate(x, y, z), colour, glow);
  }
  function rod(a: XYZ, b: XYZ, r: number, colour: string, glow = 0, end = r, sides = 8) {
    const v = new THREE.Vector3(...a), axis = new THREE.Vector3(...b).sub(v), d = axis.length();
    const g = new THREE.CylinderGeometry(end, r, d, sides, 1, r <= .027);
    g.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(up, axis.normalize()));
    v.addScaledVector(axis, d / 2); add(g.translate(v.x, v.y, v.z), colour, glow);
  }
  // The compact and fitted models share the roof's electrical equipment.
  for (const g of source) add(g);
  const parts = { add, box, rod };
  if (!classic) lowFloorChassis(n, l, parts);
  if (lowFloor && index === 0) tramDesk(n, parts, plus);
  if (classic) tatraBody(l, parts);
  else if (kt8) kt8Body(n, l, parts);
  else if (alfa) forCityAlfa(n, l, parts);
  else if (skoda14) skoda14Body(n, l, parts);
  else if (plus) forCityPlus(n, index, l, parts);
  else throw new Error('Unknown tram type: ' + kind);

  const sideZ = classic ? tatraWidth : kt8 ? kt8Width : alfa ? alfaWidth : skoda14 ? skoda14Width : plusWidth;
  const endProfile = kt8 ? kt8End : alfa ? alfaEnd : skoda14 ? skoda14End : plusEnd;
  const endX = (s: number, y: number, z: number) => {
    if (classic) return tatraEnd(s, y, z);
    return l.ends[s > 0 ? 0 : 1][0] === 'joint' ? n * s : endProfile(n, s, y, z);
  };
  const cabinRail = classic ? '#cf9045' : kind === '52T' ? '#888e87' : '#d4a944', linen = '#d2cfc1';
  // Trim the floor to the rounded nose. A rectangular slab sticks through a T3's
  // lower front corners when seen from the platform.
  const deck = sheet((u, v) => {
    const inset = highStep ? .39 : 0;
    const z = (u - .5) * (l.width - .16) - inset * u + (kt8 ? inset * (1 - u) : 0);
    const lo = endX(-1, floor, z) + .08, hi = endX(1, floor, z) - .08;
    return [lo + v * (hi - lo), floor, z];
  }, 16);
  add(deck, '#676b66', .27);
  const ceiling = sheet((u, v) => {
    const y = l.eave - .075, z = (.5 - u) * (l.width - .29);
    const lo = endX(-1, y, z) + .10, hi = endX(1, y, z) - .10; return [lo + (hi - lo) * v, y, z];
  }, 16);
  add(ceiling, linen, .43);
  for (const sz of [-1, 1]) {
    box(0, l.eave - .11, sz * .48, length - 1.45, .028, .082, '#f5e1b8', 1.2);
    rod([-n + .65, l.eave - .24, sz * .45], [n - .85, l.eave - .24, sz * .45], .018, cabinRail, .48);
  }
  // Moulded seat shell. A dished seat pan and back are one continuous piece.
  const profile: Pair[] = [[.22, .08], [.18, .105], [-.10, .08], [-.16, .115], [-.19, .30], [-.23, .432], [-.241, .47], [-.26, .53]];
  // The older moulded seat has no slot in its back. One continuous curve
  // with a rolled edge replaces the three rows around the modern handhold.
  if (classic) profile.splice(5, 2);
  const seatGeo = new THREE.PlaneGeometry(1, 1, classic ? 3 : 4, profile.length - 1);
  for (let i = 0; i < seatGeo.attributes.position.count; i++) {
    const uv = seatGeo.attributes.uv, v = 1 - uv.getY(i), [x, y] = profile[Math.round(v * (profile.length - 1))];
    const u = uv.getX(i) * 2 - 1, z = u * (.202 - .015 * Math.abs(v - .5) * 2);
    const shoulder = plus ? Math.max(0, (v - .68) / .32) * u * u : 0;
    seatGeo.attributes.position.setXYZ(i, x + u * u * .041 * v + shoulder * .031,
      y + u * u * .028 * (1 - v) - shoulder * .068, z * (1 - shoulder * .082));
  }
  if (!classic) {
    const idx = seatGeo.getIndex()!, kept = [];
    for (let i = 0; i < idx.count; i += 3) {
      const ids = [idx.getX(i), idx.getX(i + 1), idx.getX(i + 2)];
      const centre = ids.reduce((s, k) => s + seatGeo.attributes.position.getY(k) / 3, 0);
      const z = ids.reduce((s, k) => s + seatGeo.attributes.position.getZ(k) / 3, 0);
      if (centre < .432 || centre > .47 || Math.abs(z) > .087) kept.push(...ids);
    }
    seatGeo.setIndex(kept);
  }
  seatGeo.computeVertexNormals();
  // Both faces are visible through the windows. Reverse the back's winding separately.
  const backGeo = seatGeo.clone(), ix = backGeo.getIndex()!;
  for (let i = 0; i < ix.count; i += 3) { const b = ix.getX(i + 1); ix.setX(i + 1, ix.getX(i + 2)); ix.setX(i + 2, b); }
  backGeo.translate(-.014, -.012, 0); backGeo.computeVertexNormals();
  const chair = (x: number, z: number, dir: number, driver = false) => {
    const y = floor + (driver ? (lowFloor ? .74 : .43) : .33), a = dir < 0 ? Math.PI : 0;
    const tint = driver ? '#394447' : classic ? '#a95642' : kind === '15T' ? '#b79569' : kind === '52T' ? '#ab3646' : '#677a86';
    add(seatGeo.clone().rotateY(a).translate(x, y, z), tint, .57);
    add(backGeo.clone().rotateY(a).translate(x, y, z), old ? tint : '#464d4e', .44);
    if (plus) rod([x - .066, floor, z], [x - .045, y + .067, z], .041, '#818482', .27, .034, 6);
    else box(x - .035 * dir, (floor + y + .073) / 2, z, .098, y + .073 - floor, .097, '#535857', .25);
    box(x - .025 * dir, y + .055, z, .249, .055, .271, '#6d6c61', .24);
    box(x - .025 * dir, y + .079, z, .349, .032, .37, tint, .34);
  };
  for (const sz of [-1, 1]) {
    const seatsStart = -n + (l.ends[1][0] === 'cab' ? 2.0 : .92);
    const seatsEnd = n - (l.ends[0][0] === 'cab' ? 2.08 : .73);
    const rows = Math.max(1, Math.floor((seatsEnd - seatsStart) / .78) + 1);
    for (let j = 0; j < rows; j++) {
      const x = seatsStart + j * (seatsEnd - seatsStart) / Math.max(1, rows - 1);
      if ((sz > 0 || l.both) && l.doors.some(([a, b]) => x > a - .40 && x < b + .40)) continue;
      chair(x, sz * (w - .29), 1);
      if (!classic && sz < 0 && j % 3 !== 1) chair(x, sz * (w - .72), 1);
    }
    // Interior cladding below the windows, interrupted at actual doorways.
    let start = -n + .80;
    const spans = (sz > 0 || l.both) ? [...l.doors].sort((a, b) => a[0] - b[0]) : [];
    const wallEnd = skoda14 && l.ends[0][0] === 'cab' ? n - 1.74 : n - .84;
    for (const [edge, after] of [...spans, [wallEnd, wallEnd]]) {
      if (edge > start) {
        const sillHeight = kt8 && index === 1 ? 1.041 : l.glass[0];
        const x = (start + edge) / 2, h = sillHeight - floor;
        if (highStep && (kt8 || sz > 0)) box(x, floor - .039, sz * .993, edge - start, .078, .438, '#676b66', .27);
        box(x, floor + h / 2, sz * (w - .063), edge - start, h, .048, cream, .36);
        box(x, sillHeight - .012, sz * (w - .087), edge - start, .028, .087, '#676f6b', .36);
      }
      start = after;
    }
    if (sz < 0 && !l.both) continue;
    for (const [a, b] of l.doors) {
      const mid = (a + b) / 2, span = b - a, bottom = l.bottom + .025, top = l.doorTop;
      const side = (y: number) => sz * (sideZ(y) + .016);
      box(mid, bottom + .018, side(bottom), span + .045, .06, .12, '#7d817c');
      if (skoda14) {
        box(mid, floor - .044, w - .055, span, .082, .214, '#434846');
        for (let j = 0; j < 5; j++) box(mid, floor - .003, w - .151 + .043 * j, span - .043, .013, .021, '#adaea4');
        for (const x of [a, b]) box(x, (floor + top) / 2, w - .058, .047, top - floor, .151, '#353737');
      }
      if (floor - bottom > .20) {
        const steps = Math.ceil((floor - bottom) / .20), rise = (floor - bottom) / steps;
        for (let j = 0; j < steps; j++) {
          const y = bottom + (j + 1) * rise, z = sz * (w - .08 - j * .16);
          if (highStep) {
            box(mid, y - rise / 2, z, span - .059, rise, .165, '#625e53', .26);
            box(mid, y - .018, z + .069, span - .05, .037, .045, '#d6b360', .4);
          } else box(mid, y - .02, z, span - .09, .06, .175, '#a79865', .36);
        }
      }
      for (const x of [a, b]) {
        rod([x, bottom, side(bottom)], [x, top, side(top)], .026, black);
        rod([x, floor + .03, sz * (w - .27)], [x, l.eave - .17, sz * (w - .29)], .019, cabinRail, .50);
      }
      if (plus) {
        for (const x of [a, b]) {
          rod([x, floor, .708], [x, l.eave - .24, .708], .022, '#b8bcba', .49);
          rod([x, l.eave - .24, .44], [x, l.eave - .24, .972], .021, '#b8bcba', .49);
          rod([x, 1.215, .708], [x, 1.215, .974], .019, '#b8bcba', .46);
        }
        rod([a, l.eave - .24, .708], [b, l.eave - .24, .708], .023, '#b8bcba', .49);
      }
      box(mid, top + .018, side(top), span + .04, .05, .07, '#343735');
      const steps = classic ? 4 : span < .8 ? 1 : 2, pw = span / steps;
      for (let j = 0; j < steps; j++) {
        const cx = a + pw * (j + .5), outer = j < steps / 2 ? -1 : 1;
        if (sz > 0) {
          if (classic) {
            const hinge = outer < 0 ? a : b, angle = (j % 2 === 0 ? 1 : -1) * 1.27;
            const sin = Math.sin(angle), cos = Math.cos(angle);
            // Adjacent leaves meet on a common fold from sill to top.
            doorMove = (x, z, y) => [hinge + (x - hinge) * cos + (z - side(y)) * sin,
              side(y) - pw * .5 * Math.abs(sin) - (x - cx) * sin + (z - side(y)) * cos];
          } else if (skoda14) {
            // The paired sliders nest on separate tracks over the narrow
            // middle pier. Outer leaves stop before the bellows.
            const shift = steps === 1 ? .664 : Math.sign(mid) === outer ? outer * .437 : outer * .594;
            const track = steps === 2 && mid < 0 && outer > 0 ? .144 : .071;
            doorMove = (x, z) => [x + shift, z + track];
          } else doorMove = (x, z) => [x + outer * pw * .95, z + .073];
        }
        const panelBottom = classic ? 1.055 : kt8 ? (highStep ? .806 : .55) : .538;
        if (classic) {
          const stile = '#e2d5b6';
          const edge = cx + (j < 2 ? 1 : -1) * (pw / 2 - .006);
          if (j === 1 || j === 2) {
            rod([edge, bottom, side(bottom)], [edge, 1.62, side(1.62)], .018, black, 0, .018, 5);
            rod([edge, 1.62, side(1.62)], [edge, top, side(top)], .018, black, 0, .018, 5);
          } else for (const h of [.88, 1.61, 2.26]) {
            rod([edge, h - .059, side(h) + .027], [edge, h + .059, side(h) + .027], .015, '#75796c', 0, .015, 5);
          }
          box(cx, (bottom + panelBottom) / 2, side(.75), pw - .009, panelBottom - bottom, .051, stile);
          box(cx, .732, side(.75) + .027, pw - .066, .429, .009, '#cec1a8');
          box(cx, bottom + .035, side(.75), pw - .009, .064, .059, '#4b4e4c');
          for (const x of [cx - pw / 2 + .019, cx + pw / 2 - .019]) {
            rod([x, panelBottom, side(panelBottom)], [x, top, side(top)], .027, stile, 0, .027, 5);
          }
          box(cx, panelBottom, side(panelBottom), pw - .049, .046, .044, black);
          box(cx, top - .049, side(top), pw - .009, .098, .051, stile);
          box(cx, 1.6, side(1.6), pw - .051, .043, .048, stile);
        } else {
          box(cx, (bottom + panelBottom) / 2, side((bottom + panelBottom) / 2), pw - .012, panelBottom - bottom, .054, '#393e3d', .06);
          for (const x of [cx - pw / 2 + .018, cx + pw / 2 - .018]) rod([x, panelBottom, side(panelBottom)], [x, top, side(top)], .019, old ? '#4c4841' : black);
          box(cx, top - .035, side(top), pw, .065, .052, black);
        }
        add(sheet((u, v) => { const y = panelBottom + v * (top - panelBottom - .055); return [cx + (u - .5) * (pw - .043), y, side(y)]; }, 1), undefined, 0, true);
        if (kt8) {
          box(cx, (bottom + panelBottom) / 2, side((bottom + panelBottom) / 2) + sz * .026,
            pw - .069, panelBottom - bottom - .054, .009, '#b8bcbb');
          for (const x of [cx - pw * .454, cx + pw * .454]) {
            rod([x, panelBottom, side(panelBottom)], [x, 1.35, side(1.35)], .028, '#323638', 0, .028, 5);
            rod([x, 1.35, side(1.35)], [x, top, side(top)], .028, '#323638', 0, .028, 5);
          }
          box(cx, 1.323, side(1.323), pw, .067, .055, '#303336');
        }
        if (lowFloor) {
          if (skoda14) {
            for (const x of [cx - pw / 2 + .028, cx + pw / 2 - .028]) {
              box(x, (top + bottom) / 2, side(1.34), .055, top - bottom, .051, '#24272a');
            }
            box(cx, panelBottom + .024, side(panelBottom), pw - .03, .061, .04, black);
          }
          box(cx, .786, side(.786), pw - .006, .081, .034, black);
          for (const h of [1.01, 1.064]) box(cx, h, side(h), pw - .05, .016, .017, '#cbcfbe');
          box(cx, .446, side(.446), pw - .025, .02, .064, '#bfbd98');
        }
        if (!classic && j === 0) {
          const x = cx + pw * .32, y = 1.13, z = side(y);
          rod([x, y, z], [x, y, z + sz * .025], .055, '#c6aa42', .12);
          rod([x, y, z + sz * .026], [x, y, z + sz * .034], .036, '#77965d', .25);
        }
      }
      doorMove = undefined;
    }
  }
  let driver: XYZ | undefined;
  for (const s of [1, -1]) {
    const [end] = l.ends[s > 0 ? 0 : 1]; if (end === 'joint') continue;
    const cab = end === 'cab', bounds = l.endGlass[s > 0 ? 0 : 1];
    const lower = kt8 ? 1.52 : alfa || plus ? 1.32 : skoda14 ? 1.41 : bounds[0] ?? 1.3;
    const tip = (y: number, z: number, out = .016): XYZ => [endX(s, y, z) + s * out, y, z];
    if (cab && (index === 0 || kt8)) {
      const centreY = classic ? 1.24 : alfa ? 1.217 : skoda14 ? .899 : kt8 ? .895 : .66;
      const hi = classic ? .183 : plus ? .123 : .173, wide = hi * (alfa ? .89 : .61);
      for (let k = 0; k < 4; k++) digits.push(sheet((u, v) => tip(centreY + (v - .5) * hi, ((2 - k - u) * wide - (plus ? .337 : 0)) * s, .026), 1));
    }
    if (cab) {
      const dashTop = lower + .014;
      const dashboard = sheet((u, v) => {
        const z = (u - .5) * (l.width - .32) * s;
        const nose = endX(s, dashTop, z) - s * .032;
        return [THREE.MathUtils.lerp(s * (n - 1.44), nose, v), dashTop - .054 * (1 - v), z];
      }, 12);
      add(dashboard, '#414744', .19);
      box(s * (n - 1.34), dashTop - .117, 0, .18, .17, l.width - .71, '#424847', .19);
      box(s * (n - 1.36), lower + .025, -.27, .28, .12, .59, '#343f40', .24);
      rod([s * (n - 1.45), lower - .01, -.04], [s * (n - 1.49), lower + .17, -.04], .018, black);
      for (const z of [-.57, -.46, -.35]) box(s * (n - 1.51), lower + .065, z, .024, .042, .077, '#7d8e84', .35);
      box(s * (n - 1.85), floor + .38, -.54, .26, .73, .27, '#454a47', .25);
      if (lowFloor) box(n - 1.386, floor + .155, 0, 1.241, .31, 1.86, '#444a49');
      chair(s * (n - 1.53), -.34, s, true);
      if (index === 0 && s > 0) driver = [n - 1.54, floor + (lowFloor ? .82 : .51), -.34];
      if (classic) for (const z of [-.44, .44]) {
        const sweep = .36;
        rod(tip(lower + .02, z - .17, .037), tip(lower + .31, z + .07, .042), .014, black);
        rod(tip(lower + .22, z - sweep * .49, .047), tip(lower + .36, z + sweep * .51, .047), .016, '#303434');
      }
      // The low-floor cab has a full-height cab enclosure built into the shell.
      if (!lowFloor) {
        // Glazed partition behind the driver, with a solid waist below it.
        box(s * (n - 1.98), floor + .43, -.21, .035, .86, l.width - .69, cream, .25);
        const wall = s * (n - 1.97), base = floor + .86, top = l.eave - .20;
        add(sheet((u, v) => [wall, base + (top - base) * v, -w + .19 + u * (w + .16)], 1), undefined, 0, true);
        box(wall, top, -.21, .042, .039, l.width - .69, '#494d48');
        box(wall, floor + .69, -.21, .045, .017, l.width - .70, '#929b92', .28);
        for (const z of [-w + .18, .35]) rod([s * (n - 1.98), floor + .85, z], [s * (n - 1.98), l.eave - .16, z], .021, black);
      }
    }
    if (cab || index > 0) {
      const dy = classic ? 2.645 : alfa ? 2.909 : skoda14 || kt8 ? 2.827 : 2.803, dh = classic ? .19 : .278, dw = classic ? 1.13 : 1.48;
      const screen = (width: number, height: number, out: number) =>
        sheet((u, v) => tip(dy + (v - .5) * height, (.5 - u) * width * s, out));
      add(screen(dw + .072, dh + .072, .021), black);
      displays.push(screen(dw, dh, .029));
    }
  }
  let headlamp: XYZ | undefined;
  if (index === 0) {
    const [y, z, offset] = classic ? [1.25, .622, .081] : kt8 ? [.921, .616, .079]
      : alfa ? [.941, .788, .061] : skoda14 ? [.975, .79, .061] : [.966, 1.049, .052];
    headlamp = [endX(1, y, z) + offset, y, z];
  }
  if (classic || alfa) for (const [x, y] of l.mirrors) for (const sz of [-1, 1]) {
    const z = sz * (w + .16), anchor = alfa ? endX(1, y + .1, w) - .042 : x;
    rod([anchor - .06, y + .10, sz * (w - .035)], [anchor + .04, y + .16, z], .020, black);
    box(anchor + .04, y + .05, z, .083, .225, .123, black);
    box(anchor - .005, y + .05, z, .009, .183, .10, '#969f9f');
  }
  if (classic) for (const x of l.bogies) {
    box(x, .345, 0, 1.78, .215, 1.28, '#353938');
    for (const axle of [-.71, .71]) for (const sz of [-1, 1]) {
      const z = sz * .76;
      rod([x + axle, .29, z - sz * .074], [x + axle, .29, z + sz * .073], .289, '#86847a', 0, .289, 14);
      rod([x + axle, .29, z + sz * .074], [x + axle, .29, z + sz * .093], .247, '#454643', 0, .219, 12);
    }
  }
  // Side destination display, readable while standing beside the first entrance.
  if (classic || index === (kind === '14T' ? 1 : 0)) {
    const betweenDoors = kind === '14T', width = betweenDoors ? .68 : .98;
    const cx = betweenDoors ? 0 : kt8 ? -.434 : plus ? -1.78 : Math.min(n - 1.4, l.doors[0][0] - .73);
    const y = alfa ? 2.493 : plus ? 2.571 : kt8 ? 2.348 : l.glass[1] - .20, z = sideZ(y) + (kt8 ? .004 : 0);
    box(cx, y, z, width, .241, .049, '#262b28');
    displays.push(new THREE.PlaneGeometry(width - .055, .193).translate(cx, y, z + .027));
  }
  const merge = (parts: THREE.BufferGeometry[]) => { const g = mergeGeometries(parts)!; parts.forEach(p => p.dispose()); return g; };
  const numbers = digits.length ? mergeGeometries(digits)! : undefined;
  if (numbers) {
    numbers.userData.fleetSeries = fleetSeries[kind];
    const colour = new THREE.Color(skoda14 ? '#283138' : old ? '#f3da9e' : '#f4f4ef');
    const ink = new Float32Array(numbers.attributes.position.count * 3);
    for (let i = 0; i < ink.length; i += 3) colour.toArray(ink, i);
    numbers.setAttribute('color', new THREE.BufferAttribute(ink, 3));
  }
  return { body: merge(body), glass: merge(glass), displays, driver, headlamp, numbers };
}
