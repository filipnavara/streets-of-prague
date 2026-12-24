"""The ground as patches: where it is one surface, and where a wall parts it.

The survey draws a wall as lines, at its top, at its foot or at both, and closes every
surface with an outline. So the plan is cut along all of them, and joined again across each
line the ground goes on over. What is left between two patches is a wall, and it runs along
the surveyed line. LiDAR only says whether there is a step there: its metre squares are too
coarse to say where.
"""
import numpy as np
import shapely
from scipy.spatial import cKDTree

STEP = 0.7      # m: what two patches differ by at a line that is a wall
NEAR = 5.0      # m: how far from a line the ground is looked at for that
CLEAR = 1.0     # m from a wall LiDAR is a mix of both sides
THIN = 0.5      # m: half the width of what is only a wall's own thickness
SMEAR = 2.2     # m over 2 m: LiDAR here is on neither side
LINES = ("transport edge", "wall", "building edge")  # (not a culvert's course: sources.NO_EDGE)
KINDS = ("road", "pavement", "cycleway", "median", "green", "rail")


def polygons(g):
    return [p for p in shapely.get_parts(g) if p.geom_type == "Polygon" and p.area > 1e-4]


def outline(a):
    """An area as a polygon, and only as one: the reader mends outlines that cross themselves
    (sources.mended), and this keeps it so for records read without it."""
    g = shapely.Polygon(a["rings"][0], a["rings"][1:])
    if g.is_valid:
        return g
    g = shapely.make_valid(g)
    return g if g.geom_type in ("Polygon", "MultiPolygon") else shapely.union_all([q for q in shapely.get_parts(g) if q.area > 0])


def plane(p, z, at):
    """The height at `at` of ground seen at points beside it."""
    d = p - at
    if len(p) >= 5 and np.linalg.svd(d - d.mean(0), compute_uv=False)[-1] > 1.0:
        A = np.column_stack([d, np.ones(len(d))])
        w = np.ones(len(d))
        for _ in range(4):
            c = np.linalg.lstsq(A * w[:, None], z * w, rcond=None)[0]
            w = 1 / np.sqrt(1 + ((A @ c - z) / 0.15) ** 2)
        if np.hypot(*c[:2]) < 0.7:
            return float(c[2])
    return float(np.median(z))


class Faces:
    """`shapes`: polygons that cover the window; `walls`: the lines between those that differ."""

    def __init__(self, data, lidar, window, over):
        cuts = [shapely.LineString(l["pts"][:, :2]) for l in data["lines"] if l["level"] == 0 and l["kind"] in LINES and len(l["pts"]) > 1]
        cuts += [outline(a).boundary for a in data["areas"] if a["level"] == 0 and a["kind"] in KINDS]
        cuts = [c.intersection(window) for c in cuts if c is not None and not c.is_empty and c.intersects(window)]
        net = shapely.union_all([*cuts, window.boundary], grid_size=0.01)
        atoms = [g for g in polygons(shapely.polygonize([net])) if window.contains(g.representative_point())]
        self.tree = shapely.STRtree(atoms)
        # What LiDAR has well inside each.
        x0, y0, x1, y1 = window.bounds
        x, y = np.meshgrid(np.arange(np.floor(x0), x1, 0.5), np.arange(np.floor(y0), y1, 0.5))
        xy = np.column_stack([x.ravel(), y.ravel()])
        shapely.prepare(over)
        # (Not under a deck, nor in a survey building: LiDAR has the roof there.)
        houses = shapely.union_all([outline(a) for a in data["areas"] if a["kind"] == "building"])
        shapely.prepare(houses)
        xy = xy[(lidar.at(xy, lidar.range) < SMEAR) & ~shapely.contains_xy(over, *xy.T) & ~shapely.intersects_xy(houses, *xy.T)]
        z = lidar.at(xy)
        at, who = self.tree.query(shapely.points(xy), predicate="within")
        deep = shapely.distance(shapely.boundary(np.array(atoms, object))[who], shapely.points(xy[at]))
        seen = []
        for k in range(len(atoms)):
            m = who == k
            far = deep[m] > CLEAR
            i = at[m][far] if far.sum() >= 3 else at[m][deep[m] > 0.7 * CLEAR]
            seen.append((xy[i], z[i]) if len(i) else None)
        root = list(range(len(atoms)))

        def find(k):
            while root[k] != k:
                root[k] = root[root[k]]
                k = root[k]
            return k
        pairs = []
        for a, b in self.tree.query(atoms, predicate="intersects").T:
            if a < b:
                edge = shapely.intersection(atoms[a], atoms[b])
                edge = shapely.union_all([e for e in shapely.get_parts(edge) if e.length > 0])
                if edge.length > 0.05:
                    pairs.append((a, b, edge))
        apart, join, unsure, blind = {}, [], [], []
        trees = [cKDTree(s[0]) if s else None for s in seen]
        for a, b, edge in pairs:
            if seen[a] is None or seen[b] is None:
                unsure.append((a, b, edge.length))
                continue
            steps = []
            for part in shapely.get_parts(shapely.line_merge(edge) if edge.geom_type == "MultiLineString" else edge):
                for s in np.arange(min(1.0, part.length / 2), part.length, 2.0):
                    p = shapely.get_coordinates(shapely.line_interpolate_point(part, s))[0]
                    side = []
                    for k in (a, b):
                        i = trees[k].query_ball_point(p, NEAR)
                        if i:
                            side.append(plane(seen[k][0][i], seen[k][1][i], p))
                    if len(side) == 2:
                        steps.append(side[0] - side[1])
            # (Under a deck nobody saw a wall, so none is made up.)
            if not steps:
                blind.append((a, b))
                continue
            steps = np.abs(steps)
            if (steps > STEP).sum() * 2.0 >= min(2.0, edge.length) and (steps > STEP).mean() > 0.1:
                apart.setdefault(a, set()).add(b), apart.setdefault(b, set()).add(a)
            else:
                join.append((float(np.median(steps)), a, b))
        members = {k: {k} for k in range(len(atoms))}

        def merge(a, b):
            """Joined, unless a wall is known between any two of them."""
            a, b = find(a), find(b)
            if a == b:
                return True
            if any(q in members[b] for p in members[a] for q in apart.get(p, ())):
                return False
            root[b] = a
            members[a] |= members.pop(b)
            return True
        for _, a, b in sorted(join):
            merge(a, b)
        # What LiDAR says nothing of goes with what it touches most. A wall's own thickness is
        # part of what the wall holds up.
        level = lambda k: np.median(np.concatenate([seen[m][1] for m in members[find(k)] if seen[m]] or [[-np.inf]]))
        thin = [seen[k] is None and shapely.is_empty(shapely.buffer(atoms[k], -THIN)) for k in range(len(atoms))]
        for turn in range(4):
            left = {}
            for a, b, l in unsure:
                for k, o in ((a, b), (b, a)):
                    if seen[k] is None and len(members[find(k)]) == 1 and seen[o] is not None or turn and seen[k] is None and find(k) != find(o):
                        left.setdefault(k, []).append((o, l))
            for k, near in left.items():
                most = max(l for _, l in near)
                near = [(o, l) for o, l in near if l > 0.3 * most]
                key = (lambda q: level(q[0])) if thin[k] else (lambda q: q[1])
                for o, _ in sorted(near, key=key, reverse=True):
                    if merge(o, k):
                        break
        for a, b in blind:
            merge(a, b)
        roots = sorted({find(k) for k in range(len(atoms))})
        self.of = np.array([roots.index(find(k)) for k in range(len(atoms))])
        self.shapes = [shapely.union_all([atoms[m] for m in members[r]], grid_size=0.01) for r in roots]
        walls = [e for a, b, e in pairs if self.of[a] != self.of[b]]
        self.walls = shapely.union_all(walls) if walls else shapely.LineString()
        shapely.prepare(self.walls)
        self.seen = []
        for r in roots:
            have = [seen[m] for m in sorted(members[r]) if seen[m]]
            self.seen.append((cKDTree(np.vstack([p for p, _ in have])), np.concatenate([h for _, h in have])) if have else None)

    def height(self, face, xy, reach=6.0):
        """How high LiDAR has this patch near points, whatever is beyond its walls; NaN where
        it has nothing."""
        out = np.full(len(xy), np.nan)
        if face >= 0 and self.seen[face] and len(xy):
            tree, z = self.seen[face]
            d, k = tree.query(xy, k=min(12, len(z)))
            d, k = d.reshape(len(xy), -1), k.reshape(len(xy), -1)
            w = 1 / (d ** 2 + 0.5)
            out = np.where(d[:, 0] < reach, (w * z[k]).sum(1) / w.sum(1), np.nan)
        return out

    def cut(self, shape):
        """[(face, part of `shape` in it)]"""
        out = []
        for k in shapely.STRtree(self.shapes).query(shape, predicate="intersects") if not shape.is_empty else ():
            out += [(int(k), p) for p in polygons(shapely.intersection(shape, self.shapes[k], grid_size=0.01)) if p.area > 0.001]
        return out
