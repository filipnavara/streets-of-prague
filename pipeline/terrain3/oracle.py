"""An independent check of finished transport geometry.

It knows nothing about how the geometry was made: it takes triangles and the routes that
should be usable, and imports nothing from the solver. Drawn and collision triangles are
checked apart, because a wall drawn across an opening whose physics still let you through
passed every ride and walk (Výstavní, docs/terrain-v3-solver.md).

A route is the line its wheels, rails or feet run on, with heights, and an envelope: the
box `half` wide either side and from `low` to `high` above that line which must stay
empty. What lies under `low` (rails, sleepers, ballast, the slab, a kerb) is the support it
is meant to touch. The box is swept between stations and clipped exactly against every
triangle, so nothing hides between two samples.
"""
from collections import defaultdict
from dataclasses import dataclass, field, replace

import numpy as np

STEP = 1.0         # m: a swept box's length; the boxes join, so this is no sampling gap
TOLERANCE = 0.005  # m: how far into an envelope a triangle may reach (float32 and rounding)
FLOOR_UP = 0.05    # m: the floor may be this far above the running line
FLOOR_DOWN = 0.45  # m: and this far below it (rail, sleeper and ballast shoulder)
LOOK_UP = 15.0     # m: how far up headroom is looked for
CELL = 4.0


@dataclass
class Route:
    id: str
    mode: str
    pts: np.ndarray             # [n, 3]
    half: float
    low: float
    high: float
    source: str = ""            # where the envelope's dimensions come from
    floor: tuple = (FLOOR_DOWN, FLOOR_UP)
    wheels: tuple = (0.0,)      # offsets either side at which a floor must be found
    waist: tuple = (0.0, 0.0)   # (up to this height, this much is half the width): beside a platform


@dataclass
class Expect:
    """What must be there, from the evidence or a fixture and never from the solver."""
    routes: dict                               # id: least length (m)
    order: list = field(default_factory=list)  # (upper id, lower id): they cross in plan
    joins: list = field(default_factory=list)  # (id, end, id, end): ends that meet


@dataclass
class Problem:
    check: str
    route: str
    at: tuple
    detail: str
    owner: str = ""
    triangle: int = -1
    station: float = float("nan")
    mesh: str = ""

    def __str__(self):
        where = ", ".join(f"{v:.2f}" for v in self.at)
        extra = f" [{self.mesh} {self.owner} #{self.triangle}]" if self.triangle >= 0 else ""
        return f"{self.check}: {self.route} at ({where}): {self.detail}{extra}"


class Mesh:
    """Triangles [n, 3, 3] with an owner's name each, in a plan grid."""

    def __init__(self, triangles, owners):
        self.t = np.asarray(triangles, float).reshape(-1, 3, 3)
        self.owners = np.asarray(owners, object)
        if len(self.owners) != len(self.t):
            raise ValueError("each triangle needs an owner")
        if not np.isfinite(self.t).all():
            raise ValueError("a triangle has a corner that is not a number")
        self.lo, self.hi = self.t.min(1), self.t.max(1)
        n = np.cross(self.t[:, 1] - self.t[:, 0], self.t[:, 2] - self.t[:, 0])
        size = np.linalg.norm(n, axis=1)
        self.area = size / 2
        self.up = np.abs(n[:, 2]) / np.maximum(size, 1e-12)
        # The undersides, where the triangles have one winding: no floor, whatever its height.
        flat = self.up > 0.7
        down = self.area[flat & (n[:, 2] < 0)].sum() / max(self.area[flat].sum(), 1e-9)
        self.under = n[:, 2] < 0 if down < 0.35 else np.zeros(len(n), bool)
        self.cells = defaultdict(list)
        a, b = np.floor(self.lo[:, :2] / CELL).astype(int), np.floor(self.hi[:, :2] / CELL).astype(int)
        for k in range(len(self.t)):
            for i in range(a[k, 0], b[k, 0] + 1):
                for j in range(a[k, 1], b[k, 1] + 1):
                    self.cells[i, j].append(k)

    def near(self, lo, hi):
        a, b = np.floor(np.asarray(lo[:2]) / CELL).astype(int), np.floor(np.asarray(hi[:2]) / CELL).astype(int)
        found = {k for i in range(a[0], b[0] + 1) for j in range(a[1], b[1] + 1) for k in self.cells.get((i, j), ())}
        if not found:
            return np.empty(0, int)
        k = np.fromiter(found, int)
        return np.sort(k[(self.lo[k] <= hi).all(1) & (self.hi[k] >= lo).all(1)])

    def heights(self, x, y):
        """[(height, triangle)] of the faces one can stand on at a point, from the top."""
        p, out = np.array([x, y]), []
        for k in self.near((x, y, -np.inf), (x, y, np.inf)):
            if self.up[k] < 0.5:
                continue
            a, b, c = self.t[k]
            m = np.array([b[:2] - a[:2], c[:2] - a[:2]]).T
            det = m[0, 0] * m[1, 1] - m[0, 1] * m[1, 0]
            if abs(det) < 1e-10:
                continue
            u, v = np.linalg.solve(m, p - a[:2])
            if u >= -1e-6 and v >= -1e-6 and u + v <= 1 + 1e-6:
                out.append((float(a[2] + u * (b[2] - a[2]) + v * (c[2] - a[2])), int(k)))
        return sorted(out, reverse=True)


def clip(polygon, planes):
    """The part of a polygon with n·p <= c for each (n, c), or None."""
    for n, c in planes:
        out, d = [], [float(n @ p) - c for p in polygon]
        for i, p in enumerate(polygon):
            j = (i + 1) % len(polygon)
            if d[i] <= 0:
                out.append(p)
            if d[i] * d[j] < 0:
                out.append(p + (polygon[j] - p) * d[i] / (d[i] - d[j]))
        polygon = out
        if len(polygon) < 3:
            return None
    return np.array(polygon)


def stations(route, step=STEP):
    """(distance along, point) every `step` and at each vertex."""
    p = route.pts
    at = np.r_[0, np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))]
    s = np.unique(np.r_[np.arange(0, at[-1], step), at])
    s = s[np.r_[True, np.diff(s) > 1e-6]]
    return s, np.column_stack([np.interp(s, at, p[:, k]) for k in range(3)])


def boxes(route):
    """Each swept box: (station, middle, along, across, up, length)."""
    s, p = stations(route)
    for k in range(len(s) - 1):
        u = p[k + 1] - p[k]
        length = np.linalg.norm(u)
        if np.hypot(*u[:2]) < 1e-9:
            continue
        u = u / length
        v = np.array([-u[1], u[0], 0.0])
        v /= np.linalg.norm(v)
        yield s[k], (p[k] + p[k + 1]) / 2, u, v, np.cross(u, v), length


def sweep(route, mesh, name):
    """What reaches into the envelope, and the least headroom and side room with witnesses."""
    problems, least = [], {"headroom": (np.inf, None), "side": (np.inf, None)}
    for s, mid, u, v, w, length in boxes(route):
        reach = abs(u) * length / 2 + abs(v) * (route.half + 3) + abs(w) * LOOK_UP
        ends = [(u, u @ mid + length / 2), (-u, -(u @ mid) + length / 2)]
        k = mesh.near(mid - reach, mid + reach)
        # (Most lie wholly to one side of the box: no need to clip those.)
        off = mesh.t[k] - mid
        a, h = off @ u, off @ w
        t = off @ v
        out = (a.min(1) > length / 2) | (a.max(1) < -length / 2) | (h.max(1) < route.low) | (h.min(1) > LOOK_UP)
        # (Nor those that could only be further away than what is already found.)
        out |= (np.minimum(np.abs(t.min(1)), np.abs(t.max(1))) > max(least["side"][0], route.half)) & (t.min(1) * t.max(1) > 0)
        for k in k[~out]:
            slab = clip(list(mesh.t[k]), ends + [(-w, -(w @ mid) - route.low), (w, w @ mid + LOOK_UP)])
            if slab is None:
                continue
            for half, planes in ((route.waist[1], [(w, w @ mid + route.waist[0])]), (route.half, [(-w, -(w @ mid) - route.waist[0])])) if route.waist[0] else ((route.half, []),):
                within = clip(list(slab), [(v, v @ mid + half), (-v, -(v @ mid) + half), *planes])
                if within is None:
                    continue
                h = (within - mid) @ w
                i = int(h.argmin())
                if h[i] < least["headroom"][0]:
                    least["headroom"] = (float(h[i]), dict(at=within[i].round(3).tolist(), owner=str(mesh.owners[k]), triangle=int(k), station=round(float(s), 2)))
                if h[i] < route.high - TOLERANCE:
                    # Touching the box's side from outside is contact, not intrusion.
                    # (By the whole span: a cap from side to side has its corners on both.)
                    low = clip(list(within), [(w, w @ mid + route.high - TOLERANCE)])
                    t = np.array([0.0]) if low is None else (low - mid) @ v
                    if low is not None and t.min() < half - TOLERANCE and t.max() > TOLERANCE - half:
                        problems.append(Problem("clearance", route.id, tuple(within[i]), f"{h[i]:.2f} m above the running line, {route.high:.2f} m needed",
                                                str(mesh.owners[k]), int(k), float(s), name))
            beside = clip(list(slab), [(w, w @ mid + route.high)])
            if beside is not None:
                t = (beside - mid) @ v
                i = int(np.abs(t).argmin())
                d = 0.0 if t.min() < 0 < t.max() else float(abs(t[i]))
                if d < least["side"][0]:
                    least["side"] = (d, dict(at=beside[i].round(3).tolist(), owner=str(mesh.owners[k]), triangle=int(k), station=round(float(s), 2)))
    return problems, least


def supported(route, mesh, name, inside=None):
    """A floor under every wheel, at the running line's height (where something was built)."""
    problems, offs = [], []
    down, up = route.floor
    for s, mid, u, v, w, length in boxes(route):
        for side in route.wheels:
            for sign in ((1, -1) if side else (1,)):
                p = mid + v * side * sign
                if inside is not None and not inside(p[0], p[1]):
                    continue
                found = [(h - p[2], k) for h, k in mesh.heights(p[0], p[1])]
                ok = [(d, k) for d, k in found if -down <= d <= up]
                if ok:
                    offs.append(ok[0][0])
                    continue
                near = min(found, key=lambda f: abs(f[0]), default=None)
                problems.append(Problem("support", route.id, tuple(p), "no floor at all" if near is None else f"the nearest floor is {near[0]:+.2f} m from the running line",
                                        "" if near is None else str(mesh.owners[near[1]]), -1 if near is None else near[1], float(s), name))
    return problems, offs


def crossing(a, b):
    """(point, height of a, height of b) where two routes cross in plan."""
    out = []
    for i in range(len(a.pts) - 1):
        for j in range(len(b.pts) - 1):
            p, r = a.pts[i], a.pts[i + 1] - a.pts[i]
            q, t = b.pts[j], b.pts[j + 1] - b.pts[j]
            det = r[0] * t[1] - r[1] * t[0]
            if abs(det) < 1e-12:
                continue
            d = q - p
            m, n = (d[0] * t[1] - d[1] * t[0]) / det, (d[0] * r[1] - d[1] * r[0]) / det
            if 0 <= m <= 1 and 0 <= n <= 1:
                x = p + r * m
                out.append((x[:2], float(x[2]), float(q[2] + t[2] * n)))
    return out


def check(routes, expect, render, collision, inside=None):
    """{problems, routes: {id: measurements}}. `render`, `collision`: Mesh. `inside`: whether
    a point is in the part that was built (everywhere without)."""
    problems, report, by = [], {}, {r.id: r for r in routes}
    # A route left out must not pass for a route without faults.
    for rid, least in expect.routes.items():
        if rid not in by:
            problems.append(Problem("missing", rid, (), "expected and not delivered"))
            continue
        length = float(np.hypot(*np.diff(by[rid].pts[:, :2], axis=0).T).sum())
        if length < least - 0.5:
            problems.append(Problem("missing", rid, tuple(by[rid].pts[-1]), f"{length:.1f} m of {least:.1f} m delivered"))
    for r in routes:
        if r.id not in expect.routes:
            problems.append(Problem("unexpected", r.id, tuple(r.pts[0]), "not in the evidence"))
        report[r.id] = {"mode": r.mode, "envelope": {"half": r.half, "low": r.low, "high": r.high, "source": r.source}}
        for name, mesh in (("render", render), ("collision", collision)):
            if name == "collision" and collision is render:
                found, floor = ([replace(p, mesh=name) for p in f] for f in (found, floor))
            else:
                found, least = sweep(r, mesh, name)
                floor, offs = supported(r, mesh, name, inside)
            problems += found + floor
            report[r.id][name] = {k: {"m": None if not np.isfinite(d) else round(d, 3), "witness": w} for k, (d, w) in least.items()}
            report[r.id][name]["floor"] = [round(min(offs), 3), round(max(offs), 3)] if offs else None
    for up, low in expect.order:
        if up not in by or low not in by:
            continue  # already missing
        found = crossing(by[up], by[low])
        if not found:
            problems.append(Problem("order", up, (), f"no longer crosses {low}"))
        for xy, a, b in found:
            if a <= b + by[low].high:
                problems.append(Problem("order", up, (*xy, a), f"{a - b:+.2f} m from {low}, which it should pass over"))
    for a, ea, b, eb in expect.joins:
        if a in by and b in by:
            p, q = by[a].pts[ea], by[b].pts[eb]
            if np.hypot(*(p - q)[:2]) > 0.25 or abs(p[2] - q[2]) > 0.02:
                problems.append(Problem("join", a, tuple(p), f"ends {np.hypot(*(p - q)[:2]):.2f} m and {p[2] - q[2]:+.3f} m from {b}"))
    return {"problems": problems, "routes": report}
