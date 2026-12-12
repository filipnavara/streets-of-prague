import type { BufferAttribute, BufferGeometry } from 'three';

interface ClockHead {
  position: BufferAttribute;
  faces: number;
  height: number;
  dialDepth: number;
}
const heads: ClockHead[] = [];
let minute = 0;

interface TowerHand {
  first: number;
  count: number;
  period: number;
  pivot: [number, number, number];
  right: [number, number];
}

// The GLB keeps the hands at noon, together at the end of the position stream.
// Always turn the original offsets to avoid accumulating quantization error.
const towers: (() => void)[] = [];
export function registerTowerClock(geometry: BufferGeometry, scale: number, hands: TowerHand[]) {
  const pos = geometry.getAttribute('position');
  const buffer = 'data' in pos ? pos.data : pos;
  const stride = 'data' in pos ? pos.data.stride : pos.itemSize;
  const dials = hands.map(({ first, count, period, pivot, right: [dx, dz] }) => {
    const [x, y, z] = pivot.map(v => v / scale);
    const offsets = Array.from({ length: count }, (_, i) => [
      (pos.getX(first + i) - x) * dx + (pos.getZ(first + i) - z) * dz, pos.getY(first + i) - y,
    ]);
    return () => {
      const angle = minute * 2 * Math.PI / period, c = Math.cos(angle), s = Math.sin(angle);
      offsets.forEach(([u, v], i) => {
        const across = c * u + s * v;
        pos.setXYZ(first + i, x + dx * across, y - s * u + c * v, z + dz * across);
      });
    };
  });
  const update = () => {
    for (const turn of dials) turn();
    buffer.clearUpdateRanges();
    buffer.addUpdateRange(hands[0].first * stride, (pos.count - hands[0].first) * stride);
    buffer.needsUpdate = true;
  };
  towers.push(update);
  update();
}

// The last two quads on each face are the hour and minute hands. Rotate them in the
// dial's own plane, then turn the dial outwards. All instances share these vertices.
const outline = [[-1, 1], [-1, 0], [1, 1], [-1, 0], [1, 0], [1, 1]];
function setHands({ position, faces, height, dialDepth }: ClockHead) {
  const start = position.count - 12 * faces;
  let i = start;
  for (let face = 0; face < faces; face++) {
    const yaw = face * 2 * Math.PI / faces, cy = Math.cos(yaw), sy = Math.sin(yaw);
    for (const isMinute of [false, true]) {
      const angle = 2 * Math.PI * (isMinute ? minute % 60 / 60 : minute / 720);
      const c = Math.cos(angle), s = Math.sin(angle), depth = dialDepth + (isMinute ? .004 : .002);
      for (const [side, end] of outline) {
        const across = side * (isMinute ? .012 : .021);
        const along = end ? (isMinute ? .293 : .205) : -.033;
        const x = c * across + s * along;
        position.setXYZ(i++, cy * x + sy * depth, height - s * across + c * along, -sy * x + cy * depth);
      }
    }
  }
  position.clearUpdateRanges();
  position.addUpdateRange(start * 3, 36 * faces);
  position.needsUpdate = true;
}

export function registerClockHands(geometry: BufferGeometry, faces: number, height: number, dialDepth: number) {
  const head = { position: geometry.getAttribute('position') as BufferAttribute, faces, height, dialDepth };
  heads.push(head);
  setHands(head);
}

export function setStreetClockTime(secondsOfDay: number) {
  const next = Math.floor(secondsOfDay / 60) % 720;
  if (minute === next) return;
  minute = next;
  for (const head of heads) setHands(head);
  for (const update of towers) update();
}
