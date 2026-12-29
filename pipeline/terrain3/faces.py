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
        # (And along what one stands on over a building, whatever lines are there: the ground
        # that is not on it, a building's front or what is past the building, is not its.)
        tops = data.get("raised", ())
        cuts += [s.boundary for s, _ in tops]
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
        # (What one stands on over a building is read from the survey's own edges of it
        # (`corridors.raised`). Unread, the ground beside it went on into it, bent up to the top
        # of its own wall, and there was no wall.)
        every = np.column_stack([x.ravel(), y.ravel()])
        for shape, height in tops:
            p = every[shapely.contains_xy(shape, *every.T)]
            h = height(p) if len(p) else np.zeros(0)
            xy, z = np.vstack([xy, p[np.isfinite(h)]]), np.r_[z, h[np.isfinite(h)]]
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
        # (What nobody sees and is not the inside of a building, or is a floor under what is on
        # one, is the open ground's that goes on into it, not of the roof beside it: `under`.)
        thin = [seen[k] is None and shapely.is_empty(shapely.buffer(atoms[k], -THIN)) for k in range(len(atoms))]
        roof, below = shapely.union_all([s for s, _ in tops]), shapely.union_all([s for s, *_ in data.get("slabs", ())])
        at_ = [g.representative_point() for g in atoms]
        on = shapely.intersects(roof, at_)
        up = on & ~np.array(thin, bool)
        # (A sliver of it that a line cut off is its own, not of the ground on its other side.)
        its = {k for a, b, _ in pairs for k, o in ((a, b), (b, a)) if on[k] and not up[k] and up[o]}
        low = ~up & [s is None for s in seen] & ~np.array(thin, bool) & (~shapely.intersects(houses, at_) | shapely.intersects(below, at_))
        under = []

        def differ(a, b, edge):
            """How much two patches differ, every 2 m along the line between them."""
            steps = []
            for part in shapely.get_parts(shapely.line_merge(edge) if edge.geom_type == "MultiLineString" else edge):
                for s in np.arange(min(1.0, part.length / 2), part.length, 2.0):
                    p = shapely.get_coordinates(shapely.line_interpolate_point(part, s))[0]
                    side = []
                    for a_ in (a, b):
                        i = a_[0].query_ball_point(p, NEAR)
                        if i:
                            side.append(plane(a_[1][0][i], a_[1][1][i], p))
                    if len(side) == 2:
                        steps.append(side[0] - side[1])
            return np.abs(steps)
        wall = lambda steps, edge: (steps > STEP).sum() * 2.0 >= min(2.0, edge.length) and (steps > STEP).mean() > 0.1
        beside = {}
        for a, b, edge in pairs:
            if up[a] and low[b] or up[b] and low[a]:
                under.append((a, b, edge) if up[a] else (b, a, edge))
                apart.setdefault(a, set()).add(b), apart.setdefault(b, set()).add(a)
                continue
            if seen[a] is None or seen[b] is None:
                unsure.append((a, b, edge.length))
                beside.setdefault(a, []).append((b, edge)), beside.setdefault(b, []).append((a, edge))
                continue
            steps = differ((trees[a], seen[a]), (trees[b], seen[b]), edge)
            # (Under a deck nobody saw a wall, so none is made up.)
            if not len(steps):
                blind.append((a, b))
                continue
            if wall(steps, edge):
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

        def across(a, b):
            """Whether what is on a building and what is beside it, with only what nobody sees
            between them (the building's front, past the surface's edge), are at two heights
            where they are nearest: that is no way from one to the other."""
            a, b = find(a), find(b)
            if a == b or not (up[list(members[a])].any() or up[list(members[b])].any()):
                return False
            (p, h), (q, z) = ((np.vstack([np.empty((0, 2)), *(s[0] for s in v)]), np.concatenate([[], *(s[1] for s in v)])) for v in ([seen[m] for m in members[k] if seen[m]] for k in (a, b)))
            if not len(p) or not len(q):
                return False
            d, k = cKDTree(p).query(q)
            near = d < d.min() + 1.0
            return bool(abs(np.median(h[k[near]] - z[near])) > STEP)
        # What LiDAR says nothing of goes with what it touches most. A wall's own thickness is
        # part of what the wall holds up.
        level = lambda k: np.median(np.concatenate([seen[m][1] for m in members[find(k)] if seen[m]] or [[-np.inf]]))
        for turn in range(4):
            left = {}
            for a, b, l in unsure:
                for k, o in ((a, b), (b, a)):
                    if k in its and not up[o]:
                        continue
                    if seen[k] is None and len(members[find(k)]) == 1 and seen[o] is not None or turn and seen[k] is None and find(k) != find(o):
                        left.setdefault(k, []).append((o, l))
            for k, near in left.items():
                most = max(l for _, l in near)
                near = [(o, l) for o, l in near if l > 0.3 * most]
                key = (lambda q: level(q[0])) if thin[k] else (lambda q: q[1])
                for o, _ in sorted(near, key=key, reverse=True):
                    if not across(o, k) and merge(o, k):
                        break
        for a, b in blind:
            merge(a, b)
        def goes_in(k):
            """What is seen of the open ground just outside a floor under what is on a building
            that is lower than that: the way in. (That ground can be one with the roof further
            on, where it climbs round the building, and so not one patch with the floor.)"""
            out = [(np.empty((0, 2)), np.empty(0))]
            for m in members[find(k)]:
                over = next((f for s, f, *_ in data.get("slabs", ()) if s.intersects(at_[m])), None)
                for o, edge in beside.get(m, ()) if over is not None else ():
                    if seen[o] and not up[o]:
                        i = np.flatnonzero(shapely.dwithin(edge, shapely.points(seen[o][0]), NEAR))
                        i = i[seen[o][1][i] < over(seen[o][0][i]) - STEP] if len(i) else i
                        out.append((seen[o][0][i], seen[o][1][i]))
            return tuple(np.concatenate(q) for q in zip(*out))
        lent = {}
        # (That ground is one with the roof beside it after all where it is as high there, or
        # where nothing at all says how high it is: neither what it goes on from, nor a line of
        # its own that is lower.)
        for a, b, _ in under:
            apart[a].discard(b), apart[b].discard(a)
        lines = np.vstack([np.empty((0, 3)), *(l["pts"] for l in data["lines"] if l["level"] == 0 and l["kind"] in LINES)])
        for a, b, edge in under:
            have = [seen[m] for m in members[find(b)] if seen[m]]
            if have:
                have = np.vstack([p for p, _ in have]), np.concatenate([h for _, h in have])
                steps = differ((trees[a], seen[a]), (cKDTree(have[0]), have), edge) if seen[a] else ()
                same = len(steps) and not wall(steps, edge)
            else:
                p = lines[shapely.intersects_xy(atoms[b].buffer(0.1), *lines[:, :2].T) & np.isfinite(lines[:, 2])]
                same = not len(p) or not seen[a] or np.median(p[:, 2]) > np.median(seen[a][1]) - STEP
                way = goes_in(b)
                if len(way[1]) > 2:
                    same, lent[b] = False, way
            if not same:
                apart.setdefault(a, set()).add(b), apart.setdefault(b, set()).add(a)
            else:
                merge(a, b)
        roots = sorted({find(k) for k in range(len(atoms))})
        self.of = np.array([roots.index(find(k)) for k in range(len(atoms))])
        self.shapes = [shapely.union_all([atoms[m] for m in members[r]], grid_size=0.01) for r in roots]
        self.roofs = {int(self.of[k]) for k in np.flatnonzero(up)}  # (the patches with what one stands on over a building)
        walls = [e for a, b, e in pairs if self.of[a] != self.of[b]]
        self.walls = shapely.union_all(walls) if walls else shapely.LineString()
        shapely.prepare(self.walls)
        # (The walls at the edge of such a surface: `afoot.subways`.)
        self.brinks = self.walls.intersection(shapely.union_all([s for s, _ in tops]).buffer(0.05)) if tops else shapely.LineString()
        self.seen = []
        for r in roots:
            have = [seen[m] for m in sorted(members[r]) if seen[m]]
            self.seen.append((cKDTree(np.vstack([p for p, _ in have])), np.concatenate([h for _, h in have])) if have else None)
        # (A floor nobody sees is as high as the ground at its way in: `fill.lower_floors`.)
        self.lent = {int(self.of[k]) for k in lent if self.seen[self.of[k]] is None}
        for k, (p, z) in lent.items():
            if self.seen[self.of[k]] is None:
                self.seen[self.of[k]] = cKDTree(p), z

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
