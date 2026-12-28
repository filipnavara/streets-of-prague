"""The evidence stage of a window's solve: its routes, and what the survey, the map and LiDAR
where it may be read say of each. And `Work`, what the stages (evidence.py, plan.py, fill.py;
`build.solve_window` has their order) hand on to each other."""
import time

import numpy as np
import shapely
import shapely.ops

from . import corridors as C
from .corridors import SAME
from .trace import trace

PAST = 6.0     # m past the output that Faces and the land reach, for its edges
BEYOND = 14.0  # m past that again, in which corridors side by side count as one surface


class Result:
    pass


class Work:
    """What the stages of one solve hand on, each stage run once and in this order: evidence,
    plan, transport, surfaces, land, afoot, outlines; then `fill.shell(w, out)` for as many
    outputs inside `out` as are wanted. A stage reads what those before it set (each says in its
    docstring what it sets) and nothing outside `w`.

    `out`: what is solved for. `window`: `past` metres round it: what Faces cuts up, what is
    given to the routes' surfaces, and the land. `near`: BEYOND round that: the corridors that
    count. (`near` grows with `past`: a corridor in the window that `near` left out would have
    no surface there.) The records must go on past `near`. `r`: the Result so far, without what
    `shell` makes. `weld`: no slivers: cells under `solid.WELD` wide go to the cell beside
    them."""

    def __init__(self, data, output, past=PAST, fixed=None, weld=True):
        self.data, self.past, self.fixed, self.weld = data, past, fixed, bool(weld)
        self.r, self.ms, self._t = Result(), {}, time.perf_counter()
        self.r.ms = self.ms
        self.r.weld = self.weld  # (a kept solve says how it was made)
        self.out = shapely.union_all([shapely.box(*b) for b in output])
        self.near = self.out.buffer(past + BEYOND)
        self.window = self.near.buffer(-BEYOND)  # a little past the output, for its edges

    def lap(self, name):
        t = time.perf_counter()
        self.ms[name] = round(1000 * (t - self._t))
        self._t = t


# A line of the survey's over the ground (a deck's edge or outline) whose vertices lie on one
# straight grade for GRADED_RUN m or more, to within GRADED_TOL (the survey's rounding, a
# centimetre each way), has had its heights filled in between two that were measured (the deck
# of Palackého most: 109 vertices on one grade from abutment to abutment, 0.4-1.6 m under the
# deck). It is told by a surveyed axis's own heights on the deck: a vertex of one nearer than
# GRADED_NEAR to the run, off its grade by more than GRADED_OFF and less than SAME (further off,
# it is on another level). Then the run's inner vertices are no heights. A deck with no axis on
# it, or one that agrees with its grade, keeps every height its lines have. (Vertices less than
# GRADED_JOIN apart, a jog at a pier, are one place. From the survey only; never LiDAR.)
GRADED_TOL, GRADED_RUN, GRADED_JOIN = 0.02, 100.0, 3.0
GRADED_NEAR, GRADED_OFF = 8.0, 0.15


def contradicted(run, axes):
    """Whether a surveyed axis's own heights (`axes`: DI vertices, [n, 3]) beside the inside of
    `run` (a line's vertices on one grade) lie off its grade (GRADED_OFF to SAME)."""
    if axes is None or not len(axes):
        return False
    line = shapely.LineString(run[:, :2])
    pts = shapely.points(axes[:, :2])
    near = shapely.distance(line, pts) < GRADED_NEAR
    if not near.any():
        return False
    s = shapely.line_locate_point(line, pts[near])
    inside = (s > 1.0) & (s < line.length - 1.0)
    if not inside.any():
        return False
    at = np.r_[0, np.cumsum(np.hypot(*np.diff(run[:, :2], axis=0).T))]
    grade = np.interp(s[inside], at, run[:, 2])
    off = np.abs(axes[near][inside, 2] - grade)
    return bool(((off > GRADED_OFF) & (off < SAME)).any())


def ungraded(p, axes=None):
    """A line's vertices [n, 3] with the inner ones of each run graded in (above) as no height."""
    p = np.array(p, float)
    ok = np.flatnonzero(np.isfinite(p[:, 2]))
    if len(ok) < 4:
        return p
    q = p[ok]
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(q[:, :2], axis=0).T))]
    g = [0]
    for k in range(1, len(q)):
        if s[k] - s[g[-1]] >= GRADED_JOIN:
            g.append(k)
    i = 0
    while i < len(g) - 2:
        j = i + 2
        best = None
        while j < len(g):
            a, b = g[i], g[j]
            mid = np.arange(a + 1, b)
            line = np.interp(s[mid], [s[a], s[b]], [q[a, 2], q[b, 2]])
            if len(mid) and np.abs(q[mid, 2] - line).max() > GRADED_TOL:
                break
            best = j
            j += 1
        if best is not None and s[g[best]] - s[g[i]] >= GRADED_RUN and best - i >= 3 and contradicted(q[g[i]:g[best] + 1], axes):
            p[ok[g[i] + 1:g[best]], 2] = np.nan
            i = best
        else:
            i += 1
    return p


def evidence(w):
    """The first stage: the routes and what is known of each one's heights. Sets `w`'s data,
    found, blind, lidar, areas, match, cover, over, aloft, roofs, unseen, by_deck, hide."""
    r = w.r
    # (A deck's line graded in between two measured heights, told by a surveyed axis on it:
    # `ungraded`.)
    data = dict(w.data)
    axes = np.concatenate([q["pts"][np.isfinite(q["pts"][:, 2])] for q in data["rails"] if len(q["pts"])] or [np.empty((0, 3))])
    data["lines"] = [{**l, "pts": ungraded(l["pts"], axes)} if l["level"] > 0 else l for l in data["lines"]]
    # (No LiDAR is read on or under a deck, in a survey building, on or under a survey surface
    # over the ground, or under ground-level cover, as a height or to tell anything by, nor
    # from beside them: E1, and the O2 roof streets' own.)
    hide = C.unread(data)
    lidar, areas = C.Lidar(data["lidar"], hide=hide), C.Areas(data)
    data, r.roofed = C.grounded(dict(data), lidar)
    areas = C.Areas(data)
    r.misread = C.misread(data, lidar)
    found, r.ledger = C.routes(data)
    match = C.matched(data)  # (which mapped track is on which surveyed axis, one to one)
    # Where LiDAR has a roof over a corridor: never read there, as a height or to tell by.
    cover = C.Cover(data, areas, match, lidar)
    r.roofs = C.classify(found, data, lidar, areas, cover)
    # Every surface the survey has over the ground (but a building) is a deck: LiDAR has what
    # is under it, never it, and is not read there, nor to tell anything by. (The roofs
    # `grounded` has put on the ground's level are in survey buildings: `cover.houses`.)
    over = shapely.union_all([areas.union("aloft", 1), *(g for (kind, level), gs in areas.by.items() if kind == "rail" and level > 0 for g in gs)]).buffer(1.5)
    # (And every mapped deck, whole, whatever the survey has of it: a bridge, a way over a
    # covered way. Owner, 23 December: E1, E3.)
    aloft = shapely.union_all([over, C.aloft(data), C.under_decks(data)])
    # (And under a roof at the ground's level: a covered way, a building passage.)
    roofs = C.floored(data)
    unseen = shapely.union_all([aloft, cover.houses, roofs])
    shapely.prepare(unseen)
    by_deck = over.buffer(4)
    shapely.prepare(over), shapely.prepare(by_deck)
    C.hidden(found, lidar, over, cover)
    r.traced = trace(found, data, lidar, over, areas.union("aloft", 1), areas.union("road", 0), cover)
    blind = C.observe(found, data, lidar, areas, match, cover)
    # The mapped tracks no surveyed axis is on: service track, and running track off its axis.
    more, ledger, r.absent, lost = C.unsurveyed(found, data, lidar, over, areas, match, cover)
    found += more
    blind += lost
    r.ledger.update(ledger)
    # (From here on, what tells routes and levels apart never reads LiDAR under a roof.)
    C.settle(found, cover)
    r.touch = C.touching(found)
    w.lap("evidence")
    for c in blind:
        said = f"not drawn: {c.why}" if c.status == "not drawn" else f"UNRESOLVED: {c.unknown or 'too few heights on it'}"
        for v in c.sources:
            r.ledger[v] = said
        on_axis(c, r.ledger, said.replace(": ", f": on {c.id}, ", 1), match)
    # A blind route, track or street, that no fallback could solve, is refused on its own:
    # told (`status`, "blind", with its metres; a fault), not drawn, and the window solved
    # without it. Nothing is dropped without a word.
    r.blind = refused(blind, w.out)
    w.data, w.found, w.blind, w.match, w.cover = data, found, blind, match, cover
    w.lidar, w.areas, w.hide = lidar, areas, hide
    w.over, w.by_deck, w.aloft, w.roofs, w.unseen = over, by_deck, aloft, roofs, unseen


def refused(blind, out):
    """`Result.blind`: the blind routes, and how much of each is in `out`."""
    return C.told([c for c in blind if c.status != "not drawn"], out)


def on_axis(c, ledger, text, match):
    """The ledger of the mapped tracks `matched` puts on a track corridor's axes, that were told
    solved: `text`."""
    for a in c.sources:
        for w in match["axes"].get(a, {}):
            if ledger.get(w, "").startswith("solved"):
                ledger[w] = text


AT_EDGE = 1.0  # m: a place this near an area is in it (a place is told to the middle of a cell)
WORST = ("blind", "fallback", "unsurveyed", "not drawn")  # what a route cut in two is told as: the worst of its pieces


def status(found, blind, absent, out):
    """{route: {status, mode, kind, why, sources, length, inside, at, stretches}} of every route not
    solved as surveyed: "fallback" (drawn, a fault of its kind), "unsurveyed" (service track,
    drawn, no fault), "blind" (not drawn) and "not drawn" (service track in a tunnel, covered
    or in a building). A route cut in two is told once, as the worst of its pieces (WORST): a
    fallback on any of them is a fallback. `absent`: {way: (why, what of it is not drawn)}.
    A fallback's metres are those of what it fell back on (`corridors.stretches`), and `stretches` has
    what of that is in `out` (or all, where none is). A place in `out` is a fault of `out` though its
    route's axis runs past the edge there: then the stretch counts as inside."""
    out_ = {}
    drawn, fell = {c.id.split("@")[0] for c in found}, {}
    for c in [*found, *blind]:
        state = c.status if c.status == "not drawn" else "blind" if any(c is b for b in blind) else c.status
        if not state:
            continue
        rid, why = c.id.split("@")[0], c.why if state != "blind" else c.unknown or "too few heights on it"
        if state == "not drawn" and rid in drawn:
            # (Partly drawn: what is not drawn is told on its own, with where it is, so that
            # only that is not judged.)
            rid = f"{rid} (not drawn)"
        v = out_.setdefault(rid, {"status": state, "mode": c.mode, "kind": "street" if c.mode == "road" else "footpath" if c.mode == "walk" else "track", "why": why,
                                  "sources": list(c.sources), "length": 0.0, "inside": 0.0, "at": [round(v, 1) for v in c.line.interpolate(0.5, normalized=True).coords[0][:2]]})
        if rid.endswith(" (not drawn)"):
            v.setdefault("pieces", []).append(np.round(shapely.get_coordinates(c.line), 2).tolist())
        if WORST.index(state) < WORST.index(v["status"]):
            v["status"] = state
        length, inside = c.line.length, c.line.intersection(out).length
        if state == "fallback":
            length, inside = 0.0, 0.0
            for a, b, places in C.stretches(c):
                g = shapely.ops.substring(c.line, a, b)
                here = g.intersection(out)
                if here.length < 0.05 and any(out.distance(shapely.Point(p)) < AT_EDGE for p in places):
                    here = g
                length, inside = length + g.length, inside + here.length
                fell.setdefault(rid, ([], []))[0 if here.length >= 0.05 else 1].extend(q for q in shapely.get_parts(here if here.length >= 0.05 else g) if q.length > 0)
        v["length"] = round(v["length"] + length, 1)
        v["inside"] = round(v["inside"] + inside, 1)
        if why and why not in v["why"]:
            v["why"] += f"; {why}"
    for rid, (here, past) in fell.items():
        if out_[rid]["status"] == "fallback":
            of = here or past
            out_[rid]["stretches"] = [np.round(shapely.get_coordinates(g), 2).tolist() for g in of]
            out_[rid]["at"] = [round(v, 1) for v in max(of, key=lambda g: g.length).interpolate(0.5, normalized=True).coords[0][:2]] if of else out_[rid]["at"]
    for v in out_.values():
        if len(v.get("pieces", ())) > 1:
            # (Not drawn in pieces: the metres of them all, not of the first.)
            import re
            head = re.sub(r", [0-9.]+ m( \(.*\))?$", "", v["why"].split("; ")[0])
            v["why"] = f"{head}, {v['length']} m in {len(v['pieces'])} pieces"
    for w, (why, gone) in absent.items():
        key = w
        if w in out_:
            # (Drawn but for that: told there, and what is not drawn counted on its own.)
            out_[w]["why"] += f"; {why}"
            key = f"{w} (not drawn)"
        longest = max(shapely.get_parts(gone), key=lambda g: g.length, default=None)
        at = longest.interpolate(0.5, normalized=True) if longest is not None and longest.length else None
        out_[key] = {"status": "not drawn", "mode": None, "kind": "track", "why": why, "sources": [w], "length": round(gone.length, 1),
                     "inside": round(gone.intersection(out).length, 1), "at": [round(at.x, 1), round(at.y, 1)] if at else None}
    return out_
