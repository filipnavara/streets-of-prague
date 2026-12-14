"""Recover decks missed by the bridge survey from paired ground and surface scans.

The surface raster includes tree crowns, trains and roofs. Only use it with
independent evidence of a crossing and a continuous, plausible upper surface.
"""
import numpy as np
import shapely
from shapely import LineString, STRtree


def stations(line, step=2):
    return shapely.get_coordinates(shapely.line_interpolate_point(
        line, np.linspace(0, line.length, max(3, int(np.ceil(line.length / step)) + 1))))


def covered_streets(ways, ground, surface, existing):
    """Parallel short bores through a raised plaza. Keep the scanned street on
    the ground and give the upper surface its own slab, spanning the outer walks."""
    candidates = []
    for w in ways:
        if not w.get("hw") or w["kind"] != "tunnel" or not (w["grade"][0] and w["grade"][-1]):
            continue
        line = LineString(w["pts"])
        chord = np.linalg.norm(np.subtract(line.coords[0], line.coords[-1]))
        if not 15 <= line.length <= 100 or line.length > 1.03 * chord:
            continue
        pts = stations(line)
        z = ground(*pts.T)
        # Both portals and the way between them are at street height. An
        # ordinary tunnel has a hill in the ground model between its portals.
        if not np.isfinite(z).all() or abs(z[-1] - z[0]) > .06 * line.length:
            continue
        if w["hw"] == "service":
            # The scan often fills parking bays against the building with
            # interpolated heights. Only attach these to a confirmed group.
            z = np.linspace(z[0], z[-1], len(z))
        if np.ptp(z) > 3:
            continue
        upper = surface(*pts.T)
        if np.mean((upper - z > 4.5) & (upper - z < 15)) < .80:
            continue
        candidates.append((w, line, z))

    roofs, below = [], set()
    existing = STRtree(existing)
    for w, line, z in candidates:
        if w["id"] in below or w["hw"] not in ("primary", "secondary", "tertiary", "trunk"):
            continue
        ends = np.array(line.coords)[[0, -1]]
        u = ends[1] - ends[0]
        u /= np.linalg.norm(u)
        group = []
        for other, path, low in candidates:
            a, b = np.sort((np.array(path.coords)[[0, -1]] - ends[0]) @ u)
            if (other["id"] not in below and abs(a) < 4 and abs(b - line.length) < 4
                    and path.hausdorff_distance(line) < 30 and abs(np.median(low) - np.median(z)) < 2):
                group.append((other, path, low))
        if sum(o["hw"] == w["hw"] for o, *_ in group) < 2 or not any(o["hw"] == "footway" for o, *_ in group):
            continue
        slab = shapely.union_all([path.buffer(o["w"] / 2 + 1, cap_style="flat")
                                  for o, path, *_ in group]).convex_hull
        # Verify the space between the ways too. A few rows of trees along
        # neighbouring roads cannot support a slab over the whole block.
        x0, y0, x1, y1 = slab.bounds
        x, y = np.meshgrid(np.arange(x0, x1, 2), np.arange(y0, y1, 2))
        inside = shapely.contains_xy(slab, x, y)
        tops = surface(x[inside], y[inside])
        if not np.isfinite(tops).any():
            continue
        height = np.nanpercentile(tops, 20)
        if np.mean(abs(tops - height) < 1.5) < .5 or height < max(np.median(low) for _, _, low in group) + 4.5:
            continue
        # Extend the long edges over a continuous shelf up to its building.
        # Sample across the whole frontage to ignore individual trees and cars.
        v = np.array([-u[1], u[0]])
        hull = np.array(slab.exterior.coords) - ends[0]
        for direction in (v, -v):
            side = (hull @ direction).max()
            base = ends[0] + np.linspace(.08, .92, 15)[:, None] * (ends[1] - ends[0])
            reach = 0
            for distance in range(1, 16):
                row = surface(*(base + (side + distance) * direction).T)
                if np.mean((row >= height - 1) & (row <= height + 6)) < .6:
                    break
                reach = distance
            if reach:
                edge = LineString(ends + (side + reach + .5) * direction)
                slab = slab.union(edge).convex_hull
        if any(slab.intersection(existing.geometries[i]).area > 1 for i in existing.query(slab)):
            continue
        # Only service lanes use interpolated heights. Keep the actual grade
        # of through streets and paths, including their surveyed crossfall.
        lanes = [(path, o["w"] / 2, low[0], low[-1]) for o, path, low in group if o["hw"] == "service"]
        roofs.append((slab, float(height), lanes))
        below.update(o["id"] for o, *_ in group)
    return roofs, below


def foot_heights(ways, streets, decks, ground, surface):
    """An elevated path between flights of stairs, crossing a ground road.
    Pin the span only. Its stairs still run down to the actual landings."""
    stairs = {n for w in ways if w.get("hw") == "steps" and w["kind"] == "bridge"
              for n in (w["nodes"][0], w["nodes"][-1])}
    tree = STRtree(streets)
    fixed = {}
    for w in ways:
        if (w["kind"] != "bridge" or w.get("hw") not in ("footway", "path", "pedestrian")
                or not {w["nodes"][0], w["nodes"][-1]} <= stairs or any(w["grade"])):
            continue
        line = LineString(w["pts"])
        if line.length < 6 or not len(tree.query(line, predicate="crosses")):
            continue
        pts = stations(line, 1)
        if any(tuple(q) in decks for q in np.rint(pts).astype(int)):
            continue
        bottom, top = ground(*pts.T), surface(*pts.T)
        good = (top - bottom > 5) & (top - bottom < 12)
        if good.mean() < .85 or np.ptp(np.percentile(top[good], [10, 90])) > 2:
            continue
        # Bias towards the lower envelope to avoid railings.
        fixed[w["id"]] = float(np.percentile(top[good], 15))
    return fixed


def rail_profile(piece, ground, surface, decks):
    """Fit the track surface of a multi-track viaduct. Use distance along
    the longest track, so a curved span still gets a single grade across it."""
    import rail_grade
    lines = sorted(piece.tracks, key=lambda line: -line.length)
    if len(lines) < 2 or lines[1].length < 15:
        return None
    axis = lines[0]
    pts = np.vstack([stations(line, 1) for line in lines])
    if sum(tuple(p) in decks for p in np.rint(pts).astype(int)) > .25 * len(pts):
        return None
    low, high = ground(*pts.T), surface(*pts.T)
    known = np.isfinite(high) & (high - low > 2.5) & (high - low < 10)
    if known.mean() < .7:
        return None
    delta = np.median(high[known] - piece.height(*pts[known].T))
    if not np.isfinite(delta) or delta < 2:
        return None

    # A track may be split at points or switches. Use the actual extent of
    # all tracks, including continuations beyond either end of the guide.
    def project(x, y):
        s = shapely.line_locate_point(axis, shapely.points(x, y))
        for end, other, sign in ((0, 1, -1), (-1, -2, 1)):
            a = np.array(axis.coords[end])
            u = a - axis.coords[other]
            u /= np.linalg.norm(u)
            extra = (x - a[0]) * u[0] + (y - a[1]) * u[1]
            s = s + np.where(s == (0 if end == 0 else axis.length), sign * np.maximum(extra, 0), 0)
        return s

    along = project(*pts.T)
    bins = np.rint(along - along.min()).astype(int)
    z = np.full(bins.max() + 1, np.nan)
    order = np.argsort(bins[known])
    indices, starts = np.unique(bins[known][order], return_index=True)
    z[indices] = [np.median(part) for part in np.split(high[known][order], starts[1:])]
    fit = rail_grade.profile(z)
    if (not np.isfinite(fit).all() or np.max(abs(np.diff(fit))) > .035
            or np.mean(abs(high - fit[bins]) < .45) < .75):
        return None
    s = np.arange(len(fit)) + along.min()
    return lambda x, y: np.interp(project(x, y), s, fit)


def rail_spans(pieces, tracks, ground, surface, decks):
    """Connect supported railway decks along their own track. Under a canopy
    interpolate between two known ends rather than sampling the roof."""
    raised = []
    for p in pieces:
        if p.kind != "bridge" or p.members or not p.tracks:
            continue
        fit = rail_profile(p, ground, surface, decks)
        if fit is not None:
            p.height = fit
            raised.append(p)
    if not raised:
        return
    tree = STRtree([p.shape for p in raised])
    other = STRtree([p.shape for p in pieces if p.kind == "bridge" and p not in raised])
    branches = {}
    for line in tracks:
        keys = tree.query(line, predicate="intersects")
        if not len(keys):
            continue
        cut = shapely.union_all([raised[k].shape for k in keys])
        for gap in shapely.get_parts(line.difference(cut)):
            if gap.geom_type != "LineString" or gap.length <= 1:
                continue
            ends = [shapely.Point(gap.coords[k]) for k in (0, -1)]
            a, b = [raised[tree.nearest(pt)] for pt in ends]
            if a.shape.distance(ends[0]) > .05:
                gap, a, b, ends = gap.reverse(), b, a, ends[::-1]
            if a.shape.distance(ends[0]) > .05:
                continue
            z = float(a.height(*np.array(ends[0].coords).T)[0])
            if b.shape.distance(ends[1]) > .05:
                branches.setdefault(gap.coords[-1], []).append((gap, a, z))
                continue
            if a is b or gap.length >= 260 or len(other.query(gap, predicate="crosses")):
                continue
            end = float(b.height(*np.array(ends[1].coords).T)[0])
            if abs(z - end) <= .035 * gap.length and above_ground(gap, z, end, ground):
                yield gap, (z, end)

    for arms in branches.values():
        if len(arms) == 3 and len({p for _, p, _ in arms}) == 2:
            # A turnout: all three arms must end on the same pair of decks.
            if sum(line.length for line, _, _ in arms) > 280:
                continue
            h = np.average([z for _, _, z in arms], weights=[1 / line.length for line, _, _ in arms])
            if all(abs(h - z) <= .035 * line.length and above_ground(line, z, h, ground)
                   and not len(other.query(line, predicate="crosses")) for line, _, z in arms):
                for line, _, z in arms:
                    yield line, (z, h)


def above_ground(line, start, end, ground):
    pts = stations(line)
    clearance = np.linspace(start, end, len(pts)) - ground(*pts.T)
    return np.mean(clearance > 1.5) >= .8 and np.min(clearance) > .2
