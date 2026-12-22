// Horizontal check on the pieces actually laid by the game. A junction or a
// buffer ends a run, a tile boundary or switch of deck level needn't.
export function railBends(lines) {
  const vertices = new Map();
  function vertex(x, y) {
    // The exported tiles use centimetres. The splitter may also produce two
    // representations of one intersection differing at floating point precision.
    const key = Math.round(x * 100) + ',' + Math.round(y * 100);
    if (!vertices.has(key)) vertices.set(key, { x, y, neighbours: new Set() });
    return vertices.get(key);
  }
  for (const line of lines) {
    let a;
    for (const [x, y] of line) {
      const b = vertex(x, y);
      if (a && a !== b) {
        a.neighbours.add(b);
        b.neighbours.add(a);
      }
      a = b;
    }
  }

  // The deck and ground may be tessellated at very different intervals. Take
  // a fixed length on either side rather than magnifying a 1 cm rounding error
  // at a short cut. Never follow an arbitrary branch through a turnout.
  function arm(start, end) {
    let left = 5, previous = start;
    for (;;) {
      const dx = end.x - previous.x, dy = end.y - previous.y;
      const length = Math.hypot(dx, dy);
      if (length >= left) return [previous.x - start.x + dx * left / length,
                                  previous.y - start.y + dy * left / length];
      if (end.neighbours.size !== 2 || end === start) return [end.x - start.x, end.y - start.y];
      left -= length;
      const [a, b] = end.neighbours;
      [previous, end] = [end, a === previous ? b : a];
    }
  }

  const bends = [];
  for (const node of vertices.values()) {
    if (node.neighbours.size !== 2) continue;
    const [before, after] = node.neighbours;
    // Test the corner itself too. A short straight continuation beside a
    // corner can see the same bend within its five-metre arms.
    const ux = node.x - before.x, uy = node.y - before.y;
    const vx = after.x - node.x, vy = after.y - node.y;
    const corner = Math.atan2(Math.abs(ux * vy - uy * vx), ux * vx + uy * vy) * 180 / Math.PI;
    if (corner <= 8) continue;
    const [ax, ay] = arm(node, before), [bx, by] = arm(node, after);
    const cross = Math.abs(ax * by - ay * bx);
    const angle = Math.min(corner, Math.atan2(cross, -ax * bx - ay * by) * 180 / Math.PI);
    // Keep a minimum visible displacement too, to ignore the final centimetres
    // of a track clipped beside a switch or stop.
    const sag = cross / Math.max(.001, Math.hypot(ax - bx, ay - by));
    if (angle > 8 && sag > .2) bends.push({ x: node.x, y: node.y, angle, sag });
  }
  return bends.sort((a, b) => b.angle - a.angle);
}
