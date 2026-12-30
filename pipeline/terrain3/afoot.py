"""Where people walk that is neither street nor land: station platforms, and the subways one
storey down with the stairs up from them.

LiDAR sees neither well: a platform's roof is in its way, and a subway is under the ground. So a
platform is as high over the solved track beside it as the open part of it is seen to be, or as
platforms are built where none is. And a subway hangs from what its stairs come up to: as many
steps down as are mapped, level where it is mapped on one level, and clear of the tracks over it.
"""
import numpy as np
import shapely
import shapely.ops
from scipy import sparse
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import spsolve

from .corridors import DRIVEN, MODES, WALKED, layer

GAP = 1.68       # m from a track's middle to a platform's edge (EN 15273: 1.65 m on a straight track and a margin)
USUAL = 0.55     # m over the rail, where no part of a platform can be seen
OVER = (0.2, 1.2)  # m over the rail a platform may be
SERVES = 3.0     # m: a platform's outline this near a track is beside it
TREAD = 0.16     # m: the rise of a step
FLIGHT = 0.5     # the rise of stairs over their length, landings and all, if the steps aren't counted
MOVING = (0.577, 0.8)  # an escalator climbs at 30 degrees, but for this many m at each end
ROOM = 2.6       # m high, where there is room
HEAD = 2.3       # m: with less over them, stairs are open to the sky
SLOPE = 0.35     # m more over stairs: headroom is square to the way one walks
WIDE = {"steps": 1.2, "": 1.5}  # m: half the width, if it isn't mapped
NARROW = 0.6     # m: half the least width of a flight, between its walls
SLIT = 0.1       # m: half the widest gap between two passages that is no wall
LANDING = 8.0    # m: a longer way between two flights is a path
RAMP = 0.07      # a platform comes down this steeply to a street at its end
SILL = 0.15      # m: a path this little below what is beside it is out of its cutting
MOUTH = 2.0      # m round the foot of a ramp that may be open with it
SPARE = 0.25     # m more under a track, for its bed is not flat
OFF_TRACK = 2.5  # m from a track: an opening may be nearer to none
MOST = 1.0       # m: a subway this far out from what is known of it is wrong somewhere
LAP = 0.5        # m that a passage goes on into the next, so that no slit is left at a bend


def levels(t):
    """(lowest, highest) floor of a mapped way; None for either: not said."""
    try:
        v = [float(k) for k in str(t["level"]).replace(",", ";").split(";")]
        return min(v), max(v)
    except (KeyError, ValueError):
        pass
    n = layer(t)
    if n < 0 and all(t.get(k, "no") == "no" for k in ("tunnel", "covered", "indoor")):
        n = 0  # (in the open, under a bridge)
    if t.get("tunnel") == "yes" or n < 0:
        n = min(n, -1)
        return float(n), float(n)
    return 0.0, 0.0


def usual(over):
    """The height most of a platform is seen at over its track, or None."""
    v = over[(over > OVER[0]) & (over < OVER[1])]
    if len(v) < 40 or len(v) < 0.08 * len(over):
        return None
    n, at = np.histogram(v, np.arange(OVER[0], OVER[1] + 0.05, 0.05))
    k = np.convolve(n, [1, 1, 1], "same").argmax()
    return float(np.median(v[np.abs(v - at[k] - 0.025) < 0.08]))


class Platform:
    def __init__(self, id, shape, tracks, lidar, wells, houses=None, covered=False):
        """`houses`: where LiDAR has a roof or a deck, not the platform (a survey building,
        what the survey has over the ground, a covered way): never read there. `covered`: the
        map has the platform itself under a roof: LiDAR is read nowhere on it."""
        self.name, self.shape, self.tracks = f"platform/{id.split('/')[-1]}", shape, tracks
        x0, y0, x1, y1 = shape.bounds
        x, y = np.meshgrid(np.arange(np.ceil(x0), x1), np.arange(np.ceil(y0), y1))
        p = np.column_stack([x.ravel(), y.ravel()])
        p = p[shapely.contains_xy(shape.buffer(-0.8).difference(wells), *p.T)] if not covered else p[:0]
        if houses is not None and len(p):
            p = p[~shapely.intersects_xy(houses, *p.T)]
        seen = usual(lidar.at(p) - self.rail(p)) if len(p) else None
        self.told, self.over, self.ends = seen is not None, USUAL if seen is None else seen, []

    def comes_down(self, line, lidar, blind=None, street=None):
        """A street that ends at an end of a platform: it ramps down to it there. Where LiDAR
        has a roof or a deck there (`blind`), the street's own solved height (`street(xy)`, NaN
        where it has none) says how low it is; with none, no ramp: told ([why])."""
        told = []
        for k, on in ((0, 1.5), (-1, line.length - 1.5)):
            p, box = shapely.Point(line.coords[k]), shapely.get_coordinates(self.shape.minimum_rotated_rectangle)[:4]
            sides = sorted((shapely.LineString([a, b]) for a, b in zip(box, np.roll(box, -1, 0))), key=lambda g: g.length)[:2]
            if line.length < 3 or self.shape.distance(p) > 1.5 or self.shape.intersection(line).length > 0.5 * line.length:
                continue
            side = min(sides, key=lambda g: g.distance(p))
            out = shapely.get_coordinates(line.interpolate(on))
            if side.distance(p) >= 3:
                continue
            if blind is not None and shapely.intersects_xy(blind, *out.T)[0]:
                z = street(out)[0] if street is not None else np.nan
                if not np.isfinite(z):
                    told.append(f"{self.name}: no ramp down to a street at its end under a roof or a deck, which nothing else tells the height of")
                    continue
            else:
                z = lidar.at(out)[0]
            low = float(z - self.rail(out)[0])
            if self.over - low > 0.15:
                (x0, y0), (x1, y1) = side.coords
                self.ends.append((np.array([x0, y0]), np.array([y0 - y1, x1 - x0]) / side.length, max(low, -0.1)))
        return told

    def rail(self, xy):
        """The rail beside a point: of two tracks, each at its own edge."""
        top, below = np.zeros(len(xy)), np.zeros(len(xy))
        for t in self.tracks:
            s, _, d = t.c.locate(xy)
            w = 1 / (d * d + 0.1) ** 2
            top, below = top + w * t.running(s), below + w
        return top / below

    def at(self, xy):
        xy = np.asarray(xy, float)
        over = np.full(len(xy), self.over)
        for p, n, low in self.ends:
            over = np.minimum(over, low + np.maximum(np.abs((xy - p) @ n) - 1, 0) * RAMP)
        return self.rail(xy) + over


def ring(w):
    return shapely.make_valid(shapely.Polygon(w["pts"][:, :2])) if len(w["pts"]) > 3 and np.hypot(*(w["pts"][0, :2] - w["pts"][-1, :2])) < 0.05 else None


def wells(data):
    """The mapped openings of stairs in the floor they come up to."""
    found = [ring(w) for w in data.get("rooms", ()) if w["tags"].get("stairwell") == "yes" and levels(w["tags"])[1] >= 0]
    return shapely.union_all([g for g in found if g is not None])


def platforms(data, profiles, lidar, window, blind=None):
    """[Platform] beside the railway's tracks, and [(way, why not)]. `blind`: where LiDAR has a
    roof or a deck (a survey building, what the survey has over the ground, a covered way):
    never read there (by default the survey's buildings)."""
    rails = [p for p in profiles if p.c.mode == "rail"]
    out, left, holes = [], [], wells(data)
    houses = blind if blind is not None else shapely.union_all([shapely.make_valid(shapely.Polygon(a["rings"][0], a["rings"][1:])) for a in data["areas"] if a["kind"] == "building"])
    shapely.prepare(houses)
    streets = [p for p in profiles if p.c.mode == "road"]

    def street(xy):
        """The solved height of the street nearest to points, within a metre; else NaN."""
        z, best = np.full(len(xy), np.nan), np.full(len(xy), 1.0)
        for p in streets:
            s, _, d = p.c.locate(xy)
            z, best = np.where(d < best, p.running(s), z), np.minimum(best, d)
        return z
    for w in data["ways"]:
        t = w["tags"]
        if t.get("railway") != "platform" or not rails or levels(t)[0] < 0 or t.get("bridge", "no") != "no" or any(t.get(k) == "yes" for k in ("tram", "subway", "light_rail", "bus")):
            continue
        line = shapely.LineString(w["pts"][:, :2])
        tracks = [p for p in rails if p.c.line.distance(line) < SERVES]
        if not line.intersects(window) or not tracks:
            continue
        g = ring(w)
        if g is None:
            left.append((w["id"], "a platform without an outline"))
            continue
        # (The outline and the axes are two surveys: the track's gauge has the last word.)
        g = g.difference(shapely.union_all([p.c.line.buffer(GAP) for p in tracks]))
        parts = [q for q in shapely.get_parts(g) if q.geom_type == "Polygon" and q.area > 12]
        if parts:
            covered = any(t.get(k, "no") != "no" for k in ("covered", "indoor", "tunnel")) or t.get("location") in ("indoor", "underground")
            out.append(Platform(w["id"], shapely.union_all(parts), tracks, lidar, holes, houses, covered))
            for v in data["ways"]:
                if v["tags"].get("highway") in DRIVEN and levels(v["tags"]) == (0, 0) and len(v["pts"]) > 1:
                    # (Told of the platform, whose ramp it is: the street is drawn.)
                    left += [(w["id"], f"{why} ({v['id']})") for why in out[-1].comes_down(shapely.LineString(v["pts"][:, :2]), lidar, houses, street)]
    return out, left


class Passage:
    """A mapped way below: a flat or a flight of stairs, with a height at each of its points."""

    def __init__(self, way, s, z, landing=False):
        self.id, self.tags, self.line = way["id"], way["tags"], shapely.LineString(way["pts"][:, :2])
        self.steps, self.s, self.z = self.tags.get("highway") == "steps", s, z
        self.name, self.shape = f"walk/{self.id.split('/')[-1]}", None
        self.open = "seen" in way
        self.ramp = self.steps or landing or np.ptp(z) > 0.3

    def comes_out(self, xy):
        return True

    def seen(self, xy):
        return False

    def at(self, xy):
        return np.interp(shapely.line_locate_point(self.line, shapely.points(np.asarray(xy, float))), self.s, self.z)


class Flats:
    """The level parts of the subways as one floor, blended where they meet."""
    steps = False

    def __init__(self, parts, shape):
        self.parts, self.shape, self.name = parts, shape, "walk/subway"
        self.near = shapely.STRtree([p.line for p in parts])

    def at(self, xy):
        _, z, d = self._each(xy)
        # (A landing by a flight and the floor at its foot are two floors.)
        w = 1 / (d * d + 0.05) ** 2 * (np.abs(z - z[d.argmin(0), np.arange(len(xy))]) < 0.5)
        return (w * z).sum(0) / w.sum(0)

    def _each(self, xy):
        q = shapely.points(np.asarray(xy, float))
        far = self.near.query_nearest(q, return_distance=True)[1].max()
        parts = [self.parts[k] for k in np.unique(self.near.query(q, predicate="dwithin", distance=2 * far + 5)[1])]
        return parts, np.array([p.at(xy) for p in parts]), np.array([shapely.distance(p.line, q) for p in parts])

    def seen(self, xy):
        """Whether a point is on a ramp in a cutting: LiDAR has it, and so nothing is over it."""
        parts, _, d = self._each(xy[None])
        return parts[int(d[:, 0].argmin())].open

    def comes_out(self, xy):
        """Whether a point is on a ramp, or where one starts: no other floor may end in the open."""
        parts, _, d = self._each(xy[None])
        return any(p.ramp and v < max(d[:, 0].min() + 0.01, MOUTH) for p, v in zip(parts, d[:, 0]))


def rise(w):
    """(how much higher a way's last point is than its first, how sure), of stairs."""
    t = w["tags"]
    long_ = shapely.LineString(w["pts"][:, :2]).length
    if t.get("step_count", "").isdigit() and "~" not in w["id"]:
        up, sure = int(t["step_count"]) * TREAD, 0.15
    elif t.get("conveying", "no") != "no":
        up, sure = max(long_ - 2 * MOVING[1], 0) * MOVING[0], 0.4
    else:
        up, sure = long_ * FLIGHT, 0.2 * long_
    way = t.get("incline", "")
    if way in ("up", "down"):
        return up if way == "up" else -up, sure
    return 0.0, up + sure  # (up or down: what it joins has to say)


def cutting(w, lidar, back, blind=None):
    """The piece of an open path that is in a cutting, from the subway it leaves by its first
    point (`back`: its last): (a way of its own with LiDAR's heights, whether that is all of
    the path), or None. (LiDAR sees it: there is nothing over it. Where LiDAR has a roof or a
    deck, `blind`, it is no cutting LiDAR can tell: it ends before that, beside it too.)"""
    p = w["pts"][::-1, :2] if back else w["pts"][:, :2]
    line = shapely.LineString(p)
    s = np.r_[np.arange(0, line.length, 1.0), line.length]
    if len(s) < 4:
        return None
    q = shapely.get_coordinates(shapely.line_interpolate_point(line, s))
    u = np.gradient(q, axis=0)
    u = np.column_stack([-u[:, 1], u[:, 0]]) / np.maximum(np.hypot(*u.T), 1e-9)[:, None]
    seen = (lambda xy: np.where(shapely.intersects_xy(blind, *xy.T), np.nan, lidar.at(xy))) if blind is not None else lidar.at
    z = seen(q)
    z[0] = min(z[0], z[1])  # (at the mouth LiDAR may still be on the roof)
    beside = np.arange(0.5, 6.1, 0.5)
    sides = np.array([[seen(q + side * k * u) for k in beside] for side in (-1, 1)]) - z  # [side, how far, point]
    with np.errstate(invalid="ignore"):
        top = np.median(sides[:, beside >= 3], axis=1).min(0)
    top = np.where(np.isfinite(top), top, -np.inf)  # (where any of it is unseen: no cutting)
    deep = top > SILL
    if not (top[1:4] > MOST).all() or np.abs(np.diff(z)).max(initial=0, where=np.r_[deep[1:]]) > 0.4:
        return None
    n = int(np.argmin(deep)) if not deep.all() else len(s) - 1
    unseen = np.flatnonzero(~np.isfinite(z[:n + 1]))
    if len(unseen):
        n, deep = unseen[0] - 1, np.zeros(len(deep), bool)  # (it ends where LiDAR is not read)
    if n < 3:
        return None
    half = [beside[np.argmax(v > t / 2)] - 0.25 if (v > t / 2).any() else 3.0 for side in sides for v, t in zip(side[:, 1:n].T, top[1:n])]
    tags = {**w["tags"], "level": "-1;0", "width": str(round(2 * float(np.clip(np.median(half), 0.8, 4)), 2))}
    return {"id": f"{w['id']}~cutting", "tags": tags, "pts": np.column_stack([q, z])[:n + 1], "seen": True}, bool(deep.all())


def subways(data, tracks, ground, window, lidar=None, blind=None, front=None):
    """What is one storey down: ([Passage], [(way, why not)]). `tracks`: Profiles of the
    railway; `ground(xy)`: the floor in the open, NaN where there is none. `front`: (what one
    stands on over a building, the walls at its edge): a way that goes out from under it through
    such a wall comes out in front of the wall, not on top."""
    below, open_, left, meets = [], {}, [], {}
    for w in data["ways"]:
        t = w["tags"]
        if len(w["pts"]) < 2 or t.get("highway") not in WALKED | {"corridor"} | DRIVEN:
            continue
        low, high = levels(t)
        for p in np.round(w["pts"][:, :2], 1):
            meets.setdefault(tuple(p), set()).add(w["id"])
        if low < 0 and t["highway"] not in DRIVEN and t.get("bridge", "no") == "no":
            if low > -2:
                below.append(w)
            else:
                left.append((w["id"], f"more than a storey down (level {low:g})"))
        elif low >= 0:
            for k, p in enumerate(np.round(w["pts"][:, :2], 1)):
                open_.setdefault(tuple(p), []).append((w, k))
    # (Stairs that set off from a subway are part of it, whatever floor they are mapped on.)
    ends = {tuple(p) for w in below for p in np.round(w["pts"][:, :2], 1)}
    for w in {id(w): w for v in open_.values() for w, _ in v if w["tags"]["highway"] == "steps"}.values():
        if any(tuple(p) in ends for p in np.round(w["pts"][[0, -1], :2], 1)):
            below.append(w)
            for v in open_.values():
                v[:] = [q for q in v if q[0] is not w]
    # (And a landing between two flights is, though nothing says so.)
    flights = {tuple(p) for w in below if w["tags"]["highway"] == "steps" for p in np.round(w["pts"][[0, -1], :2], 1)}
    for w in {id(w): w for v in open_.values() for w, _ in v if "level" not in w["tags"] and w["tags"]["highway"] in WALKED}.values():
        if {tuple(p) for p in np.round(w["pts"][[0, -1], :2], 1)} <= flights and np.hypot(*np.diff(w["pts"][:, :2], axis=0).T).sum() < LANDING:
            below.append(w)
            for v in open_.values():
                v[:] = [q for q in v if q[0] is not w]
    # (And the way out of a subway through a building is: LiDAR has the building there. But where
    # both its ends meet only ways below the ground, drawn or not, it comes out nowhere: it is a
    # stretch of the subway, under what is over it, and no cutting.)
    def comes_out(w):
        others = [({v["id"] for v, _ in open_.get(p, ())} - {w["id"]}, meets[p] - {w["id"]}) for p in map(tuple, np.round(w["pts"][[0, -1], :2], 1))]
        return any(up or not all_ for up, all_ in others)
    ends = {tuple(p) for w in below for p in np.round(w["pts"][[0, -1], :2], 1)}
    for w in {id(w): w for v in open_.values() for w, _ in v if w["tags"].get("tunnel") == "building_passage" and "level" not in w["tags"] and w["tags"]["highway"] in WALKED}.values():
        if any(tuple(p) in ends for p in np.round(w["pts"][[0, -1], :2], 1)):
            below.append({**w, "seen": True} if comes_out(w) else w)
            for v in open_.values():
                v[:] = [q for q in v if q[0] is not w]
    # (And an open ramp is, as far as it is in a cutting.)
    ends, more = {tuple(p) for w in below for p in np.round(w["pts"][[0, -1], :2], 1)}, True
    while more and lidar is not None:
        more = False
        for w in {id(w): w for v in open_.values() for w, _ in v if w["tags"]["highway"] in WALKED - {"steps"} and all(w["tags"].get(k, "no") == "no" for k in ("bridge", "tunnel", "covered", "indoor"))}.values():
            for back in (False, True):
                end = tuple(np.round(w["pts"][-1 if back else 0, :2], 1))
                piece = cutting(w, lidar, back, blind) if end in ends else None
                if piece:
                    below.append(piece[0])
                    if piece[1]:
                        ends.add(tuple(np.round(piece[0]["pts"][-1, :2], 1)))
                    for v in open_.values():
                        v[:] = [q for q in v if q[0] is not w]
                    more = True
                    break
    if not below:
        return [], left
    node, links, rows = {}, [], []
    name = lambda p: node.setdefault(tuple(np.round(p[:2], 1)), len(node))
    ids = []
    for w in below:
        p = w["pts"][:, :2]
        n, d = [name(q) for q in p], np.hypot(*np.diff(p, axis=0).T)
        ids.append(n)
        low, high = levels(w["tags"])
        long_ = max(d.sum(), 0.1)
        up, sure = rise(w) if w["tags"]["highway"] == "steps" else (0.0, 0.0)
        for a, b, l in zip(n[:-1], n[1:], d):
            if a == b:
                continue
            links.append((a, b))
            if w["tags"]["highway"] == "steps":
                rows.append(({b: 1.0, a: -1.0}, up * l / long_, sure * np.sqrt(l / long_) + 0.01))
            else:
                # (A floor mapped on one level is level; a ramp climbs as it has to.)
                ramp = high > low or "level" not in w["tags"] or w["tags"].get("incline") not in (None, "0", "0%")
                rows.append(({b: 1.0, a: -1.0}, 0.0, (0.06 if ramp else 0.004) * l + 0.002))
    xy = np.array(list(node))
    # (A floor mapped below and one mapped above that share a point: a lift.)
    lift = {n for w, i in zip(below, ids) if w["tags"]["highway"] != "steps" and "level" in w["tags"] and levels(w["tags"])[1] < 0 for n in i}
    # Where it comes out: the floor there, as it is a step further on, clear of the opening.
    known = {}
    for key, n in node.items():
        out = []
        for w, k in open_.get(key, ()):
            if n in lift and "level" in w["tags"]:
                continue
            for k2 in (k - 1, k + 1):
                if 0 <= k2 < len(w["pts"]):
                    u = w["pts"][k2, :2] - w["pts"][k, :2]
                    long_ = np.hypot(*u)
                    if long_ > 0.05:
                        p = w["pts"][k, :2]
                        far = p + u * min(1.5 / long_, 1)
                        if front is not None and shapely.intersects_xy(front[0], *p):
                            # (However far behind the wall it sets off: along all of it.)
                            line = shapely.LineString(w["pts"][k:, :2] if k2 > k else w["pts"][k::-1, :2])
                            x = shapely.line_locate_point(line, shapely.points(shapely.get_coordinates(front[1].intersection(line))))
                            if len(x):
                                far = shapely.get_coordinates(shapely.line_interpolate_point(line, x.min() + 1.5))[0]
                        out.append(far)
        if not out:
            for w, i in zip(below, ids):
                if w["tags"]["highway"] == "steps" and n in (i[0], i[-1]) and levels(w["tags"])[1] >= 0 and "~" not in w["id"] and w["tags"].get("incline") in ("up", "down"):
                    if n == (i[-1] if w["tags"]["incline"] == "up" else i[0]):
                        out.append(xy[n])
        z = ground(np.array(out)) if out else np.zeros(0)
        z = np.r_[z, [p[2] for w in below if "~cutting" in w["id"] for p in w["pts"] if tuple(np.round(p[:2], 1)) == key]]
        z = z[np.isfinite(z)]
        if len(z):
            known[n] = float(np.median(z))
    a, b = np.array(links).T
    _, part = connected_components(sparse.coo_matrix((np.ones(len(a)), (a, b)), (len(node), len(node))), directed=False)
    told = np.isin(part, part[list(known)]) if known else np.zeros(len(node), bool)
    climbs = np.array([w["tags"]["highway"] == "steps" for w, i in zip(below, ids) for a, b in zip(i[:-1], i[1:]) if a != b], bool)
    rows += [({n: 1.0}, z, 0.1) for n, z in known.items()]
    loose = np.r_[climbs, np.ones(len(known), bool)]
    rows += [({n: 1.0}, 0.0, 1.0) for n in np.flatnonzero(~told)]  # (only so that there is an answer)
    # What it has to pass under.
    need = HEAD + SPARE
    under = []
    for w, i in zip(below, ids):
        line = shapely.LineString(w["pts"][:, :2])
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(w["pts"][:, :2], axis=0).T))]
        for t in tracks:
            for p in shapely.get_parts(line.intersection(t.c.line)):
                if p.geom_type != "Point":
                    continue
                bed = float(t.running(t.c.line.project(p))) - t.bed - t.need["depth"]
                for at in {float(np.clip(line.project(p) + d, 0, s[-1])) for d in (-OFF_TRACK - 1, 0, OFF_TRACK + 1)}:
                    k = min(max(int(np.searchsorted(s, at)) - 1, 0), len(s) - 2)
                    v = (at - s[k]) / max(s[k + 1] - s[k], 1e-9)
                    weights = {i[k]: 1 - v}
                    weights[i[k + 1]] = weights.get(i[k + 1], 0) + v
                    under.append((weights, bed - need, w["id"], t.c.id))
    at_most = []
    for turn in range(20):
        use = rows + [(q, m, 0.01) for q, m, *_ in at_most]
        A = sparse.csr_matrix(([v for q, *_ in use for v in q.values()], ([k for k, (q, *_) in enumerate(use) for _ in q], [n for q, *_ in use for n in q])), (len(use), len(node)))
        want, sigma = np.array([v for _, v, _ in use]), np.array([v for *_, v in use])
        # (A floor in the open may be read wrong, or steps miscounted: the others outvote it.)
        weight = np.ones(len(use))
        for _ in range(8):
            W = sparse.diags(weight / sigma ** 2)
            z = np.atleast_1d(spsolve((A.T @ W @ A + 1e-9 * sparse.eye(len(node))).tocsc(), A.T @ (W @ want)))
            off = (A @ z - want) / sigma
            weight = np.ones(len(use))
            weight[:len(loose)][loose] = 1 / (1 + (off[:len(loose)][loose] / 3) ** 2)
        more = [u for u in under if u not in at_most and sum(v * z[n] for n, v in u[0].items()) > u[1] + 0.01]
        if not more:
            break
        at_most += more
    wrong = {}
    for p in {*part[list(known)].tolist()}:
        off = {n: v - z[n] for n, v in known.items() if part[n] == p}
        odd = [n for n, v in off.items() if abs(v) > MOST]
        if 3 * len(odd) > len(off):
            wrong[p] = f"what is known of it is {max(map(abs, off.values())):.1f} m apart"
        else:
            left += [(f"the ground at {xy[n].tolist()}", f"{off[n]:+.1f} m from where the subway comes out") for n in odd]
    out = []
    for w, i in zip(below, ids):
        why = "nothing says how deep it is" if not told[i[0]] else wrong.get(part[i[0]])
        if why:
            left.append((w["id"], why))
            continue
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(w["pts"][:, :2], axis=0).T))]
        up = abs(z[i[-1]] - z[i[0]])
        if w["tags"]["highway"] == "steps" and "step_count" in w["tags"] and abs(up - abs(rise(w)[0])) > MOST and "incline" in w["tags"]:
            left.append((f"the steps of {w['id']}", f"{w['tags']['step_count']} of them for {up:.1f} m"))
        out.append(Passage(w, s, z[i], {tuple(p) for p in np.round(w["pts"][[0, -1], :2], 1)} <= flights))
    return outlines(out, data, window), left


def outlines(passages, data, window):
    """[Passage or Flats] with a shape each: as mapped, else as wide as said, else as usual."""
    rooms = {"flat": [], "steps": []}
    for w in data.get("rooms", ()):
        t, g = w["tags"], ring(w)
        if g is None or not -2 < levels(t)[0] < 0:
            continue
        if t.get("indoor") in ("corridor", "area") or t.get("stairwell") == "stair_landing":
            rooms["flat"].append(g)
        elif t.get("stairwell") == "flight_of_stairs":
            rooms["steps"].append(g)

    def wide(p):
        try:
            return max(float(p.tags["width"]) / 2, 0.5)
        except (KeyError, ValueError):
            return WIDE["steps" if p.steps else ""]
    stairs, flats = [], []
    for p in passages:
        if not p.line.intersects(window):
            continue
        if p.steps:
            own = [g for g in rooms["steps"] if g.intersection(p.line).length > 0.6 * min(p.line.length, np.sqrt(g.area))]
            p.shape = shapely.union_all([*own, p.line.buffer(NARROW, cap_style="flat")]).intersection(p.line.buffer(4, cap_style="flat")) if own else None
            stairs.append(p)
        else:
            flats.append(p)
    passing = list(flats)
    if flats:
        # (Square to its ends, and on a bit: the next may set off at an angle.)
        bands = [shapely.ops.substring(p.line, 0, p.line.length).buffer(wide(p), cap_style="flat", join_style="mitre").union(shapely.union_all([shapely.Point(q).buffer(LAP) for q in (p.line.coords[0], p.line.coords[-1])])) for p in flats]
        lines = shapely.union_all([p.line for p in flats])
        halls = [g for g in rooms["flat"] if g.intersection(lines).length > min(2, np.sqrt(g.area) / 2)]
        whole = shapely.union_all([*bands, *halls], grid_size=0.01).intersection(window)
        flats = [Flats(flats, whole)]
    for p in stairs:
        if p.shape is None:
            # (Mapped from the middle of the passage: it climbs from the passage's side.)
            across = [q for q in passing if min(q.line.distance(shapely.Point(c)) for c in (p.line.coords[0], p.line.coords[-1])) < 0.05]
            foot = [0.0, p.line.length]
            for q in across:
                inside = p.line.intersection(q.line.buffer(wide(q), cap_style="flat"))
                for part in shapely.get_parts(inside):
                    if part.geom_type == "LineString" and LAP < part.length < p.line.length / 2:
                        a, b = sorted(p.line.project(shapely.Point(c)) for c in (part.coords[0], part.coords[-1]))
                        if a < 0.05:
                            foot[0] = max(foot[0], b)
                        elif b > p.line.length - 0.05:
                            foot[1] = min(foot[1], a)
            p.s = foot[0] + p.s * (foot[1] - foot[0]) / p.line.length
            p.shape = shapely.ops.substring(p.line, *foot).buffer(wide(p), cap_style="flat")
            for f in flats:  # (and the corner between them is floor)
                turn = [shapely.Point(p.line.coords[k]).buffer(wide(p)) for k in (0, -1) if any(q.line.distance(shapely.Point(p.line.coords[k])) < 0.05 for q in across)]
                f.shape = shapely.union_all([f.shape, p.line.buffer(wide(p), cap_style="flat"), *turn]).intersection(window)
    taken = shapely.Polygon()
    for p in stairs:
        # (Side by side, each has at least its own lane.)
        lanes = shapely.union_all([q.line.buffer(NARROW, cap_style="flat") for q in stairs + passing if q is not p and q.line.distance(p.line) < 3])
        p.shape = p.shape.intersection(window).difference(taken).difference(lanes)
        taken = taken.union(p.shape)
    for f in flats:
        f.shape = f.shape.difference(taken)
    made = [p for p in stairs + flats if not p.shape.is_empty and p.shape.area > 0.05]
    # (Outlines drawn apart leave slits; none of them is a wall.)
    whole = shapely.union_all([p.shape for p in made])
    for slit in shapely.get_parts(whole.buffer(SLIT, join_style="mitre").buffer(-SLIT, join_style="mitre").difference(whole)):
        beside = next((p for p in made if p.shape.distance(slit) < 0.02), None)
        if beside and slit.area > 1e-5:
            beside.shape = shapely.union_all([beside.shape, slit.buffer(0.005, join_style="mitre")]).intersection(window)
    return made


def brinks(p, clear):
    """The lines a flight or a ramp is cut along so that no patch of it is half open and half
    under a roof: `clear(xy)`: from its floor to the underside of what is over it."""
    out = []
    for q in [p] if p.steps else p.parts:
        if not q.ramp:
            continue
        s = np.arange(0, q.line.length, 0.1)
        xy = shapely.get_coordinates(shapely.line_interpolate_point(q.line, s))
        ok = clear(xy) - q.at(xy) >= HEAD + SLOPE * p.steps
        for k in np.flatnonzero(np.diff(ok.astype(int))):
            u = xy[k + 1] - xy[k]
            u = np.array([-u[1], u[0]]) / max(np.hypot(*u), 1e-9) * 4
            out.append(shapely.LineString([xy[k] - u, xy[k] + u]))
    return out
