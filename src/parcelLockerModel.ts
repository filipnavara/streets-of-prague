import * as THREE from 'three';
import { box, finish, join, type Swatch } from './furnitureParts.ts';

let enamel: THREE.MeshStandardMaterial | undefined;
export function parcelLockerMaterial() {
  if (!enamel) {
    const map = new THREE.TextureLoader().load(import.meta.env.BASE_URL + 'parcel-lockers.webp');
    map.colorSpace = THREE.SRGBColorSpace; map.anisotropy = 4;
    enamel = new THREE.MeshStandardMaterial({ map, vertexColors: true, roughness: .72 });
  }
  return enamel;
}

const sheet = (w: number, h: number, color: string, patch?: Swatch) =>
  finish(new THREE.PlaneGeometry(w, h), color, patch);
const white = '#ffffff', metal = '#a4aab0', grey = '#727d81';
const zboxWrap: Swatch = [3, 3, 359, 219], alzaWrap: Swatch = [3, 225, 359, 433];

// The installers wrap the assembled doors. Each door takes its own slice of the same print,
// leaving the folded metal edges of the cabinet visible in the gaps. Local +z is the front.
export function parcelLockerModel(alza: boolean, detail: boolean) {
  const width = alza ? 3.68 : 3.0, depth = alza ? .78 : .68, count = alza ? 8 : 6;
  const bottom = .15, top = alza ? 1.99 : 1.91, h = top - bottom;
  const bank = width - .052, pitch = bank / count, front = depth / 2 - .044;
  const wrap = alza ? alzaWrap : zboxWrap, main = alza ? '#e5e7e4' : '#b83229';
  const xAt = (col: number) => -bank / 2 + (col + .5) * pitch;
  const parts = [box(width - .024, top - .095, depth - .072, 0, (.095 + top) / 2, -.012, metal),
    box(width, .086, depth, 0, top + .043, 0, '#9ca4a7')];

  // AlzaBox stands on adjustable feet under its individual cabinets. The Z-BOX has a low skirt.
  if (alza) {
    if (detail) {
      for (let i = 0; i <= count; i++)
        parts.push(box(.085, .098, depth - .16, (i / count - .5) * (width - .12), .049, -.011, grey));
    } else parts.push(box(width - .20, .098, depth - .16, 0, .049, -.011, grey));
  } else {
    parts.push(box(width - .064, .101, depth - .10, 0, .0505, -.01, grey));
    // The solar module sits above the first two bays, on a sloping metal carrier.
    const sx = xAt(0) + pitch / 2, sy = top + .204, tilt = .14;
    parts.push(box(.79, .085, .39, sx, top + .124, -.025, metal),
      box(.94, .035, .60, 0, 0, 0, grey).rotateX(tilt).translate(sx, sy, -.009),
      sheet(.918, .577, detail ? white : '#304051', detail ? [367, 236, 487, 308] : undefined)
        .rotateX(-Math.PI / 2).translate(0, .018, 0).rotateX(tilt).translate(sx, sy, -.009));
  }

  const terminal = xAt(alza ? 3 : 1);
  if (detail) {
    // In the Alza terminal bay the top and bottom locker doors frame the steel console.
    for (let col = 0; col < count; col++) {
      const cuts = alza && col === 3 ? [0, .18, .30, .43, .82, 1]
        : (col % 3 === 0 ? [0, .20, .34, .41, .47, .53, .59, .66, .76, .86, 1]
          : [0, .16, .29, .39, .46, .52, .58, .64, .72, .82, 1]);
      for (let row = 1; row < cuts.length; row++) {
        const lo = cuts[row - 1], hi = cuts[row];
        if (alza && col === 3 && lo === .43) continue;
        const u = (fraction: number) => wrap[0] + (col + fraction) / count * (wrap[2] - wrap[0]);
        const v = (fraction: number) => wrap[3] - fraction * (wrap[3] - wrap[1]);
        const patch: Swatch = [u(0), v(hi), u(1), v(lo)];
        parts.push(sheet(pitch - .014, (hi - lo) * h - .008, white, patch)
          .translate(xAt(col), bottom + (hi + lo) * h / 2, front));
      }
      // Uprights fold round the rear. Their recesses make individual units legible from behind.
      if (col > 0) parts.push(sheet(.009, h + .028, '#69747a').rotateY(Math.PI)
        .translate(xAt(col) - pitch / 2, bottom + h / 2, -.012 - (depth - .072) / 2 - .001));
    }
  } else {
    parts.push(sheet(bank, h, main).translate(0, bottom + h / 2, front));
    for (let col = 1; col < count; col++) parts.push(sheet(.016, h, '#a2a8ab')
      .translate(xAt(col) - pitch / 2, bottom + h / 2, front + .001));
    for (const f of [.20, .41, .59, .76]) parts.push(sheet(bank, .009, '#adb3b4')
      .translate(0, bottom + f * h, front + .001));
    if (alza) parts.push(sheet(3 * pitch - .028, .14, '#edd642').translate(xAt(1), .70, front + .002));
  }

  if (alza) {
    const cy = bottom + .625 * h;
    parts.push(box(pitch - .012, .39 * h - .009, .030, terminal, cy, front + .012, '#909ca1'));
    if (detail) {
      parts.push(sheet(pitch - .024, .39 * h - .019, white, [367, 4, 491, 146])
        .translate(terminal, cy, front + .028),
        box(pitch - .025, .018, .060, terminal, bottom + .811 * h, front + .010, '#747e86'));
    } else parts.push(sheet(.30, .22, '#334741').translate(terminal, cy + .12, front + .028));
  } else {
    parts.push(box(.142, .181, .022, terminal - .058, 1.194, front + .010, '#353d40'));
    if (detail) parts.push(sheet(.136, .175, white, [367, 156, 423, 227])
      .translate(terminal - .058, 1.194, front + .022));
  }
  return join(parts);
}
