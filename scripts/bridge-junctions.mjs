// Look along the assigned driving surface. Falling back to a nearby deck
// can conceal a missing link, particularly on a short connector.
function approach(edge, node, sample) {
  const reverse = edge.v === node;
  const pts = reverse ? [...edge.pts].reverse() : edge.pts;
  const lengths = pts.slice(1).map(([x, y], i) => Math.hypot(x - pts[i][0], y - pts[i][1]));
  const total = lengths.reduce((a, b) => a + b, 0);
  const rows = [];
  let start = 0, s = Math.min(1, total / 3);
  for (const [i, length] of lengths.entries()) {
    if (!length) continue;
    const [x, y] = pts[i], [u, v] = pts[i + 1];
    while (s <= start + length && s <= Math.min(24, total - .25)) {
      const t = (s - start) / length, along = reverse ? total - s : s;
      const level = edge.levels?.findLast(([d]) => d <= along)?.[1] ?? edge.level ?? 0;
      const point = [x + t * (u - x), y + t * (v - y)];
      rows.push({ s, point, level, ...sample(...point, level) });
      s++;
    }
    start += length;
  }
  return rows;
}

export function bridgeJunctions(atNode, sample, locate) {
  const findings = [];
  let checked = 0;
  for (const [node, edges] of atNode) {
    const cars = edges.filter(e => e.net === 'drive' && !e.tunnel && e.pts.length > 1);
    if (!cars.some(e => e.bridge) || cars.length < 2) continue;
    const arms = cars.map(e => ({ e, rows: approach(e, node, sample) })).filter(a => a.rows.length);
    const pairs = [];
    for (const a of arms) for (const b of arms) {
      if (a.e.v !== node || b.e.u !== node || a.e.u === b.e.v || !(a.e.bridge || b.e.bridge)) continue;
      pairs.push([a, b]);
    }
    if (!pairs.length) continue;
    checked++;
    const issues = new Map();
    function record(kind, metres, row, edge, other) {
      if (metres > (issues.get(kind)?.metres ?? 0))
        issues.set(kind, { kind, metres: +metres.toFixed(2), at: locate(...row.point), edge: edge.id, other });
    }
    for (const [a, b] of pairs) {
      const first = a.rows[0], next = b.rows[0];
      if (Math.hypot(first.point[0] - next.point[0], first.point[1] - next.point[1]) > 2.5) continue;
      const gap = Math.abs(first.z - next.z);
      if (gap > 1.5) record('join', gap, first, a.e, b.e.id);
    }
    for (const { e, rows } of new Set(pairs.flat())) {
      let missing = 0;
      const runs = new Map();
      for (const [i, row] of rows.entries()) {
        missing = row.level > 0 && !Number.isFinite(row.z) ? missing + 1 : 0;
        if (missing >= 3) record('missing deck', missing, row, e);
        for (let j = Math.max(0, i - 16); j < i; j++) {
          const rise = Math.abs(row.z - rows[j].z);
          if (rise > 3 && rise > .3 * (row.s - rows[j].s)) record('steep approach', rise, row, e);
        }
        // A flyover crossing another road is normal. Look for a second
        // slab that actually meets this arm and then separates from it.
        for (const [level, z] of row.decks) {
          if (level === row.level || !Number.isFinite(z - row.z)) continue;
          const prev = runs.get(level), gap = Math.abs(z - row.z);
          const run = prev?.i === i - 1 ? prev : { min: Infinity, max: 0 };
          run.i = i;
          run.min = Math.min(run.min, gap);
          if (gap > run.max) { run.max = gap; run.worst = row; }
          runs.set(level, run);
          if (run.min < .5 && run.max > 2) record('diverging slabs', run.max, run.worst, e, level);
        }
      }
    }
    if (issues.size) findings.push({ node, name: cars.find(e => e.name)?.name ?? '', issues: [...issues.values()] });
  }
  const worst = f => Math.max(...f.issues.map(i => i.metres));
  return { checked, findings: findings.sort((a, b) => worst(b) - worst(a)) };
}
