"""Routes, what carries each along the way, and how they pass each other.

Evidence only: the surveyed axes and areas, bare-earth LiDAR and OSM's network. Support is
settled before any height is solved, because it says which observations are about the route
(LiDAR over a covered track is about its roof). Nothing here knows a place.
"""
from dataclasses import dataclass, field

import numpy as np
import shapely
import shapely.ops
from scipy.interpolate import LinearNDInterpolator
from scipy.ndimage import distance_transform_edt, map_coordinates
from shapely import STRtree
from scipy.spatial import QhullError, cKDTree

from .sources import tallest

DRIVEN = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "living_street", "service",
          "motorway_link", "trunk_link", "primary_link", "secondary_link", "tertiary_link"}
WALKED = {"footway", "path", "cycleway", "pedestrian", "steps", "track"}


def layer_at(c, s):
    """The map's layer of corridor `c` at stations `s`: its mapped bridges' (`c.bridges`), else 0."""
    s = np.asarray(s, float)
    out = np.zeros(s.shape)
    for a, b, l in c.bridges:
        out[(s >= a - 0.5) & (s <= b + 0.5)] = l
    return out


def footbridge(tags):
    """Whether a mapped way is walked (or cycled) on a bridge: a footbridge, steps on one, a
    bridge's pavement mapped on its own. It is built as a deck, as a street's bridge is (owner,
    24 December): a corridor of mode "walk" (`routes`). (Not a boardwalk: planks laid on the
    ground, over a bog or a bank, not a deck over anything.)"""
    return tags.get("highway") in WALKED and tags.get("bridge", "no") not in ("no", "boardwalk") and tags.get("area") != "yes"


# What each kind of traffic needs. `half`: half its width with a margin each side; `low`: up
# to here is support; `high`: what must be free over the running line; `room`: what a
# structure is given where there is room (an overhead line's); `bed`: the surface under
# the running line; `depth`: from that surface to the underside of what carries it.
MODES = {
    "rail": dict(half=1.85, low=0.35, high=4.75, room=5.8, bed=0.2, depth=0.9, sheet=9.0, beside=2.5, gauge=0.75,
                 source="UIC GC vehicle outline 3.15 x 4.65 m, 0.275 m to each side, 0.10 m over; assumed 0.9 m from ballast top to soffit"),
    "tram": dict(half=1.5, low=0.2, high=3.8, room=5.6, bed=0.0, depth=1.2, sheet=6.0, beside=1.6, gauge=0.75,
                 source="tram 2.5 x 3.6 m, 0.25 m to each side, 0.20 m over; the wire is not in it"),
    "road": dict(half=1.5, low=0.2, high=4.2, room=4.8, bed=0.0, depth=1.2, sheet=10.0, beside=1.6, gauge=0.9,
                 source="lorry 2.5 x 4.0 m, 0.25 m to each side, 0.20 m over; assumed 1.2 m from paving to soffit"),
    "walk": dict(half=0.45, low=0.25, high=2.2, room=2.5, bed=0.0, depth=0.8, sheet=2.0, beside=1.0, gauge=0.0, source="walker 0.9 x 2.2 m"),
}
LANDING = (2.0, 6.0)  # m past a footbridge's end: where the open ground it comes down onto is read
ASHORE = 3.0           # m past a footbridge's end: the survey's heights there are where it lands
SHEER = 2.2            # m over 2 m: LiDAR this steep there is a wall's smear, not ground (as ground.STEEP)
STEPS = 0.6            # the steepest of a footbridge with steps on it: as stairs are (build.STAIRS)
RAMP = 0.25            # the steepest of a footbridge without (build.GRADE)
HUMP = 1 / 12          # the steepest a footbridge without steps rises from its ends to clear a street (a ramp anyone can walk: 1 in 12)
DECK_RUN = 20.0        # m of a footbridge a surface the survey has over the ground carries: its own deck
THIN = 0.3             # m from a surveyed footbridge deck's surface to its underside, at the least: a slab or a steel deck
LEVEL = 0.3            # m: two footbridges that meet within this of each other's height are one level there
ALONG_DECK = 0.5       # of a footbridge's length along a street's bridge: that bridge's sidewalk
BESIDE = 0.9           # |cos| of the angle between a sidewalk and its street, at least

JOIN = 0.6       # m: axes' ends this close are one point (districts' files are cut 0.2 m apart)
NODE = 0.01      # m: a mapped way's end this near a node of another is on that node (the map shares it)
END = 1.0        # m: a route's station this near another's end, or the other way round, is where they meet
SMEARED = 0.8               # m within a metre: bare earth at a wall, on neither level
STEEPEST = 3                # of them a metre: 15 %
RISE = 0.05                 # m: how finely heights are told apart
CLOSE = 0.3                 # m: evidence this near the way taken is on it
SLIM = 0.6                  # m of structure under a ramp the survey draws no deck for
SLOT = 8                    # m between two decks: too little for LiDAR to be level in
THROUGH = 12.0   # degrees: the most a route turns where two axes meet
APART = 2.5      # m: heights further apart than this are different levels
SAME = 1.2       # m: and closer than this one level; between the two it can't be said
VERTEX = 10.0    # m from a surveyed vertex that a line's height is known: a 20 m chord sags 0.1 m on a 4 % change of grade
OFF = 5.0        # m: a mapped track this near a surveyed axis of its mode is on it
ASTRAY = 11.0    # m: running track up to this far from a parallel axis may be that axis, moved or surveyed before it moved
SHORT = 5.0      # m: less of a track than this off its axis is where the map and the axis part ways
PARALLEL = 5.0   # degrees: the most a witness axis may turn from the track it tells of
UNDER = "a stretch under a roof no height of its own tells"
TURN = 1 / 500     # of a track's gradient, per m: the sharpest vertical curve a tram is laid on
PAIRED = 4.5       # m: two tracks no further apart than this lie on one bed (3 to 4 m, axis to axis)
STEEP = 0.09       # no track climbs steeper than this between two of its heights
TELLS = 0.3        # m: a track's height is told where nothing it could do puts it further off than this
SERVICE_BORE = "service track in a tunnel, left undrawn like a covered yard"
SEALED = "a tunnel with no portal in the window, which nothing here gives a height (a long-structure job)"
SERVICE_HALL = "service track in a depot hall or a covered yard"
ROOFED = 2.0     # m: a street's axis this near its own covered or tunnel way is under it (it is drawn on its way); and of a street on a roof (`on_roof`), as far as its LiDAR is the roof's own surface
PORTAL = 10      # m along an axis: as near as it is to its own cover, it is at a portal
EDGES = ("transport edge", "wall", "building edge")  # the survey's lines that are a surface's edge (faces.LINES)
STEP = 0.7       # m: two heights surveyed at one place this far apart are two surfaces' (faces.STEP)
LEVEL_ = 0.35    # m: heights that differ by less are one (ground.MEET)
CLIMB = 0.6      # the steepest one stands on: as stairs are (fill.STAIRS)
UNDER_DECK = ("road", "tram", "rail", "pavement", "cycleway")  # the survey's surfaces for traffic: on the ground under an upper one, that is a deck
FOOTPRINT = ROOFED + MODES["road"]["half"]  # m: as far from a covered street's way its roof is over what is beside it


class Unresolved(Exception):
    """The evidence doesn't say how things are arranged. Never guessed at."""


@dataclass
class Corridor:
    id: str
    mode: str
    line: shapely.LineString
    sources: list
    tags: dict = field(default_factory=dict)
    seen: list = field(default_factory=list)      # observations [(station, left, height, sigma, source)]
    rough: np.ndarray = None                      # the height before the fit, per metre
    bare: np.ndarray = None                       # where `rough` is LiDAR's own reading, per metre (`Cover.rough`)
    support: np.ndarray = None                    # "ground", "covered" or "deck", per metre
    unknown: str = ""                             # why it can't be solved, if it can't
    gaps: list = field(default_factory=list)      # stretches only their ends tell of [(from, to, "deck" or "covered")]
    bared: list = field(default_factory=list)     # of the covered ones, what nothing is shown to be over: no roof is drawn there [(from, to)]
    signs: list = field(default_factory=list)     # posted heights [(from, to, m)]
    traced: np.ndarray = None                     # where `rough` is from trace.py, per metre
    blank: np.ndarray = None                      # where LiDAR can't see it: under a deck
    on: np.ndarray = None                         # ... and evidence lies on it
    held: np.ndarray = None                       # ... and its known heights on both sides tell it (`reaches`)
    cuts: tuple = ()                              # its ends that were one street with the next part
    part: str = ""                                # "ground" or "structure", once cut in two
    bridges: list = field(default_factory=list)   # mapped bridges [(from, to, layer)]
    status: str = ""                              # "fallback" or "unsurveyed", if not solved as surveyed
    why: str = ""                                 # ... and why
    aside: str = ""                               # why it is out of the window's scope, said before it is solved (`routes`)
    grade: float = None                           # the steepest it may be, where not its mode's (`build.GRADE`)
    depth: float = None                           # from its surface to its underside, where not its mode's (`decked_walks`)
    fell: list = field(default_factory=list)      # the stretches a fallback fell back on [(from, to, the place (x, y) or None)] (`fall`); none: from end to end

    @property
    def need(self):
        # (A ramp one lane wide is a slab half as thick as a road bridge.)
        slim = any(kind == "deck" for *_, kind in self.gaps)
        if self.depth is not None:
            return {**MODES[self.mode], "depth": self.depth}
        return {**MODES[self.mode], "depth": SLIM} if slim else MODES[self.mode]

    def free(self, s):
        """What must be free over it at a station: what is posted, where that is less."""
        return min([self.need["high"], *(m for a, b, m in self.signs if a - 1 <= s <= b + 1)])

    @property
    def s(self):
        return np.linspace(0, self.line.length, int(np.ceil(self.line.length)) + 1)

    def at(self, s):
        return shapely.get_coordinates(shapely.line_interpolate_point(self.line, s))

    def locate(self, xy):
        """(station, how far left, distance) of points."""
        p = shapely.points(xy)
        s = shapely.line_locate_point(self.line, p)
        # (The three readings along the line in one call, and its length once: the same values.)
        length, n = self.line.length, len(s)
        q = self.at(np.concatenate([np.maximum(s - 0.25, 0), np.minimum(s + 0.25, length), s]))
        a, b, here = q[:n], q[n:2 * n], q[2 * n:]
        u = b - a
        u /= np.maximum(np.hypot(*u.T), 1e-9)[:, None]
        d = np.asarray(xy) - here
        far = shapely.distance(self.line, p)
        for end, way in ((0.0, -1), (length, 1)):
            if end in self.cuts:
                # Past the mouth of a tunnel the street is down in it, not on the ground here.
                far = far + 3 * np.where(np.abs(s - end) < 1e-6, np.maximum(way * (u * d).sum(1), 0), 0)
        return s, u[:, 0] * d[:, 1] - u[:, 1] * d[:, 0], far


def span(c, a, b):
    """The stations of a corridor from `a` to `b` m along it, as a mask. One rule for every
    stretch, so that where its support is set and where it is traced are the same stations."""
    return (c.s >= a - 1e-6) & (c.s <= b + 1e-6)


def fall(c, why, on=None):
    """A corridor solved with a constraint it can't meet left out: drawn, and told as a fault, of the
    stretches `on` that can't meet it ([(from, to)] or [(from, to, the place (x, y) it is told of)], m
    along it), or from end to end where the constraint is the whole route's (None). A chain of axes, and
    streets joined into one surface, go on for kilometres past the one place that fell back.
    (Service track too: "unsurveyed" is no fault only while it keeps its grade and its room.)"""
    if not on or c.status == "fallback" and not c.fell:
        c.fell = []
    else:
        c.fell = c.fell + [(min(max(float(a), 0.0), c.line.length), min(max(float(b), 0.0), c.line.length), at[0] if at else None) for a, b, *at in on]
    c.status = "fallback"
    c.why = why if not c.why else c.why if why in c.why else f"{c.why}; {why}"


def stretches(c):
    """What a fallback fell back on, those that run into each other as one: [(from, to, [their places])]."""
    out = []
    for a, b, at in sorted(c.fell, key=lambda f: f[:2]) or [(0.0, c.line.length, None)]:
        if out and a <= out[-1][1] + 1e-6:
            out[-1] = (out[-1][0], max(b, out[-1][1]), out[-1][2])
        else:
            out.append((a, b, []))
        out[-1][2].extend([at] if at is not None else [])
    return out


def reaches(length):
    """Whether a track's height is told all along a stretch `length` m long by its heights at both
    ends and beyond them: of all the ways from one end to the other, as high and as steep at
    each as the track is, that turn no sharper than TURN, none lies further than
    TURN * length ** 2 / 16
    from the one that bends least (full turn one way for a quarter of it, the other way for half)."""
    return TURN * length ** 2 / 16 <= TELLS


def lone(c, own):
    """The stations of a surveyed track no heights of its own (`own`: its vertices with heights, as
    `Corridor.seen` has them) tell: further than VERTEX from every one, and not between two that
    are near enough to tell what is between them (`reaches`)."""
    at = np.unique([o[0] for o in own])
    if not len(at):
        return np.ones(len(c.s), bool)
    out = np.abs(c.s[:, None] - at[None]).min(1) > VERTEX
    for a, b in zip(at[:-1], at[1:]):
        if reaches(b - a):
            out &= ~((c.s >= a) & (c.s <= b))
    return out


def beside(c, others, own):
    """The stations of a surveyed track where another beside it (`others`, of its mode, within
    PAIRED, on the same kind of structure and at its height) is told by heights of its own
    (`own`: {id(corridor): its vertices with heights}): two tracks on one bed are as high there."""
    out, xy = np.zeros(len(c.s), bool), c.at(c.s)
    for o in others:
        if o is c or o.mode != c.mode or not own.get(id(o)) or o.line.distance(c.line) > PAIRED:
            continue
        s, _, d = o.locate(xy)
        k = np.clip(np.round(s / o.line.length * (len(o.s) - 1)).astype(int), 0, len(o.s) - 1)
        out |= (d <= PAIRED) & (o.support[k] == c.support) & (np.abs(o.rough[k] - c.rough) < SAME) & ~lone(o, own[id(o)])[k]
    return out


def runs(c, mask):
    """The stretches of a corridor whose stations are in a mask, half a station out each way: [(from, to)]."""
    at, half = np.flatnonzero(np.diff(np.r_[False, mask, False].astype(int))), c.line.length / max(len(c.s) - 1, 1) / 2
    return [(c.s[a] - half, c.s[b - 1] + half) for a, b in zip(at[::2], at[1::2])]


def carry(c, p, a):
    """Tells `p`, the piece of corridor `c` from `a` m along it, a fallback only if `c` fell back on it."""
    if c.status == "fallback" and c.fell:
        end = a + p.line.length
        p.fell = [(max(u - a, 0.0), min(v, end) - a, at) for u, v, at in c.fell if v > a + 1e-6 and u < end - 1e-6]
        if not p.fell:
            p.status, p.why = "", ""
    return p


class Lidar:
    def __init__(self, d, hide=None, only=None):
        """`hide`: where LiDAR is never read (under cover): its cells take the nearest cell's
        outside it, so neither a height nor a spread read beside it reaches in, nor whether LiDAR
        has anything there (`z`), nor what stands in for its holes. `only`: the same of all but
        this (a street's own roof, `Cover.read`). (`raw`: as given.)"""
        self.x0, self.y0, self.raw = d["x0"], d["y0"], d["z"]
        z = self.raw
        yy, xx = np.mgrid[0:z.shape[0], 0:z.shape[1]]
        cells, under = ((xx + self.x0).ravel().astype(float), (yy + self.y0).ravel().astype(float)), np.zeros(z.size, bool)
        if hide is not None and not hide.is_empty:
            under |= shapely.intersects_xy(hide, *cells)
        if only is not None:
            under |= ~shapely.intersects_xy(only, *cells)
        under = under.reshape(z.shape)
        seen = z[~under & np.isfinite(z)]
        if under.all():
            z = np.full(z.shape, np.nan)
        elif under.any():
            k = distance_transform_edt(under, return_distances=False, return_indices=True)
            z = z[k[0], k[1]]
        self.z = z
        z = np.where(np.isfinite(z), z, np.median(seen) if len(seen) else 0.0)
        pad = np.pad(z, 1, mode="edge")
        around = np.stack([pad[1 + i:pad.shape[0] - 1 + i, 1 + j:pad.shape[1] - 1 + j] for i in (-1, 0, 1) for j in (-1, 0, 1)])
        self.filled, self.range = z, around.max(0) - around.min(0)

    def at(self, xy, of=None):
        xy = np.asarray(xy, float)
        return map_coordinates(self.filled if of is None else of, [xy[:, 1] - self.y0, xy[:, 0] - self.x0], order=1, mode="nearest")


def chains(parts):
    """Axes put end to end into through routes: [(coordinates, [part ids])], and where the
    others branch off them [(route, end, route)]. `parts`: [(id, coordinates)]."""
    if not parts:
        return []
    ends = [(k, e, np.asarray(c)[0 if e == 0 else -1, :2]) for k, (_, c) in enumerate(parts) for e in (0, 1)]
    xy = np.array([p for *_, p in ends])
    near = STRtree(shapely.points(xy)).query(shapely.points(xy), predicate="dwithin", distance=JOIN).T

    def away(k, e):
        """The direction out of a part at its end, over its last 5 m."""
        line = shapely.LineString(np.asarray(parts[k][1])[:, :2])
        a, b = (0, min(5, line.length)) if e == 0 else (line.length, max(line.length - 5, 0))
        a, b = shapely.get_coordinates(line.interpolate(a))[0], shapely.get_coordinates(line.interpolate(b))[0]
        return (a - b) / max(np.hypot(*(a - b)), 1e-9)

    pairs = []
    for i, j in near:
        if i < j and ends[i][0] != ends[j][0]:
            turn = np.degrees(np.arccos(np.clip(-(away(*ends[i][:2]) @ away(*ends[j][:2])), -1, 1)))
            if turn < THROUGH:
                pairs.append((turn, i, j))
    mate = {}
    for _, i, j in sorted(pairs):
        if i not in mate and j not in mate:
            mate[i], mate[j] = j, i
    out, done = [], set()
    # From each free end (then whatever is left: a ring).
    for start in sorted(range(len(ends)), key=lambda i: i in mate):
        if ends[start][0] in done:
            continue
        coords, ids, i = [], [], start
        while ends[i][0] not in done:
            k, e, _ = ends[i]
            done.add(k)
            c = np.asarray(parts[k][1])
            c = c if e == 0 else c[::-1]
            if coords and np.hypot(*(c[0, :2] - coords[-1][:2])) < JOIN:
                coords[-1] = np.where(np.isfinite(coords[-1]), coords[-1], c[0])
                c = c[1:]
            coords += list(c)
            ids.append(parts[k][0])
            i = mate.get(i ^ 1)
            if i is None:
                break
        out.append((np.array(coords), ids))
    return out


def layer(tags):
    try:
        return int(float(tags.get("layer", 0)))
    except ValueError:
        return 0


def routes(data):
    """Every corridor of a window, and a ledger saying what became of each mapped way."""
    found, ledger = [], {}
    tall = data["tall"] if "tall" in data else tallest(data["ways"])
    # (The survey's tracks do not say where they are in a tunnel; the map does.)
    bores = [w["pts"] for w in data["ways"] if w["tags"].get("railway") == "tram" and w["tags"].get("tunnel") == "yes" and len(w["pts"]) > 1]
    for mode in ("rail", "tram"):
        parts = [(r["id"], r["pts"]) for r in data["rails"] if r["mode"] == mode]
        for pts, ids in chains(parts) if parts else ():
            line = shapely.LineString(pts[:, :2])
            c = Corridor("+".join(ids), mode, line, ids)
            s = np.r_[0, np.cumsum(np.hypot(*np.diff(pts[:, :2], axis=0).T))]
            c.seen = [(float(a), 0.0, float(z), 0.05, ids[0]) for a, z in zip(s, pts[:, 2]) if np.isfinite(z)]
            for w in bores if mode == "tram" else ():
                q, _, d = c.locate(shapely.get_coordinates(shapely.line_interpolate_point(shapely.LineString(w), np.linspace(0, 1, 20), normalized=True)))
                if np.median(d) < 2 and np.ptp(q[d < 2]) > 3:
                    c.gaps.append((float(q[d < 2].min()), float(q[d < 2].max()), "covered"))
            found.append(c)
    driven = [w for w in data["ways"] if (w["tags"].get("highway") or w["tags"].get("railway")) in DRIVEN and w["tags"].get("area") != "yes" and len(w["pts"]) > 1]
    # What is out of the window's scope is said first, then what is solved. (The other way
    # round, a street in a tunnel was never out of scope: it was solved, and with nothing in
    # the window to give it a height it came out blind.)
    shut = sealed(driven)
    for w in data["ways"]:
        t = w["tags"]
        kind = t.get("highway") or t.get("railway")
        if w["id"] in shut:
            ledger[w["id"]] = f"out of scope here: {SEALED}"
        elif kind in DRIVEN and t.get("area") != "yes" and len(w["pts"]) > 1:
            ledger[w["id"]] = "solved"
        elif footbridge(t) and len(w["pts"]) > 1:
            ledger[w["id"]] = "solved"
        elif kind in WALKED:
            ledger[w["id"]] = "lies on the land; no profile of its own"
        elif t.get("railway") in ("rail", "tram"):
            ledger[w["id"]] = "a track: see unsurveyed"
        elif t.get("tunnel") == "yes" and layer(t) <= -2:
            ledger[w["id"]] = f"out of scope: a tunnel at layer {layer(t)}"
        else:
            ledger[w["id"]] = f"no traffic of its own here ({kind})"
    by = {w["id"]: w for w in driven}
    decks, low = decked(data), lows(data)
    for i in low:
        # (What the map's layer is taken to mean, told: what is neither is a doubt of the records'.)
        m = {k: sum(b - a for a, b in low[i][k]) for k in ("over", "deck", "open", "unsaid")}
        gone, bare = (sum(b - a for a, b in low[i][k]) for k in ("covered", "bared"))
        ledger[i] += ", mapped below ground: " + ", ".join(f"{metric(m[k])} m {said}" for k, said in (
            ("over", "under what the records have over it"), ("deck", "under a surveyed deck"), ("open", "in the open"),
            ("unsaid", "with nothing to say which")) if m[k] > 0.05) + (
            f"; {metric(gone)} m of it solved as covered" + (f", {metric(bare)} m of that with no roof drawn" if bare > 0.05 else "") if gone else "")
    for pts, ids in chains([(w["id"], w["pts"]) for w in driven]):
        c = Corridor("+".join(ids), "road", shapely.LineString(pts), ids, by[ids[0]]["tags"])
        # The same street runs on through a bridge: only what carries it changes. (Any mapped
        # deck is one, along its whole mapped length: `decked`.)
        for i in ids:
            if i in decks:
                s = c.locate(by[i]["pts"])[0]
                c.bridges.append((float(s.min()), float(s.max()), layer(by[i]["tags"])))
            s = c.locate(by[i]["pts"])[0]
            if by[i]["tags"].get("tunnel") == "yes":
                c.gaps.append((float(s.min()), float(s.max()), "covered"))
            for k in ("covered", "bared") if i in low else ():
                for a, b in low[i][k]:
                    q = c.locate(shapely.get_coordinates(shapely.line_interpolate_point(shapely.LineString(by[i]["pts"][:, :2]), [a, b])))[0]
                    if k == "covered":
                        c.gaps.append((float(q.min()), float(q.max()), k))
                    else:
                        c.bared.append((float(q.min()), float(q.max())))
            if i in tall:
                c.signs.append((float(s.min()), float(s.max()), tall[i]))
        if shut.intersection(ids):
            c.aside = SEALED  # (not drawn, and told with its metres: `observe`)
        found.append(c)
    # Footbridges: decks, along their whole mapped length (owner, 24 December), as a street's
    # bridge is; their heights from the survey's edges on the deck and from where they meet the
    # ground or a street at their ends (`observe`, `landings`), never LiDAR.
    feet = {w["id"]: w for w in data["ways"] if footbridge(w["tags"]) and len(w["pts"]) > 1}
    # (The streets' bridges, and the tramways': these from the map's tram bridges, as the survey's
    # tracks have their bridges only once classified.)
    streets = [c for c in found if c.mode == "road" and c.bridges]
    for w in data["ways"]:
        if w["tags"].get("railway") == "tram" and w["tags"].get("bridge", "no") != "no" and len(w["pts"]) > 1:
            t = Corridor(w["id"], "tram", shapely.LineString(w["pts"][:, :2]), [w["id"]], w["tags"])
            t.bridges = [(0.0, float(t.line.length), layer(w["tags"]))]
            streets.append(t)
    for pts, ids in chains([(k, w["pts"][:, :2]) for k, w in feet.items()]):
        c = Corridor("+".join(ids), "walk", shapely.LineString(pts), ids, feet[ids[0]]["tags"])
        if c.line.length < JOIN:
            continue
        c.bridges = [(0.0, float(c.line.length), max(layer(feet[i]["tags"]) for i in ids))]
        if sidewalk(c, streets):
            # (A street bridge's sidewalk, or a crossing on its deck, mapped as a way of its own:
            # on that street's deck, as it was, not a footbridge.)
            for i in ids:
                ledger[i] = "lies on the land; no profile of its own"
            continue
        if any(feet[i]["tags"].get("highway") == "steps" for i in ids):
            c.grade = STEPS
        found.append(c)
    return found, ledger


def sidewalk(walk, streets):
    """Whether a footbridge runs along a street's or a tramway's bridge (`streets`), at its layer,
    for most of its length (ALONG_DECK), or crosses it there at its layer (a crossing on its
    deck, from one sidewalk to the other): on that bridge's deck, not a footbridge. Along:
    within the street's sheet of its axis, in its direction (BESIDE)."""
    st = np.arange(0.5, walk.line.length, 1.0)
    if not len(st):
        return False
    for c in streets:
        if walk.line.crosses(c.line):
            at = shapely.get_coordinates(walk.line.intersection(c.line))
            if len(at) and (layer_at(walk, walk.locate(at)[0]) == layer_at(c, c.locate(at)[0])).any():
                return True
    xy = walk.at(st)
    t = walk.at(np.minimum(st + 0.5, walk.line.length)) - walk.at(np.maximum(st - 0.5, 0.0))
    t /= np.maximum(np.hypot(*t.T), 1e-9)[:, None]
    along = np.zeros(len(st), bool)
    for c in streets:
        if c.line.distance(walk.line) > c.need["sheet"]:
            continue
        sc, _, d = c.locate(xy)
        u = c.at(np.minimum(sc + 0.5, c.line.length)) - c.at(np.maximum(sc - 0.5, 0.0))
        u /= np.maximum(np.hypot(*u.T), 1e-9)[:, None]
        along |= (d < c.need["sheet"]) & (np.abs((t * u).sum(1)) > BESIDE) & (layer_at(walk, st) == layer_at(c, sc))
    return along.mean() >= ALONG_DECK


def sealed(ways):
    """The ids of the driven ways in a tunnel that no way in the open reaches in the window:
    the tunnel has no portal here, so nothing here gives it a height (LiDAR is never read in a
    bore, and the survey has no floor there). Ways meet where their ends are one point (JOIN),
    as `chains` joins them, or where one ends on a node of the other (NODE: the map's shared
    node, at a T); a way that passes over or under another meets it nowhere, nor does a way
    cut off at the window's edge, which ends where the window does. A ramp with its portal in
    the window that meets a tunnel puts that tunnel in scope. By the map's network alone:
    neither the layer (one bore can be at -1 and at -2) nor LiDAR."""
    if not ways:
        return set()
    ends = shapely.points(np.array([w["pts"][e, :2] for w in ways for e in (0, -1)], float))
    who = np.repeat(np.arange(len(ways)), 2)
    nodes = shapely.points(np.vstack([w["pts"][:, :2] for w in ways]).astype(float))
    whose = np.repeat(np.arange(len(ways)), [len(w["pts"]) for w in ways])
    parent = list(range(len(ways)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for a, b in STRtree(ends).query(ends, predicate="dwithin", distance=JOIN).T:
        parent[root(who[a])] = root(who[b])
    for a, b in STRtree(nodes).query(ends, predicate="dwithin", distance=NODE).T:
        parent[root(who[a])] = root(whose[b])
    portal = {root(k) for k, w in enumerate(ways) if w["tags"].get("tunnel") != "yes"}
    return {w["id"] for k, w in enumerate(ways) if root(k) not in portal}


def misread(data, lidar, far=1.0, reach=14.0, least=4):
    """Track heights the survey has wrong: out by more than `far` from the bare earth and from
    the tracks beside them, which agree with each other, where no tunnel is mapped. In `data`
    they get the height beside them; returned: [{track, at, height, beside}]."""
    rails = [r for r in data["rails"] if r["mode"] == "rail"]
    if not rails:
        return []
    p = np.vstack([r["pts"] for r in rails])
    who = np.repeat(np.arange(len(rails)), [len(r["pts"]) for r in rails])
    known = np.isfinite(p[:, 2])
    # (Nor under cover of any class, of any way; nor in a survey building, nor on or under
    # anything the survey has over the ground: LiDAR has the roof or what is under the deck
    # there, and is no witness of the track.)
    # (Nor on or under a mapped deck, nor in a covered area: `decked`, `shape`.)
    bore = [shape(w) or shapely.LineString(w["pts"][:, :2]) for w in data["ways"] if len(w["pts"]) > 1 and (roofed(w["tags"]) or below(w["tags"]))]
    houses = shapely.union_all([polygon(a) for a in data["areas"] if a["kind"] == "building"])
    seen = known & ~shapely.intersects_xy(houses, *p[:, :2].T) & ~shapely.intersects_xy(aloft(data), *p[:, :2].T) & ~shapely.intersects_xy(under_decks(data), *p[:, :2].T)
    odd = seen & (np.abs(p[:, 2] - lidar.at(p[:, :2])) > far) & (shapely.distance(shapely.union_all(bore), shapely.points(p[:, :2])) > 4 if bore else True)
    out = []
    for k in np.flatnonzero(odd):
        near = known & (who != who[k]) & (np.hypot(*(p[:, :2] - p[k, :2]).T) < reach)
        if near.sum() < least:
            continue
        z = np.median(p[near, 2])
        if abs(p[k, 2] - z) > far and abs(z - lidar.at(p[k:k + 1, :2])[0]) < far:
            out.append((k, {"track": rails[who[k]]["id"], "at": np.round(p[k, :2], 2).tolist(), "height": round(float(p[k, 2]), 2), "beside": round(float(z), 2)}))
    if out:
        p[[k for k, _ in out], 2] = [o["beside"] for _, o in out]
        data["rails"] = [r for r in data["rails"] if r["mode"] != "rail"] + [{**r, "pts": q} for r, q in zip(rails, np.split(p, np.cumsum([len(r["pts"]) for r in rails])[:-1]))]
    return [o for _, o in out]


class Areas:
    """The survey's surfaces by kind and level."""

    def __init__(self, data):
        self.by = {}
        for a in data["areas"]:
            g = shapely.make_valid(shapely.Polygon(a["rings"][0], a["rings"][1:]))
            self.by.setdefault((a["kind"], a["level"]), []).append(g)
        # What carries streets over others, however many storeys the survey counts there.
        # (Drawn as decks: "deck" and "carriageway". What carries anything over the ground,
        # whatever the survey calls it, is "aloft" (but track's own, "rail"): LiDAR has what is
        # under it, never it, and a route on it is on a deck.)
        upper = tuple({k for k, _ in self.by} - {"building", "rail"})
        for name, kinds in (("deck", ("bridge", "road")), ("carriageway", ("road",)), ("aloft", upper)):
            parts = [g for (kind, level), gs in self.by.items() if kind in kinds and level > 0 for g in gs]
            if parts:
                # (Joined first and put on the grid once: `union_all(grid_size=)` rounds after
                # each of its many small unions, whose order what lies far off decides, and the
                # outline here then moved by up to 0.1 m with how far the records went.)
                # (And off the grid's own rounding again: it would go on into every later union.)
                self.by[name, 1] = [g for g in shapely.get_parts(shapely.set_precision(shapely.set_precision(shapely.union_all(parts), 0.01), 0)) if g.geom_type == "Polygon"]

    def of(self, kind, level):
        return self.by.get((kind, level), [])

    def union(self, kind, level):
        return shapely.union_all(self.of(kind, level)) if self.of(kind, level) else shapely.Polygon()


def _sides(g):
    """Each straight side of a polygonal geometry, as a line. (Not one under a tenth of a
    millimetre: a joint of two outlines, whose direction is only rounding.)"""
    c = [shapely.get_coordinates(r) for r in shapely.get_rings(shapely.get_parts(g))]
    s = np.concatenate([np.stack([p[:-1], p[1:]], 1) for p in c]) if c else np.empty((0, 2, 2))
    return shapely.linestrings(s[np.hypot(*(s[:, 1] - s[:, 0]).T) > 1e-4])


def grown(g, d):
    """`g.buffer(d)`, each side of it on its own. GEOS first drops vertices of a ring that are out
    by less than d / 100, one after another from wherever the ring begins; where the records
    end decides where a joined outline begins, and so moved it by up to a centimetre."""
    return shapely.union_all([g, *shapely.buffer(_sides(g), d, quad_segs=16)])


def shrunk(g, d):
    """`g.buffer(-d)`, as `grown`."""
    return g.difference(shapely.union_all(shapely.buffer(_sides(g), d, quad_segs=16)))


def carried(areas):
    """What the survey has over the ground (but a building), and 1.5 m round it: decks."""
    return grown(shapely.union_all([areas.union("aloft", 1), *(g for (kind, level), gs in areas.by.items() if kind == "rail" and level > 0 for g in gs)]), 1.5)


def polygon(a):
    return shapely.make_valid(shapely.Polygon(a["rings"][0], a["rings"][1:]))


def aloft(data):
    """What the survey has over the ground, as one prepared geometry: every surface of it at a
    level over 0 that is not a building (a deck, a bridge, a raised tram, pavement, cycleway or
    green, track's own). LiDAR has what is under it there, never it: it is not read there, nor
    used to tell anything by (owner, 23 December). Of the records as read: `grounded` keeps it
    as it was (`data["aloft"]`), though it puts roofs on the ground's level."""
    if "aloft" in data:
        return data["aloft"]
    g = shapely.union_all([polygon(a) for a in data["areas"] if a["level"] > 0 and a["kind"] != "building"])
    shapely.prepare(g)
    return g


def roofed(tags):
    """Whether a mapped way of any kind is under cover of any class: a tunnel of any value
    (building_passage too), covered, indoor, or located indoors or underground."""
    return any(tags.get(k, "no") != "no" for k in ("tunnel", "covered", "indoor")) or tags.get("location") in ("indoor", "underground")


def sunk(tags):
    """Whether a way under cover is below the ground (a tunnel but a building passage, located
    underground, or mapped below ground): its roof is the ground over it, which LiDAR has."""
    return tags.get("tunnel", "no") not in ("no", "building_passage") or tags.get("location") == "underground" or below(tags)


def overhead(tags):
    """Whether a mapped way of any kind is under a roof at the ground's level or above it:
    covered, indoor, a building passage or located indoors, and not below the ground."""
    return roofed(tags) and not sunk(tags)


def course(w):
    """A mapped way's points, all of them, also where the window cuts it (`build.restrict`)."""
    return w.get("whole", w["pts"])[:, :2]


def shape(w):
    """A mapped way as an area (its polygon) where it is one: a closed way tagged an area, or a
    platform's outline; otherwise None (a line, closed or not). (Of its whole `course`: an area
    the window cuts is still one.)"""
    p, t = course(w), w["tags"]
    if len(p) > 3 and np.hypot(*(p[0] - p[-1])) < 0.05 and (t.get("area") == "yes" or t.get("railway") == "platform" or t.get("public_transport") == "platform"):
        g = shapely.make_valid(shapely.Polygon(p))
        return g if g.area > 0 else None
    return None


def floored(data, near=ROOFED):
    """Where a mapped way of any kind runs under a roof at the ground's level (`overhead`),
    `near` to each side of it, and the whole of a covered area (its polygon and `near` round
    it: owner, 23 December, E2). LiDAR has the roof there: no floor in the open, no land, no
    platform, no cutting is read there."""
    parts = [(shape(w) or shapely.LineString(course(w))).buffer(near) for w in data["ways"] if len(w["pts"]) > 1 and overhead(w["tags"])]
    g = shapely.union_all(parts) if parts else shapely.Polygon()
    shapely.prepare(g)
    return g


LANE_WIDTH = 3.5  # m a mapped lane is wide, where the map gives no width
DECK_HALF = {"rail": 2.5, "tram": 2.5, "road": LANE_WIDTH, "walk": 1.5}  # m: half a deck's width, by what is on it, where the map gives none


def deck_half(tags):
    """Half the width of a mapped way's deck: its `width`, its lanes, or by its kind."""
    for k, f in (("width", 0.5), ("lanes", LANE_WIDTH / 2)):
        try:
            v = float(str(tags.get(k, "")).split(";")[0].replace(",", ".").replace("m", "").strip()) * f
            if v > 0.5:
                return max(v, 1.0)
        except ValueError:
            pass
    kind = tags.get("railway") if tags.get("railway") in ("rail", "tram") else "road" if tags.get("highway") in DRIVEN else "walk"
    return DECK_HALF[kind]


def decked(data):
    """The mapped ways that are decks, whole, whatever the survey has of them: {way: its
    footprint}. (Owner, 23 December.)
    - E1: a way mapped as a bridge, along its whole mapped length, as wide as it is
      (`deck_half`), even where the survey has no surface for it.
    - E3: a way at layer 1 or more, not under cover itself, over a mapped way under a roof at
      the ground's level (`overhead`) at a lower layer: a deck, even with no survey building or
      surface there.
    LiDAR is never read on one or under it, as a height or to tell anything by."""
    if "decked" in data:
        return data["decked"]
    ways = [w for w in data["ways"] if len(w["pts"]) > 1 and (w["tags"].get("highway") or w["tags"].get("railway"))]
    # (Of each way's whole `course`: a piece of one the window cuts is a deck if the way is.)
    roofs = [((shape(w) or shapely.LineString(course(w)).buffer(ROOFED)), layer(w["tags"])) for w in ways if overhead(w["tags"])]
    tree = STRtree([g for g, _ in roofs]) if roofs else None
    out = {}
    for w in ways:
        t = w["tags"]
        g = shape(w) or shapely.LineString(course(w)).buffer(deck_half(t), cap_style="flat")
        if t.get("bridge", "no") != "no":
            out[w["id"]] = g
        elif tree is not None and layer(t) >= 1 and not roofed(t) and not below(t):
            if any(roofs[k][1] < layer(t) for k in tree.query(g, predicate="intersects")):
                out[w["id"]] = g
    return out


def under_decks(data):
    """`decked`'s footprints as one prepared geometry."""
    g = shapely.union_all(list(decked(data).values())) if decked(data) else shapely.Polygon()
    shapely.prepare(g)
    return g


def unread(data):
    """Where no LiDAR is read, by anything (`Lidar(hide=)`: its cells there take the nearest
    cell's outside, so neither a bilinear height beside it nor the spread reaches in): the
    survey's buildings and every surface it has over the ground (`aloft`), at their exact
    outlines; every mapped deck (`decked`); and the ground-level cover (`floored`: covered
    ways of any kind and covered areas). Also where a street is on a roof (O2, `tops`): what
    LiDAR has there is that street's own, read by its corridor alone (`Cover.read`). To anything
    else, the land beside the building, what is in it or under it, a street at another height, it
    is a roof as any. Of the records as read. (Owner, 23 December.)"""
    houses = shapely.union_all([polygon(a) for a in data["areas"] if a["kind"] == "building"])
    g = shapely.union_all([houses, aloft(data), under_decks(data), floored(data)])
    shapely.prepare(g)
    return g


def covered(data):
    """The mapped decks and the ground-level cover: where not even a street on a roof reads LiDAR."""
    g = shapely.union_all([under_decks(data), floored(data)])
    shapely.prepare(g)
    return g


def tops(data):
    """Where a street on a roof reads its own LiDAR (O2): {way: within ROOFED of it over a survey
    building}, of each street `on_roof` that is no deck (`decked`), of its whole `course`. (No
    piece without the middle of a LiDAR cell to read: one in it and not under `covered`.)"""
    decks = decked(data)
    ways = [w for w in data["ways"] if len(w["pts"]) > 1 and w["tags"].get("highway") in DRIVEN and w["tags"].get("area") != "yes" and on_roof(w["tags"]) and w["id"] not in decks]
    if not ways:
        return {}
    houses, shut = shapely.union_all([polygon(a) for a in data["areas"] if a["kind"] == "building"]), covered(data)
    x0, y0 = data["lidar"]["x0"], data["lidar"]["y0"]

    def read(g):
        a, b, c, d = g.bounds
        x, y = np.meshgrid(np.arange(np.floor(a - x0), np.ceil(c - x0) + 1) + x0, np.arange(np.floor(b - y0), np.ceil(d - y0) + 1) + y0)
        x, y = x.ravel(), y.ravel()
        return (shapely.intersects_xy(g, x, y) & ~shapely.intersects_xy(shut, x, y)).any()
    out = {}
    for w in ways:
        parts = shapely.get_parts(shapely.LineString(course(w)).buffer(ROOFED, cap_style="flat").intersection(houses))
        parts = [g for g in parts if g.geom_type == "Polygon" and not g.is_empty and read(g)]
        if parts:
            out[w["id"]] = shapely.union_all(parts)
    return out


def place(p):
    """A surveyed point, as the survey files it: on one level or on two."""
    return tuple(np.round(p, 2).tolist())


def edged(a, whole, lines, tree, ground=frozenset(), ways=shapely.Point()):
    """height(xy) of a surface the survey has over the ground, from its surveyed edges: straight
    between them, and past them as high as the nearest is; None where it has none. The edges of
    its own level and of a surface's own kind, if there are any; or else a wall's or a building's
    (a parapet, a taller house at its side); or else another level's (the foot of its wall).
    `ground`: the points (`place`) of the survey's lines on the ground's level. Where two floors
    end in one line it is filed on both, with one height at each point: the upper floor's, the
    lower's or one between them. So a point that is filed there too says nothing of this surface
    where it is lower than another of its edge by more than stairs would climb from it; and at
    `ways` (the mapped ways under a roof, `floored`), where one walks through under this surface
    and no stairs come down from it, where it is lower than another at all."""
    rim, tiers = whole.boundary.buffer(0.1), ([], [], [])
    for k in tree.query(rim, predicate="intersects"):
        level, kind, p = lines[k]
        at = np.r_[0, np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))]
        s = np.unique(np.r_[at, np.arange(0, at[-1], 1.0)])
        q = np.column_stack([np.interp(s, at, p[:, c]) for c in range(3)])
        # (With each the two points of the line it is between: a point of the line, itself twice.)
        q = np.column_stack([q, p[np.searchsorted(at, s, side="right") - 1], p[np.searchsorted(at, s)]])
        tiers[2 if level != a["level"] else 0 if kind == "transport edge" else 1].append(q[shapely.intersects_xy(rim, *q[:, :2].T)])
    p = next((q for q in (np.vstack([np.empty((0, 9)), *t]) for t in tiers) if len(q) > 1), None)
    if p is None:
        return None
    # (Two surfaces that share a line have each their own height filed on it: this one's is the
    # one that is near the rest of its edges, if that is most of them: a ramp beside a square has
    # little that is its own.)
    two = cKDTree(p[:, :2]).query_pairs(0.15, output_type="ndarray")
    two = two[np.abs(p[two[:, 0], 2] - p[two[:, 1], 2]) > STEP]
    rest = np.setdiff1d(np.arange(len(p)), two)
    if 0 < len(np.unique(two)) < 2 * len(rest):
        off = np.abs(p[:, 2] - np.median(p[rest, 2]))
        p = np.delete(p, np.where(off[two[:, 0]] > off[two[:, 1]], *two.T), axis=0)
    # (The points the lines have here, the highest first; one just told to be another surface's
    # is no witness, but the line on from it goes with it.)
    own, high = set(map(tuple, p[(p[:, 3:6] == p[:, 6:]).all(1), :3])), []
    given = np.unique(np.vstack([p[:, 3:6], p[:, 6:]]), axis=0)
    given = given[shapely.intersects_xy(rim, *given[:, :2].T)]
    for q in given[np.argsort(-given[:, 2], kind="stable")]:
        climb = 0 if ways.intersects(shapely.Point(q[:2])) else CLIMB
        if high and place(q) in ground and (np.array(high)[:, 2] - q[2] > LEVEL_ + climb * np.hypot(*(np.array(high)[:, :2] - q[:2]).T)).any():
            p = p[(p[:, 3:6] != q).any(1) & (p[:, 6:] != q).any(1)]
        elif tuple(q) in own:
            high.append(q)
    tree = cKDTree(p[:, :2])
    try:
        f, o = LinearNDInterpolator(p[:, :2] - p[0, :2], p[:, 2]), p[:1, :2]
    except (QhullError, ValueError):
        f, o = None, p[:1, :2]  # (All on one line.)

    def height(xy):
        xy = np.asarray(xy, float)
        z = f(xy - o) if f is not None else np.full(len(xy), np.nan)
        k = ~np.isfinite(z)
        if k.any():
            z[k] = p[tree.query(xy[k])[1], 2]
        return z
    return height


def raised(data):
    """What the survey has one stands on over a building (a square, a street, a green on a survey
    building), each at the heights of its own surveyed edges (`edged`). LiDAR is not read there
    (`unread`): this is read in its place, by Faces (is there a wall at its edge?) and by the
    land. From the survey and the map, never LiDAR. Two lists:
    - [(outline, height(xy))]: where the ground is solid up to it: on the building, and as far as
      it goes on past the building (owner's E1: solid, unless something is told to be below). Not
      where something goes under it at the ground's level (a survey road or track, a mapped street
      or track, a way under cover: `floored`): the ground there is the floor below. Nor where
      a mapped bridge is: that is a deck, whatever building stands under it.
    - [(outline, height(xy), kind)]: where the survey has a pavement or a cycleway on the ground
      under it (an arcade, a passage): both are floors (owner's E1), so it is a roof over that
      one, and the ground there is the floor below.
    The highest where there are more over each other. A part of it narrower than 2 m counts only
    with what is wider beside it."""
    tops = sorted(((a, polygon(a)) for a in data["areas"] if a["level"] > 0 and a["kind"] not in ("building", "rail", "bridge")), key=lambda q: -q[0]["level"])
    houses = shapely.union_all([polygon(a) for a in data["areas"] if a["kind"] == "building"])
    lines = [(l["level"], l["kind"], l["pts"][np.isfinite(l["pts"][:, 2])]) for l in data["lines"] if l["level"] > 0 and l["kind"] in EDGES]
    lines = [q for q in lines if len(q[2]) > 1]
    low = {place(p) for l in data["lines"] if l["level"] == 0 and l["kind"] in EDGES for p in l["pts"]}
    if not lines or not any(g.intersects(houses) for _, g in tops):
        return [], []
    ways = [(shapely.LineString(w["pts"][:, :2]), w["tags"]) for w in data["ways"] if len(w["pts"]) > 1 and
            (w["tags"].get("highway") or w["tags"].get("railway")) in DRIVEN | {"rail", "tram"} and w["tags"].get("area") != "yes"]
    built = shapely.union_all([houses] + [g for _, g in tops if g.intersects(houses)])
    # (A street the map says nothing of cover on, where the survey has a road up here and none on
    # the ground under it, is the one up here.)
    roads = lambda up: shapely.union_all([polygon(a) for a in data["areas"] if a["kind"] == "road" and (a["level"] > 0) == up])
    up_here = roads(True).difference(roads(False))
    lower = shapely.union_all([polygon(a) for a in data["areas"] if a["level"] == 0 and a["kind"] in ("road", "tram", "rail")] +
                              [(g if roofed(t) else g.difference(up_here)).intersection(built).buffer(FOOTPRINT) for g, t in ways if not sunk(t) and layer(t) < 1 and g.intersects(built)])
    ways_under = floored(data)  # (the ground there is a floor, and it has a roof if the survey has paving on it)
    bridges = shapely.union_all([shapely.LineString(w["pts"][:, :2]).buffer(deck_half(w["tags"]) + ROOFED, cap_style="flat") for w in data["ways"] if len(w["pts"]) > 1 and w["tags"].get("bridge", "no") != "no"])
    past = lambda g: g.difference(paved).difference(bridges).difference(ways_under)
    paved = shapely.union_all([polygon(a) for a in data["areas"] if a["level"] == 0 and a["kind"] in ("pavement", "cycleway")]).buffer(-0.5).buffer(0.5)
    parts = lambda g, least: [r for r in shapely.get_parts(g) if r.geom_type == "Polygon" and r.area > least]
    tree, found, higher = STRtree([shapely.LineString(p[:, :2]) for *_, p in lines]), [], shapely.Polygon()
    for a, whole in tops:
        g = whole.difference(higher).difference(lower)
        height = edged(a, whole, lines, tree, low, ways_under) if g.intersection(houses).area > 0.05 else None
        if height is not None:
            higher = higher.union(whole)
            found.append((a, g, height))
    all_ = shapely.union_all([past(g) for _, g, _ in found], grid_size=0.001)
    wide = shapely.union_all(parts(all_.intersection(houses).buffer(-1.0).buffer(1.0), 4))
    keep = shapely.union_all([r for r in parts(all_, 4) if r.intersection(wide).area > 1])
    shapely.prepare(keep)
    solid = [(shapely.union_all(p), f) for _, g, f in found for p in [parts(past(g).intersection(keep), 0.05)] if p]
    roofs = [(shapely.union_all(p), f, a["kind"]) for a, g, f in found for p in [parts(g.intersection(paved), 1)] if p]
    return solid, roofs


def grounded(data, lidar=None):
    """`data` with the roofs that are ground put on the ground's level, and how many m2, by
    kind. The survey decides, never LiDAR (owner, 23 December: `lidar` is not read): an upper
    surface over a survey building is its roof, on the ground's level for what is on it, unless
    a surface of the survey's for traffic (`UNDER_DECK`) lies under it on the ground, or the map
    has a street or a track under cover through it: then it is a deck over that, and stays on
    its level. Anywhere else an upper surface stays on its level: a deck (`aloft`).
    (Less than 2 m of a roof beside what is under is no roof of its own.)"""
    solid, slabs = raised(data)
    data = {**data, "aloft": aloft(data), "decked": decked(data), "lows": lows(data), "raised": solid, "slabs": slabs}
    # (Tracks have heights of their own to tell by.)
    upper = [k for k, a in enumerate(data["areas"]) if a["level"] > 0 and a["kind"] not in ("building", "rail", "bridge")]
    if not upper:
        return data, {}
    houses = shapely.union_all([polygon(a) for a in data["areas"] if a["kind"] == "building"])
    traffic = lambda t: (t.get("highway") or t.get("railway")) in DRIVEN | {"rail", "tram"} and t.get("area") != "yes"
    # (The map's: a street or a track under cover, or below the ground; or through the
    # building and not mapped on its roof, at layer 1 or more: the building's own traffic.)
    ways = [(shapely.LineString(course(w)), w["tags"]) for w in data["ways"] if len(w["pts"]) > 1 and traffic(w["tags"])]
    lower = shapely.union_all([polygon(a) for a in data["areas"] if a["level"] == 0 and a["kind"] in UNDER_DECK] +
                              [g.buffer(FOOTPRINT) for g, t in ways if roofed(t) or below(t)] +
                              [g.intersection(houses).buffer(FOOTPRINT) for g, t in ways if not (roofed(t) or below(t)) and layer(t) < 1 and g.intersects(houses)])
    areas, roofs, count = list(data["areas"]), [], {}
    for k in upper:
        a = data["areas"][k]
        g = polygon(a)
        flat = g.intersection(houses).difference(lower).buffer(-1.0).buffer(1.0).intersection(g)
        solid = shapely.union_all([r for r in shapely.get_parts(flat) if r.geom_type == "Polygon" and r.area > 4])
        if solid.is_empty:
            continue
        rest = shapely.union_all([r for r in shapely.get_parts(g.difference(solid)) if r.geom_type == "Polygon" and r.area > 4])
        areas[k] = None
        for level, part in ((0, solid), (a["level"], rest)):
            for n, r in enumerate(shapely.get_parts(part)):
                areas.append({**a, "id": f"{a['id']}^{level}.{n}", "level": level, "rings": [shapely.get_coordinates(v) for v in (r.exterior, *r.interiors)]})
        roofs.append(solid)
        count[a["kind"]] = round(count.get(a["kind"], 0) + solid.area)
    if not roofs:
        return data, {}
    return finish(data, areas, roofs, count)


def finish(data, areas, roofs, count):
    """`grounded`'s end: bridges' own outlines and the upper surfaces' edges brought down with
    the roofs (a roof the survey says is one: its edges too, without LiDAR)."""
    # (A bridge's own outline has no edges: it is up where the street on it is.)
    near = shapely.union_all(roofs).buffer(0.3)
    for k, a in list(enumerate(areas)):
        if a and a["kind"] == "bridge" and a["level"] > 0:
            g = polygon(a)
            if g.intersects(near):
                areas[k] = None
                # (Threads left beside the roof go. Further off the outline stays as surveyed,
                # or a roof at one end of a long bridge would round its corners at the other.)
                rest = g.difference(near)
                beside = grown(near, 1.0)
                rest = shapely.union_all([rest.difference(beside), grown(shrunk(rest, 0.5), 0.5).intersection(beside)])
                areas += [{**a, "id": f"{a['id']}^{n}", "rings": [shapely.get_coordinates(v) for v in (r.exterior, *r.interiors)]}
                          for n, r in enumerate(shapely.get_parts(rest)) if r.geom_type == "Polygon" and r.area > 4]
    shapely.prepare(near)
    lines = list(data["lines"])
    for l in data["lines"]:
        if l["level"] > 0:
            q = l["pts"]
            ok = shapely.intersects_xy(near, *q[:, :2].T)
            cut = np.flatnonzero(np.diff(np.r_[False, ok, False].astype(int)))
            lines += [{**l, "id": f"{l['id']}^{n}", "level": 0, "pts": q[a:b]} for n, (a, b) in enumerate(zip(cut[::2], cut[1::2])) if b - a > 1]
    return {**data, "areas": [a for a in areas if a], "lines": lines}, count


def classify(found, data, lidar, areas, cover=None):
    """What carries each corridor along its way, from how its height lies to the bare earth.
    Not under its cover (`Cover`): there LiDAR has the roof, and the map and the survey tell.
    A surveyed railway is there on a deck the survey has for it; "covered" in its own mapped
    tunnel, or where the survey has a surface over it in a building (land or a street is on
    top); and otherwise on the floor of its hall or building, which is the ground's ("ground":
    the building is drawn over it, not land). Every surface the survey has over the ground
    (`aloft`) is under cover too: a railway there is on a deck where the map has it on a
    bridge, or the survey has an edge of that surface at its own height; otherwise under it.
    A tramway is on a deck where the map has it on a bridge, as a street is."""
    decks = {m: areas.union(k, 1) for m, k in (("rail", "rail"), ("road", "aloft"), ("tram", "aloft"))}
    edges = [measured(p, 2.0) for l in data["lines"] if l["level"] > 0 and l["kind"] in ("transport edge", "building edge")
             for p in [l["pts"][np.isfinite(l["pts"][:, 2])]] if len(p) > 1]
    edges = np.vstack([np.empty((0, 3)), *edges])
    tops = cKDTree(edges[:, :2]) if len(edges) else None
    pts = {w["id"]: w["pts"] for w in data["ways"]}
    over = shapely.union_all([g for (kind, level), gs in areas.by.items() if level > 0 and kind not in ("building", "rail") for g in gs])
    cover = cover or Cover(data, areas, matched(data), lidar)
    cover.lidar = cover.lidar or lidar
    notes = []
    for c in found:
        xy = c.at(c.s)
        ground = cover.heights(c, xy)
        if c.mode == "rail":
            if len(c.seen) < 2:
                # (Per route: `observe` mends it from the railways it meets, or it is blind.
                # Its support from the map alone: LiDAR can't say without a height.)
                c.unknown, c.rough = "a railway without surveyed heights", np.full(len(xy), np.nan)
                c.bare = np.zeros(len(xy), bool)
                c.support = np.where(shapely.contains_xy(decks["rail"], *xy.T), "deck", "ground").astype(object)
                for w in data["ways"]:
                    if w["tags"].get("railway") == "rail" and track_class(w["tags"]) in ("tunnel", "covered") and len(w["pts"]) > 1:
                        s, _, d = c.locate(w["pts"])
                        if np.median(d) < 2 and np.ptp(s[d < 2]) > 3:
                            c.support[span(c, s[d < 2].min(), s[d < 2].max())] = "covered"
                continue
            # (The middle of three: one wrong vertex must not make a tunnel.)
            z = np.array([o[2] for o in c.seen])
            if len(z) > 2:
                m = np.r_[np.median(z[:3]), np.median(np.stack([z[:-2], z[1:-1], z[2:]]), 0), np.median(z[-3:])]
                z = np.where(np.abs(z - m) > SAME, m, z)
            c.rough, c.bare = np.interp(c.s, [o[0] for o in c.seen], z), np.zeros(len(xy), bool)
            on = shapely.contains_xy(decks["rail"], *xy.T)
            gap = ground - c.rough
            c.support = np.where(gap > APART, "covered", np.where(on | (gap < -APART), "deck", "ground")).astype(object)
            # (Under its cover the map and the survey say: on its deck, in its tunnel or under
            # what is built over it, or on the floor.)
            blind = ~np.isfinite(ground)
            if blind.any():
                house = shapely.intersects_xy(cover.houses, *xy.T)
                up = shapely.intersects_xy(over, *xy.T)
                roof = up & house
                bridged = carries(c, cover.match, pts, lambda t: t.get("bridge", "no") != "no")
                for w in c.sources:
                    for m in cover.match["axes"].get(w, {}):
                        if m in cover.ways and track_class(cover.match["tags"][m]) == "tunnel":
                            roof |= shapely.intersects_xy(cover.ways[m], *xy.T)
                # (On what the survey has over the ground where an edge of it is at its height.)
                level = np.zeros(len(xy), bool)
                for k in np.flatnonzero(blind & up & ~on & ~bridged) if tops is not None else ():
                    near = tops.query_ball_point(xy[k], 6.0)
                    level[k] = bool(near) and np.abs(edges[near, 2] - c.rough[k]).min() < SAME
                c.support[blind] = np.where((on | bridged | level)[blind], "deck", np.where(roof[blind], "covered", "ground"))
            # A mapped tunnel is a second witness of where the roof ends.
            for w in data["ways"]:
                if w["tags"].get("railway") != "rail" or w["tags"].get("tunnel") != "yes" or len(w["pts"]) < 2:
                    continue
                s, _, d = c.locate(w["pts"])
                if d.max() > 2 or np.ptp(s) < 3:
                    continue
                roof = c.s[c.support == "covered"]
                roof = roof[(roof > s.min() - 25) & (roof < s.max() + 25)]
                notes.append({"route": c.id, "tunnel": w["id"], "mapped": [round(float(s.min()), 1), round(float(s.max()), 1)],
                              "measured": [round(float(roof.min()), 1), round(float(roof.max()), 1)] if len(roof) else None})
        elif c.mode == "walk":
            # (A footbridge is a deck end to end: its height from the survey's edges on it and
            # its ends, `observe`; nothing is read from LiDAR on it.)
            c.support = np.full(len(xy), "deck", object)
            c.rough, c.bare = np.full(len(xy), np.nan), np.zeros(len(xy), bool)
        else:
            c.support = np.full(len(xy), "ground", object)
            c.rough, c.bare = cover.read(c, xy), np.ones(len(xy), bool)  # (a height only where `Cover.rough` says so)
            if c.mode == "tram" and not c.bridges:
                # (A surveyed tramway's mapped bridges: the map's tramways on its axis.)
                for a in c.sources:
                    for m in cover.match["axes"].get(a, {}):
                        if m in cover.decks and m in pts:
                            s, _, d = c.locate(pts[m][:, :2])
                            if (d < OFF).sum() > 1:
                                c.bridges.append((float(s[d < OFF].min()), float(s[d < OFF].max()), layer(cover.match["tags"][m])))
            if c.bridges:
                on = shapely.contains_xy(decks["road"], *xy.T)
                mapped = np.zeros(len(xy), bool)
                for a, b, _ in c.bridges:
                    k = span(c, a, b)
                    if on[k].mean() < 0.5:
                        c.gaps.append((a, b, "deck"))
                        continue
                    mapped |= k
                # (The surveyed deck reaches past the mapped one, to its abutments.)
                run = np.cumsum(np.r_[0, np.diff((on | mapped).astype(int)) != 0])
                c.support[(on | mapped) & np.isin(run, run[mapped])] = "deck"
    return notes


def carries(c, match, pts, which):
    """Where, per metre, a track corridor's axis carries a mapped way (`matched`) whose tags
    are `which`."""
    out = np.zeros(len(c.s), bool)
    for a in c.sources:
        for m in match["axes"].get(a, {}):
            if which(match["tags"][m]) and m in pts and len(pts[m]) > 1:
                s, _, d = c.locate(pts[m][:, :2])
                if (d < OFF).sum() > 1:
                    out |= span(c, s[d < OFF].min(), s[d < OFF].max())
    return out


def way(evidence, count):
    """The best heights at `count` stations a metre apart. `evidence`: [(station, height,
    weight)]; weights over 1 are for what the way has to pass."""
    s = np.array([e[0] for e in evidence], int)
    h, w = (np.array([e[k] for e in evidence], float) for k in (1, 2))
    low = np.floor(h.min() / RISE) * RISE - 1
    grid = np.arange(low, h.max() + 1, RISE)
    gain = np.zeros((count, len(grid)))
    for k, z, v in zip(s, h, w):
        gain[k] = np.maximum(gain[k], v * np.exp(-((grid - z) / (CLOSE / 2)) ** 2))
    best, back = gain[0].copy(), np.zeros((count, len(grid)), int)
    moves = range(-STEEPEST, STEEPEST + 1)
    for k in range(1, count):
        options = np.full((len(moves), len(grid)), -np.inf)
        for n, m in enumerate(moves):
            a, b = max(m, 0), len(grid) + min(m, 0)
            options[n, a:b] = best[a - m:b - m] - 0.02 * m * m
        pick = options.argmax(0)
        best = options[pick, np.arange(len(grid))] + gain[k]
        back[k] = pick - STEEPEST
    out = np.zeros(count, int)
    out[-1] = best.argmax()
    for k in range(count - 1, 0, -1):
        out[k - 1] = out[k] - back[k, out[k]]
    z = grid[out]
    # (Straight where nothing lies on it: in steps of RISE it could be so in many ways.)
    held = np.unique(np.r_[0, s[np.abs(h - z[s]) < CLOSE], count - 1])
    return np.interp(np.arange(count), held, z[held])


def hidden(found, lidar, over, cover=None):
    """Adds the stretches of streets and tramways that lie under a deck to their `gaps`. LiDAR
    has the deck's top there, the ground, or something between, and does not say which.
    (Under a corridor's cover LiDAR says nothing of that either: the survey's decks tell.)"""
    for c in found:
        if c.mode == "rail":
            continue
        xy = c.at(c.s)
        # (Beside its abutments LiDAR is already on its way down.)
        spread = cover.spread(c, xy) if cover is not None else lidar.at(xy, lidar.range)
        falls = (spread > SMEARED) & (shapely.distance(over, shapely.points(xy)) < SLOT)
        under = (shapely.contains_xy(over, *xy.T) | falls) & (c.support != "deck")
        # (Nor does it in a slot between two decks.)
        cuts = np.flatnonzero(np.diff(np.r_[False, under, False].astype(int)))
        for a, b in zip(cuts[1:-1:2], cuts[2::2]):
            under[a:b] |= b - a < SLOT and (c.support[a:b] != "deck").all()
        for a, b, _ in c.gaps:
            under &= ~span(c, a, b)
        cuts = np.flatnonzero(np.diff(np.r_[False, under, False].astype(int)))
        c.gaps += [(float(c.s[a]), float(c.s[b - 1]), "under") for a, b in zip(cuts[::2], cuts[1::2]) if b - a > 1]


class Cover:
    """Where LiDAR has a roof over a corridor, or a way over or under it, and not the corridor
    itself (`at`): LiDAR is never read there, at any length, as a height or to tell anything
    else by (a support, a level, an end: `heights`, `rough`, `seen`).
    - The survey's buildings, and every surface the survey has over the ground (`aloft`: a
      deck, a bridge, raised paving or track), for every corridor; but for a street's own way
      that is not under cover, not a bridge, and is mapped at layer 1 or more (`on_roof`),
      within ROOFED of it over a survey building (`tops`): a street on a roof, whose LiDAR is its
      own surface (O2), and is read by it alone (`read`).
    - The map's covered track (a depot hall, a covered yard: `track_class` "covered"), within
      OFF of any track and of its ends, as the hall covers the tracks beside it and its doors.
    - Its own ways under cover of any class (a tunnel of any value, covered, indoor; a street
      mapped below ground, `below`, but where it is shown to be in the open: `lows`): a street's own ways, within ROOFED (it is drawn on them);
      a surveyed track's, the mapped ways `matched` puts on its axes, within OFF (the axis may
      lie that far off them). Not another way's tunnel: that is under or over it, at another
      level.
    - For a street, another street's way under cover at the layer of one of its own ways, within
      FOOTPRINT of it: beside it, or joining it, the street is under that roof too.
    - For every corridor, of every mode, whatever its layer (owner, 23 December: E1-E3):
      every mapped way of any kind under a roof at the ground's level or above it (`overhead`:
      covered, indoor, a building passage; a footway's canopy over a street too), within
      ROOFED of it, and the whole of a covered area; and every mapped deck (`decked`: a bridge
      along its whole mapped length, as wide as it is; a way at layer 1 or more over a mapped
      covered way). A street on a roof reads its LiDAR only where none of these is over it.
    A way under cover ends at a portal (the open past it) only where a way of its kind that is
    not under cover goes on from that end (the end is one of its nodes: it goes on from there,
    or by); any other end of it is under its cover too. What lies on the edge of a cover is
    under it."""

    def __init__(self, data, areas, match, lidar=None):
        houses = [g for (kind, _), gs in areas.by.items() if kind == "building" for g in gs]
        track = lambda t: t.get("railway") in ("rail", "tram")
        street = lambda t: (t.get("highway") or t.get("railway")) in DRIVEN and t.get("area") != "yes"
        kind = lambda t: t.get("railway") if track(t) else "street" if street(t) else "walk" if t.get("highway") in WALKED else None
        roofed = lambda t: track_class(t) in ("tunnel", "covered") or street(t) and below(t)
        # (Of a street mapped below ground, only what is not shown to be in the open: `lows`.)
        shown = {i: v["open"] for i, v in lows(data).items() if v["open"]}
        length = lambda w: shapely.LineString(w["pts"][:, :2]).length
        bare = {w["id"] for w in data["ways"] if w["id"] in shown and shown[w["id"]] == [(0.0, length(w))]}
        under = [w for w in data["ways"] if len(w["pts"]) > 1 and roofed(w["tags"]) and w["id"] not in bare]
        # (The nodes of the open ways of each kind: where one goes on from a covered way's end, that is a portal.)
        ends = {}
        for w in data["ways"]:
            if len(w["pts"]) > 1 and kind(w["tags"]) and (not roofed(w["tags"]) or w["id"] in bare):
                ends.setdefault(kind(w["tags"]), []).extend(w["pts"][:, :2])
        trees = {k: STRtree(shapely.points(np.array(v, float))) for k, v in ends.items()}

        def line(w, near, trim=0.0):
            """A way's cover, `near` to each side of it: its ends too, but where it ends at a
            portal (and `trim` short of that, so that what passes the portal is not under it)."""
            p = w["pts"][:, :2]
            tree = trees.get(kind(w["tags"]))
            shut = [tree is None or not len(tree.query(shapely.Point(e), predicate="dwithin", distance=JOIN)) for e in (p[0], p[-1])]
            g = shapely.LineString(p)
            a, b = (0.0 if shut[0] else min(trim, g.length / 2)), (g.length if shut[1] else max(g.length - trim, g.length / 2))
            g = shapely.ops.substring(g, a, b) if (a, b) != (0.0, g.length) else g
            for u, v in shown.get(w["id"], ()):
                # (Where it comes out into the open is a portal, at an end of it or between.)
                whole = shapely.LineString(p)
                g = g.difference(shapely.ops.substring(whole, max(u - trim, 0), min(v + trim, whole.length)).buffer(NODE, cap_style="flat"))
                shut = [x and not (u <= e <= v) for x, e in zip(shut, (0.0, whole.length))]
            return shapely.union_all([g.buffer(near, cap_style="flat"), *(shapely.Point(e).buffer(near) for e, x in zip((p[0], p[-1]), shut) if x)])
        self.partly = set(shown) - bare
        self.houses = shapely.union_all(houses)
        shapely.prepare(self.houses)
        self.aloft = aloft(data)
        self.shared = {"road": shapely.union_all([self.houses, self.aloft]),
                       "track": shapely.union_all(houses + [self.aloft] + [shapely.LineString(w["pts"][:, :2]).buffer(OFF) for w in under if track(w["tags"]) and track_class(w["tags"]) == "covered"])}
        self.ways = {w["id"]: line(w, OFF if track(w["tags"]) else ROOFED) for w in under if track(w["tags"]) or street(w["tags"])}
        # (What is over everything under it: canopies of any way's, covered areas, and decks.)
        self.decks = decked(data)
        # (Short of a portal by JOIN, as a covered street's roof is: what passes it is not under it.)
        canopies = [shape(w) or line(w, ROOFED, JOIN) for w in data["ways"] if len(w["pts"]) > 1 and overhead(w["tags"]) and (w["tags"].get("highway") or w["tags"].get("railway"))]
        self.overhead = shapely.union_all(canopies + list(self.decks.values())) if canopies or self.decks else shapely.Polygon()
        # (A street's roof is as wide as the street under it: what is beside it or joins it is under it too.)
        self.roofs = [(w["id"], layer(w["tags"]), line(w, FOOTPRINT, JOIN)) for w in under if street(w["tags"])]
        self.roof_tree = STRtree([g for *_, g in self.roofs]) if self.roofs else None
        self.streets = {w["id"]: w for w in data["ways"] if len(w["pts"]) > 1 and street(w["tags"])}
        self.match, self.made, self.lidar, self.under = match, {}, lidar, {}
        # (The streets on roofs, where each reads its own LiDAR; and per corridor, that LiDAR.)
        self.tops, self.own = tops(data), {}
        self.shut = covered(data) if self.tops else shapely.Polygon()

    def of(self, c):
        """The cover of corridor `c`, as one prepared geometry."""
        key = (c.mode, tuple(c.sources))
        if key not in self.made:
            own = set(c.sources) | {w for a in c.sources for w in self.match["axes"].get(a, {})}
            shared = self.shared["road" if c.mode in ("road", "walk") else "track"]
            parts = [self.ways[w] for w in sorted(own) if w in self.ways]
            if c.mode == "road":
                # (A street mapped below ground that is partly in the open: that part of it too.)
                mine = [self.streets[w] for w in c.sources if w in self.streets and (w not in self.ways or w in self.partly)]
                # A street on a roof: its own LiDAR, over the building under it (only there).
                roof = self.top(c)
                if not roof.is_empty:
                    shared = shared.difference(roof)
                # Beside or joining another street's covered way at its layer: under that roof.
                for w in mine if self.roof_tree is not None else ():
                    near = shapely.LineString(w["pts"][:, :2]).buffer(FOOTPRINT)
                    for k in self.roof_tree.query(near, predicate="intersects"):
                        wid, level, g = self.roofs[k]
                        if wid not in own and level == layer(w["tags"]):
                            parts.append(g.intersection(near))
            self.made[key] = shapely.union_all([shared, self.overhead] + parts)
            shapely.prepare(self.made[key])
        return self.made[key]

    def top(self, c):
        """Where corridor `c` is a street on a roof and reads its own LiDAR (`tops`)."""
        return shapely.union_all([self.tops[w] for w in c.sources if w in self.tops])

    def read(self, c, xy, spread=False):
        """LiDAR at points `xy` for corridor `c`, its heights or their `spread` (`Lidar.range`):
        on its own roof (`top`) that roof's, from the cells there alone; anywhere else the open
        ground's, never a roof's. (Under `c`'s cover it is a stand-in: `heights`, `spread`.)"""
        xy = np.asarray(xy, float).reshape(-1, 2)
        out = self.lidar.at(xy, self.lidar.range if spread else None)
        key = (c.mode, tuple(c.sources))
        if key not in self.own:
            g = self.top(c)
            shapely.prepare(g)
            self.own[key] = None if g.is_empty else (g, Lidar({"x0": self.lidar.x0, "y0": self.lidar.y0, "z": self.lidar.raw}, hide=self.shut, only=g))
        if self.own[key] is not None:
            g, roof = self.own[key]
            on = shapely.intersects_xy(g, *xy.T)
            if on.any():
                out[on] = roof.at(xy[on], roof.range if spread else None)
        return out

    def at(self, c, xy, edge=True):
        """Of points `xy`, those under cover of corridor `c` (`edge`: its edge too)."""
        return (shapely.intersects_xy if edge else shapely.contains_xy)(self.of(c), *np.asarray(xy, float).reshape(-1, 2).T)

    def heights(self, c, xy):
        """LiDAR's heights at points `xy` as evidence for corridor `c`: NaN under its cover."""
        xy = np.asarray(xy, float).reshape(-1, 2)
        return np.where(self.at(c, xy), np.nan, self.read(c, xy)) if len(xy) else np.zeros(0)

    def spread(self, c, xy):
        """How much LiDAR's heights vary within a metre of points `xy` (`Lidar.range`), as a
        witness for corridor `c`: NaN under its cover (a test of it there is never passed)."""
        xy = np.asarray(xy, float).reshape(-1, 2)
        return np.where(self.at(c, xy), np.nan, self.read(c, xy, spread=True)) if len(xy) else np.zeros(0)

    def rough(self, c, s=None, to=None, xy=None):
        """`c.rough` as a height, per metre (or at stations `s`): NaN where it is LiDAR's own
        reading (`c.bare`) under `c`'s cover. (Between a station of each, NaN too.) Taken as a
        height of corridor `to` at its points `xy` (an end, a pin, a witness): NaN too where
        it is LiDAR's under `to`'s cover there (in it: at a portal, its edge, `c` is in the open)."""
        if c.bare is None or not c.bare.any():
            z = c.rough
        else:
            if self.under.get(id(c), (None,))[0] is not c:
                self.under[id(c)] = (c, self.at(c, c.at(c.s)))
            z = np.where(c.bare & self.under[id(c)][1], np.nan, c.rough)
        if s is None:
            return z
        z = np.interp(np.asarray(s, float), c.s, z)
        if to is not None and c.bare is not None and c.bare.any():
            z[(np.interp(np.asarray(s, float), c.s, c.bare.astype(float)) > 0) & self.at(to, xy, edge=False)] = np.nan
        return z


def settle(found, cover):
    """Each corridor's height before the fit where it is LiDAR's under its cover (`Cover.rough`)
    made the straight way between what it has off it and the survey's heights on it there
    (its observations but LiDAR's): what tells one route from another, or whether it is on a
    level, never reads a roof as a street. (The fit has never read it there.)"""
    for c in found:
        if c.bare is None or not c.bare.any():
            continue
        z = cover.rough(c)
        gone = ~np.isfinite(z)
        if not gone.any():
            continue
        k = np.clip(np.round(np.array([o[0] for o in c.seen], float) / max(c.line.length, 1e-9) * (len(c.s) - 1)).astype(int), 0, len(c.s) - 1) if c.seen else np.zeros(0, int)
        said = [(int(n), float(o[2])) for n, o in zip(k, c.seen) if gone[n] and o[4] != "ipr_lidar" and np.isfinite(o[2])]
        at = np.r_[c.s[~gone], [c.s[n] for n, _ in said]]
        h = np.r_[z[~gone], [v for _, v in said]]
        if len(at):
            order = np.argsort(at, kind="stable")
            c.rough = np.where(gone, np.interp(c.s, at[order], h[order]), c.rough)
        else:
            c.rough = np.where(gone, np.nan, c.rough)
        c.bare = c.bare & ~gone


def below(tags):
    """Whether a way is mapped below ground (a layer or a level under 0), with or without a
    tunnel or covered tag: a driven way there is under cover."""
    def low(v):
        try:
            return min(float(x) for x in str(v).split(";") if x.strip()) < 0
        except ValueError:
            return False
    return layer(tags) < 0 or low(tags.get("level", "0"))


def rank(tags):
    """How high the map has a way among those it crosses: its layer, or where it has none, the
    level below ground it is on."""
    try:
        level = min(float(x) for x in str(tags.get("level", "0")).split(";") if x.strip())
    except ValueError:
        level = 0.0
    return layer(tags) or min(level, 0.0)


def lows(data):
    """What is over each street mapped below ground (`below`) that no tag puts under a roof
    (`roofed`), stretch by stretch: {way: {"over", "deck", "open", "unsaid", "covered", "bared":
    [(from, to)] m along it}}. Such a layer alone does not say: the map has it on underpasses and
    garages, and on streets in the open that only lie lower than what is beside them.
    - "over": something the records have is over it: a survey building, a mapped deck, a canopy,
      a mapped square, or a mapped way higher than it (`rank`) that crosses it with no node of
      both there, as wide as that way is.
    - "deck": only a surface the survey has over the ground is, as over any street (`hidden`).
    - "open": a street in the open goes on into it. From a node of both, as far as nothing is
      over it, the survey's carriageway on the ground's level carries it, and LiDAR goes on
      without a step, no steeper than a street climbs: a way under the ground begins at a
      portal, and LiDAR has a step there. Paving and LiDAR alone don't show it, with no such
      node: over a garage they are the square's. (It goes on past what is over it for no more
      than KNOWN, a footbridge or a passage, where paving and LiDAR go on level with it.)
    - "unsaid": neither. LiDAR is not read there as its height (`Cover`).
    - "covered": what is solved as a tunnel is, by its ends: "over", and what is unsaid next to it
      where LiDAR has stepped up over the street, as no street climbs (APART more than STEEPEST):
      what it has there is over the street. Two such no further apart than KNOWN are one, and it
      goes on to a street in the open that near, as no height is read closer to either. Not
      where no street in the open is that near, as nothing would give it a height, nor for no
      more than a tunnel's mouth (MOUTH) of it: a footbridge, however it slants, or the corner
      of a house. Those stay as any street is. With nothing "over" it, none. What is behind it
      with LiDAR on the street's own level stays unsaid: a yard past a gateway, or a square over
      a garage, and no roof is drawn on a guess.
    - "bared": of "covered", what is neither: its height is the tunnel's, but no roof is drawn.
    Of the records as read (`grounded` keeps it: `data["lows"]`)."""
    if "lows" in data:
        return data["lows"]
    from .trace import KNOWN, MOUTH  # (it imports this module)
    street = lambda t: t.get("highway") in DRIVEN and t.get("area") != "yes"
    decks = decked(data)
    low = [w for w in data["ways"] if len(w["pts"]) > 1 and street(w["tags"]) and below(w["tags"]) and not roofed(w["tags"]) and w["id"] not in decks]
    if not low:
        return {}
    ways = [w for w in data["ways"] if len(w["pts"]) > 1 and shape(w) is None and (street(w["tags"]) or w["tags"].get("highway") in WALKED or w["tags"].get("railway") in ("rail", "tram"))]
    squares = [(w, shape(w)) for w in data["ways"] if w["tags"].get("highway") in DRIVEN | WALKED and shape(w) is not None]
    line = {w["id"]: shapely.LineString(w["pts"][:, :2]) for w in ways}
    tree = STRtree([line[w["id"]] for w in ways])
    canopies = [(w, shape(w) or shapely.LineString(w["pts"][:, :2]).buffer(ROOFED, cap_style="flat")) for w in data["ways"] if len(w["pts"]) > 1 and overhead(w["tags"])]
    # (What is no wider than a tunnel's mouth is long, a footbridge, is over a street but makes no tunnel of it.)
    slight = lambda w: shape(w) is None and 2 * deck_half(w["tags"]) <= MOUTH
    narrow = {w["id"] for w in data["ways"] if w["id"] in decks and slight(w)}
    built = shapely.union_all([polygon(a) for a in data["areas"] if a["kind"] == "building"] + [g for i, g in decks.items() if i not in narrow])
    small = shapely.union_all([decks[i] for i in sorted(narrow)])
    raised, roofs = aloft(data), floored(data)
    paved = shapely.union_all([polygon(a) for a in data["areas"] if a["kind"] == "road" and a["level"] == 0]).buffer(NODE)
    shapely.prepare(built), shapely.prepare(small), shapely.prepare(paved)
    lidar = Lidar(data["lidar"], hide=unread(data))
    holes = (~np.isfinite(lidar.z)).astype(float)  # (LiDAR has nothing there: that is no level ground)
    on = lambda g, s: shapely.get_coordinates(shapely.line_interpolate_point(g, np.clip(s, 0, g.length)))
    node = lambda w, xy: np.hypot(*(w["pts"][:, :2] - xy).T).min() < NODE
    station = lambda i, xy: int(np.abs(at[i] - line[i].project(shapely.Point(xy))).argmin())
    climb = lambda d: STEEPEST * RISE * d  # (the most a street does in `d` m)
    level = lambda xy: (lidar.at(xy, lidar.range) < SMEARED) & (lidar.at(xy, holes) == 0)

    def even(g, s):
        """Where, of stations `s` of a line, LiDAR goes on as a street does: no step, no steeper
        (over 2 m each way, and RISE for its noise)."""
        a, b = np.maximum(s - 2, 0), np.minimum(s + 2, g.length)
        return level(on(g, s)) & (lidar.at(on(g, a), holes) + lidar.at(on(g, b), holes) == 0) & (np.abs(lidar.at(on(g, b)) - lidar.at(on(g, a))) <= climb(b - a) + RISE)

    def outside(w, xy):
        """Whether a street on the ground is in the open at its node `xy`: under nothing, and
        even, for VERTEX to each side."""
        g = line[w["id"]]
        s = np.arange(max(g.project(shapely.Point(xy)) - VERTEX, 0.0), min(g.project(shapely.Point(xy)) + VERTEX, g.length) + 1e-6)
        under = [shapely.intersects_xy(x, *on(g, s).T).any() for x in (built, small, raised, roofs)]
        return not any(under) and bool(even(g, s).all())
    at, over, broad, deck, free, opened, near, joins = {}, {}, {}, {}, {}, {}, {}, []
    for w in low:
        i, g = w["id"], line[w["id"]]
        s = at[i] = np.linspace(0, g.length, int(np.ceil(g.length)) + 1)
        xy = on(g, s)
        broad[i], deck[i], opened[i] = shapely.intersects_xy(built, *xy.T), shapely.intersects_xy(raised, *xy.T), np.zeros(len(s), bool)
        thin = shapely.intersects_xy(small, *xy.T)

        def along(r):
            """The stations of the way on a stretch of its line."""
            q = shapely.line_locate_point(g, shapely.points(shapely.get_coordinates(r)))
            return (s >= q.min() - 0.5) & (s <= q.max() + 0.5)
        for v, roof in canopies:
            # (Not one it only goes on into: that begins at the node.)
            if not any(node(w, e) for e in v["pts"][[0, -1], :2]):
                broad[i] |= shapely.intersects_xy(roof, *xy.T)
        for v, area in squares:
            # (Under the whole of a square, but where it comes onto it at a node of both.)
            if rank(v["tags"]) > rank(w["tags"]) and area.intersects(g):
                for r in shapely.get_parts(g.intersection(area)):
                    if r.length > NODE and not any(node(w, e) and node(v, e) for e in shapely.get_coordinates(r)):
                        broad[i] |= along(r)
        for v in (ways[k] for k in tree.query(g, predicate="intersects")):
            if v is w:
                continue
            meet = shapely.get_coordinates(g.intersection(line[v["id"]]))
            joint = [node(w, p) and node(v, p) for p in meet]
            joins += [(i, v, p) for p, j in zip(meet, joint) if j and street(v["tags"])]
            cross = shapely.points(meet[~np.array(joint, bool)])
            if rank(v["tags"]) > rank(w["tags"]) and len(cross):
                for r in shapely.get_parts(g.intersection(line[v["id"]].buffer(deck_half(v["tags"]), cap_style="flat"))):
                    if shapely.distance(r, cross).min() < NODE:
                        (thin if slight(v) else broad[i])[along(r)] = True
        over[i] = broad[i] | thin
        free[i] = ~over[i] & ~deck[i] & shapely.intersects_xy(paved, *xy.T) & even(g, s)
        # (Its runs that can be open, each with those a short cover away on a level with it.)
        ends = np.flatnonzero(np.diff(np.r_[False, free[i], False].astype(int)))
        z, near[i] = lidar.at(xy), [[(a, b)] for a, b in zip(ends[::2], ends[1::2])]
        for p, q in list(zip(near[i][:-1], near[i][1:])):
            a, b = p[-1][1] - 1, q[0][0]
            if (over[i] | deck[i])[a + 1:b].all() and s[b] - s[a] <= KNOWN and abs(z[b] - z[a]) <= climb(s[b] - s[a]) + RISE:
                q[:0] = p
                near[i] = [r for r in near[i] if r is not p]
    # (From node to node: a street that is open so far opens the next one mapped below ground.)
    above = lambda v: not (roofed(v["tags"]) or below(v["tags"]) or v["id"] in decks)
    more = True
    while more:
        more = False
        for i, v, p in joins:
            n, j = station(i, p), v["id"]
            if free[i][n] and not opened[i][n] and (opened[j][station(j, p)] if j in opened else above(v) and outside(v, p)):
                for a, b in next(r for r in near[i] if any(a <= n < b for a, b in r)):
                    opened[i][a:b] = True
                more = True

    def stepped(s, z, ok, lit):
        """Where, of what lies on one side of a street in the open, LiDAR is over the street: it
        has gone up by a level more than a street climbs since it was last on it, and not come
        down again. And where it is on it. (`ok`: what it says something of; right at a step it
        has neither level, and there its height tells only what is well over the street.)"""
        up, on_it, last, high = np.zeros(len(s), bool), np.zeros(len(s), bool), None, False
        for n in range(len(s)):
            if lit[n]:
                last, high = None, False
            if not ok[0][n]:
                continue
            over_it = last is not None and z[n] - z[last] > (-APART if high else climb(abs(s[n] - s[last])) + APART)
            if ok[1][n]:
                high, last = over_it, n
                on_it[n] = not high
            up[n] = over_it
        return up, on_it
    out = {}
    for i, s in at.items():
        # (Where it is open, or meets a street that is.)
        lit = opened[i].copy()
        for k, v, p in joins:
            if k == i and (opened[v["id"]][station(v["id"], p)] if v["id"] in opened else above(v)):
                lit[station(i, p)] = True
        xy, seen = on(line[i], s), ~(over[i] | deck[i])
        z, ok = lidar.at(xy), (seen & (lidar.at(xy, holes) == 0), seen & level(xy))
        up, own = np.zeros(len(s), bool), np.zeros(len(s), bool)
        if lit.any():
            # (From each street in the open outwards; where two tell, one that has it on the street is believed.)
            first, final = np.flatnonzero(lit)[[0, -1]]
            for cut in (slice(first, None), slice(final, None, -1)):
                a, b = stepped(s[cut], z[cut], (ok[0][cut], ok[1][cut]), lit[cut])
                up[cut] |= a
                own[cut] |= b
            up &= ~own & ~lit
        roof, groups = over[i] | up, []
        cut = np.flatnonzero(np.diff(np.r_[False, roof, False].astype(int)))
        half = np.r_[0.0, (s[1:] + s[:-1]) / 2, s[-1]]  # (a stretch ends half way to the next station)
        for a, b in zip(cut[::2], cut[1::2]):
            if over[i][a:b].any() and (np.diff(half)[a:b] * (broad[i] | up)[a:b]).sum() > MOUTH:
                if groups and s[a] - s[groups[-1][1] - 1] <= KNOWN and not lit[groups[-1][1]:a].any():
                    groups[-1][1] = b
                else:
                    groups.append([a, b])
        shut, open_ = np.zeros(len(s), bool), np.flatnonzero(lit)
        for a, b in groups:
            back, on_ = open_[open_ <= a], open_[open_ >= b - 1]
            back, on_ = [k for k in back[-1:] if s[a] - s[k] <= KNOWN], [k for k in on_[:1] if s[k] - s[b - 1] <= KNOWN]
            if back or on_ or lit[a:b].any():
                shut[back[0] if back else a:on_[0] + 1 if on_ else b] = True
        shut &= roof | ~opened[i]

        def parts(mask):
            cut = np.flatnonzero(np.diff(np.r_[False, mask, False].astype(int)))
            return [(float(half[a]), float(half[b])) for a, b in zip(cut[::2], cut[1::2])]
        out[i] = {"over": parts(over[i]), "deck": parts(deck[i] & ~over[i]), "open": parts(opened[i]), "unsaid": parts(~(over[i] | deck[i] | opened[i])),
                  "covered": parts(shut), "bared": parts(shut & ~roof)}
    return out


def on_roof(tags):
    """Whether a street's own way is on a roof: mapped at layer 1 or more, not under cover, and
    not a bridge (a bridge is a deck, not a roof)."""
    return layer(tags) >= 1 and track_class(tags) not in ("tunnel", "covered") and not below(tags) and tags.get("bridge", "no") == "no"


def observe(found, data, lidar, areas, match=None, cover=None):
    """The corridors with too little to go on, taken out of `found`. Heights for the corridors whose axis has none: from the surveyed edges of the surface
    they run on, at their own level, and from LiDAR where nothing is overhead."""
    blind = []
    match = match or matched(data)
    cover = cover or Cover(data, areas, match, lidar)
    cover.lidar = cover.lidar or lidar
    # A railway axis without surveyed heights (`classify`): its ends from the railways it
    # meets, a fallback, or blind (refused only where it reaches the box).
    rails = [c for c in found if c.mode == "rail" and not c.unknown]
    for c in [c for c in found if c.mode == "rail" and c.unknown]:
        own = [o for o in c.seen if str(o[4]).startswith("DI/")]
        why, c.unknown = c.unknown, ""
        if mend(c, why, np.zeros(len(c.s), bool), own, rails, blind, cover) and len(c.seen) >= 2:
            o = sorted((v[0], v[2]) for v in c.seen)
            c.rough = np.interp(c.s, [v[0] for v in o], [v[1] for v in o])
            continue
        c.unknown = why
        blind.append(c)
    # (Under or on anything the survey has over the ground: LiDAR is not read there.)
    over = carried(areas)
    shapely.prepare(over)
    some = [c for c in found if c.mode in ("road", "tram")]
    # (A surveyed axis's own heights, before anything is taken from what it has seen.)
    own = {id(c): [o for o in c.seen if str(o[4]).startswith("DI/")] for c in some}

    def indoors(c, s):
        """Where, of stations `s`, a corridor is under cover (`Cover`): LiDAR is not read there."""
        return cover.at(c, c.at(np.asarray(s, float)))

    def in_hall(c):
        """Where a surveyed track is under cover (`Cover`): in a survey building, the map's
        covered track (a depot hall, a covered yard), or its own tunnel or covered way."""
        return indoors(c, c.s)

    def bored(c):
        """Whether a surveyed track is in its own tunnel (of any value), and not in a hall: a
        survey building or the map's covered track."""
        mine = [cover.ways[m] for a in c.sources for m in match["axes"].get(a, {}) if m in cover.ways and track_class(match["tags"][m]) == "tunnel"]
        xy = c.at(c.s)
        return bool(mine) and shapely.intersects_xy(shapely.union_all(mine), *xy.T).mean() > 0.5 and shapely.intersects_xy(cover.shared["track"], *xy.T).mean() <= 0.5
    lift = {}
    rim = shapely.boundary(areas.union("carriageway", 1))
    for l, p in ((l, p) for l in data["lines"] for p in gentle(l["pts"], 0.3)):
        deck = l["level"] > 0
        if l["level"] < 0 or (l["kind"] not in ("transport edge", "building edge") if deck else l["kind"] != "transport edge" or l["sort"] not in ("1", "4")):
            continue
        line, q = shapely.LineString(p), measured(p, 2.0)
        if deck:
            # On a deck the lines are its parapets and edges alike: those on the
            # carriageway's own outline are the ones that say how high it is.
            q = q[shapely.distance(rim, shapely.points(q[:, :2])) < 0.3]
        # (A deck's two carriageways lie side by side, and its edges are the outer ones.)
        reach = MODES["road"]["sheet"] + (4 if deck else 0)
        near = [c for c in some if c.line.distance(line) < reach]
        if not len(q) or not near:
            continue
        where = [c.locate(q[:, :2]) for c in near]
        far = np.stack([np.where((c.support[np.clip(np.round(w[0] / c.line.length * (len(c.s) - 1)).astype(int), 0, len(c.s) - 1)] == "deck") == deck, w[2], np.inf) + untold(c, w[0])
                        for c, w in zip(near, where)])
        for k, i in enumerate(far.argmin(0)):
            s, t, _ = (v[k] for v in where[i])
            if far[i, k] < reach and 0 < s < near[i].line.length:
                near[i].seen.append((float(s), float(t), float(q[k, 2]), 0.05, l["id"]))
                if deck:
                    lift.setdefault(id(near[i]), []).append((float(s), float(q[k, 2])))
    for c in some:
        up = (c.support == "deck") & ~(c.traced if c.traced is not None else np.zeros(len(c.s), bool))
        if id(c) in lift and up.any():
            # Decks lie side by side and over one another here: of all their edges, those
            # that lie on one way from end to end, as a street climbs.
            at = lambda s: np.clip(np.round(np.asarray(s) / c.line.length * (len(c.s) - 1)).astype(int), 0, len(c.s) - 1)
            o = np.array(lift[id(c)])
            xy = c.at(c.s)
            told = np.zeros(len(c.s), bool) if c.blank is None else c.blank | c.traced
            known = cover.rough(c)  # (not LiDAR's under a roof)
            firm = ~up & np.isfinite(known) & (told | ~shapely.contains_xy(over, *xy.T) & (cover.spread(c, xy) < SMEARED))
            z = way([(k, h, 1.0) for k, h in zip(at(o[:, 0]), o[:, 1])] + [(k, known[k], 2.0) for k in np.flatnonzero(firm)], len(c.s))
            c.seen = [v for v in c.seen if not up[at(v[0])] or abs(v[2] - z[at(v[0])]) < SAME]
            lift[id(c)] = [v for v in lift[id(c)] if abs(v[1] - z[at(v[0])]) < SAME]
            if not lift[id(c)]:
                del lift[id(c)]
    for c in some:
        if c.gaps and c.traced is not None:
            on = c.on if c.on is not None else np.zeros(len(c.s), bool)
            # (What trace.py solved replaces what was seen there, but a surveyed axis's own heights
            # on a deck: they are the deck's, as trace.py read them.)
            c.seen = [o for o in c.seen if not c.traced[min(int(round(o[0] / c.line.length * (len(c.s) - 1))), len(c.s) - 1)]
                      or str(o[4]).startswith("DI/") and c.support is not None and c.support[min(int(round(o[0] / c.line.length * (len(c.s) - 1))), len(c.s) - 1)] == "deck"]
            # (To both sides alike: nothing here tells of a lean. Only what trace.py has solved:
            # a stretch it could not is LiDAR's still, and under a roof that is no height.)
            known = cover.rough(c)
            c.seen += [(float(c.s[k]), t, float(known[k]), 0.1 if on[k] else 0.3, "traced") for k in np.flatnonzero(c.traced & np.isfinite(known))[::2] for t in (-1.5, 1.5)]
    for c in some:
        c.traced = c.traced if c.traced is not None else np.zeros(len(c.s), bool)
        c.blank = c.blank if c.blank is not None else np.zeros(len(c.s), bool)
        before = list(c.seen)  # (what it had to go on before this: a piece of it starts from that)
        # The top of a wall beside a street is filed as the street's edge too. In the open the
        # bare earth on the street's own axis tells: no street leans as much as that.
        s = np.array([o[0] for o in c.seen])
        if len(s):
            xy = c.at(s)
            k = np.clip(np.round(s / c.line.length * (len(c.s) - 1)).astype(int), 0, len(c.s) - 1)
            open_ = ~shapely.contains_xy(over, *xy.T) & (c.support[k] == "ground") & ~c.traced[k] & ~c.blank[k] & ~indoors(c, s)
            off = np.abs(np.array([o[2] for o in c.seen]) - cover.read(c, xy)) - 0.12 * np.abs([o[1] for o in c.seen])
            # (Under a deck, the way between the street's known ends.)
            astray = np.abs(np.array([o[2] for o in c.seen]) - c.rough[k]) > SAME
            c.seen = [o for o, bad in zip(c.seen, open_ & (off > 0.4) | c.blank[k] & astray) if not bad]
        told, known = np.array([o[0] for o in c.seen]), cover.rough(c)
        for k in np.flatnonzero(c.blank & np.isfinite(known))[::2]:
            if not len(told) or np.abs(told - c.s[k]).min() > 4:
                c.seen.append((float(c.s[k]), 0.0, float(known[k]), 0.3, "traced"))
        xy, up = c.at(c.s), c.support == "deck"
        # (Never under a deck, nor under a roof: a survey building, a covered or tunnel way, at any length.)
        ground = cover.heights(c, xy)
        free = ~shapely.contains_xy(over, *xy.T) & (cover.spread(c, xy) < 0.8) & (c.support == "ground") & ~c.traced & ~c.blank & np.isfinite(ground)
        c.seen += [(float(s), 0.0, float(z), 0.1, "ipr_lidar") for s, z, ok in zip(c.s, ground, free) if ok][::2]
        few = min(4, 1 + c.line.length / 5)
        up = up & ~c.traced
        # Under a roof LiDAR is not read: a surveyed track's stretch there that no heights of its
        # own lie around (beyond VERTEX of the first and last) is told by nothing. More than
        # SHORT of it is a fault, not a guess.
        roof = np.zeros(len(c.s), bool)
        if c.sources[0].startswith("DI/"):
            at = np.array([o[0] for o in own[id(c)]])
            far = (c.s < at.min() - VERTEX) | (c.s > at.max() + VERTEX) if len(at) else np.ones(len(c.s), bool)
            inside = indoors(c, c.s) & ~c.traced
            if (inside & far).sum() * c.line.length / max(len(c.s) - 1, 1) > SHORT:
                roof = inside
        why = c.unknown or ("too few heights on it" if len(c.seen) < few else "") or ("a deck no surveyed edge lies on" if up.any() and id(c) not in lift else "") or (
            UNDER if roof.any() else "")
        if not why:
            if up.any():
                o = sorted(lift[id(c)])
                c.rough[up] = np.interp(c.s[up], [v[0] for v in o], [v[1] for v in o])
                c.bare[up] = False
            continue
        if c.sources[0].startswith("DI/") and in_hall(c).mean() > 0.5:
            if yard_track(c, match):
                # A service track the survey has, mostly in a tunnel, a depot hall or a covered
                # yard: what of it is under cover is not drawn, and told in metres; what of it is
                # in the open is drawn and judged as any track is (owner, 23 December: E4).
                where = SERVICE_BORE if bored(c) else SERVICE_HALL
                inside = indoors(c, c.s)
                parts = hall_parts(c, inside)
                if not any(drawn for _, _, drawn in parts):
                    c.status, c.why = "not drawn", f"{why}: {where}, {metric(c.line.length)} m"
                    blind.append(c)
                    continue
                gone = [c]
                for n, (a, b, drawn) in enumerate(parts):
                    p = piece(c, a, b, f"{c.id}@{n}", before)
                    if drawn:
                        own[id(p)] = [(o[0] - a, *o[1:]) for o in own[id(c)] if a <= o[0] <= b]
                        found.append(p)
                        some.append(p)  # (judged as any route is, below)
                    else:
                        roof_m = min(float(np.diff(c.s).mean()) * (span(c, a, b) & inside).sum(), b - a)
                        p.status, p.why = "not drawn", f"{why}: {where}, {metric(b - a)} m" + (
                            f" ({metric(b - a - roof_m)} m of it in the open between, in pieces of {SHORT:.0f} m or less)" if b - a - roof_m > 0.5 else "")
                        blind.append(p)
                found[:] = [o for o in found if all(o is not g for g in gone)]
                continue
            # Running track under a roof: a fallback, or refused. (LiDAR is never read under cover.)
            why = f"{why}: running track under a roof"
        fell = c.status == "fallback"  # (already a fault, of trace.py's: it stays one)
        if not mend(c, why, up & (id(c) not in lift) | roof, own[id(c)], some, blind, cover, lone(c, own[id(c)]) & ~beside(c, some, own) if why.startswith(UNDER) and c.sources[0].startswith("DI/") else None):
            if c.aside:
                # (Out of the window's scope, said before it was solved (`routes`): not drawn,
                # and told with its metres, not refused.)
                c.status, c.why = "not drawn", f"{c.aside}, {metric(c.line.length)} m"
            blind.append(c)
        elif why == UNDER and yard_track(c, match) and not fell:
            # (Service track the survey has, partly in a hall or a covered yard: straight
            # across it, as service track the survey hasn't is fitted. Told, no fault.)
            c.status, c.fell = "unsurveyed", []
    decked_walks(found, data, lidar, areas, cover, [c for c in some if not c.unknown and all(c is not b for b in blind)], blind)
    found[:] = [o for o in found if all(o is not b for b in blind)]
    return blind


def decked_walks(found, data, lidar, areas, cover, streets, blind):
    """Heights for the footbridges (corridors of mode "walk", owner, 24 December), as a street's
    deck has them: the survey's edges on the deck (lines over the ground on the outline of a
    surface it has there: a bridge, raised pavement), and where the footbridge meets the ground
    or a street at each end (`landings`). Between them, straight. Never LiDAR on it or under it.
    One with neither an edge on its deck nor both ends is not drawn, and told with its metres
    (no fault: it lies on the land, as it did); so is one those heights put too low over, or
    too close under, what it crosses (`unclear`): the records contradict a deck there."""
    walks = [c for c in found if c.mode == "walk"]
    if not walks:
        return
    upper = areas.of("aloft", 1)
    edges = [measured(p, 2.0) for l in data["lines"] if l["level"] > 0 and l["kind"] in ("transport edge", "building edge") for p in gentle(l["pts"], 0.3)]
    edges = np.vstack([np.empty((0, 3)), *edges])
    ground = grounds(data, upper)
    plan = {}
    for c in walks:
        length = c.line.length
        reach = deck_half(c.tags) + 4
        lift = []
        # (Its own deck: a surface the survey has over the ground that carries most of it, or
        # DECK_RUN of it. Another deck's edges beside it or under it are not its own.)
        own = [g for g in upper if c.line.intersection(g).length >= min(0.5 * length, DECK_RUN)]
        rim = shapely.boundary(shapely.union_all(own)) if own else None
        if len(edges) and rim is not None:
            near = (shapely.distance(c.line, shapely.points(edges[:, :2])) < reach) & (shapely.distance(rim, shapely.points(edges[:, :2])) < 0.3)
            if near.any():
                s, t, _ = c.locate(edges[near, :2])
                lift = [(float(a), float(z)) for a, z in zip(s, edges[near, 2]) if 0 < a < length]
        plan[id(c)] = (lift, landings(c, data, lidar, cover, streets, ground, [g for g in upper if all(g is not o for o in own)]))
    # An end with no landing of its own on another footbridge (one the map joins to it there,
    # at its end or its side) is as high as that one is there, once that one has its heights:
    # footbridges joined as the map joins them are one structure. (First those that have their
    # heights from their own evidence, then, round by round, those that go on from them.)
    whys = {id(c): heights_of(c, *plan[id(c)]) for c in walks}
    done = {id(c) for c in walks if not whys[id(c)]}
    more = True
    while more:
        more = False
        for c in walks:
            if id(c) in done:
                continue
            lift, ends = plan[id(c)]
            ends = ends + joined_ends(c, ends, [o for o in walks if id(o) in done])
            whys[id(c)] = heights_of(c, lift, sorted(ends))
            if not whys[id(c)]:
                done.add(id(c))
                more = True
    for c in walks:
        if whys[id(c)]:
            c.status, c.why = "not drawn", f"a footbridge {whys[id(c)]}, {metric(c.line.length)} m"
            blind.append(c)
    # What it crosses, with the heights before the fit: a footbridge those put too low over a
    # route or a way under it, or too close under one over it, is not drawn, and told.
    # (One whose own deck the survey has, with both its ends, is as thin as THIN where only
    # that leaves the room: two measured heights say the deck is there. Otherwise a
    # footbridge's depth, as the fit and the mesh have it.)
    rest = [o for o in found if o.rough is not None and all(o is not b for b in blind)]
    for c in [c for c in walks if all(c is not b for b in blind)]:
        thin, c.depth = c.depth, None
        why = unclear(c, [o for o in rest if o is not c], data, cover, ground)
        if why and thin is not None:
            c.depth = thin
            why = unclear(c, [o for o in rest if o is not c], data, cover, ground)
        if why:
            c.status, c.why = "not drawn", f"a footbridge {why}, {metric(c.line.length)} m"
            blind.append(c)
    # A deck is drawn where the survey has it (its edges on the deck), or where something
    # passes under it: a route, or a way the map has below it (G2, 25 December). One with
    # neither, over a stream, a ditch or a bank only, lies on the land, as it did, and is told.
    left = [c for c in walks if all(c is not b for b in blind)]
    keep = [c for c in left if any(o[4] == "deck edge" for o in c.seen) or spans(c, [o for o in found if o is not c and all(o is not b for b in blind)], data)]
    for c in left:
        if all(c is not k for k in keep):
            c.status, c.why = "not drawn", f"a footbridge the survey has no deck for, over no route or way the map has under it, {metric(c.line.length)} m: it lies on the land"
            blind.append(c)
    # (Nor is one whose end is only as high as another footbridge that is not drawn.)
    gone = True
    while gone:
        gone = False
        out = {o.id for o in walks if any(o is b for b in blind)}
        for c in [c for c in walks if all(c is not b for b in blind)]:
            on = [o[4][len("end on "):] for o in c.seen if o[4].startswith("end on ") and o[4][len("end on "):] in out]
            if on:
                c.status, c.why = "not drawn", f"a footbridge with an end only on {on[0]}, which is not drawn, {metric(c.line.length)} m"
                blind.append(c)
                gone = True


def heights_of(c, lift, ends):
    """A footbridge's heights before the fit (`rough`, `seen`), from the survey's edges on its own
    deck (`lift`: [(station, height)]) and where it meets the ground, a street or another deck at
    its ends (`ends`: [(station, height, from what)]); "" once it has them, else why it has not.
    Where the survey has its deck and both its ends are known, it may be as thin as THIN under
    its surface (`Corridor.depth`)."""
    n, length = len(c.s), c.line.length
    at = lambda s: np.clip(np.round(np.asarray(s, float) / length * (n - 1)).astype(int), 0, n - 1)
    if lift and ends:
        # (Not an edge it could not climb to from where it meets the ground: another deck's,
        # over it or beside it.)
        g = c.grade or RAMP
        lift = [(a, z) for a, z in lift if all(abs(z - h) <= g * abs(a - e) + SAME for e, h, _ in ends)]
    if lift and ends and c.grade is None:
        # (Of all the edges near it, those that lie on one way from end to end, as a deck
        # comes down to where it meets the ground: not a deck over or under it.)
        z = way([(int(k), h, 1.0) for k, h in zip(at([v[0] for v in lift]), [v[1] for v in lift])] + [(int(at(e)), h, 2.0) for e, h, _ in ends], n)
        lift = [v for v in lift if abs(v[1] - z[at(v[0])]) < SAME]
    if not lift and len(ends) < 2:
        return f"with {'one end' if ends else 'no end'} on the ground or a street and no surveyed edge on its deck"
    if len(ends) == 2 and abs(ends[0][1] - ends[1][1]) > (c.grade or RAMP) * length + SAME:
        # (Ends further apart in height than it could climb: one of them is not where it is.)
        return f"whose ends are {abs(ends[0][1] - ends[1][1]):.1f} m apart in height over {metric(length)} m"
    o = sorted([(s, z) for s, z in lift] + [(e, h) for e, h, _ in ends])
    c.rough, c.bare = np.interp(c.s, [v[0] for v in o], [v[1] for v in o]), np.zeros(n, bool)
    c.seen = [(s, 0.0, z, 0.05, "deck edge") for s, z in lift] + [(e, 0.0, h, 0.1, why) for e, h, why in ends]
    # (It may be thin only where its own deck's edges and both its ends pin it: an end in the
    # air is not evidence that it clears what is under it. Whether it is: `decked_walks`.)
    c.depth = THIN if lift and len(ends) == 2 else None
    return ""


def joined_ends(c, ends, others):
    """For each end of footbridge `c` with no landing in `ends`, on another footbridge with its
    heights (`others`, within JOIN of its axis, at its end or its side): [(station, that one's
    height there, "end on" it)]."""
    out = []
    for e in (0.0, float(c.line.length)):
        if any(abs(e - x[0]) < 1e-6 for x in ends):
            continue
        here = shapely.Point(c.at(np.array([e]))[0])
        on = sorted((o.line.distance(here), k) for k, o in enumerate(others) if o.line.distance(here) < JOIN)
        if on:
            o = others[on[0][1]]
            out.append((e, float(np.interp(o.line.project(here), o.s, o.rough)), f"end on {o.id}"))
    return out


def spans(c, others, data):
    """Whether footbridge `c` passes over something between its ends: a route (`others`), or a
    way the map has below it (a street, a path or a track at a lower layer, not on a bridge,
    nor in a tunnel or under a roof) that does not go on from it."""
    inside = lambda s: END < s < c.line.length - END
    for o in others:
        if o.mode == "walk" and shapely.distance(c.line, shapely.points(o.at(np.array([0.0, o.line.length])))).min() < JOIN:
            continue  # (another footbridge that goes on from it, at its end or its side)
        x = c.line.intersection(o.line)
        if any(inside(c.line.project(shapely.Point(xy))) for xy in shapely.get_coordinates(x)):
            return True
    top = c.bridges[0][2] if c.bridges else 1
    for w in data["ways"]:
        t = w["tags"]
        if len(w["pts"]) < 2 or w["id"] in c.sources or not (t.get("highway") or t.get("railway")):
            continue
        if roofed(t) or below(t) or t.get("bridge", "no") != "no" or layer(t) >= top:
            continue
        g = shapely.LineString(w["pts"][:, :2])
        x = g.intersection(c.line)
        if x.is_empty or shapely.distance(c.line, shapely.points(w["pts"][[0, -1], :2])).min() < JOIN:
            continue
        if any(inside(c.line.project(shapely.Point(xy))) for xy in shapely.get_coordinates(x)):
            return True
    return False


def grounds(data, upper):
    """The survey's heights on the ground's level that a footbridge's landing, or a way under
    it, takes before LiDAR: its transport edges (kerbs, the edges of paths and steps, on their
    gentle runs, where a vertex is near) and its track axes. Not one inside a surface the
    survey has over the ground or on its rim (within 0.3 m): a deck's edge recorded at the
    ground's level. [n, 3]."""
    p = [measured(q, 1.0) for l in data["lines"] if l["level"] == 0 and l["kind"] == "transport edge" for q in gentle(l["pts"], 0.3)]
    p += [r["pts"][np.isfinite(r["pts"][:, 2])] for r in data.get("rails", ())]
    p = np.vstack([np.empty((0, 3)), *[q[:, :3] for q in p if len(q)]])
    if len(p) and upper:
        inner = shapely.union_all(upper).buffer(0.3)
        p = p[~shapely.intersects_xy(inner, *p[:, :2].T)] if not inner.is_empty else p
    return p


def unclear(c, others, data, cover, ground):
    """Why footbridge `c`'s heights before the fit put it too low over what it crosses between
    its ends, or too close under what crosses over it, or "": a route (`others`), as high as
    that has it, with what must be free over it (posted, or its mode's) and the deck's own
    structure; a mapped way with no profile of its own the map puts below it (a lower layer,
    not a bridge), as high as the survey has it beside it past the deck, else the open ground
    there (never under the deck), with a walker's room. The fit would push the one under it
    down, or make the deck climb off its evidence, or fall back: the records contradict a deck
    there."""
    length = c.line.length
    ends = [(o[0], o[2]) for o in c.seen if o[4] != "deck edge"]
    straight = lambda s: float(np.interp(s, c.s, c.rough))
    if len(ends) == len(c.seen) == 2:
        # (Nothing on its deck: over a street or a track it may rise from its ends, as stairs
        # climb with steps on it (STEPS), as a ramp anyone can walk without (HUMP); the fit lifts
        # it there to the room that route needs. Over a way with no profile of its own, which the
        # fit does not know, or another footbridge, only with steps.)
        rise = c.grade or HUMP
        climb = lambda s: max(straight(s), min(h + rise * abs(s - e) for e, h in ends))
        zc = climb if c.grade is not None else straight
    else:
        climb = zc = straight
    inside = lambda s: END < s < length - END
    for o in others:
        x = c.line.intersection(o.line)
        if x.is_empty:
            continue
        z = o.rough if o.mode == "walk" else cover.rough(o)
        ok = np.isfinite(z)
        for xy in shapely.get_coordinates(x):
            sa, so = c.line.project(shapely.Point(xy)), o.line.project(shapely.Point(xy))
            if not inside(sa):
                continue
            if not ok.any():
                return f"over {o.id}, which nothing gives a height there"
            h, zo = zc(sa), float(np.interp(so, o.s[ok], z[ok]))
            if o.mode == "walk" and not END < so < o.line.length - END and abs(h - zo) < LEVEL:
                continue  # (another footbridge's end on it, at its height: where they join, not a crossing)
            if h >= zo and o.mode != "walk":
                h = climb(sa)  # (over a street or a track: as high as it may rise there)
            need = o.free(so) + c.need["depth"] if h >= zo else c.free(sa) + o.need["depth"]
            if abs(h - zo) < need:
                return f"{abs(h - zo):.1f} m {'over' if h >= zo else 'under'} {o.id}, where {need:.1f} m is needed"
    routed = set(c.sources) | {w for o in others for w in o.sources} | {w for o in others for a in o.sources for w in cover.match["axes"].get(a, {})}
    tree = cKDTree(ground[:, :2]) if len(ground) else None
    top = c.bridges[0][2] if c.bridges else 1
    half = deck_half(c.tags)
    for w in data["ways"]:
        t = w["tags"]
        if len(w["pts"]) < 2 or w["id"] in routed or not (t.get("highway") or t.get("railway")):
            continue
        if roofed(t) or below(t) or t.get("bridge", "no") != "no" or layer(t) >= top:
            continue
        g = shapely.LineString(w["pts"][:, :2])
        x = g.intersection(c.line)
        if x.is_empty or shapely.distance(c.line, shapely.points(w["pts"][[0, -1], :2])).min() < JOIN:
            continue  # (one that goes on from it is where it comes down, not under it)
        for xy in shapely.get_coordinates(x):
            sa = c.line.project(shapely.Point(xy))
            if not inside(sa):
                continue
            sw = g.project(shapely.Point(xy))
            st = np.arange(max(sw - 12.0, 0.0), min(sw + 12.0, g.length) + 0.01, 0.5)
            q = shapely.get_coordinates(shapely.line_interpolate_point(g, st))
            d = shapely.distance(c.line, shapely.points(q))
            q = q[(d > half + 0.5) & (d < half + 8.0)]
            h = np.full(len(q), np.nan)
            if tree is not None and len(q):
                dd, k = tree.query(q, distance_upper_bound=1.5)
                h = np.where(np.isfinite(dd), ground[np.minimum(k, len(ground) - 1), 2], np.nan)
            if len(q) and not np.isfinite(h).any():
                h = cover.heights(c, q)  # (the open ground past the deck: NaN under any cover)
            if not np.isfinite(h).any():
                return f"over {w['id']}, which nothing gives a height beside it"
            gap, need = zc(sa) - float(np.nanmedian(h)), MODES["walk"]["high"] + c.need["depth"]
            if gap < need:
                return f"{gap:.1f} m over {w['id']}, where {need:.1f} m is needed"
    return ""


def landings(c, data, lidar, cover, streets, ground, decks=()):
    """Where a footbridge (`c`) meets the ground or a street at each end: [(its station, height,
    from what)]. A street it ends on (JOIN): as high as that street is there, before the fit.
    A surface the survey has over the ground it ends on, not its own (`decks`): that deck's
    edges at its end. Another bridge the map has (`decked`): none. Otherwise the ground it comes
    down onto, along the ways that go on from its end (or straight on), to LANDING[1] past it:
    the survey's heights there on the ground's level (`ground`), the survey winning on open
    ground where it has a line; only where it has none, LiDAR LANDING past it where nothing is
    over it, nor a roof, a building or any deck (`Cover`), nor a wall's smear (SHEER). A straight
    line through what is read, back to the end, no steeper than STEPS (as steps come down from
    it). Never under the deck."""
    out, own = [], set(c.sources)
    others = [w for w in data["ways"] if len(w["pts"]) > 1 and w["id"] not in own and (w["tags"].get("highway") or w["tags"].get("railway"))]
    tree = STRtree([shapely.LineString(w["pts"][:, :2]) for w in others]) if others else None
    d = np.arange(LANDING[0], LANDING[1] + 0.5, 1.0)
    side = deck_half(c.tags) + 1.0
    rims = [measured(p, 1.0) for l in data["lines"] if l["level"] > 0 and l["kind"] == "transport edge" for p in gentle(l["pts"], 0.3)]
    rims = np.vstack([np.empty((0, 3)), *rims])

    def line_fit(r, h):
        """The height at the end of a straight line through (distance past it, height)."""
        if len(r) == 1 or np.ptp(r) < 0.5:
            return float(np.median(h))
        slope, base = np.polyfit(r, h, 1)
        if abs(slope) > STEPS:
            slope = np.sign(slope) * STEPS
            base = float(np.median(h - slope * r))
        return float(base)
    for e in (0.0, float(c.line.length)):
        p = c.at(np.array([e]))
        here = shapely.Point(p[0])
        z, why = np.nan, ""
        for o in streets:
            if o.line.distance(here) < JOIN:
                # (Its height where it is known: not LiDAR's under any cover, this deck's too;
                # between, straight, as `settle` has it.)
                h, at = cover.rough(o), o.locate(p)[0][0]
                ok = np.isfinite(h) & (np.abs(o.s - at) < LANDING[1] + 4)
                if ok.any():
                    z, why = float(np.interp(at, o.s[ok], h[ok])), f"end on {o.id}"
                    break
        if not np.isfinite(z) and len(rims):
            # (On another surface the survey has over the ground: that deck's height at its end.)
            on = [g for g in decks if g.distance(here) < JOIN]
            if on:
                k = (np.hypot(*(rims[:, :2] - p[0]).T) < side + 2.0) & (shapely.distance(shapely.boundary(shapely.union_all(on)), shapely.points(rims[:, :2])) < 0.3)
                if k.any():
                    z, why = float(np.median(rims[k, 2])), "end on a deck"
        # (An end on another bridge, or any deck the map has, is on that, whose height is not
        # the ground's: it has no landing.)
        aloft = [k for k in (tree.query(here, predicate="dwithin", distance=JOIN) if tree is not None else ()) if others[k]["id"] in decked(data)]
        if not np.isfinite(z) and not aloft:
            inward = c.at(np.array([min(e + 2.0, c.line.length) if e == 0 else max(e - 2.0, 0.0)]))[0] - p[0]
            out_ = -inward / max(np.hypot(*inward), 1e-9)
            ways = [p[0] + np.outer(d, out_)]
            for k in (tree.query(here, predicate="dwithin", distance=JOIN) if tree is not None else ()):
                g = shapely.LineString(others[k]["pts"][:, :2])
                s0 = g.project(here)
                for sign in (1, -1):
                    # (Along it, on it: not past its far end, nor counted from that end.)
                    s = s0 + sign * d
                    s = s[(s >= 0) & (s <= g.length)]
                    if len(s) < 2:
                        continue
                    q = shapely.get_coordinates(shapely.line_interpolate_point(g, s))
                    if (np.hypot(*(q - p[0]).T) > LANDING[0] - 0.5).all() and ((q[-1] - p[0]) @ out_) > 0:
                        ways.append(q)
            # The survey first: its heights on the ground's level beside each way on, from the
            # end to ASHORE past it, the nearest counting most.
            best = None
            near = ground[np.hypot(*(ground[:, :2] - p[0]).T) < ASHORE + side] if len(ground) else ground
            if len(near):
                # (Past the end, not beside its deck or under it, short of its end: that is a
                # lower level the deck passes over, not where it comes down.)
                st = shapely.line_locate_point(c.line, shapely.points(near[:, :2]))
                near = near[~((st > 0.5) & (st < c.line.length - 0.5) & (shapely.distance(c.line, shapely.points(near[:, :2])) < side))]
            for q in ways if len(near) else ():
                path = shapely.LineString(np.vstack([p, q]))
                pts = shapely.points(near[:, :2])
                r = shapely.line_locate_point(path, pts)
                k = (shapely.distance(path, pts) < side) & (r <= ASHORE)
                if k.any() and (best is None or k.sum() > best[0]):
                    w, h = 1 / (0.5 + r[k]), near[k, 2]
                    o = np.argsort(h)
                    best = (int(k.sum()), float(h[o][np.searchsorted(np.cumsum(w[o]), w.sum() / 2)]))
            if best is not None:
                z, why = best[1], "survey landing"
            else:
                for q in ways:
                    h = cover.heights(c, q)
                    h[lidar.at(q, lidar.range) >= SHEER] = np.nan
                    ok = np.isfinite(h)
                    if ok.sum() >= 2 and (best is None or ok.sum() > best[0]):
                        best = (int(ok.sum()), line_fit(np.hypot(*(q - p[0]).T)[ok], h[ok]))
                if best is not None:
                    z, why = best[1], "landing"
        if np.isfinite(z):
            out.append((e, z, why))
    return out


def hall_parts(c, inside):
    """A corridor's stretches under cover and in the open, per metre `inside`: [(from, to,
    whether it is drawn)]. A stretch in the open of SHORT or less is too short to fit, and
    goes with the cover beside it; so does one at an end."""
    cuts = np.flatnonzero(np.diff(np.r_[False, ~inside, False].astype(int)))
    open_ = [(float(c.s[a]), float(c.s[b - 1])) for a, b in zip(cuts[::2], cuts[1::2])]
    open_ = [(a, b) for a, b in open_ if b - a > SHORT]
    out, at = [], 0.0
    for a, b in open_:
        if a - at > 1e-6:
            out.append((at, a, False))
        out.append((a, b, True))
        at = b
    if c.line.length - at > 1e-6:
        out.append((at, float(c.line.length), False))
    return out


def piece(c, a, b, name, seen=None):
    """The stretch of corridor `c` from `a` to `b` m along it, as a corridor of its own named
    `name`, with what `c` has of it (its observations: `seen`, or `c.seen`)."""
    p = Corridor(name, c.mode, shapely.ops.substring(c.line, a, b), c.sources, c.tags, unknown=c.unknown, status=c.status, why=c.why)
    carry(c, p, a)
    p.seen = [(o[0] - a, *o[1:]) for o in (c.seen if seen is None else seen) if a <= o[0] <= b]
    k = np.clip(np.round((p.s + a) / c.line.length * (len(c.s) - 1)).astype(int), 0, len(c.s) - 1)
    for name_ in ("on", "support", "traced", "blank", "bare", "held"):
        v = getattr(c, name_)
        setattr(p, name_, v[k].copy() if v is not None and len(v) == len(c.s) else None)
    p.rough = np.interp(p.s + a, c.s, c.rough) if c.rough is not None else None
    for name_ in ("bridges", "gaps", "signs"):
        setattr(p, name_, [(max(u - a, 0.0), min(v - a, b - a), w) for u, v, w in getattr(c, name_) if v > a and u < b])
    return p


def mend(c, why, untold, own, some, blind, cover, alone=None):
    """A fallback for a corridor `observe` can't solve: solved again without what it lacks, by
    a general rule, and told as a fault (`fall`). Whether that could be done.
    - A surveyed axis with two heights of its own or more: where nothing else tells, they do.
    - A deck no surveyed edge lies on, or a roof: straight between the heights it has off it.
    - Too few heights: its ends are as high as the streets it meets there.
    `alone`: where, of its stations, neither its own heights (`lone`) nor those of a track beside
    it (`beside`) tell it. Under a roof (UNDER), solved on its own heights, it is told of these
    only, or of nothing where they are SHORT or less. Nor is it told of what lies under a deck
    between heights on both sides near enough to tell it (`Corridor.held`), as a street is not
    there. For any other reason it is told as ever. Its heights are the same, told or not.
    Every height it takes is one `cover` lets it read (`Cover.rough`): none is LiDAR's under a
    roof; with none, the end, or the stretch, is unknown."""
    k = lambda s: np.clip(np.round(np.asarray(s, float) / c.line.length * (len(c.s) - 1)).astype(int), 0, len(c.s) - 1)
    # (Told of what it has no height on; of all of it where that is the reason: too few heights, or out of scope.)
    whole = why.startswith("too few heights") or bool(c.aside)
    held = c.held if c.held is not None and why.startswith(UNDER) else np.zeros(len(c.s), bool)
    much = lambda gone: whole or gone.sum() * c.line.length / max(len(c.s) - 1, 1) > SHORT or not (held.any() or alone is not None)
    if len(own) >= 2:
        if c.unknown:
            untold = untold | c.traced
        at, z = np.array([o[0] for o in own]), np.array([o[2] for o in own])
        c.rough[untold] = np.interp(c.s[untold], at, z)
        c.bare[untold] = False
        c.seen = [o for o in c.seen if not untold[k(o[0])] and not str(o[4]).startswith("DI/")] + own
        c.unknown = ""
        gone = untold & ~held if alone is None else untold & ~held & alone
        if much(gone):
            fall(c, f"{why}: solved on its own surveyed heights", None if whole else runs(c, gone))
        return True
    if c.unknown:
        return False
    if untold.any():
        known = cover.rough(c)
        off = ~untold & np.isfinite(known)
        if not off.any():
            return False
        c.rough[untold] = np.interp(c.s[untold], c.s[off], known[off])
        c.bare[untold] = False
        c.seen += [(float(c.s[n]), 0.0, float(c.rough[n]), 0.3, "traced") for n in np.flatnonzero(untold)[::2]]
        gone = untold & ~held
        if much(gone):
            fall(c, f"{why}: straight between the heights it has off it", None if whole else runs(c, gone))
    if len(c.seen) < min(4, 1 + c.line.length / 5):
        for e in (0.0, c.line.length):
            p = c.at(np.array([e]))
            for o in some:
                if o is not c and not any(o is b for b in blind) and not o.unknown and o.line.distance(shapely.Point(p[0])) < JOIN:
                    z = float(cover.rough(o, o.locate(p)[0], c, p)[0])
                    if np.isfinite(z):
                        c.seen.append((e, 0.0, z, 0.1, f"end on {o.id}"))
                        break
        if not c.seen:
            return False
        fall(c, f"{why}: {len(c.seen)} heights, its ends from the streets it meets")
    return True


def track_class(tags):
    """What a mapped track is, by its tags alone: "tunnel", "covered" (a depot hall, a covered
    yard), "service" (spurs, yards, sidings: the survey draws no axis for them) or "running".
    (Under cover first: `track_use` tells service from running there too.)"""
    if tags.get("tunnel", "no") != "no":
        return "tunnel"
    if any(tags.get(k, "no") != "no" for k in ("covered", "indoor")) or tags.get("location") in ("indoor", "underground"):
        return "covered"
    return track_use(tags)


def track_use(tags):
    """"service" (spurs, yards, sidings, depot track) or "running", under cover or not."""
    return "service" if tags.get("service") else "running"


def yard_track(c, match):
    """Whether the mapped track on a surveyed axis is service track (a depot's, a yard's): the
    track `matched` puts on the axis itself decides, and any running track along it (more than
    SHORT of it) makes it running. No mapped track on it: it can't be said to be, so it is not."""
    on = {"service": 0.0, "running": 0.0}
    for a in c.sources:
        for w, m in match["axes"].get(a, {}).items():
            on[track_use(match["tags"][w])] += m
    return on["running"] <= SHORT and on["service"] > 0


ALONG = 20.0     # degrees: the most a mapped track turns from an axis it runs along


def matched(data):
    """Which stretch of each mapped track is on which surveyed axis of its mode, one to one: an
    axis is one track, so it carries one mapped way at each station. Each axis takes the mapped
    way that runs along it best (the least lateral offset and turn over their overlap, then the
    longest overlap). A way beside an axis another way has taken is not on it, however near,
    but for where it is within the track's own half width of it (a turnout: one track there).
    {"ways": {way: (stations 1 m apart, on an axis there)}, "axes": {axis: {way: metres}},
    "tags": {way: tags}, "beside": {way: stations off an axis only because another way has
    taken it, parallel to it (within PARALLEL)}}."""
    out = {"ways": {}, "axes": {}, "tags": {}, "beside": {}}
    for mode in ("rail", "tram"):
        axes = [(r["id"], shapely.LineString(r["pts"][:, :2])) for r in data["rails"] if r["mode"] == mode and len(r["pts"]) > 1]
        ways = [w for w in data["ways"] if w["tags"].get("railway") == mode and len(w["pts"]) > 1]
        tree = STRtree([g for _, g in axes]) if axes else None
        pairs = {}
        for w in ways:
            line = shapely.LineString(w["pts"][:, :2])
            s = np.linspace(0, line.length, max(int(np.ceil(line.length)) + 1, 2))
            out["ways"][w["id"]], out["tags"][w["id"]] = (s, np.zeros(len(s), bool)), w["tags"]
            if tree is None:
                continue
            p = shapely.line_interpolate_point(line, s)
            u = shapely.get_coordinates(shapely.line_interpolate_point(line, np.minimum(s + 0.5, line.length))) - shapely.get_coordinates(shapely.line_interpolate_point(line, np.maximum(s - 0.5, 0)))
            n, a = tree.query(p, predicate="dwithin", distance=OFF)
            for k in np.unique(a):
                i = n[a == k]
                g = axes[k][1]
                sa = shapely.line_locate_point(g, p[i])
                v = shapely.get_coordinates(shapely.line_interpolate_point(g, np.minimum(sa + 0.5, g.length))) - shapely.get_coordinates(shapely.line_interpolate_point(g, np.maximum(sa - 0.5, 0)))
                cos = np.abs((u[i] * v).sum(1)) / np.maximum(np.hypot(*u[i].T) * np.hypot(*v.T), 1e-9)
                turn = np.degrees(np.arccos(np.clip(cos, 0, 1)))
                d = shapely.distance(g, p[i])
                ok = turn < ALONG
                if ok.any():
                    pairs[w["id"], k] = (float(d[ok].mean() + 0.1 * turn[ok].mean()), -int(ok.sum()), i[ok], sa[ok], d[ok], turn[ok])
        owner, half = {}, MODES[mode]["half"]
        for (wid, k), (_, _, i, sa, d, turn) in sorted(pairs.items(), key=lambda kv: (kv[1][0], kv[1][1], kv[0][0], kv[0][1])):
            on = out["ways"][wid][1]
            for n, b, e, a in zip(i, np.round(sa).astype(int), d, turn):
                if on[n]:
                    continue
                if owner.get((k, b), wid) != wid:
                    on[n] = e < half
                    if not on[n] and a < PARALLEL:
                        out["beside"].setdefault(wid, set()).add(int(n))
                    continue
                on[n] = True
                for q in (b - 1, b, b + 1):  # (no other way slips in between two of its stations)
                    owner.setdefault((k, q), wid)
                got = out["axes"].setdefault(axes[k][0], {})
                got[wid] = got.get(wid, 0.0) + 1.0
    return out


def off_axis(w, match):
    """The pieces of a mapped track that `matched` put on no axis, longer than SHORT, and the
    points where they leave an axis the way is on: ([pieces], [(x, y)])."""
    line = shapely.LineString(w["pts"][:, :2])
    s, on = match["ways"][w["id"]]
    cut = np.flatnonzero(np.diff(np.r_[False, ~on, False].astype(int)))
    out, joins = [], []
    for a, b in zip(cut[::2], cut[1::2]):
        lo, hi = s[a - 1] if a else 0.0, s[min(b, len(s) - 1)]
        if hi - lo > SHORT:
            out.append(shapely.ops.substring(line, lo, hi))
            joins += [shapely.get_coordinates(line.interpolate(v))[0] for v, at in ((lo, a > 0), (hi, b < len(s))) if at]
    return out, joins


def on_deck_beside(c, surveyed):
    """How high, at each station of mapped track `c`, the nearest surveyed track of its mode is that
    lies on a deck within ASTRAY beside it; NaN where none does."""
    best, z = np.full(len(c.s), ASTRAY), np.full(len(c.s), np.nan)
    for o in surveyed:
        if o.mode == c.mode:
            s, _, d = o.locate(c.at(c.s))
            n = np.clip(np.round(s / o.line.length * (len(o.s) - 1)).astype(int), 0, len(o.s) - 1)
            on = (d < best) & (o.support[n] == "deck")
            best[on], z[on] = d[on], o.rough[n[on]]
    return z


def beneath_it(c, deck, open_, surveyed):
    """The stations of a mapped track with no surveyed axis that lie in a surveyed deck's outline
    (`deck`) and under it, not on it: where the surveyed tracks on that deck are higher than this
    one could climb to, or fall to, from the open ground it comes from (`open_`: its height where
    it is in the open and clear of every deck, or NaN). The map does not have it on a bridge there."""
    out = np.zeros(len(c.s), bool)
    known = np.flatnonzero(np.isfinite(open_) & ~deck)
    if not deck.any() or not len(known):
        return out
    beside = on_deck_beside(c, surveyed)
    for a, b in runs(c, deck):
        k = np.flatnonzero((c.s >= a) & (c.s <= b))
        high = beside[k][np.isfinite(beside[k])]
        if len(high):
            near = known[np.abs(c.s[known][:, None] - c.s[k][None]).min(1).argmin()]
            out[k] = abs(np.median(high) - open_[near]) > APART + STEEP * np.abs(c.s[k] - c.s[near]).max()
    return out


def unsurveyed(found, data, lidar, over, areas, match=None, cover=None):
    """The mapped tracks no surveyed axis of their mode is on (`matched`), as corridors of their
    own, and what became of every mapped track: (corridors, {way: ledger}, {way: (why not
    drawn, what of it is not drawn)}, [running track nothing tells the height of]).
    - Service track is fitted to open-ground LiDAR, its ends pinned to the axes it leaves
      ("unsurveyed": the survey never draws it, so that is no fault).
    - Running track is drawn the same way, but from the heights of a parallel axis of the same
      kind of structure where one is near ("fallback": the survey or the map is out of date).
      In a tunnel, covered or through a surveyed building it is drawn under cover ("covered"
      support, as a surveyed bore is) from its pins and witnesses alone; with neither it is
      refused (the last list: blind, as `observe`'s are).
    - Service track in a tunnel, covered or in a surveyed building (a depot hall, a covered
      yard) is not drawn, and told.
    - A whole mapped track of SHORT or less that no axis is on goes with the tracks it goes on
      into (`stubs`); what is left of it is service track not drawn, or running track drawn
      as a fallback. None is told solved on an axis it has not got.
    LiDAR is not read on a deck, under cover (`Cover`: a building, a hall, a covered or tunnel
    way, at any length), nor where it smears a step; nor is an axis's height where it is
    LiDAR's under the axis's cover (`Cover.rough`)."""
    match = match or matched(data)
    cover = cover or Cover(data, areas, match, lidar)
    cover.lidar = cover.lidar or lidar
    offs = {w["id"]: off_axis(w, match) for w in data["ways"] if w["tags"].get("railway") in ("rail", "tram") and len(w["pts"]) > 1}
    chained = stubs(data, match, offs)
    houses = [shapely.union_all([g for (kind, _), gs in areas.by.items() if kind == "building" for g in gs])]
    shapely.prepare(houses[0])
    raised = areas.union("rail", 1)  # (the survey's own track on a deck)
    shapely.prepare(raised)
    axes = {m: shapely.union_all([shapely.LineString(r["pts"][:, :2]) for r in data["rails"] if r["mode"] == m and len(r["pts"]) > 1]) for m in ("rail", "tram")}
    ledger, absent, pieces, tags, roofed, roofs, aside, joins, lost = {}, {}, {}, {}, {}, {}, {}, {}, []
    for w in data["ways"]:
        mode = w["tags"].get("railway")
        if mode not in ("rail", "tram") or len(w["pts"]) < 2:
            continue
        kind = track_class(w["tags"])
        off, leaves = offs[w["id"]]
        if w["id"] in chained:
            off = [shapely.LineString(w["pts"][:, :2])]
        if not off:
            ledger[w["id"]] = "solved on its surveyed axis"
            continue
        metres, use = sum(p.length for p in off), track_use(w["tags"])
        # (How much of that the old rule, any axis of its mode within OFF, had told solved:
        # alongside another track's axis, which carries that track and not this one.)
        s, on = match["ways"][w["id"]]
        beside = float(np.diff(s).mean()) * len([n for n in match["beside"].get(w["id"], ()) if not on[n]])
        if use == "service" and kind in ("tunnel", "covered"):
            # (The rule for service track under cover of the map's own: never drawn, told in metres.)
            ledger[w["id"]] = f"not drawn: {SERVICE_BORE if kind == 'tunnel' else SERVICE_HALL}, {metric(metres)} m with no surveyed axis"
            absent[w["id"]] = (ledger[w["id"]], shapely.MultiLineString(off))
            continue
        if use == "service":
            # (In the open it is drawn; in a building it is not, nor an open piece of SHORT or
            # less between buildings: too short to fit. Either is told, in metres, at any length.)
            parts = [q for p in off for q in shapely.get_parts(p.difference(houses[0])) if q.geom_type == "LineString"]
            # (A short track that goes on into others is drawn with them.)
            fits = lambda q: q.length > SHORT or chained.get(w["id"])
            drawn, short = [q for q in parts if fits(q)], [q for q in parts if not fits(q)]
            inside = shapely.MultiLineString(off).intersection(houses[0])
            said = [f"{metric(inside.length)} m in a surveyed building"] if inside.length > 0.05 else []
            said += [f"{metric(sum(q.length for q in short))} m in the open{' between' if said else ''}, in pieces of {SHORT:.0f} m or less"] if sum(q.length for q in short) > 0.05 else []
            if said:
                absent[w["id"]] = (f"not drawn: service track, {', '.join(said)}", shapely.union_all([inside, *short]))
        else:
            # (Running track is never left out: under cover it is drawn as a bore is.)
            drawn = off
            roof = shapely.MultiLineString(off) if kind in ("tunnel", "covered") else shapely.MultiLineString(off).intersection(houses[0])
            if roof.length > SHORT:
                roofed[w["id"]] = roof
        if kind in ("tunnel", "covered"):
            roofs[w["id"]] = shapely.MultiLineString(off)
        status = "unsurveyed" if use == "service" else "fallback"
        for q in drawn:
            pieces.setdefault((mode, status), []).append((w["id"], shapely.get_coordinates(q)))
        tags[w["id"]], aside[w["id"]] = w["tags"], beside
        joins[w["id"]] = leaves
        if not drawn and w["id"] in absent:
            ledger[w["id"]] = absent[w["id"]][0]
            continue
        ledger[w["id"]] = (f"unsurveyed: {kind} track fitted to open-ground LiDAR, no surveyed axis" if status == "unsurveyed" else
                           f"FALLBACK: running track, {metres:.0f} m of it off its surveyed axis" + (
                               f", {beside:.0f} m of that beside another track's axis" if beside > SHORT else "")) + (f"; {absent[w['id']][0]}" if w["id"] in absent else
                                                                                                      f"; {roofed[w['id']].length:.0f} m of it under cover" if w["id"] in roofed else "")
    surveyed = [c for c in found if c.mode in ("rail", "tram") and c.sources[0].startswith("DI/") and c.rough is not None]
    out = []
    for (mode, status), parts in sorted(pieces.items()):
        for pts, ids in chains(parts):
            c = Corridor("+".join(ids), mode, shapely.LineString(pts[:, :2]), ids, tags[ids[0]], status=status, why="service track fitted to open-ground LiDAR, no surveyed axis")
            xy = c.at(c.s)
            # (On a mapped bridge it is on a deck; under a deck LiDAR can't see it, but it is on the ground.)
            deck, hidden_ = shapely.contains_xy(raised, *xy.T), shapely.contains_xy(over, *xy.T)
            bridged = np.zeros(len(c.s), bool)
            for i in ids:
                if tags[i].get("bridge", "no") != "no":
                    s = c.locate(next(w["pts"] for w in data["ways"] if w["id"] == i))[0]
                    bridged |= span(c, s.min(), s.max())
            # (Its own height in the open: read clear of every deck, further off than a mapped line
            # strays. Beside one it may be on it all the same.)
            off = shapely.distance(raised, shapely.points(xy)) if not raised.is_empty else np.full(len(xy), np.inf)
            open_ = np.where(hidden_ | (off < ASTRAY) | (cover.spread(c, xy) >= SMEARED), np.nan, cover.heights(c, xy))
            deck = deck & ~beneath_it(c, deck & ~bridged, open_, surveyed) | bridged
            # (Under cover: in a tunnel, covered, in a building. LiDAR has the roof or the street there.)
            roof = ~deck & (shapely.distance(shapely.union_all([roofed[i] for i in ids if i in roofed]), shapely.points(xy)) < 0.5
                            if any(i in roofed for i in ids) else np.zeros(len(c.s), bool))
            witness = np.zeros(len(c.s), bool)
            if status == "fallback":
                d = float(np.median(shapely.distance(axes[mode], shapely.points(xy)))) if not axes[mode].is_empty else np.inf
                c.why = (f"running track {d:.1f} m off its surveyed axis" if d <= ASTRAY else "running track with no surveyed axis") + (
                    ", beside another track's axis" if any(aside[i] > SHORT for i in ids) else "") + (
                    f", {float(np.diff(c.s).mean()) * roof.sum():.0f} m of it under cover" if roof.any() else "")
                # Survey wins: a parallel axis on the same kind of structure is the witness.
                for b in surveyed if d <= ASTRAY else ():
                    if b.mode != mode:
                        continue
                    sb, _, gap = b.locate(xy)
                    zb = cover.rough(b, sb, c, xy)  # (not LiDAR's under the axis's roof, nor under this track's)
                    u = np.gradient(xy, axis=0)
                    v = np.gradient(b.at(np.clip(sb, 0, b.line.length)), axis=0)
                    turn = np.degrees(np.arccos(np.clip(np.abs((u * v).sum(1)) / np.maximum(np.hypot(*u.T) * np.hypot(*v.T), 1e-9), 0, 1)))
                    kb = np.clip(np.round(sb / b.line.length * (len(b.s) - 1)).astype(int), 0, len(b.s) - 1)
                    ok = (gap <= ASTRAY + 1) & (turn < PARALLEL) & ((b.support[kb] == "deck") == deck) & ((b.support[kb] == "covered") == roof) & ~witness & np.isfinite(zb)
                    c.seen += [(float(c.s[n]), 0.0, float(zb[n]), 0.05, b.id) for n in np.flatnonzero(ok)[::2]]
                    witness |= ok
            ground = cover.heights(c, xy)  # (only where it is `sure`: in the open)
            # (LiDAR has the roof in a surveyed building, in a hall, and on a covered or tunnel
            # way: never read there, at any length.)
            heard = cover.heights(c, xy)
            indoor = ~np.isfinite(heard) | (shapely.distance(shapely.union_all([roofs[i] for i in ids if i in roofs]), shapely.points(xy)) < 0.5
                                            if any(i in roofs for i in ids) else False)
            sure = ~deck & ~hidden_ & ~roof & ~indoor & ~witness & (cover.spread(c, xy) < SMEARED)
            c.seen += [(float(c.s[n]), 0.0, float(heard[n]), 0.1, "ipr_lidar") for n in np.flatnonzero(sure)[::2]]
            for e, n in ((0.0, 0), (c.line.length, -1)):
                # Its ends are pinned to the axes it leaves: the nearest on its own level, on the
                # same kind of structure. (An end under cover takes an open axis only where the
                # way leaves that axis there, or the axis is at a portal itself: a bore is not as
                # high as the line over it.)
                p = c.at(np.array([e]))
                mine = [q for i in ids for q in joins.get(i, ())]
                leaves = bool(mine) and np.hypot(*(np.array(mine) - p[0]).T).min() < 0.5
                pins = []
                for b in surveyed:
                    if b.mode != mode or b.line.distance(shapely.Point(p[0])) > OFF + 1:
                        continue
                    sb = b.locate(p)[0][0]
                    k, z = min(int(round(sb / b.line.length * (len(b.s) - 1))), len(b.s) - 1), float(cover.rough(b, [sb], c, p)[0])
                    if not np.isfinite(z):
                        continue  # (LiDAR's, under the axis's roof: no height)
                    state = "deck" if deck[n] else "covered" if roof[n] else "ground"
                    near = b.support[max(k - PORTAL, 0):k + PORTAL + 1]
                    if (b.support[k] == state or state == "covered" and b.support[k] == "ground" and (leaves or (near == "covered").any())) and (not sure[n] or abs(z - ground[n]) < APART):
                        pins.append((b.line.distance(shapely.Point(p[0])), z, b.id))
                if pins:
                    _, z, by = min(pins)
                    c.seen.append((e, 0.0, z, 0.02, f"pinned to {by}"))
            c.support = np.where(deck, "deck", np.where(roof, "covered", "ground")).astype(object)
            c.traced, c.blank = np.zeros(len(c.s), bool), np.zeros(len(c.s), bool)
            if not c.seen:
                why = "no open ground, nor an axis beside it, tells its height"
                if status == "fallback":
                    # (Running track: refused where it is, by the rule for any blind route.)
                    c.unknown, c.rough = why, np.full(len(c.s), np.nan)
                    lost.append(c)
                    continue
                here = c.line.buffer(0.01)
                for i in ids:
                    # (Only its pieces in this chain: others of the way may be drawn.)
                    mine = [g for j, q in parts if j == i for g in [shapely.LineString(q[:, :2])]]
                    gone = [g for g in mine if g.within(here)]
                    said = f"not drawn: service track, {why}, {sum(g.length for g in gone):.0f} m"
                    ledger[i] = said if len(gone) == len(mine) else f"{ledger[i]}; {said}"
                    absent[i] = (said if i not in absent else f"{said}; {absent[i][0]}", shapely.union_all(gone + ([absent[i][1]] if i in absent else [])))
                continue
            o = sorted((v[0], v[2]) for v in c.seen)
            c.rough, c.bare = np.interp(c.s, [v[0] for v in o], [v[1] for v in o]), np.zeros(len(c.s), bool)
            out.append(c)
    return out, ledger, absent, lost


def stubs(data, match, offs):
    """Of the mapped tracks, the whole ways of SHORT or less that no axis is on (`off_axis`
    has nothing of them), chained with each other and with the pieces off an axis that they
    go on into, end to end within JOIN: {way: whether that makes them more than SHORT, or
    joins them to such a piece}."""
    ways = {w["id"]: w for w in data["ways"] if w["id"] in offs}
    short = [i for i in offs if not offs[i][0] and not match["ways"][i][1].any()]
    if not short:
        return {}
    mode = lambda i: ways[i]["tags"].get("railway")
    ends = lambda g: [np.asarray(g.coords[0])[:2], np.asarray(g.coords[-1])[:2]]
    line = {i: shapely.LineString(ways[i]["pts"][:, :2]) for i in short}
    meet = lambda a, b: min(np.hypot(*(p - q)) for p in a for q in b) < JOIN
    group = {i: i for i in short}

    def root(i):
        while group[i] != i:
            i = group[i]
        return i
    for n, i in enumerate(short):
        for j in short[n + 1:]:
            if mode(i) == mode(j) and meet(ends(line[i]), ends(line[j])):
                group[root(i)] = root(j)
    long_ = [(mode(i), ends(g)) for i in offs for g in offs[i][0]]
    out = {}
    for i in short:
        k = [j for j in short if root(j) == root(i)]
        out[i] = bool(sum(line[j].length for j in k) > SHORT or any(m == mode(j) and meet(ends(line[j]), e) for j in k for m, e in long_))
    return out


def metric(m):
    """Metres as told: whole ones, or a tenth below one, so that nothing is told as none."""
    return f"{m:.0f}" if m >= 1 else f"{m:.1f}"


def told(blind, out):
    """What `observe` took out, for the reports: [(id, mode, metres, metres in `out`, why, x, y)].
    Nothing is left out without a word: each of them, track or street, is refused on its own,
    told here and in `build.status` ("blind"), and counted as a fault."""
    return [(c.id, c.mode, round(c.line.length, 1), round(c.line.intersection(out).length, 1), c.unknown or "too few heights on it",
             *(round(v, 1) for v in c.line.interpolate(0.5, normalized=True).coords[0][:2])) for c in blind]


def untold(c, s):
    """Infinity where a corridor's height is from trace.py, which has read the edges itself."""
    if c.traced is None:
        return 0.0
    k = np.clip(np.round(s / c.line.length * (len(c.s) - 1)).astype(int), 0, len(c.s) - 1)
    return np.where(c.traced[k], np.inf, 0.0)


def cut(found, which):
    """Streets cut in two where a bridge or a tunnel begins, so that what is over them can be
    a surface of its own though they join it round a corner: (corridors, [(corridor, its
    station, corridor, its station)] that go on into each other)."""
    out, ties = [], []
    for i, c in enumerate(found):
        up = c.support != "ground" if i in which else np.zeros(1, bool)
        at = np.flatnonzero(np.diff(up.astype(int)))
        stops = [0.0]
        for s in (c.s[k] + 0.5 for k in at) if len(at) else ():
            if s - stops[-1] > 3 and c.line.length - s > 3:
                stops.append(float(s))
        if len(stops) == 1:
            c.part = "" if i not in which else "structure" if up.mean() > 0.5 else "ground"
            out.append(c)
            continue
        stops.append(c.line.length)
        for n, (a, b) in enumerate(zip(stops[:-1], stops[1:])):
            p = Corridor(f"{c.id}@{n}", c.mode, shapely.ops.substring(c.line, a, b), c.sources, c.tags, unknown=c.unknown, status=c.status, why=c.why)
            carry(c, p, a)
            last = n == len(stops) - 2
            p.cuts = (*([0.0] if n else []), *([p.line.length] if not last else []))
            p.seen = [(o[0] - a, *o[1:]) for o in c.seen if a <= o[0] < b or last and o[0] == b]
            k = np.clip(np.round((p.s + a) / c.line.length * (len(c.s) - 1)).astype(int), 0, len(c.s) - 1)
            p.on = c.on[k].copy() if c.on is not None else None
            p.rough, p.support, p.traced, p.blank = np.interp(p.s + a, c.s, c.rough), c.support[k].copy(), c.traced[k].copy(), c.blank[k].copy()
            p.bare = c.bare[k].copy() if c.bare is not None else None
            for name in ("bridges", "gaps", "signs"):
                setattr(p, name, [(max(u - a, 0.0), min(v - a, b - a), w) for u, v, w in getattr(c, name) if v > a and u < b])
            p.part = "structure" if (p.support != "ground").mean() > 0.5 else "ground"
            if n:
                ties.append((len(out) - 1, out[-1].line.length, len(out), 0.0))
            out.append(p)
    return out, ties


def tangled(found, group, near, gaps=True):
    """The streets that are to be cut: those with a stretch only their ends tell of, those
    that pass over themselves, and those that pass over another of their own group."""
    out = set()
    for i, a in enumerate(found):
        if a.mode == "rail" or not a.line.intersects(near):
            continue
        if gaps and any(kind != "under" for *_, kind in a.gaps):
            out.add(i)
        if not (a.support != "ground").any():
            continue
        if not a.line.is_simple:
            out.add(i)
        for j, b in enumerate(found):
            if i != j and group[i] == group[j] and a.line.distance(b.line) < 3:
                s, _, d = b.locate(a.at(a.s))
                if (np.abs(a.rough - np.interp(s, b.s, b.rough))[d < 3] > APART).any():
                    out |= {i, j}
    return out


def measured(p, step):
    """Points along a surveyed line, `step` m apart, where its height is known: within
    VERTEX m of one of its own vertices. Between two vertices far apart the survey says
    nothing of the height: a straight chord over a crest is under the street."""
    line = shapely.LineString(p)
    at = shapely.line_locate_point(line, shapely.points(p[:, :2]))
    s = np.minimum(np.arange(0, line.length + 1, step), line.length)
    near = np.abs(s[:, None] - at[None]).min(1) <= VERTEX
    return shapely.get_coordinates(shapely.line_interpolate_point(line, s[near]), include_z=True)


def gentle(p, steepest):
    """The runs of a surveyed line that lie on the ground: a line that goes on up a wall or
    an abutment has vertices at its foot and its top, and nothing at all in between."""
    p = p[np.isfinite(p[:, 2])]
    if len(p) < 2:
        return []
    d = np.diff(p, axis=0)
    ok = np.abs(d[:, 2]) <= steepest * np.hypot(d[:, 0], d[:, 1]) + 0.05
    cut = np.flatnonzero(np.diff(np.r_[False, ok, False].astype(int)))
    return [p[a:b + 1] for a, b in zip(cut[::2], cut[1::2])]


def touching(found):
    """Where corridors run side by side on one level: [(corridor, its stations, corridor,
    its stations, distance apart)]."""
    touch = []
    for i, a in enumerate(found):
        for j in range(i + 1, len(found)):
            b = found[j]
            if (a.mode == "rail") != (b.mode == "rail"):
                continue
            wide = min(a.need["sheet"], b.need["sheet"])
            if a.line.distance(b.line) > wide:
                continue
            sa = a.s
            sb, _, d = b.locate(a.at(sa))
            zb = np.interp(sb, b.s, b.rough)
            level = np.abs(a.rough - zb) < SAME
            # Where they run side by side on one level; and where they don't, where one ends
            # on the other (end to end, or at a T) on one level: that is a contact whether or
            # not the two also run side by side somewhere else, and whichever comes first.
            near = (d < wide) & (sb > 0) & (sb < b.line.length) & level
            if not near.any():
                near = (d < END) & level
            # (A footbridge meets another route only at its own ends: whatever it passes over in
            # between is below it, as the map has it, however high the two are before the fit.)
            for c, at in ((a, sa), (b, sb)):
                if c.mode == "walk":
                    near &= (at < END) | (at > c.line.length - END)
            if near.any():
                touch.append((i, sa[near], j, sb[near], d[near]))
    return touch
