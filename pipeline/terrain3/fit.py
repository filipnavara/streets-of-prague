"""Height profiles for a fixed plan: a strictly convex fit under linear limits.

Each corridor's height along its axis is a cubic B-spline, and a road's crossfall another,
so a height, a gradient or a clearance at any station is one linear row of the unknowns.
The fit is

    min |A z - b|²   (observations over their uncertainty, and a penalty on bending)
    with  G z >= h   (clearances, gradients)

Limits are only added where they are broken, looked for every quarter metre, so nothing
hides between knots. The limited fit is a least-distance problem (Lawson and Hanson):
non-negative least squares on the few active limits. If they contradict each other it
says so with multipliers: the limits with weight in them are the conflict.
"""
from dataclasses import dataclass, field

import numpy as np
from scipy import sparse
from scipy.optimize import nnls
from scipy.sparse.linalg import splu


class Infeasible(Exception):
    """No heights meet every limit. `witnesses`: the limits that contradict each other."""

    def __init__(self, witnesses):
        self.witnesses = witnesses
        super().__init__("no heights meet: " + "; ".join(str(w["what"]) for w in witnesses))


def basis(s, step, n, slope=False):
    """(first coefficient, four weights) of a uniform cubic B-spline at s."""
    k = min(max(int(np.floor(s / step)), 0), n - 4)
    t = s / step - k
    if slope:
        w = np.array([-(1 - t) ** 2, 3 * t * t - 4 * t, -3 * t * t + 2 * t + 1, t * t]) / (2 * step)
    else:
        w = np.array([(1 - t) ** 3, 3 * t ** 3 - 6 * t * t + 4, -3 * t ** 3 + 3 * t * t + 3 * t + 1, t ** 3]) / 6
    return k, w


@dataclass
class Strip:
    """A corridor's unknowns: heights every `step` m and crossfall every `cross` m (0: none)."""
    id: str
    length: float
    step: float
    cross: float = 0.0
    bend: float = 0.02      # expected change of gradient per knot, for the bending penalty
    base: int = 0           # its first unknown
    shift: float = 0.0      # m added to a station before the knots are found: so that they lie on
    cshift: float = 0.0     # the route's global station knots, whatever window it was cut from
    n: int = field(init=False)
    m: int = field(init=False)

    def __post_init__(self):
        self.n = int(np.ceil((self.length + self.shift) / self.step)) + 3
        self.m = int(np.ceil((self.length + self.cshift) / self.cross)) + 3 if self.cross else 0

    def row(self, s, t=0.0, slope=False):
        """{unknown: weight} of the height (or gradient) at station s, t to the left."""
        k, w = basis(s + self.shift, self.step, self.n, slope)
        out = {self.base + k + i: v for i, v in enumerate(w)}
        if self.m and t:
            k, w = basis(s + self.cshift, self.cross, self.m, slope)
            out |= {self.base + self.n + k + i: v * t for i, v in enumerate(w)}
        return out

    def anchors(self):
        """[(unknown, its station, "h" or "x")]: where each coefficient acts most, the middle
        of its support, (c - 1) step from the first knot (docs/terrain-v3-city.md, the seam rule)."""
        return [(self.base + c, (c - 1) * self.step - self.shift, "h") for c in range(self.n)] + \
               [(self.base + self.n + c, (c - 1) * self.cross - self.cshift, "x") for c in range(self.m)]


@dataclass
class Row:
    weights: dict
    value: float
    sigma: float
    robust: bool = True
    source: str = ""


def matrix(rows, n):
    i = np.repeat(np.arange(len(rows)), [len(r) for r in rows])
    j = np.fromiter((k for r in rows for k in r), int)
    v = np.fromiter((w for r in rows for w in r.values()), float)
    return sparse.csr_matrix((v, (i, j)), (len(rows), n))


def add(a, b, scale=-1.0):
    out = dict(a)
    for k, v in b.items():
        out[k] = out.get(k, 0) + scale * v
    return out


def solve(strips, rows, limits=(), search=None, rounds=40, robust=15, tolerance=1e-4, fixed=None):
    """The unknowns and a report. `limits`: [(weights, least value, about)] always checked;
    `search(z)`: broken limits found between stations, in the same form. `fixed`: {unknown:
    value} decided elsewhere (by the tile that owns them). They are eliminated exactly: their
    columns move to the right-hand side of the observations, the bending and the limits, so
    a route is one function across tiles, not pinned softly. A limit they break is Infeasible."""
    n = 0
    for s in strips:
        s.base, n = n, n + s.n + s.m
    # (Rows were built with the strips' bases: see `place`.)
    A, b = matrix([r.weights for r in rows], n), np.array([r.value for r in rows])
    sigma, free = np.array([r.sigma for r in rows]), np.array([r.robust for r in rows])
    bend, scale = [], []
    for s in strips:
        for first, count, step, size in ((s.base, s.n, s.step, s.bend * s.step), (s.base + s.n, s.m, s.cross, 0.02)):
            for k in range(max(count - 2, 0)):
                bend.append({first + k: 1.0, first + k + 1: -2.0, first + k + 2: 1.0})
                scale.append(size)
            for k in range(max(count - 1, 0)):  # (hardly any pull: only so that nothing is left undecided)
                bend.append({first + k: 1.0, first + k + 1: -1.0})
                scale.append(50.0)
        if s.m:
            for k in range(s.m):
                bend.append({s.base + s.n + k: 1.0})
                scale.append(0.5)
    Q = sparse.diags(1 / np.array(scale)) @ matrix(bend, n)
    fixed = {int(k): float(v) for k, v in (fixed or {}).items()}
    F = np.array(sorted(fixed), int)
    v = np.array([fixed[k] for k in F], float)
    U = np.setdiff1d(np.arange(n), F)  # (what is left to solve)
    A, b = A.tocsc(), b - (A.tocsc()[:, F] @ v if len(F) else 0)
    A = A[:, U].tocsr()
    Q = Q.tocsc()
    P, p = (Q[:, U].T @ Q[:, U]).tocsc(), -(Q[:, U].T @ (Q[:, F] @ v)) if len(F) else np.zeros(len(U))
    limits = list(limits)
    active, weight, z = [], np.ones(len(rows)), None
    if not len(U):
        # (Nothing to solve: a window with no corridors, or one whose every unknown is fixed.)
        z = np.zeros(n)
        z[F] = v
        broken = [k for k, (w, least, _) in enumerate(limits) if sum(c * z[i] for i, c in w.items()) < least - tolerance]
        if broken:
            raise Infeasible([dict(limits[k][2], weight=round(1 / len(broken), 4)) for k in broken])
        return z, {"unknowns": n, "fixed": len(F), "observations": len(rows), "active": [], "residual": -b, "weight": weight, "turns": 0}

    def whole(u):
        out = np.empty(n)
        out[U], out[F] = u, v
        return out

    def fit(weight, active):
        z0, lam = part(weight, active)
        return whole(z0), lam

    def part(weight, active):
        W = sparse.diags(weight / sigma ** 2)
        H = (A.T @ W @ A + P + 1e-9 * sparse.eye(len(U))).tocsc()
        lu = splu(H)
        z0 = lu.solve(A.T @ (W @ b) + p)
        if not active:
            return z0, np.zeros(0)
        G = matrix([limits[k][0] for k in active], n).tocsc()
        h = np.array([limits[k][1] for k in active]) - (G[:, F] @ v if len(F) else 0)
        G = G[:, U].toarray()
        # min ½(z-z0)'H(z-z0) with Gz >= h, through its dual, min over u >= 0 of
        # ½u'Mu - u'(h - Gz0) with M = G H⁻¹ G'. As least distance: E = [L; r'].
        X = lu.solve(G.T)
        M, r = G @ X, h - G @ z0
        e, Q = np.linalg.eigh((M + M.T) / 2)
        root = (np.sqrt(np.maximum(e, 0))[:, None] * Q.T)
        unit = max(np.abs(r).max(), 1e-9)
        size = max(np.sqrt(np.diag(M).max()), 1e-9)
        u, rest = nnls(np.vstack([root / size, r[None] / unit]), np.r_[np.zeros(len(M)), 1.0], maxiter=50 * len(M) + 200)
        gap = 1 - (r / unit) @ u
        if gap < 1e-9:
            raise Infeasible([dict(limits[k][2], weight=round(float(v / u.sum()), 4)) for k, v in zip(active, u) if v > 1e-6 * u.sum()])
        lam = u / gap * unit / size ** 2
        return z0 + X @ lam, lam

    # Which observations are wrong is decided by the others, before any limit: judged
    # with a limit pushing, the height it pushes against would look like the mistake.
    for turn in range(robust):
        z, _ = part(weight, [])
        away = (A @ z - b) / sigma
        new = np.where(free, 1 / (1 + (away / 2.0) ** 2) ** (1.0 if turn < 3 else 1.5), 1.0)
        settled = not len(new) or turn > 3 and np.abs(new - weight).max() < 1e-3  # (no rows: nothing to weigh)
        weight = new
        if settled:
            break
    for turn in range(rounds):
        z, lam = fit(weight, active)
        broken = [k for k, (w, least, _) in enumerate(limits) if k not in active and sum(v * z[i] for i, v in w.items()) < least - tolerance]
        for limit in search(z) if search else ():
            limits.append(limit)
            broken.append(len(limits) - 1)
        if not broken:
            break
        active = sorted(set(active) | set(broken))
    else:
        raise RuntimeError("the limits did not settle")
    residual = A @ z[U] - b
    return z, {"unknowns": n, "fixed": len(F), "observations": len(rows), "active": [dict(limits[k][2], force=round(float(v), 3)) for k, v in zip(active, lam) if v > 1e-6],
               "residual": residual, "weight": weight, "turns": turn + 1}


def place(strips):
    """Give each strip its place among the unknowns (before rows are made from it)."""
    n = 0
    for s in strips:
        s.base, n = n, n + s.n + s.m
    return n


def evaluate(z, row):
    return sum(v * z[k] for k, v in row.items())
