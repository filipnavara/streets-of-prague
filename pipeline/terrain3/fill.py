"""The filling stages of a window's solve: the land between the transport's surfaces (`land`),
subways and steps (`afoot`), what the plan is cut along (`outlines`), and the mesh of any part
of it (`shell`)."""
import collections

import numpy as np
import shapely
import shapely.ops
from scipy.spatial import cKDTree

from . import afoot as F, corridors as C, stairs
from .corridors import APART, grounds
from .evidence import on_axis, refused, status
from .faces import LINES as FACE_LINES, NEAR, STEP, plane
from .ground import MEET, STEEP, Land
from .plan import CLEARANCE, SPARE, ahead, areal, assumed, lie, on_platform, polygons_of, spans
from .solid import CRUST, HAIR, LANES, WELD, cells, compile_, welded
from .sources import NO_EDGE
from .verdict import BLOCK, GROSSED, SPIKE

BESIDE = 6.0   # m: decks this near each other are told apart by level
REACH = 6.0      # m to each side of a wall a path may climb it in
STAIRS = 0.6     # the steepest of a path: as stairs are
STOREY = 3.5     # m
STAIR = 0.3      # m: a step this high in a path is a flight of steps
FLIGHT = 1.2     # m: half its width
SQUEEZED = 5.0   # m: too little room at a place squeezes the routes of the surface this near it (the nearest at least), this far along them each way
REACH_IN = 6.0   # m: open ground this near a floor under a surface over a building goes on into it
ALONG = 30.0     # m along a way under a deck, past the deck, in which its ends and joins give its height


# The survey verdict's reasons (terrain3/verdict.py, from the survey and the map only) for which
# the land does not read a stretch of a line: far off most survey lines round it, off its own
# axis and those beside it, or in a group joined to the rest only by jumps. A mislevelled line;
# nothing of it is the ground's. (A line set aside for any other reason, a contradiction with
# its neighbours, a step, a wall, a deck's edge, a carriageway's two edges disagreeing, still
# tells the land of a step or a slope's foot, and is read as before.)
ADRIFT = (GROSSED, SPIKE, BLOCK)


def adrift(data, lines):
    """`lines` without the stretches the verdict `data` carries sets aside as ADRIFT: each line's
    vertices outside them, in runs of two or more, each a line of its own. (Records with no
    verdict, a test's: the lines as they are.)"""
    v = data.get("verdict")
    if v is None:
        return lines
    out = []
    for l in lines:
        e, p = v["lines"].get(l["id"]), l["pts"]
        st = [(s0, s1) for s0, s1, c in e["st"] if c in ADRIFT] if e is not None else []
        if not st:
            out.append(l)
            continue
        at = np.r_[0, np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))]
        keep = np.ones(len(p), bool)
        for s0, s1 in st:
            keep &= ~((at > s0 + 1e-3) & (at < s1 - 1e-3))
            # (A stretch from the line's very end takes that end with it.)
            if s0 <= 1e-3 and s1 > 1e-3:
                keep[0] = False
            if s1 >= at[-1] - 1e-3 and s0 < at[-1] - 1e-3:
                keep[-1] = False
        k = np.flatnonzero(keep)
        for run in np.split(k, np.flatnonzero(np.diff(k) > 1) + 1) if len(k) else ():
            if len(run) > 1:
                out.append({**l, "pts": p[run]})
    return out


def columns(data, deck):
    """The surveyed columns under decks: small round or square outlines, one each."""
    out = []
    for l in data["lines"]:
        if l["kind"] in NO_EDGE:
            continue
        p = l["pts"][:, :2]
        if len(p) < 5 or np.hypot(*(p[0] - p[-1])) > 0.05:
            continue
        g = shapely.Polygon(p)
        if g.is_valid and 0.2 < g.area < 12 and 4 * np.pi * g.area / g.length ** 2 > 0.7 and shapely.intersects(deck, g) and not any(g.intersection(o).area > 0.5 * g.area for o in out):
            out.append(g)
    return out


WALL_LINES = ("wall", "building edge")  # surveyed line kinds a step on which is a wall
KERB_LINES = ("transport edge",)         # ... and a kerb: the edge of a road, a pavement, a bed, ...
ON_LINE = 0.25  # m: a step this near a surveyed line, along most of it, stands on it
BY_HEIGHT = 0.5  # m: and the line's height is within this of the step's foot to its top


def crest(lines):
    """`compile_`'s crest: the surveyed line a step stands on, by its kind, and so what the
    step is: on a wall line (a wall's or a building's edge) a wall, whatever its rise; on a
    transport edge a kerb, however low or high a kerb it is, up to a wall's rise (Faces'
    STEP: the survey has no kerb class of its own, a transport edge is only the edge of a
    road, pavement or bed, and where one runs along the top or foot of a bank or a wall the
    reader has no line of, 030202 or 016804, the step there is that wall); a wall where both
    run. A line stands on a step if, at 2 of 3 points along it, it runs within ON_LINE in
    plan and its surveyed height (where it has one) lies between the step's foot and top,
    BY_HEIGHT either way: a deck's edge over a step below it is not the step's line. Returns
    (line, drawn as) or None. No LiDAR."""
    trees = {}
    for look, kinds in (("wall", WALL_LINES), ("kerb", KERB_LINES)):
        seg = [(p[k], p[k + 1]) for l in lines if l["kind"] in kinds and l["kind"] not in NO_EDGE
               for p in [l["pts"]] for k in range(len(p) - 1) if np.hypot(*(p[k + 1, :2] - p[k, :2])) > 1e-6]
        if seg:
            ends = np.array(seg, float)
            trees[look] = (shapely.STRtree(shapely.linestrings(ends[:, :, :2])), ends)

    def on(a, b, z0, z1):
        if not trees:
            return None
        a, b = np.asarray(a, float), np.asarray(b, float)
        q = a + np.array([0.25, 0.5, 0.75])[:, None] * (b - a)
        lo, hi = float(np.min(z0)) - BY_HEIGHT, float(np.max(z1)) + BY_HEIGHT
        for line in ("wall", "kerb"):
            if line not in trees:
                continue
            tree, ends = trees[line]
            i, k = tree.query(shapely.points(q), predicate="dwithin", distance=ON_LINE)
            if len(np.unique(i)) < 2:
                continue
            p0, p1 = ends[k, 0], ends[k, 1]
            d = p1[:, :2] - p0[:, :2]
            t = np.clip(((q[i] - p0[:, :2]) * d).sum(1) / (d * d).sum(1), 0, 1)
            z = p0[:, 2] + t * (p1[:, 2] - p0[:, 2])
            ok = ~np.isfinite(z) | ((z >= lo) & (z <= hi))
            if len(np.unique(i[ok])) >= 2:
                return line, "kerb" if line == "kerb" and float(np.max(np.asarray(z1) - np.asarray(z0))) < STEP else "wall"
        return None
    return on


def crests(r, out):
    """The steps `compile_` made in `out` (metres), by the surveyed line they stand on: a
    wall line; a kerb line, drawn a kerb, and drawn a wall (a wall's rise on a transport
    edge); and none (drawn by their rise: the plan's "unsupported step"), all of them and
    those rising 0.2-0.7 m, with the place of the largest of those."""
    told = {"wall m": 0.0, "kerb m": 0.0, "kerb line wall m": 0.0, "none m": 0.0, "none 0.2-0.7 m": 0.0, "none at": None}
    worst = 0.0
    for line, kind, m, rise, mid in getattr(r.mesh, "steps", ()):
        if not out.contains(shapely.Point(mid)):
            continue
        if line == "wall":
            told["wall m"] += m
        elif line == "kerb":
            told["kerb m" if kind == "kerb" else "kerb line wall m"] += m
        else:
            told["none m"] += m
            if 0.2 <= rise <= 0.7:
                told["none 0.2-0.7 m"] += m
                if m * rise > worst:
                    worst, told["none at"] = m * rise, [round(float(mid[0]), 1), round(float(mid[1]), 1)]
    return {k: round(v, 1) if isinstance(v, float) else v for k, v in told.items()}


def below_deck(w, poly, s, profiles, lines, ground=None):
    """The height of a mapped way with no profile of its own under deck `s` (outline `poly`),
    from the survey and the map, never LiDAR (owner, 23 December): the routes it runs on or
    joins (their running surface where it is on their carriageway, on the ground), and the survey's surveyed
    level-0 edges along it past the deck (`lines`: [n, 3]), within ALONG; and only where
    neither has anything, the open ground it lies on past the deck (`ground(xy)`: NaN in a building, under
    cover or another deck, where none is read; for a way below the ground, a bore, that is
    the open ground over it, which is what is under the deck). No LiDAR is read under the
    deck. Under the deck only what is lower than its underside counts. Between them it is
    straight, past them level. A function of points, or None where nothing gives one."""
    g = shapely.LineString(w["pts"][:, :2])
    st = np.r_[np.arange(0, g.length, 1.0), g.length]
    xy = shapely.get_coordinates(shapely.line_interpolate_point(g, st))
    inside = shapely.intersects_xy(poly, *xy.T)
    if not inside.any():
        return None
    near = (st >= st[inside].min() - ALONG) & (st <= st[inside].max() + ALONG)
    st, xy, inside = st[near], xy[near], inside[near]
    z = np.full(len(xy), np.nan)
    open_ = ground(xy) if ground is not None else np.full(len(xy), np.nan)
    for p in profiles:
        if any(p is m for m in s.members) or p.c.line.distance(shapely.MultiPoint(xy)) > p.need["half"]:
            continue
        sp, tp, d = p.c.locate(xy)
        on = (d <= p.need["half"]) & np.isnan(z)
        if p.c.support is not None and len(p.c.support):
            # (On it where it is on the ground: not a deck that crosses over it.)
            on &= np.asarray(p.c.support, object)[np.clip(np.searchsorted(p.c.s, sp), 0, len(p.c.s) - 1)] == "ground"
        z[on] = p.running(sp[on], tp[on]) - p.bed
    if len(lines):
        d, k = cKDTree(lines[:, :2]).query(xy, distance_upper_bound=1.5)
        # (Past the deck, in the open: under it, or under another deck or a roof, an edge may
        # be an abutment's, a ramp's, or anything's.)
        ok = np.isfinite(d) & np.isnan(z) & ~inside & np.isfinite(open_)
        z[ok] = lines[k[ok], 2]
    # (Only where neither has anything: the open ground past the deck, its ends there, or over
    # a bore. Owner, 23 December.)
    if not (np.isfinite(z) & (z < s.at(xy) - s.depth - 0.5)).any():
        z[~inside] = open_[~inside]
    # (Only what is lower than the deck's underside: not the top of an abutment, nor the deck's own.)
    z[~(z < s.at(xy) - s.depth - 0.5)] = np.nan
    known = np.isfinite(z)
    if not known.any():
        return None
    at, h = st[known], z[known]
    return lambda q, g=g, at=at, h=h: np.interp(shapely.line_locate_point(g, shapely.points(np.asarray(q, float).reshape(-1, 2))), at, h)


def joined(w, walks):
    """Whether mapped way `w` meets a footbridge (`walks`) only where it ends: it goes on through
    its end (the footbridge branches off it there), and crosses none between its ends."""
    g = shapely.LineString(w["pts"][:, :2])
    met = False
    for c in walks:
        if g.distance(c.line) >= C.JOIN:
            continue
        x = shapely.get_coordinates(g.intersection(c.line))
        s = shapely.line_locate_point(c.line, shapely.points(x)) if len(x) else np.zeros(0)
        if ((s > C.END) & (s < c.line.length - C.END)).any():
            return False
        met = met or min(g.distance(shapely.Point(p)) for p in c.at(np.array([0.0, c.line.length]))) < C.JOIN
    return met


def ways_of(c, match=None):
    """A route's own ways: its sources, and the mapped track `match` (`corridors.matched`) puts
    on its survey axes."""
    axes = (match or {}).get("axes", {})
    return set(c.sources) | {w for a in c.sources for w in axes.get(a, {})}


def carried(data, decks, under, out, match=None):
    """What of each deck's routes in `out` is over open space (a bridge) and over solid ground
    (an embankment), in metres. `under`: what `beneath` has under each of `decks`."""
    survey = data["aloft"] if "aloft" in data else C.aloft(data)
    told = []
    for (s, poly), (_, _, hollow) in zip(decks, under):
        mine = {w for m in s.members for w in ways_of(m.c, match)}
        # (What of its routes is carried over which, inside the output.)
        bridge_m = embankment_m = 0.0
        for m in s.members:
            c = m.c
            xy = c.at(c.s)
            ds = np.gradient(c.s) if len(c.s) > 1 else np.zeros(len(c.s))
            here = shapely.contains_xy(poly, *xy.T) & shapely.contains_xy(out, *xy.T)
            open_ = shapely.contains_xy(hollow, *xy.T) if not hollow.is_empty else np.zeros(len(xy), bool)
            bridge_m += float(ds[here & open_].sum())
            embankment_m += float(ds[here & ~open_].sum())
        if bridge_m + embankment_m > 0:
            told.append({"deck": s.name, "routes": sorted(mine), "bridge m": round(bridge_m, 1), "embankment m": round(embankment_m, 1),
                         "surveyed": bool(poly.intersection(survey).area > 1.0) if not survey.is_empty else False})
    return told


def beneath(data, decks, profiles, out, match=None, ground=None, surfaces=None, wider=None):
    """The under-deck rule (owner, 23 December: E1). Under a deck (a survey surface over the
    ground, or a mapped bridge) the ground stays at the deck, solid, unless the survey or the
    map puts something below it at that place: a route its solved heights put lower than the
    deck by APART or more; another surface (`surfaces`: [(surface, outline)]) under its underside; a mapped way of any other kind (a path, steps) under
    cover, below the ground, or at a lower layer than the deck and not a bridge itself; a
    surface the survey has for traffic on the ground under one of its upper surfaces; or, for
    water, which the records do not have, the survey's own bridge outline (its structure: a
    river or a valley is under it, not an embankment). Only there is the deck open, as wide as
    what is below and CLEARANCE beside it. (And where a track's deck goes on past the survey's
    outline of it, for its wheels (`wider`: {id(surface): shape}): the survey has nothing raised
    there, so the ground stays the ground it was.) Neither LiDAR
    nor anything read from it is used. The route on the deck is not changed: only what is under
    it. A route's own ways are its sources and the mapped track `match` (`corridors.matched`)
    puts on its survey axes: a deck's own track, by any id, is never what is below it.
    A mapped way below with no profile of its own has its height there from the survey and the
    map (`below_deck`); where nothing gives one, the deck stays solid over it, and that is told,
    never dropped. A route the map puts below a deck (a lower layer, under cover, below the
    ground) that its solved heights put within APART of it is told too.
    Returns [(surface, solid, open)] for each deck; what of each deck's routes in `out` is over
    open space (a bridge) and over solid ground (an embankment), in metres; [(footprint,
    height(xy))] of the ways below with their heights; and what is told: [{way, deck, m, at,
    why}]."""
    own, wider = lambda c: ways_of(c, match), wider or {}
    # (The records' ways are streets, paths and tracks: no waterways, which they do not have.)
    ways = [w for w in data["ways"] if len(w["pts"]) > 1 and (w["tags"].get("highway") or w["tags"].get("railway"))]
    routed = {w for p in profiles for w in own(p.c)}
    survey = data["aloft"] if "aloft" in data else C.aloft(data)
    lower = shapely.union_all([C.polygon(a) for a in data["areas"] if a["level"] == 0 and a["kind"] in C.UNDER_DECK])
    lower = lower.intersection(survey).buffer(-0.5).buffer(0.5) if not lower.is_empty and not survey.is_empty else shapely.Polygon()
    structures = shapely.union_all([C.polygon(a) for a in data["areas"] if a["level"] > 0 and a["kind"] == "bridge"])
    lower = shapely.union_all([lower, structures])
    bridge = lambda t: t.get("bridge", "no") != "no"
    # (Each mapped way that is not a route, as wide as it is and CLEARANCE beside it.)
    feet = []
    for w in ways:
        if w["id"] not in routed:
            g = C.shape(w)
            feet.append((w, g.buffer(CLEARANCE) if g is not None else shapely.LineString(w["pts"][:, :2]).buffer(C.deck_half(w["tags"]) + CLEARANCE)))
    tree = shapely.STRtree([f for _, f in feet]) if feet else None
    made, floors, unknown = [], [], []
    seen = [l["pts"] for l in data["lines"] if l["level"] == 0 and l["kind"] == "transport edge" and len(l["pts"])]
    seen = np.vstack(seen) if seen else np.empty((0, 3))
    seen = seen[np.isfinite(seen[:, 2])]
    lowered = lambda t: C.roofed(t) or C.below(t)
    tags = {w["id"]: w["tags"] for w in ways}
    for s, poly in decks:
        mine = {w for m in s.members for w in own(m.c)}
        # (A deck is at least a storey up: the layer of the highest bridge or raised way on it.)
        top = max([1] + [C.layer(w["tags"]) for w in ways if w["id"] in mine and (bridge(w["tags"]) or C.layer(w["tags"]) > 0)])
        parts = [(lower.intersection(poly), None)] if not lower.is_empty else []
        # (Another surface under this one, a deck or on the ground, under its underside: a
        # track field under a road bridge. The build stacks the two there.)
        for s2, poly2 in (surfaces if surfaces is not None else decks):
            if s2 is s or not poly2.intersects(poly):
                continue
            both = poly2.intersection(poly)
            if both.area < 1.0:
                continue
            x0, y0, x1, y1 = both.bounds
            gx, gy = np.meshgrid(np.arange(x0 + 0.5, x1, 1.0), np.arange(y0 + 0.5, y1, 1.0))
            pts = np.column_stack([gx.ravel(), gy.ravel()])
            pts = pts[shapely.contains_xy(both, *pts.T)] if len(pts) else pts
            if len(pts):
                low = s.at(pts) - s.depth - s2.at(pts) > 0.05
                if low.any():
                    parts.append((shapely.MultiPoint(pts[low]).buffer(0.75, cap_style="square").intersection(both), None))
        wide = {}
        for p in profiles:
            reach = max(p.need["sheet"] / 2, p.need["half"]) + CLEARANCE
            if any(p is m for m in s.members) or p.c.line.distance(poly) > reach:
                continue
            if reach not in wide:
                wide[reach] = poly.buffer(reach)
            piece = p.c.line.intersection(wide[reach])
            pts = np.vstack([shapely.get_coordinates(shapely.line_interpolate_point(q, np.arange(0, q.length + 0.5, 1.0))) for q in shapely.get_parts(piece) if q.geom_type == "LineString"] or [np.empty((0, 2))])
            if not len(pts):
                continue
            sp, tp, _ = p.c.locate(pts)
            low = s.at(pts) - p.running(sp, tp) > APART
            if low.any():
                parts.append((shapely.MultiPoint(pts[low]).buffer(reach), p))
            # (One the map puts below, solved as high as the deck: told, the deck kept solid.)
            under = [w for w in own(p.c) if w in tags and (lowered(tags[w]) or C.layer(tags[w]) < top and not bridge(tags[w]))]
            # (Not one solved over the deck by APART or more: that is over it, not under it.)
            on = shapely.contains_xy(poly, *pts.T) & ~low & (p.running(sp, tp) - s.at(pts) <= APART)
            if under and on.sum() >= 2 and not set(own(p.c)) & mine:
                unknown.append({"way": p.c.id, "deck": s.name, "m": float(on.sum()), "at": np.round(pts[on].mean(0), 1).tolist(),
                                "why": f"the map puts it under {s.name}, but it is solved within {APART} m of the deck: kept solid"})
        # (A way that goes on from a footbridge, from its end or from its side (steps down off
        # it), is joined to it, where it comes down: not below it.)
        walks = shapely.union_all([m.c.line for m in s.members if m.c.mode == "walk"])
        for k in (tree.query(poly, predicate="intersects") if tree is not None else ()):
            w, foot = feet[k]
            t = w["tags"]
            if w["id"] in mine:
                continue
            if not walks.is_empty and (shapely.distance(walks, shapely.points(w["pts"][[0, -1], :2])).min() < C.JOIN or joined(w, [m.c for m in s.members if m.c.mode == "walk"])):
                continue
            if C.roofed(t) or C.below(t) or (C.layer(t) < top and not bridge(t)):
                f = below_deck(w, poly, s, profiles, seen, ground)
                if f is None:
                    # (Nothing says how high it is: solid, and told.)
                    piece = shapely.LineString(w["pts"][:, :2]).intersection(poly.difference(wider[id(s)]) if id(s) in wider else poly)
                    if piece.length > 0:
                        unknown.append({"way": w["id"], "deck": s.name, "m": round(piece.length, 1), "at": np.round(shapely.get_coordinates(piece.centroid)[0], 1).tolist(),
                                        "why": f"under {s.name} with nothing in the survey or the map to give its height: kept solid"})
                    continue
                parts.append((foot, None))
                floors.append((foot.intersection(poly), f))
        made += [(g.intersection(poly), p) for g, p in parts if not g.is_empty]
    out_ = []
    for s, poly in decks:
        mine = {w for m in s.members for w in own(m.c)}
        # (What is below one deck is below any other over it too, but the deck's own routes.)
        hollow = shapely.union_all([g for g, p in made if p is None or not any(p is m for m in s.members)]).intersection(poly) if made else shapely.Polygon()
        if id(s) in wider:
            hollow = shapely.union_all([hollow, wider[id(s)].intersection(poly)])
        out_.append((s, poly.difference(hollow), hollow))
    # (One way under two decks over each other is told once.)
    once = {}
    for u in unknown:
        once.setdefault(u["way"], u)
    return out_, carried(data, decks, out_, out, match), [(g, f) for g, f in floors if not g.is_empty], list(once.values())


def solid_gap(beneath, ground, out, step=1.0):
    """Over every deck's solid area (`beneath`: [(surface, solid, open)]) in `out`, on a grid
    `step` apart: the highest ground one stands on (`ground`: triangles [n, 3, 3]) against the
    deck's own height there (what the land is pinned to): its square metres, those more than
    0.05 m off and with no ground at all, the largest and 95th percentile |ground - deck|,
    and where the largest is."""
    told = {"solid m2": 0.0, "solid off m2": 0.0, "solid missing m2": 0.0, "solid max": 0.0, "solid p95": 0.0, "solid at": None}
    t = np.asarray(ground, float).reshape(-1, 3, 3)
    a, b, c = t[:, 0], t[:, 1], t[:, 2]
    n = np.cross(b - a, c - a)
    det = n[:, 2]
    up = np.abs(det) / np.maximum(np.linalg.norm(n, axis=1), 1e-12) >= 0.5
    t, a, b, c, det = t[up], a[up], b[up], c[up], det[up]
    tree = shapely.STRtree(shapely.polygons(t[:, :, :2])) if len(t) else None
    gap, where, missing = [], [], 0
    for s, solid, _ in beneath:
        q = solid.intersection(out) if not solid.is_empty else solid
        if q.is_empty:
            continue
        x0, y0, x1, y1 = q.bounds
        gx, gy = np.meshgrid(np.arange(np.floor(x0 / step) * step + step / 2, x1, step), np.arange(np.floor(y0 / step) * step + step / 2, y1, step))
        xy = np.column_stack([gx.ravel(), gy.ravel()])
        xy = xy[shapely.contains_xy(q, *xy.T)] if len(xy) else xy
        if not len(xy):
            continue
        deck = s.at(xy)
        k = np.isfinite(deck)
        xy, deck = xy[k], deck[k]
        top = np.full(len(xy), -np.inf)
        if tree is not None:
            i, j = tree.query(shapely.points(xy), predicate="intersects")
            x, y = xy[i, 0], xy[i, 1]
            u = ((x - a[j, 0]) * (c[j, 1] - a[j, 1]) - (c[j, 0] - a[j, 0]) * (y - a[j, 1])) / det[j]
            v = ((b[j, 0] - a[j, 0]) * (y - a[j, 1]) - (x - a[j, 0]) * (b[j, 1] - a[j, 1])) / det[j]
            np.maximum.at(top, i, a[j, 2] + u * (b[j, 2] - a[j, 2]) + v * (c[j, 2] - a[j, 2]))
        seen = np.isfinite(top)
        missing += int((~seen).sum())
        gap.append(top[seen] - deck[seen])
        where.append(xy[seen])
    gap = np.concatenate(gap) if gap else np.zeros(0)
    area = step * step
    told.update({"solid m2": round((len(gap) + missing) * area, 1), "solid missing m2": round(missing * area, 1),
                 "solid off m2": round(float((np.abs(gap) > 0.05).sum()) * area, 1)})
    if len(gap):
        k = int(np.argmax(np.abs(gap)))
        told.update({"solid max": round(float(np.abs(gap[k])), 3), "solid p95": round(float(np.percentile(np.abs(gap), 95)), 3),
                     "solid at": np.round(np.concatenate(where)[k], 1).tolist()})
    return told


def embanked(r, out, step=1.0):
    """On each deck's embankment (where `beneath` has it solid), the ground one stands on (the
    payload's level 0: `payload.ground_floor`) against the deck's own floor, at the stations of
    the deck's routes in `out` (1 m apart): {"stations", "missing" (no ground at all: the game
    would take another's), "max" |ground - deck|, "p95", "above" (the most the ground stands
    over the deck)}; they must coincide (owner, 23 December). And by the mesh, not the rule, of
    all the deck's stations: "bridge m" (the ground more than 0.05 m under the deck) and
    "embankment m" (at it). And over the whole of each deck's solid area in `out`, not only
    under its routes (`solid_gap`): "solid m2", "solid off m2" (the ground more than 0.05 m
    from the deck), "solid missing m2" (no ground), "solid max", "solid p95", "solid at"."""
    from .oracle import Mesh
    from .payload import ground_floor
    told = {"stations": 0, "missing": 0, "max": 0.0, "p95": 0.0, "above": 0.0, "bridge m": 0.0, "embankment m": 0.0}
    floors = [k for k, l in enumerate(r.mesh.level) if l is not None and l > 0]
    if not floors or not getattr(r, "beneath", None):
        return told
    ground = ground_floor(r.mesh)
    told.update(solid_gap(r.beneath, ground, out, step))
    g, d = Mesh(ground, [0] * len(ground)), Mesh(np.asarray(r.mesh.t, float)[floors], [0] * len(floors))
    gap, missing, open_, shut = [], 0, 0.0, 0.0
    for s, solid, hollow in r.beneath:
        for m in s.members:
            c = m.c
            xy = c.at(np.arange(0, c.line.length, step))
            k = shapely.contains_xy(out, *xy.T) & shapely.contains_xy(shapely.union_all([solid, hollow]), *xy.T)
            on = (shapely.contains_xy(solid, *xy.T) & ~shapely.intersects_xy(hollow.buffer(0.5), *xy.T)) if not solid.is_empty else np.zeros(len(xy), bool)
            for (x, y), h, rule in zip(xy[k], s.at(xy[k]) if k.any() else [], on[k]):
                top = [v for v, _ in d.heights(x, y)]
                if not top:
                    continue
                deck = min(top, key=lambda v: abs(v - h))
                low = [v for v, _ in g.heights(x, y)]
                z = max(low) - deck if low else None
                if z is not None and abs(z) <= 0.05:
                    shut += step
                else:
                    open_ += step
                if rule:
                    if z is None:
                        missing += 1
                    else:
                        gap.append(z)
    gap = np.array(gap)
    told.update({"stations": int(len(gap)) + missing, "missing": missing, "bridge m": round(open_, 1), "embankment m": round(shut, 1)})
    if len(gap):
        told.update({"max": round(float(np.abs(gap).max()), 3), "p95": round(float(np.percentile(np.abs(gap), 95)), 3), "above": round(float(max(gap.max(), 0)), 3)})
    return told


def layers(decks):
    """{surface's name: level}: 1 for a deck with none under it nearby, one more for each
    storey of decks below. (The map's own layers can be alike for decks over one another.)"""
    known = {}
    probe = lambda d, p: float(np.median(d.at(shapely.get_coordinates(shapely.line_interpolate_point(p.boundary, np.linspace(0, 1, 40), normalized=True)))))
    items = sorted(((probe(d, p), d, p) for d, p in decks), key=lambda q: q[0])
    for k, (z, d, p) in enumerate(items):
        under = [known[o.name] for w, o, q in items[:k] if o is not d and p.distance(q) < BESIDE and z - w > APART]
        known[d.name] = max(known.get(d.name, 1), 1 + max(under, default=0))
    return known


class Slab:
    """What one stands on over a building with a floor of the survey's under it
    (`corridors.raised`), at the heights of its own surveyed edges."""
    depth = CRUST

    def __init__(self, name, height, kind):
        self.name, self.at, self.kind = name, height, "asphalt" if kind == "road" else "grass" if kind == "green" else "paving"


def feet(floor, lines, p, z, over, above=frozenset()):
    """The survey's own heights of a floor under cover, [n, 3]: the vertices of `lines` (on the
    floor's own level) on it or at its edge, and every metre between two of them that follow each
    other. A line there is as often at the top of a wall. So where open ground is near (`p`, `z`)
    a vertex counts if that ground comes to it at its height, whether it goes on as it slopes or
    levels off on the way; and where none is, if there is room to stand between it and what is
    over the floor (`over(xy)`), and it is not filed on the level over it too (`above`: the points
    of its lines, `corridors.place`): one height for two floors is either's, or between them."""
    out, tree = [np.empty((0, 3))], cKDTree(p)
    for l in lines:
        v = l["pts"]
        ok = shapely.dwithin(floor, shapely.points(v[:, :2]), 0.3) & np.isfinite(v[:, 2])
        for k in np.flatnonzero(ok):
            i = tree.query_ball_point(v[k, :2], NEAR)
            if i:
                a, b = sorted((plane(p[i], z[i], v[k, :2]), z[tree.query(v[k, :2])[1]]))
                ok[k] = a - MEET < v[k, 2] < b + MEET
            else:
                ok[k] = C.place(v[k]) not in above and v[k, 2] < over(v[k:k + 1, :2])[0] - F.HEAD - CRUST
        out.append(v[ok])
        for a, b in zip(v[:-1][ok[:-1] & ok[1:]], v[1:][ok[:-1] & ok[1:]]):
            long_ = np.hypot(*(b - a)[:2])
            out.append(a + (b - a) * np.arange(1, long_)[:, None] / max(long_, 1e-9))
    return np.vstack(out)


def lower_floors(slabs, faces, lines=(), above=frozenset()):
    """The ground under a surface over a building where the survey has a floor too
    (`corridors.raised`), and the open ground that goes on into it is low enough to be under it
    on one side and as high as what is over it on another. The floor goes on from the low side:
    it has room to stand in, and ends at a wall. The survey's own heights of it (`feet`, from
    `lines`; `above`: the points of those over it) come before LiDAR's of the ground outside:
    where that falls away from the floor's end (a slope down to a street), or climbs from it, it
    says nothing of the floor.
    Where the ground is that low all round, is one patch with the floor and the survey says
    nothing of the floor's height, the land goes on into it as anywhere.
    Returns [(outline, height(xy), False, whether it ends at a wall)] (`Land`'s pins), and {patch of the ground that goes on
    into a floor: [(outline, height(xy), whether the survey has heights of its own of it)]} (its tops)."""
    out, tops_ = [], {}
    if not len(slabs):
        return out, tops_
    tree_, tops = shapely.STRtree([g for g, *_ in slabs]), [f for _, f, *_ in slabs]
    # (One floor, whatever different surfaces are over parts of it, and through a neck of it.)
    floor = shapely.union_all([g for g, *_ in slabs])
    for whole in polygons_of(floor.buffer(1.0)):
        parts = {}
        for k, q in faces.cut(floor.intersection(whole)):
            parts.setdefault(k, []).append(q)
        for k, q in parts.items():
            q = shapely.union_all(q)
            if faces.seen[k] is None:
                continue
            p, z = faces.seen[k][0].data, faces.seen[k][1]
            i = np.flatnonzero(shapely.dwithin(q, shapely.points(p), REACH_IN))
            near = tree_.nearest(shapely.points(p[i])) if len(i) else i
            low = np.zeros(len(i), bool)
            for n in np.unique(near):
                m = near == n
                low[m] = z[i[m]] < tops[n](p[i[m]]) - F.HEAD - CRUST
            if low.sum() < 3:
                continue
            at, h = p[i[low]], z[i[low]]
            own = feet(q, lines, at, h, lambda xy: tops[tree_.nearest(shapely.Point(xy[0]))](xy), above)
            if len(own):
                # (Where each comes to the floor, and how high the survey has it there.)
                end = shapely.get_coordinates(shapely.shortest_line(q, shapely.points(at)))[::2]
                d, n = cKDTree(own[:, :2]).query(end)
                level = (d > REACH_IN) | (np.abs(h - own[n, 2]) < MEET)
                at, h = np.vstack([at[level], own[:, :2]]), np.r_[h[level], own[:, 2]]
            tree = cKDTree(at)

            def height(xy, tree=tree, h=h):
                d, n = tree.query(xy, k=np.arange(min(12, len(h))) + 1)  # (A row each, of one height too.)
                v = 1 / (d ** 2 + 0.5)
                return (v * h[n]).sum(1) / v.sum(1)
            if len(own) or not low.all() or k in faces.lent:
                out.append((q, height, False, not low.all()))
            tops_.setdefault(k, []).append((q, height, len(own) > 0))
    return out, tops_


def land(w):
    """The fifth stage: the land that is left, at the heights the transport's edges, LiDAR and the
    survey's lines give it. Sets regions, land, slabs (roofs over a floor of the survey's), underneath (what is solid and what is open under
    each deck), decked (all decks, where LiDAR is not the ground), and the lookups of `floor_at`."""
    r, window, found, here, faces = w.r, w.window, w.found, w.here, w.faces
    data, lidar, hide, match, cover = w.data, w.lidar, w.hide, w.match, w.cover
    ground, decks, aloft, roofs, dark = w.ground, w.decks, w.aloft, w.roofs, w.dark
    taken = shapely.union_all([p for _, p in ground], grid_size=0.01)
    # (Land goes on across a surveyed line only where the ground does.)
    rest = window.difference(taken)
    pieces = [] if rest.is_empty else faces.cut(rest)  # (none where transport takes the whole box)
    # Under a deck the ground is at the deck, solid, but where something is below it (E1): a
    # piece of land of its own, so that its side is a wall, not a slope into the land beside.
    # (The open ground: as Land reads it, not within 1.5 m of what is not read, nor a wall's smear.)
    shy = hide.buffer(1.5)
    shapely.prepare(shy)
    wider = {id(r.surfaces[g]): p for g, p in w.wider.items()}
    underneath, r.underdeck, below_, r.unheighted = beneath(data, decks, r.profiles, w.out, match, surfaces=decks + ground, wider=wider, ground=
                                                            lambda xy: np.where(shapely.intersects_xy(shy, *xy.T) | (lidar.at(xy, lidar.range) >= STEEP), np.nan, lidar.at(xy)))
    r.beneath = underneath
    for u in r.unheighted:
        for v in u["way"].split("@")[0].split("+"):
            r.ledger[v] = f"{r.ledger[v]}; UNRESOLVED: {u['why']}" if v in r.ledger and r.ledger[v] != "lies on the land; no profile of its own" else f"UNRESOLVED: {u['why']}"
    solid_ = shapely.union_all([q for _, q, _ in underneath if not q.is_empty]) if underneath else shapely.Polygon()
    if not solid_.is_empty:
        pieces = [(f, q) for f, g in pieces for part in (g.intersection(solid_), g.difference(solid_)) for q in polygons_of(part) if q.area > 0.05]
    above = frozenset(C.place(p) for l in data["lines"] if l["level"] > 0 and l["kind"] in C.EDGES for p in l["pts"]) if data.get("slabs") else frozenset()
    floors_, tops_ = lower_floors(data.get("slabs", ()), faces, adrift(data, [l for l in data["lines"] if l["level"] == 0 and l["kind"] in FACE_LINES]), above)
    # (And a floor told of under a deck on a building has a wall at its side, however far it is
    # below what one stands on there: neither bends the other. Not where the survey has a floor of
    # its own there, which the open ground goes on into.)
    hollow = shapely.union_all([g for g, _ in below_]) if faces.roofs and below_ else shapely.Polygon()
    hollow = hollow.difference(shapely.union_all([g for g, *_ in data.get("slabs", ())]))
    # (A floor with low ground all round has no wall: it is one with that ground.)
    for v, on in [(v, None) for v, *_, wall in floors_ if wall] + [(hollow, faces.roofs)]:
        pieces = [q for f, g in pieces for q in ([(f, q) for part in (g.intersection(v), g.difference(v)) for q in polygons_of(part) if q.area > 0.05]
                                                 if (on is None or f in on) and g.intersects(v) else [(f, g)])]
    whose, regions = (list(x) for x in zip(*pieces)) if pieces else ([], [])
    edge, height = [np.empty((0, 2))], [np.empty(0)]
    # (What a tunnel has of a street's paving (`plan.shared_floor`) is read on that paving's own rim, at
    # the tunnel's height: else the points all round it move, and the land with them, streets away.)
    parts_ = {m for _, given in w.shared.values() for m in given}
    for n, (s, shape) in enumerate(ground):
        if n in parts_:
            continue
        shape, given = w.shared.get(n, (shape, ()))
        rim = shapely.union_all([p.boundary for p in polygons_of(shape)])
        if rim.is_empty:
            continue
        p = shapely.get_coordinates(shapely.line_interpolate_point(rim, np.arange(0, rim.length, 1.0))) if rim.geom_type == "LineString" else \
            np.vstack([shapely.get_coordinates(shapely.line_interpolate_point(q, np.arange(0, q.length, 1.0))) for q in shapely.get_parts(rim)])
        within = np.full(len(p), -1)
        a, b = shapely.STRtree(faces.shapes).query(shapely.points(p), predicate="intersects")
        for q, f in zip(a, b):  # (on a wall: as the street has it, not what is beyond)
            within[q] = f if within[q] < 0 else within[q]
        s.at(p)
        for f in {*within.tolist()}:
            ahead(w, s, p[within == f], f)
        whose_ = [s] * len(p)
        for m in given:
            for q in np.flatnonzero(shapely.dwithin(ground[m][1], shapely.points(p), 0.02)):
                whose_[q] = ground[m][0]
        h, up = np.concatenate([lie(w, whose_[q], p[q:q + 1], int(within[q])) for q in range(len(p))]), on_platform(w, p)
        for f in {*up.tolist()} - {-1}:
            h[up == f] = r.platforms[f].at(p[up == f])
        edge.append(p), height.append(h)
    built = shapely.union_all([p for _, p in decks])
    # (What a track's deck has past its outline for its wheels hides what is under it, and no more:
    # beside it the ground is read as far in as the outline lets it.)
    outlined = shapely.union_all([p.difference(wider[id(s)]) if id(s) in wider else p for s, p in decks])
    over = shapely.union_all([outlined.buffer(1.5), built, aloft])  # (all of them, drawn or not)
    # (The roof one stands on over an arcade or a passage, but where a street's deck is.)
    w.slabs = [(Slab(f"slab/{k}", f, kind), q) for k, (g, f, kind) in enumerate(data.get("slabs", ())) for q in [g.difference(built).intersection(window)] if q.area > 0.05]
    houses_ = shapely.union_all([cover.houses, roofs])
    pins_ = [(g, f, False) for g, f in below_] + [(solid, s.at) for s, solid, _ in underneath if not solid.is_empty]
    pins_ += floors_ + [(g, f, False) for g, f in data.get("raised", ())]  # (as LiDAR is read in the open)
    # Where the land's LiDAR that steep can be a wall's smear (`ground.smeared`): beside a line the
    # survey drew on the ground's level, and the outlines of buildings and of what is over the
    # ground (`over`: every deck, 1.5 m out, so what is solid up to one, inside it, needs no outline
    # of its own); and the mapped paths, as benches (`Land`). Not a transport surface's outline, nor
    # a wall between patches, where no line the survey drew runs along it: a face may come down to
    # the very edge of a rail bed (48_87). (The records carry no OSM walls.)
    sheer_ = shapely.union_all([*(shapely.LineString(l["pts"][:, :2]) for l in data["lines"] if l["level"] == 0 and l["kind"] in FACE_LINES and len(l["pts"]) > 1),
                                shapely.boundary(over), shapely.boundary(houses_)])
    w.land = Land(regions, lidar, adrift(data, [l for l in data["lines"] if l["level"] == 0 and (l["kind"] in ("transport edge", "wall") or l["kind"] == "building edge" and shapely.LineString(l["pts"][:, :2]).intersects(over))]),
                over, (np.vstack(edge), np.concatenate(height)), [(p, lambda xy, s=s: s.at(xy) - s.depth) for s, p in decks + w.slabs], faces.walls, dark, [lambda xy, f=f: faces.height(f, xy) for f in whose],
                shapely.union_all([p for i in here for p in spans(found[i], ("covered",))]).buffer(2 * LANES), houses_, pins=pins_, sheer=sheer_, tops=[tops_.get(f, ()) for f in whose], twofold=above,
                benches=shapely.union_all([shapely.LineString(v["pts"][:, :2]) for v in data["ways"] if v["tags"].get("highway") in C.WALKED and len(v["pts"]) > 1]))
    w.face_tree, w.ground_tree, w.region_tree = shapely.STRtree(faces.shapes), shapely.STRtree([p for _, p in ground]), shapely.STRtree(regions)
    w.regions, w.underneath, w.decked = regions, underneath, over
    # (What one stands on over a building is no deck to a path that climbs to it.)
    if data.get("raised"):
        w.decked = shapely.union_all([outlined.buffer(1.5), built]).union(aloft.difference(shapely.union_all([g for g, _ in data["raised"]])))


def floor_at(w, xy):
    """The floor of what is solved at points: the land, a street, a platform. NaN past the window."""
    q, z = shapely.points(xy), np.full(len(xy), np.nan)
    a, b = w.region_tree.query(q, predicate="intersects")
    for f in np.unique(b):
        z[a[b == f]] = w.land.at(int(f), xy[a[b == f]])
    face = np.full(len(xy), -1)
    a, b = w.face_tree.query(q, predicate="intersects")
    face[a] = b
    for n, g in dict(zip(*w.ground_tree.query(q, predicate="intersects"))).items():
        z[n] = lie(w, w.ground[g][0], xy[n:n + 1], int(face[n]))[0]
    up = on_platform(w, xy)
    for f in {*up.tolist()} - {-1}:
        z[up == f] = w.r.platforms[f].at(xy[up == f])
    return z


def open_floor(w, xy):
    """The floor in the open, further out than what is built too: a subway may come out there.
    (Not LiDAR in a survey building, on or under a deck, or under a roof of any class: it
    has the roof there. None is known.)"""
    z = floor_at(w, xy)
    away = ~shapely.contains_xy(w.window, *xy.T) & (on_platform(w, xy) < 0)
    z[away] = np.where(shapely.intersects_xy(w.unseen, *xy[away].T), np.nan, w.lidar.at(xy[away]))
    return z


def mapped_flights(w, down, walls, lanes=shapely.Polygon()):
    """The mapped flights in the open and what of the paths that join them goes with them (`stairs`), as `afoot`
    has flights: [(outline, line, stations, heights, whether each end runs out into the ground)]. And the
    ids of the flights that need no other. `down`: the ways of the subways; `lanes`: of the
    streets and tracks, where the land stays if it is as high anyway."""
    dark = shapely.union_all([w.unseen, w.dark])
    shapely.prepare(dark)
    taken = shapely.union_all([p for _, p in w.ground])
    paved = shapely.union_all([p for s, p in w.ground if s.kind != "rail"])
    shapely.prepare(paved), shapely.prepare(taken)
    # (Nor does what LiDAR has under a deck, a roof or a cover, or on one, reach what is read beside it.)
    lidar = C.Lidar(w.data["lidar"], hide=shapely.union_all([dark, *(g for _, g in w.decks)]))

    def seen(xy):
        return np.where(shapely.intersects_xy(dark, *xy.T) | shapely.intersects_xy(taken, *xy.T), np.nan, lidar.at(xy))

    def held(xy):
        # (Not a railway's: nobody walks up onto its ballast.)
        on = shapely.intersects_xy(paved, *xy.T) | (on_platform(w, xy) >= 0)
        z = np.full(len(xy), np.nan)
        if on.any():
            z[on] = floor_at(w, xy[on])
        for k, p in enumerate(map(tuple, xy) if landed else ()):
            z[k] = landed.get(p, z[k])
        return z
    even, landed = None, {}

    def land(xy):
        # Out of the window no land is solved. The next window's is as high as LiDAR at the nearest place where that is even,
        # with no wall between: so the two draw the same.
        nonlocal even
        z, out = floor_at(w, xy), ~shapely.intersects_xy(w.window, *xy.T)
        if out.any():
            if even is None:
                y, x = np.nonzero(np.isfinite(lidar.z) & (lidar.range < stairs.EVEN[False] / 2))
                even = np.c_[x + lidar.x0, y + lidar.y0, lidar.z[y, x]].astype(float)
                even = even, cKDTree(even[:, :2]) if len(even) else None, shapely.union_all([shapely.LineString(l["pts"][:, :2]) for l in w.data["lines"] if l["kind"] == "wall" and len(l["pts"]) > 1])
                shapely.prepare(even[2])
            for k in np.flatnonzero(out) if even[1] else ():
                z[k] = np.nan
                for j in even[1].query(xy[k], 16, distance_upper_bound=stairs.FAR)[1]:
                    if j < len(even[0]) and not even[2].intersects(shapely.LineString([xy[k], even[0][j, :2]])):
                        z[k] = even[0][j, 2]
                        break
        return z
    given = grounds(w.data, [g for _, g in w.decks])
    near = cKDTree(given[:, :2]) if len(given) else None

    def surveyed(xy):
        # The nearest point the survey has of the open ground, with no wall between.
        z = np.full(len(xy), np.nan)
        if near is not None:
            d, k = near.query(xy, distance_upper_bound=stairs.BESIDE)
            on = np.flatnonzero(np.isfinite(d))
            # (Up to it, not onto it: its own line may be one a wall can stand on.)
            to = xy[on] + 0.95 * (given[k[on], :2] - xy[on])
            on = on[~shapely.intersects(walls, shapely.linestrings(np.stack([xy[on], to], 1)))] if len(on) else on
            z[on] = given[k[on], 2]
        return z
    # (And of what is out of the window whatever can hold a flight that is partly in it.)
    around = w.window.buffer(2 * stairs.ON)
    ways = [v for v in w.data["ways"] if len(v["pts"]) > 1 and shapely.LineString(v["pts"][:, :2]).intersects(around)]
    items = stairs.pieces(ways, down)
    # Where one ends on a deck or on a subway's floor: as high as that.
    ends, bridges = {}, {}
    for p in w.r.walks:
        for q in [p] if p.steps else p.parts:
            for k in (0, -1):
                ends[stairs.key(np.array(q.line.coords[k]))] = float(q.z[k])
    joints = {stairs.key(p) for q in items for p in q.xy[q.corner]}
    over, spans_ = set(), []
    for v in w.data["ways"]:
        if v["tags"].get("highway") and v["tags"].get("bridge", "no") != "no" and joints & (ks := {stairs.key(p) for p in v["pts"]}):
            zs = {}
            for p in v["pts"][:, :2]:
                at = shapely.Point(p)
                # (On a deck, or where the survey has the bridge out to there and only its carriageway is a deck here.)
                near_ = stairs.BRIDGE if w.aloft.intersects(at) else 0.5
                if on := [d for d, g in w.decks if g.distance(at) < near_]:
                    zs[stairs.key(p)] = float(max(d.at(p[None])[0] for d in on))
            # (And a footway beside that carriageway, with no height of its own, is on the bridge from end to end.)
            if len(zs) == len(ks) > 1 and "no profile of its own" in w.r.ledger.get(v["id"], ""):
                over.add(v["id"])
                line = shapely.LineString(v["pts"][:, :2])
                spans_.append(stairs.Piece(v, line, False, line.length))
            bridges |= {k: z for k, z in zs.items() if k in joints or v["id"] in over}
    ends |= bridges
    if spans_:
        # (And what goes on from that bridge is as high there.)
        items = stairs.pieces(ways, down, {stairs.key(p) for q in spans_ for p in q.xy[[0, -1]]}) + spans_
    # (A flight that ends on a deck is up at the deck's edge, not where the two lines meet.)
    upon = {}
    for q in items:
        for k, way in ((0, 1), (-1, -1)) if q.steps else ():
            if stairs.key(q.xy[k]) in bridges and (on := [(d, g) for d, g in w.decks if g.intersects(shapely.Point(q.xy[k]))]):
                d, g = max(on, key=lambda v: v[0].at(q.xy[[k]])[0])
                n = int(np.argmin(np.r_[shapely.intersects_xy(g, *q.xy[::way].T), False]))
                if n < len(q.s):
                    landed |= {tuple(p): float(z) for p, z in zip(q.xy[::way][:n], d.at(q.xy[::way][:n]))}
                    upon.setdefault(q.id, []).append(g)
    spread = lambda xy: lidar.at(xy, lidar.range)
    stairs.solve(items, seen, spread, held, land, ends, bridges, surveyed)
    flown = {q.id for q in items if q.steps and stairs.told(q)}
    parts, shapes = [], []
    for q, a, b in stairs.drawn(items, land, held):
        try:
            half = float(np.clip(float(q.tags["width"]) / 2, stairs.LEAST, 4))
        except (KeyError, ValueError):
            half = stairs.HALF
        for c, e in stairs.turned(q, a, b, half):
            line = shapely.ops.substring(q.line, q.s[c], q.s[e])
            shape = stairs.outline(line, half, walls, stairs.LEAST)
            off = [g for _, g in w.decks] if q.id in over else upon.get(q.id)
            shape = stairs.solid(shape.difference(shapely.union_all(off))) if off else shape
            v, z = q.s[c:e + 1] - q.s[c], q.z[c:e + 1]
            for part in stairs.arms(line, *(stairs.landings(line, v, z) if q.steps else (v, z)), shape, half):
                parts.append((q, *part[:3])), shapes.append(part[3])
    shapes = stairs.shared(shapes, [l for _, l, *_ in parts])
    # (And no wider than to half way to another way beside it, which stays on the land; but as wide as one walks.)
    drawn = shapely.union_all([l for _, l, *_ in parts])
    beside = [g for v in w.data["ways"] if len(v["pts"]) > 1 and stairs.open_(v["tags"], C.WALKED | C.DRIVEN) for g in [shapely.LineString(v["pts"][:, :2])] if g.intersects(around)]
    beside = [g for l in beside for g in shapely.get_parts(l.difference(drawn.buffer(0.05))) if g.length > 0.1 and g.distance(drawn) < 2 * stairs.HALF] if parts else []
    if beside:
        yields = stairs.shared(shapes + [g.buffer(stairs.HALF, cap_style="flat") for g in beside], [l for _, l, *_ in parts] + beside)
        tree = shapely.STRtree(beside)
        for k, (g, (_, l, *_)) in enumerate(zip(shapes, parts)):
            for part in shapely.get_parts(stairs.solid(g.difference(yields[k]).difference(l.buffer(stairs.LEAST, cap_style="flat")))):
                # (Where the land there is that way's own ground, and no piece of what is on the flight's other side.)
                p = np.vstack([c := part.representative_point().coords[0], 0.9 * shapely.get_coordinates(part) + 0.1 * np.array(c)])
                to = beside[tree.nearest(part.representative_point())]
                its = land(shapely.get_coordinates(shapely.line_interpolate_point(to, shapely.line_locate_point(to, shapely.points(p)))))
                if (np.abs(land(p) - its) < stairs.BACKED).all():
                    shapes[k] = stairs.solid(shapes[k].difference(part, grid_size=0.001))
    meets = collections.Counter(stairs.key(p) for _, l, *_ in parts for p in {l.coords[0], l.coords[-1]})
    out = []
    for (q, line, v, z), shape in zip(parts, shapes):
        shape = shape.intersection(w.window).difference(taken)
        xy = shapely.get_coordinates(shapely.line_interpolate_point(line, v))
        on = shapely.intersects_xy(lanes, *xy.T)
        if on.any() and (np.abs(land(xy[on]) - z[on]) < stairs.BACKED).all():
            shape = shape.difference(lanes)
        if shape.area > 0.05:
            out.append((shape, line, v, z, tuple(meets[stairs.key(np.array(line.coords[k]))] < 2 for k in (0, -1))))
    return out, flown


def afoot(w):
    """The sixth stage: the subways, and the steps where a mapped path climbs a wall. Sets
    flights: [(outline, line, stations, heights)]."""
    r, data, window, found = w.r, w.data, w.window, w.found
    r.walks, left = F.subways(data, [p for p in r.profiles if p.c.mode == "rail"], lambda xy: open_floor(w, xy), window, w.lidar, w.unseen,
                             (shapely.union_all([g for g, _ in data["raised"]]), w.faces.brinks) if data.get("raised") else None)
    r.unwalked += left
    down = {v.id for p in r.walks for v in ([p] if p.steps else p.parts)}
    drawn_ = {v for c in found for v in c.sources}
    for v, why in r.unwalked:
        # (A note on a drawn route is told with it, never in its place.)
        if v in drawn_ and v in r.ledger:
            r.ledger[v] = f"{r.ledger[v]}; UNRESOLVED: {why}"
        elif v in r.ledger:
            r.ledger[v] = f"UNRESOLVED: {why}"
    r.ledger.update({v: "solved, a storey down" for v in down})
    lanes_ = shapely.union_all([c.line for c in found]).buffer(LANES / 2)
    sheer = shapely.union_all([w.faces.walls, *(p.boundary for _, p in w.ground)])
    # The mapped flights in the open, each whole, and what of the paths at their ends goes with them.
    flights, flown = mapped_flights(w, down, sheer, lanes_)
    stairs_ = shapely.union_all([f[0] for f in flights])
    shapely.prepare(stairs_)

    def floor_(xy):
        """`floor_at`, but on a flight its own."""
        z, on = floor_at(w, xy), shapely.intersects_xy(stairs_, *xy.T) if flights else np.zeros(len(xy), bool)
        for k in np.flatnonzero(on):
            p = shapely.Point(xy[k])
            _, l, v, h, *_ = min(flights_, key=lambda f: (f[0].distance(p), f[1].distance(p)))
            z[k] = np.interp(l.project(p), v, h)
        return z
    flights_ = list(flights)
    # A mapped path goes on over a wall: there are steps.
    for way in data["ways"]:
        t = way["tags"]
        if way["id"] in flown:
            continue
        if t.get("highway") not in C.WALKED or way["id"] in down or len(way["pts"]) < 2 or C.layer(t) or any(t.get(k, "no") != "no" for k in ("bridge", "tunnel", "covered", "indoor")) or t.get("level", "0") != "0":
            continue
        path = shapely.LineString(way["pts"][:, :2])
        near_ = path.intersection(sheer)
        if near_.is_empty:
            continue
        s = np.arange(0, path.length, 0.5)
        xy = shapely.get_coordinates(shapely.line_interpolate_point(path, s))
        ok = (shapely.distance(near_, shapely.points(xy)) < 2 * REACH) & shapely.contains_xy(window, *xy.T) & ~shapely.contains_xy(w.decked, *xy.T)
        for a, b in zip(*(np.flatnonzero(np.diff(np.r_[False, ok, False].astype(int)))[n::2] for n in (0, 1))):
            v, z = s[a:b], floor_(xy[a:b])
            if b - a < 3 or not np.isfinite(z).all():
                continue
            # (The nearest to the ground that nowhere is steeper than stairs.)
            far = STAIRS * np.abs(v[:, None] - v[None])
            even = ((z + far).min(1) + (z - far).max(1)) / 2
            # (Where it joins one of the flights above, it starts from that.)
            on = np.flatnonzero(shapely.intersects_xy(stairs_, *xy[a:b].T))
            if len(on):
                q = on[np.abs(v[:, None] - v[on]).argmin(1)]
                even = np.clip(even, z[q] - STAIRS * np.abs(v - v[q]), z[q] + STAIRS * np.abs(v - v[q]))
            # (A street is not cut up for it.)
            for q in np.flatnonzero(shapely.contains_xy(lanes_, *xy[a:b].T)):
                even = np.clip(even, z[q] - far[q], z[q] + far[q])
            off = np.abs(even - z) > 0.05
            for c, e in zip(*(np.flatnonzero(np.diff(np.r_[False, off, False].astype(int)))[n::2] for n in (0, 1))):
                c, e = max(c - 3, 0), min(e + 3, len(v))
                rise = np.abs(np.diff(z[c:e])).max() if e - c > 1 else 0
                # (A whole storey is more likely two levels than one path.)
                if rise < STAIR or rise > STOREY and t["highway"] != "steps":
                    continue
                line = shapely.ops.substring(path, v[c], v[e - 1])
                shape = line.buffer(FLIGHT, cap_style="flat").difference(shapely.union_all([lanes_, *(f[0] for f in flights)]))
                if shape.area > 0.5:
                    flights.append((shape, line, v[c:e] - v[c], even[c:e], *([(True, True)] if len(on) and ((on >= c) & (on < e)).any() else [])))
    r.flights = [(np.round(l.centroid.coords[0], 1).tolist(), round(float(z[-1] - z[0]), 2)) for _, l, _, z, *_ in flights]
    w.flights = flights
    w.lap("land")


def outlines(w):
    """The seventh stage: everything the plan is cut along, and what the cells are told by. Sets
    lines, looks (the survey's areas on the ground, by kind), paving (on decks), wells and lanes;
    on w.r the piers and the levels of the surfaces."""
    r, data, areas, window, found, here = w.r, w.data, w.areas, w.window, w.found, w.here
    ground, decks, covered, beside, own = w.ground, w.decks, w.covered, w.beside, w.own
    regions, underneath, flights = w.regions, w.underneath, w.flights
    looks = {k: areas.union(k, 0).intersection(window) for k in ("road", "pavement", "cycleway", "median", "rail", "green")}
    top_road = areas.union("carriageway", 1)
    top_paving = shapely.union_all([areas.union("pavement", k) for k in (1, 2, 3)]).difference(top_road)
    lines = [areal(p).boundary for _, p in ground + decks + covered + beside + own + w.slabs] + [g.boundary for g in looks.values() if not g.is_empty] + [top_road.intersection(window).boundary, top_paving.intersection(window).boundary] + [p.boundary for p in regions] + [f[0].boundary for f in flights]
    wells = F.wells(data).intersection(window)
    lines += [p.shape.boundary for p in r.platforms + r.walks] + ([wells.boundary] if not wells.is_empty else [])
    lines += [l for p in r.walks for l in F.brinks(p, lambda xy: floor_at(w, xy) - CRUST)]
    piers = columns(data, shapely.union_all([p for _, p in decks]))
    # (None stands in a street: the map and the survey differ by a metre there.)
    lanes = shapely.union_all([part for i in here if found[i].mode != "rail" for part in spans(found[i], ("ground", "covered"), 0)]).buffer(1.5)
    r.dropped_piers = [np.round(p.centroid.coords[0], 1).tolist() for p in piers if p.intersects(lanes)]
    piers = [p for p in piers if not p.intersects(lanes)]
    lines += [p.boundary for p in piers]
    # (Where a deck is open over what is below it and where it is solid: E1.)
    lines += [h.boundary for h in (areal(h.intersection(window)) for _, _, h in underneath) if not h.is_empty]
    r.piers = piers
    levels = {**{s.name: 1 for s in r.surfaces.values()}, **layers(decks), **{s.name: 1 for s, _ in w.slabs}}
    r.levels = levels  # (read only, as r.faces)
    w.lines, w.looks, w.paving, w.wells, w.lanes = lines, looks, top_paving, wells, lanes
    # (What each route is told as before any tile is shelled: `shell`.)
    w.standing = [(c.status, c.why, c.fell) for c in found]


def twin(x):
    """A copy of an object that has the same things: what is then set on one is not on the other."""
    y = object.__new__(type(x))
    y.__dict__.update(x.__dict__)
    return y


def squeezed(conflicts, surfaces):
    """Too little room over a route: drawn as it is, the room squeezed, and told, of the routes at
    each place (`SQUEEZED`) and not of all that are joined into its surface."""
    for name in dict.fromkeys(c["route"] for c in conflicts):
        tight = [c for c in conflicts if c["route"] == name]
        at = shapely.points([c["at"] for c in tight])
        for s in surfaces:
            if s.name != name:
                continue
            far = np.array([shapely.distance(m.c.line, at) for m in s.members])
            for m, here in zip(s.members, far <= np.maximum(far.min(0), SQUEEZED)):
                if here.any():
                    mine = [tight[k] for k in np.flatnonzero(here)]
                    worst = max(mine, key=lambda c: c["short"])
                    C.fall(m.c, f"no room under {worst['under']}: {worst['short']} m short at {worst['at']}",
                           [(q - SQUEEZED, q + SQUEEZED, tuple(c["at"])) for c, q in zip(mine, shapely.line_locate_point(m.c.line, at[here]).tolist())])


def shell(w, out):
    """The last stage, for `out` (a polygon: all of w.out, or a tile of it): the window's Result
    with the mesh of `out`, and its conflicts, status, ledger and other metres counted in `out`.
    Nothing the stages before decided is changed, so it can be run for one tile after another, in
    any order, each as if it were the only one: `w` keeps its own Result and land as they were.
    (One thing is shared: a corridor's own `status`, `why` and `fell` are as the last shell left them.
    What a tile's routes are told as is its Result's `status`.)"""
    if not w.window.covers(out):
        raise ValueError(f"{out.bounds} is not inside the window that was planned ({w.window.bounds})")
    r = twin(w.r)
    r.ledger = dict(w.r.ledger)
    for c, told in zip(w.found, w.standing):
        c.status, c.why, c.fell = told
    if out is not w.out:
        # (What the stages before told of the whole output, told of this part of it.)
        r.blind, r.assumed = refused(w.blind, out), assumed(w.bare, out)
        r.underdeck = carried(w.data, w.decks, w.underneath, out, w.match)
    land = twin(w.land)
    land.known = {}  # (the heights kept for this mesh's corners)
    found, faces, regions, flights = w.found, w.faces, w.regions, w.flights
    ground, decks, covered, beside, own = w.ground, w.decks, w.covered, w.beside, w.own
    looks, paving, wells, lanes, piers = w.looks, w.paving, w.wells, w.lanes, r.piers

    def surfaces(points):
        """What each point lies in, of the streets, tracks, decks and what covers them."""
        hit = [[] for _ in points]
        for n, items in enumerate((ground, decks, covered)):
            if items:
                for a, b in shapely.STRtree([p for _, p in items]).query(points, predicate="within").T:
                    hit[a].append((n, int(b)))
        return [tuple(sorted(h)) for h in hit]
    made = made_of = cells(w.lines, out)
    if w.weld:
        made, made_of = welded(made, WELD, surfaces)
    tree = lambda items: (shapely.STRtree([p for _, p in items]), items)
    # (A cell that takes in a sliver is decided where it was without: `made_of`.)
    centre = [g.representative_point() for g in made_of]

    def owners(items):
        """Each cell's [(surface)] of those it lies in."""
        hit = [[] for _ in made]
        if items:
            t, _ = tree(items)
            for a, b in t.query(centre, predicate="within").T:
                hit[a].append(items[b][0])
        return hit
    slab = owners(w.slabs)
    on_ground, on_deck, in_cover, by_track, in_lane = owners(ground), owners(decks), owners(covered), owners(beside), owners(own)
    t = shapely.STRtree(regions)
    region = np.full(len(made), -1)
    a, b = t.query(centre, predicate="within")
    region[a] = b
    lost = np.flatnonzero((region < 0) & np.array([not g for g in on_ground]))
    if len(lost) and len(regions):  # (slivers that rounding left between two)
        region[lost] = t.nearest([centre[k] for k in lost])
    steps = np.full(len(made), -1)
    if flights:
        a, b = shapely.STRtree([f[0] for f in flights]).query(centre, predicate="within")
        steps[a] = b
    patch = np.full(len(made), -1)
    a, b = shapely.STRtree(faces.shapes).query(centre, predicate="within")
    patch[a] = b
    lost = np.flatnonzero(patch < 0)
    if len(lost):
        patch[lost] = shapely.STRtree(faces.shapes).nearest([centre[k] for k in lost])
    platform, walk, well = np.full(len(made), -1), np.full(len(made), -1), np.zeros(len(made), bool)
    for into, items in ((platform, r.platforms), (walk, r.walks)):
        if items:
            a, b = shapely.STRtree([p.shape for p in items]).query(centre, predicate="within")
            into[a] = b
    if not wells.is_empty:
        shapely.prepare(wells)
        well = shapely.contains(wells, centre)
    paths_ = shapely.contains(lanes, centre) if not lanes.is_empty else np.zeros(len(made), bool)
    look = {}
    for name in ("green", "median", "cycleway", "pavement", "rail", "road"):
        shapely.prepare(looks[name])
        look[name] = shapely.contains(looks[name], centre)
    shapely.prepare(paving)
    slabs = shapely.contains(paving, centre)
    shaft = np.zeros(len(made), bool)
    if piers:
        shaft[shapely.STRtree(piers).query(centre, predicate="within")[0]] = True
    r.conflicts, r.short = [], []

    def top_of(k, xy):
        """The highest the ground is seen in a cell, on its own side of any wall. (Not LiDAR's
        own in a survey building or under a deck: it has the roof there. Then nothing.)"""
        z = faces.height(int(patch[k]), xy) if patch[k] >= 0 else np.full(len(xy), np.nan)
        if np.isfinite(z).all():
            return z.max()
        sky = ~shapely.intersects_xy(w.unseen, *xy.T) & ~shapely.contains_xy(w.dark, *xy.T)
        return w.lidar.at(xy[sky]).max() if sky.any() else -np.inf

    trains = shapely.union_all([p.c.line for p in r.profiles if p.c.mode == "rail"])
    shapely.prepare(trains)

    def clear_of_trains(k):
        return trains.is_empty or shapely.distance(trains, made[k]) > F.OFF_TRACK

    def dig(k, xy, spaces, base, crust, floor, s):
        """A subway under what is there already, or its stairs cut into it."""
        sub = r.walks[walk[k]]
        z, roof, level, head = sub.at(xy), base - crust, -1, F.HEAD + F.SLOPE * sub.steps
        middle = shapely.get_coordinates(centre[k])[0]
        sky = well[k] or sub.seen(middle)
        for bed, _, hi, _ in spaces:
            level = -2
            if (bed - CRUST - z).min() >= head:
                roof = np.minimum(roof, bed - CRUST)
            elif (z - hi).min() < CRUST:
                return base, floor  # (It opens into it.)
        if (roof - z).min() >= head - 0.01 and not sky:
            spaces.append((z, (sub.name, "stairs" if sub.steps else "paving", level), np.minimum(roof, z + F.ROOM + F.SLOPE * sub.steps), f"roof/{floor[0]}"))
        elif (base - z).max() <= 0.02:
            pass  # (It is out.)
        elif level == -1 and (sky or sub.comes_out(middle)) and not (s and (s.kind == "rail" and platform[k] < 0 and not clear_of_trains(k) or paths_[k])):
            return np.minimum(base, z), (sub.name, "stairs" if sub.steps else "paving", 0)
        else:
            r.short.append({"route": sub.name, "under": floor[0], "at": np.round(xy.mean(0), 1).tolist(), "free": round(float((roof - z).min()), 2)})
        return base, floor

    def stack(k, xy):
        if on_ground[k]:
            s = on_ground[k][0]
            # (Ballast far from any track carries none.)
            middle = np.unique(np.round(shapely.get_coordinates(made_of[k]), 4), axis=0).mean(0) if made_of[k] is not made[k] else None
            base, crust = lie(w, s, xy, int(patch[k]), middle), CRUST if s.kind == "rail" and walk[k] >= 0 and clear_of_trains(k) else s.depth
            floor = (s.name, "ballast" if s.kind == "rail" else "asphalt", 0)
        else:
            s = None
            base, crust = land.kept(region[k], xy) if region[k] >= 0 else np.full(len(xy), np.nan), CRUST  # (no land left in the box)
            kind = next((v for n, v in (("road", "asphalt"), ("rail", "ballast"), ("pavement", "paving"), ("cycleway", "asphalt"), ("median", "paving"), ("green", "grass")) if look[n][k]), "earth")
            floor = (f"land/{region[k]}", kind, 0)
            if np.isnan(base).any():
                # A sliver of land no source says the height of: as high as what it lies beside.
                n = min(ground, key=lambda g: g[1].distance(centre[k]))
                base = n[0].at(xy)
        if platform[k] >= 0:  # (A lane mapped along a platform is on it.)
            p = r.platforms[platform[k]]
            base, crust, floor = p.at(xy), CRUST, (p.name, "paving", 0)
        if steps[k] >= 0:
            _, l, v, z, *ends = flights[steps[k]]
            at = shapely.line_locate_point(l, shapely.points(xy))
            # (Its ends run out into the ground across their whole width; a flight's own, and of steps that go on from one, where the ground is at its height.)
            a, b = ends[0] if ends else (True, True)
            on = np.clip(np.minimum(at if a else np.inf, l.length - at if b else np.inf), 0, 1)
            here = stairs.across(l, v, z, xy) if ends else np.interp(at, v, z)
            if ends:
                on = np.where(np.abs(base - here) < stairs.RUNS_OUT, on, 1.0)
            base = on * here + (1 - on) * base
            floor = (floor[0], "paving", 0)
        spaces = []
        for t in by_track[k]:
            # Land beside an open track is cut back to its bed; another route's surface
            # there, a storey up, hangs over it.
            if s is None and t not in in_cover[k] and platform[k] < 0:
                base = np.minimum(base, t.at(xy))
        for t in {id(t): t for t in in_cover[k] + (by_track[k] + [t for t in in_lane[k] if t is s] if s else [])}.values():
            if t in on_deck[k]:
                continue
            bed = t.at(xy)
            if t is s:
                # (Its paving is the roof here, and its own lane still goes on below.)
                bed = t.on_side(xy, shapely.get_coordinates(centre[k])[0]) if t.kind != "rail" else base
                if np.median(base - bed) < APART or (base - CRUST - bed.max() < t.high(xy) - HAIR).any():
                    continue
            if s is not None and np.median(base - bed) < APART:
                continue
            # (A lorry is level across a street that leans.)
            least = (bed if t.kind == "rail" else bed.max()) + t.members[0].bed + t.high(xy)
            if s is None:
                base = np.maximum(base, least + CRUST + (0 if t.kind == "rail" else SPARE))
            elif (base - crust < least).any() and t is s or (base - crust < least).any() and max(base.max(), top_of(k, xy)) > (least + CRUST).min() - 0.05:
                # Partly on the street over the tunnel and partly on the one that comes out of
                # it: it is roof, and what is lower meets it at a wall. (Or short by a hair.)
                base, crust = np.maximum(base, least + CRUST + (0 if t.kind == "rail" else SPARE)), CRUST
            hi = np.minimum(base - crust, bed + t.members[0].bed + t.room)
            if (hi < least - 0.01).any():
                r.conflicts.append({"route": t.name, "under": floor[0], "at": np.round(xy.mean(0), 2).tolist(), "short": round(float((least - hi).max()), 3)})
            spaces.append((bed, (t.name, "ballast" if t.kind == "rail" else "asphalt", -1), hi, f"roof/{floor[0]}"))
        if walk[k] >= 0:
            base, floor = dig(k, xy, spaces, base, crust, floor, s)
        above = sorted(((d, d.at(xy)) for d in on_deck[k] if d is not s), key=lambda q: q[1].mean())
        lo, tag = base, floor
        for d, top in above:
            under = top - d.depth
            # (An abutment: the land comes up to the deck and stops at its underside.)
            lo = np.minimum(lo, top)
            # (Solid up to it, nothing under it (E1): an embankment, no slab over a void.)
            if not shaft[k] and (np.maximum(under, lo) - lo).max() > 0.05:
                spaces.append((lo, tag, np.maximum(under, lo), f"deck/{d.name}"))
            name = "ballast" if d.kind == "rail" else "paving" if slabs[k] else "asphalt"
            lo, tag = top, (d.name, name, r.levels[d.name])
        if slab[k]:
            # (The survey has both floors, this one and the one under it. One with no room to
            # stand in is none: solid; and a street that is up here already is what is here.)
            d = slab[k][0]
            top = d.at(xy)
            if (top - d.depth - lo).min() >= F.HEAD:
                spaces.append((lo, tag, top - d.depth, f"deck/{d.name}"))
                lo, tag = top, (d.name, d.kind, r.levels[d.name])
            elif s is None:
                lo, tag = np.maximum(lo, top), (tag[0], d.kind, tag[2])
        spaces.append((lo, tag, None, ""))
        return spaces
    # Every height at once: one at a time takes ten times as long.
    use, on_land = {}, {}
    for k, g in enumerate(made):
        xy = np.round(shapely.get_coordinates(g), 4)
        for s in {id(s): s for s in on_ground[k][:1] + on_deck[k] + in_cover[k] + by_track[k]}.values():
            use.setdefault(id(s), (s, []))[1].append(xy)
        if not on_ground[k] and region[k] >= 0:
            on_land.setdefault(region[k], []).append(xy)
    for s, xy in use.values():
        s.at(np.unique(np.vstack(xy), axis=0))
    batch = {}
    for k, g in enumerate(made):
        if on_ground[k] and on_ground[k][0].kind != "rail" and patch[k] >= 0:
            batch.setdefault((id(on_ground[k][0]), int(patch[k])), (on_ground[k][0], []))[1].append(np.round(shapely.get_coordinates(g), 4))
    for (_, f), (s, xy) in batch.items():
        ahead(w, s, np.unique(np.vstack(xy), axis=0), f)
    for g, xy in on_land.items():
        land.keep(g, np.unique(np.vstack(xy), axis=0))
    land.meet()
    r.mesh = compile_(made, stack, crest(w.data["lines"]))
    r.land, r.regions, r.cells = land, regions, made
    r.ground, r.decks, r.covered = ground, decks, covered
    squeezed(r.conflicts, r.surfaces.values())
    r.status = status(found, w.blind, r.absent, out)
    for rid, v in r.status.items():
        for way in v["sources"] if v["status"] == "fallback" else ():
            if not r.ledger.get(way, "").startswith(("UNRESOLVED", "FALLBACK")):
                r.ledger[way] = f"FALLBACK: {v['why']}"
    for c in found:
        if c.status == "fallback" and c.mode != "road":
            on_axis(c, r.ledger, f"FALLBACK: on {c.id.split('@')[0]}, {c.why}", w.match)
    # (However many routes fall back, each is refused or falls back on its own, a fault told
    # with it, and the window is solved without what they lack: owner, 23 December, E5.)
    w.lap("surfaces")
    r.ms = dict(w.ms)
    return r
