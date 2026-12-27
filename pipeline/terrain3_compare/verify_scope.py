"""Whether a change of the checker (or of the solver under a frozen checker) hides a fault:
Terrain V3 step 5's counter-test. Written apart from terrain3/expect.py: it reads the records,
the survey verdict's product and the finished mesh, never the checker's evidence code.

    python -m terrain3_compare.verify_scope BEFORE AFTER --set census|g1|squares [--mesh DIR] [--json OUT]

BEFORE and AFTER are folders of reports (census.py run --out, area.py --json) with "problems"
and "judged". The unit of proof is the fault point: every point of BEFORE with no point of the
same route within LOST m in AFTER is lost, whether its cluster went or only shrank. A lost point
passes only if
  - it is off every structure, survey building and cover (the verdict's mask, a tunnel, hall or
    covered way, a route off level 0), and
  - the survey gives it a height by the checker's own rule, worked out here from the records:
    for a street or tram, in-scope carriageway edges on the outline of the level-0 road or tram
    area that holds it (and within VERTEX m of one of their own vertices: a long chord is no
    height), within ALONG m along of its cross-section, the way to them inside that area: both
    sides LATERAL m apart or less, the straight line between the nearest of each; else the
    nearer alone within ONE_SIDE (rule 2); for a walk, the nearest such edge within WALK m on the
    outline of the road or pavement area that holds it (rule 4); a tram first by its own in-scope
    DI within DI_REACH (rule 6). Those heights are taken at the checker's stations along the
    route (its vertices and every metre); a station with none takes the straight line between
    the nearest stations with one within GAP m on both sides, or the one within SLAB m; a point
    between two stations, the straight line between them. A track (rail): its own in-scope DI
    vertices within DI_ALONG m along its axis, less the running line (their envelope), and
  - the floor is within the kind's limit of that height.
Two more, explained one by one and listed apart from the passes, off every structure only: a
lost point with no attributed survey where a stretch the verdict sets aside lies within
ASIDE_NEAR (it is no longer evidence) and the floor is within the limit of the open-ground LiDAR
cell ("released"); and one where the nearest in-scope edge within OPEN_PICK is within 1 m of
LiDAR and the floor within the limit of it ("unattributed pick", today's rule on in-scope
survey). This tool reads LiDAR on open ground only, never under a structure.
A lost point on or under a structure never passes by itself: it is listed with its anchors, the
first points off every structure along the network of streets, paths and tram axes either way
(within REACH m, branching where lines share a vertex): what its height between known ends leans
on. It passes only if there is one and every one passes: the test above, or, with no attributed
survey there, the floor within the limit of open LiDAR (as before), or a fault told there.
Per route: the route set and judged lengths must be identical, "metres judged by its ends" must
not grow unless a stretch the verdict sets aside lies along the route (it is no longer evidence:
listed with its reason), and every status change is listed. Points with no place (missing,
order) are compared by count. Bar: 0 lost points unexplained, nothing else changed.

The floor at a lost point: its own height where the fault was measured on the floor (evidence,
step); otherwise every floor the mesh has there (from --mesh DIR/<unit>.pkl, a kept solve, or
solved again), and all of them must pass.
"""
import argparse
import collections
import json
import pickle
import re
import sys
from pathlib import Path

import numpy as np
import shapely
from scipy.spatial import cKDTree

from terrain3 import verdict as V

LIMIT = {"road": 0.35, "walk": 0.6, "rail": 0.35, "tram": 0.3, "platform": 0.4}
OVER = {"rail": 0.2}   # m: the running line over the floor
LOST = 2.0     # m: a fault point with none of its route this near in AFTER is lost
SLAB = 2.0     # m along the route: a station with no height of its own takes one attributed this near (one side)
GAP = 4.0      # m along the route either way: between two attributed stations this near, the line between them
ALONG = 1.5    # m along: a cross-section's edges (rule 2)
LATERAL = 12.0  # m across: the farthest edge of the cross-section
WALK = 2.0     # m: a walk's kerb
ONE_SIDE = 2.0  # m: one side's edge alone attributes a street this near (rule 2; today's reach)
DI_REACH = 10.0  # m: a tram is by its own in-scope DI this near along it (rule 6)
DI_ALONG = 25.0  # m along a track's axis
STRIDE = 0.5   # m: steps along a route looking for its anchors
REACH = 400.0  # m along the network an anchor is looked for
ASIDE_NEAR = 2.0  # m: a set-aside stretch this near a route was evidence for it before (the old pick's reach)
OPEN_PICK = 2.0   # m: an edge this near an open point is the checker's pick where no area attributes one
SPAN = 1.5        # m round a bridge's way that is not open ground (the checker's SPAN)
ROUND = 0.01      # m: the slack of a floor at the very limit (the checker tells offsets to 1 cm)
READ = 10.0       # m: how far along its route a point's height is read between stations the checker is sure of
VERTEX = 10.0  # m from one of its own vertices that a surveyed line's height is known
FOOT = {"footway", "steps", "path", "pedestrian", "cycleway", "corridor"}
FLOORED = ("evidence", "step")


def read(folder):
    return {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in sorted((Path(folder) / "reports").glob("*.json"))}


def same_telling(*runs):
    """Refuses a run whose fallbacks are told of whole routes against one that tells the stretches (as
    gate.same_telling): the statuses of the one say nothing of the other's."""
    how = {"stretches" in f for reps in runs for r in reps.values() for f in r.get("features", []) if f["status"] == "fallback"}
    if len(how) > 1:
        raise SystemExit("one run tells a fallback of the whole route and the other of the stretch that fell back: tell the older run again (solve and judge its tiles that have one)")


def two_levels(scope, line, apart=1.0):
    """Points along a route (every metre) where the six nearest near-level carriageway vertices
    within OPEN_PICK (today's pick's) differ by `apart` m or more: [[x, y, low, high]]."""
    out = []
    if line is None or line.is_empty or not len(scope.vtx):
        return out
    tree = cKDTree(scope.vtx[:, :2])
    for g in shapely.get_parts(line):
        for s in np.arange(0, g.length + 1e-9, 1.0):
            q = np.array(g.interpolate(s).coords[0])
            k = [i for i in tree.query_ball_point(q, OPEN_PICK)]
            if len(k) < 2:
                continue
            k = sorted(k, key=lambda i: np.hypot(*(scope.vtx[i, :2] - q)))[:6]
            z = scope.vtx[k, 2]
            if np.ptp(z) >= apart:
                out.append([round(float(q[0]), 2), round(float(q[1]), 2), round(float(z.min()), 2), round(float(z.max()), 2)])
    return out


def unit_data(which, unit, rep, verdict):
    """(records restricted and with the verdict attached, output boxes) as the run read them."""
    if which == "squares":
        from terrain3_compare import area
        box = rep["box"]
        around = [box[0] - area.AROUND, box[1] - area.AROUND, box[2] + area.AROUND, box[3] + area.AROUND]
        return V.attach(area.restrict(area.records(rep.get("stratum") or "station"), around), verdict, around), [list(box)]
    from terrain3.build import restrict
    from terrain3.spikes import records as R
    from terrain3.spikes.census import AROUND
    tile = rep["box"]
    m = rep.get("margin", AROUND)
    box = [int(np.floor(tile[0] - m)), int(np.floor(tile[1] - m)), int(np.ceil(tile[2] + m)), int(np.ceil(tile[3] + m))]
    data = restrict(R.read_box(box, chosen=R.picked([tile[0] - m - 2, tile[1] - m - 2, tile[2] + m + 2, tile[3] + m + 2])), box)
    V.attach(data, verdict, box)
    return data, [tile]


def mesh_of(unit, mesh_dir, data, out):
    from terrain3.oracle import Mesh
    f = Path(mesh_dir) / f"{unit}.pkl" if mesh_dir else None
    if f is not None and f.exists():
        r = pickle.load(f.open("rb"))["r"]
    else:
        from terrain3.build import solve_window
        r = solve_window(data, out, log=lambda *a: None)
    return Mesh(r.mesh.t, r.mesh.owner)


def V_NAME(a):
    """An area's name as the survey verdict's V6 pairing gives it."""
    return a.get("id") or "@{:.1f},{:.1f}".format(*a["rings"][0][0][:2])


def level_vertices(p, st):
    """A line's vertices that a near-level stretch of it reaches (|dz| < 0.05 + 0.25 d to a
    neighbour with a height), within the stretches `st` in scope or covered (None: all)."""
    f = np.isfinite(p[:, 2])
    idx = np.flatnonzero(f)
    ok = np.zeros(len(p), bool)
    if len(idx) >= 2:
        q = p[idx]
        good = np.abs(np.diff(q[:, 2])) < 0.05 + 0.25 * np.hypot(*np.diff(q[:, :2], axis=0).T)
        ok[idx] = np.r_[good, False] | np.r_[False, good]
    if st is not None:
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))]
        keep = np.zeros(len(p), bool)
        for s0, s1, c in st:
            if c <= V.COVERED:
                keep |= (s >= s0 - 1e-3) & (s <= s1 + 1e-3)
        ok &= keep
    return p[ok]


class Scope:
    """The verdict's in-scope survey of a unit, and what speaks for a point (records only)."""

    def __init__(self, data):
        v = data["verdict"]
        self.areas = [a for a in data["areas"] if a["level"] == 0 and a["kind"] in ("road", "tram", "pavement")]
        polys = [V.polygon(a) for a in self.areas]
        self.kind = np.array([a["kind"] for a in self.areas], object)
        self.tree = shapely.STRtree(polys) if polys else None
        self.room = np.array([g.buffer(V.ON_RIM) for g in polys], object)
        shapely.prepare(self.room)
        name = {V_NAME(a): k for k, a in enumerate(self.areas)}
        pts, pairs, ids, vtx = [], [], [], [np.empty((0, 3))]
        for l in data["lines"]:
            if l["sort"] not in V.CARRIAGEWAY or not V.judged(l):
                continue
            e = v["lines"].get(l["id"])
            # (Today's pick: the line's near-level vertices in stretches in scope or covered; a
            # line the product lacks, all of them, as before.)
            vtx.append(level_vertices(l["pts"], None if e is None else e["st"]))
            if e is None:
                continue
            p = l["pts"]
            s = np.r_[0, np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))]
            f = np.isfinite(p[:, 2])
            if f.sum() < 2:
                continue
            for s0, s1, c in e["st"]:
                if c != V.IN:
                    continue
                # (The ends of a stretch on an area's outline too; one that only touches it is
                # not on it.)
                ends = [x for a0, a1, _ in e.get("on", []) if a1 > a0 for x in (a0, a1) if s0 <= x <= s1]
                st = np.unique(np.round(np.r_[np.arange(s0, s1, V.SPACING), s1, ends], 3))
                st = st[np.abs(st[:, None] - s[f][None, :]).min(1) <= VERTEX]
                q = np.column_stack([np.interp(st, s, p[:, 0]), np.interp(st, s, p[:, 1]), np.interp(st, s[f], p[f, 2])])
                for a0, a1, aid in e.get("on", []):
                    if aid in name and a1 > a0:
                        pairs += [(len(pts) + int(k), name[aid]) for k in np.flatnonzero((st >= a0 - 1e-3) & (st <= a1 + 1e-3))]
                pts += [tuple(x) for x in q]
                ids += [l["id"]] * len(q)
        self.pts = np.array(pts, float).reshape(-1, 3)
        self.vtx = np.vstack(vtx)
        self.pid = np.array(ids, object)
        paved = [k for k, a in enumerate(self.areas) if a["kind"] == "pavement"]
        if paved and len(self.pts):
            i, j = shapely.STRtree([polys[k].boundary for k in paved]).query(shapely.points(self.pts[:, :2]), predicate="dwithin", distance=V.ON_RIM)
            pairs += [(int(a), paved[b]) for a, b in zip(i, j)]
        pairs = sorted(set(pairs))
        # (Each in-scope point's areas, for the checker's "foreign" test of today's pick.)
        self.on_pts = collections.defaultdict(set)
        for i, a in pairs:
            self.on_pts[i].add(a)
        self.all_near = cKDTree(self.pts[:, :2]) if len(self.pts) else None
        self.pp = self.pts[[i for i, _ in pairs]] if pairs else np.empty((0, 3))
        self.ppid = self.pid[[i for i, _ in pairs]] if pairs else np.empty(0, object)
        self.last, self.at_point = set(), None
        self.pa = np.array([a for _, a in pairs], int)
        self.near = cKDTree(self.pp[:, :2]) if len(self.pp) else None
        # Where nothing is open ground, as the checker has it: the verdict's mask (decks, bridges,
        # ways above the ground, buildings, ground-level cover), under a deck (a transport area
        # above level 0, 1.5 m round: the checker's `overhead`), ways under a roof at the ground's
        # level (`V.overhead`), DI_COVER round, and SPAN round a bridge's way (past its ends too:
        # the mask's band of a bridge stops square at them). A tunnel or a covered way below the
        # ground is not cover of the ground above it: open ground over a bore is open (rule 7).
        decks = [shapely.make_valid(shapely.Polygon(a["rings"][0], a["rings"][1:])).buffer(1.5) for a in data["areas"] if a["level"] > 0 and a["kind"] in ("road", "rail", "bridge")]
        roofs = [shapely.LineString(w["pts"][:, :2]).buffer(V.DI_COVER) for w in data["ways"] if len(w["pts"]) > 1 and (w["tags"].get("highway") or w["tags"].get("railway")) and V.overhead(w["tags"])]
        # (And a bridge the map draws as a way only, SPAN round its line.)
        spans = [shapely.LineString(w["pts"][:, :2]).buffer(SPAN) for w in data["ways"] if len(w["pts"]) > 1 and w["tags"].get("highway") and w["tags"].get("bridge") not in (None, "no")]
        self.shut = shapely.union_all([V.mask(data), *decks, *roofs, *spans])
        shapely.prepare(self.shut)
        self.ground = data["lidar"]
        geo = {l["id"]: l for l in data["lines"]}
        self.aside = [(lid, V.reason_of(c), V.stretch_geometry(geo[lid]["pts"], s0, s1)) for lid, e in v["lines"].items() if lid in geo
                      for s0, s1, c in e["st"] if c > V.COVERED]
        self.aside_tree = shapely.STRtree([g for *_, g in self.aside]) if self.aside else None
        # A track's own DI vertices: in scope (a tram's rule 6), and all but those set aside (a
        # railway's: the checker keeps covered vertices too, as before).
        notin = {(p[0], round(float(p[3]), 3), round(float(p[4]), 3)) for p in v["points"] if p[6] != V.IN}
        aside = {(p[0], round(float(p[3]), 3), round(float(p[4]), 3)) for p in v["points"] if p[6] > V.COVERED}
        self.di, self.di_kept = {}, {}
        for r in data["rails"]:
            p = r["pts"]
            if len(p) < 2:
                continue
            line = shapely.LineString(p[:, :2])
            s = shapely.line_locate_point(line, shapely.points(p[:, :2]))
            for out, drop in ((self.di, notin), (self.di_kept, aside)):
                ok = np.isfinite(p[:, 2]) & np.array([(r["id"].split("~")[0], round(float(x), 3), round(float(y), 3)) not in drop for x, y in p[:, :2]], bool)
                out[r["id"]] = (line, s[ok], p[ok, 2], r["mode"])

    def survey(self, kind, xy, t):
        """The attributed in-scope heights for a point of a route of `kind` with direction t.
        Edges that would speak but disagree with each other (two levels: across, LEAN of their
        distance) speak for nothing: `self.two` is then True."""
        self.last, self.at_point, self.two = set(), None, False
        if self.near is None or self.tree is None:
            return []
        hold = self.tree.query(shapely.Point(xy), predicate="within")
        want = ("road", "tram") if kind in ("road", "tram") else ("road", "pavement") if kind == "walk" else ()
        hold = [a for a in hold if self.kind[a] in want]
        self.last, self.at_point = set(), None
        if not hold:
            return []
        reach = np.hypot(LATERAL, ALONG) if kind != "walk" else WALK
        out, sides, plan = [], {True: [], False: []}, []
        for j in self.near.query_ball_point(xy, reach):
            if self.pa[j] not in hold:
                continue
            d = self.pp[j, :2] - xy
            if kind != "walk" and abs(float(d @ t)) > ALONG:
                continue
            if shapely.covered_by(shapely.LineString([xy, self.pp[j, :2]]), self.room[self.pa[j]]):
                out.append(float(self.pp[j, 2]))
                lat = float(t[0] * d[1] - t[1] * d[0])
                sides[lat > 0].append((abs(lat), float(self.pp[j, 2]), self.ppid[j]))
                plan.append((float(np.hypot(*d)), float(self.pp[j, 2]), self.ppid[j], float(self.pp[j, 0]), float(self.pp[j, 1]), lat))
        if kind == "walk" or not out:
            # (A walk: the nearest edge in plan whose way to it stays in the area, rule 4, if
            # every edge within WALK of the point agrees with it.)
            if out:
                near = min(plan)
                if all(abs(p[1] - near[1]) <= V.LEAN[0] * np.hypot(p[3] - near[3], p[4] - near[4]) + V.LEAN[1] for p in plan):
                    self.at_point, self.last = near[1], {near[2]}
                else:
                    self.two, self.last = True, {p[2] for p in plan}
            return out
        # Rule 2: both sides, LATERAL apart or less, and what lies between them; else the
        # nearer side alone if ONE_SIDE or nearer. (Each side: its edge's points in the slab.)
        near = {k: min(v)[0] for k, v in sides.items() if v}
        # (The rule's own height there: the straight line between the two sides' nearest, or
        # the one side's.)
        first = {k: min(v) for k, v in sides.items() if v}
        if len(first) == 2 and sum(near.values()) <= LATERAL:
            (a0, h0, _), (a1, h1, _) = first[True], first[False]
            if abs(h0 - h1) <= V.LEAN[0] * (a0 + a1) + V.LEAN[1]:
                self.at_point = (h0 * a1 + h1 * a0) / max(a0 + a1, 1e-9)
            else:
                self.two = True
        else:
            k = min(near, key=near.get)
            close = [(p[5], p[1]) for p in plan if abs(p[5]) <= ONE_SIDE]
            if near[k] <= ONE_SIDE and all(abs(h - g) <= V.LEAN[0] * abs(w - v) + V.LEAN[1] for w, h in close for v, g in close):
                self.at_point = first[k][1]
            else:
                self.at_point = None
                self.two = near[k] <= ONE_SIDE
        take = lambda k: [x for x in sides[k] if x[0] <= near[k] + 1.0]
        if len(near) == 2 and sum(near.values()) <= LATERAL:
            got = take(True) + take(False)
        else:
            k = min(near, key=near.get)
            got = take(k) if near[k] <= ONE_SIDE else []
        self.last = {x[2] for x in got}
        return [x[1] for x in got]

    def nearest_edge(self, xy):
        """(whether an in-scope edge lies within OPEN_PICK of an open point, whether it is only
        another area's: on the outline of areas none of which holds the point)."""
        if self.all_near is None:
            return False, False
        d, j = self.all_near.query(xy, distance_upper_bound=OPEN_PICK)
        if not np.isfinite(d):
            return False, False
        on = self.on_pts.get(int(j), set())
        held = set() if self.tree is None else {int(a) for a in self.tree.query(shapely.Point(xy), predicate="within") if self.kind[a] in ("road", "tram", "pavement")}
        return True, bool(on and held and not (on & held))

    def picked(self, xy):
        """Whether the checker keeps today's pick at an open point its rules attribute nothing
        to: an in-scope edge within OPEN_PICK that is not only another area's."""
        near, foreign = self.nearest_edge(xy)
        return near and not foreign

    def lidar(self, xy):
        """The LiDAR cell at a point off every structure (open ground only: never read here
        otherwise)."""
        if shapely.contains_xy(self.shut, *xy):
            return np.nan
        d = self.ground
        i, j = int(round(xy[1] - d["y0"])), int(round(xy[0] - d["x0"]))
        return float(d["z"][i, j]) if 0 <= i < d["z"].shape[0] and 0 <= j < d["z"].shape[1] else np.nan

    def aside_near(self, xy):
        """[(line, reason)] of the stretches the verdict sets aside within ASIDE_NEAR of a point."""
        if self.aside_tree is None:
            return []
        return sorted({tuple(self.aside[k][:2]) for k in self.aside_tree.query(shapely.Point(xy), predicate="dwithin", distance=ASIDE_NEAR)})

    def pick(self, xy):
        """Today's pick: the weighted middle of the six nearest near-level carriageway vertices
        (in stretches in scope or covered) when the nearest is within OPEN_PICK, or None."""
        if not len(self.vtx):
            return None
        d = np.hypot(*(self.vtx[:, :2] - xy).T)
        k = np.argsort(d)[:6]
        if d[k[0]] > OPEN_PICK:
            return None
        w, z = 1 / (d[k] + 0.5), self.vtx[k, 2]
        o = np.argsort(z)
        run = np.cumsum(w[o])
        return float(z[o][(run >= run[-1] / 2).argmax()])

    def nearest(self, xy, reach):
        """(distance, height) of the nearest in-scope edge point within reach, or None."""
        if not len(self.pts):
            return None
        d = np.hypot(*(self.pts[:, :2] - xy).T)
        k = int(np.argmin(d))
        return (float(d[k]), float(self.pts[k, 2])) if d[k] <= reach else None

    def steady(self, xy):
        """Whether LiDAR is steady at an open point (its 3 x 3 cells within 0.8 m), as the
        checker has always asked before reading it."""
        if shapely.contains_xy(self.shut, *xy):
            return False
        d = self.ground
        i, j = int(round(xy[1] - d["y0"])), int(round(xy[0] - d["x0"]))
        c = d["z"][max(i - 1, 0):i + 2, max(j - 1, 0):j + 2]
        return bool(c.size and np.isfinite(c).all() and np.ptp(c) < 0.8)

    def own_di(self, rid, xy, reach=DI_ALONG, kept=False):
        di = self.di_kept if kept else self.di
        if rid not in di:
            return []
        line, s, z, _ = di[rid]
        at = line.project(shapely.Point(xy))
        near = np.abs(s - at) <= reach
        if reach < DI_ALONG:
            # (Between the two nearest, as the track runs.)
            return [float(np.interp(at, s, z))] if near.any() else []
        return [float(h) for h in z[near]]


class Net:
    """The streets, paths and tram axes of the records, joined where they share a vertex: the
    network the checker shares heights along."""

    def __init__(self, data):
        self.ids, self.geo, self.tags, self.s = [], [], [], []
        for w in data["ways"]:
            if w["tags"].get("highway") and len(w["pts"]) > 1:
                self._add(w["id"], w["pts"][:, :2], w["tags"])
        for r in data["rails"]:
            if r["mode"] == "tram" and len(r["pts"]) > 1:
                self._add(r["id"], r["pts"][:, :2], {})
        self.at = collections.defaultdict(list)
        for li, g in enumerate(self.geo):
            for vi, c in enumerate(np.asarray(g.coords)):
                self.at[tuple(np.round(c, 1))].append((li, vi))
        self.index = {i: k for k, i in enumerate(self.ids)}

    def _add(self, rid, p, tags):
        g = shapely.LineString(p)
        self.ids.append(rid), self.geo.append(g), self.tags.append(tags)
        self.s.append(np.r_[0, np.cumsum(np.hypot(*np.diff(np.asarray(g.coords), axis=0).T))])

    def direction(self, li, s):
        return direction(self.geo[li], s)

    def anchors(self, rid, s0, ok, reach=REACH, most=12):
        """[(line, station, (x, y))] of the first points `ok` along the network from a point of
        the line `rid`, either way, branching at shared vertices, within `reach` m."""
        if rid not in self.index:
            return []
        out, seen = [], set()
        todo = [(self.index[rid], s0, +1, 0.0), (self.index[rid], s0, -1, 0.0)]
        while todo and len(out) < most:
            li, s, d, gone = todo.pop()
            g, vs = self.geo[li], self.s[li]
            while gone <= reach:
                n = s + d * STRIDE
                # Vertices passed: branch there onto the lines that share them.
                passed = np.flatnonzero((vs > min(s, n)) & (vs <= max(s, n))) if d > 0 else np.flatnonzero((vs >= min(s, n)) & (vs < max(s, n)))
                for vi in passed:
                    for lj, vj in self.at[tuple(np.round(np.asarray(g.coords)[vi], 1))]:
                        if lj == li:
                            continue
                        for dd in (+1, -1):
                            if (lj, vj, dd) not in seen and 0 <= vj + dd < len(self.s[lj]):
                                seen.add((lj, vj, dd))
                                todo.append((lj, float(self.s[lj][vj]), dd, gone + abs(vs[vi] - s)))
                if n < 0 or n > g.length:
                    break
                q = g.interpolate(n)
                gone += STRIDE
                s = n
                if ok((q.x, q.y), li):
                    out.append((li, s, (q.x, q.y)))
                    break
        return out


def route_kind(rid, mode, streets):
    if "/edge" in rid or mode == "platform":
        return "platform"
    if mode in ("rail", "tram"):
        return mode
    return "walk" if streets.get(rid.split("#")[0]) in FOOT else "road"


def geometry(rid, data):
    base = rid.split("#")[0]
    for w in data["ways"]:
        if w["id"] == base and len(w["pts"]) > 1:
            return shapely.LineString(w["pts"][:, :2]), w["tags"]
    for r in data["rails"]:
        if r["id"] == base and len(r["pts"]) > 1:
            return shapely.LineString(r["pts"][:, :2]), {}
    return None, {}


def off_level(tags):
    return V.layer(tags) != 0 or V.roofed(tags) or V.below(tags) or tags.get("bridge", "no") != "no"


def direction(line, at):
    a, b = line.interpolate(max(at - 0.5, 0)), line.interpolate(min(at + 0.5, line.length))
    t = np.array([b.x - a.x, b.y - a.y])
    return t / max(np.hypot(*t), 1e-9)


def own_rule(scope, kind, rid, xy, t):
    """The checker's rule at one point of a route, by itself: (height, line ids) or (None, set())."""
    base = rid.split("#")[0]
    if kind == "tram":
        h = scope.own_di(base, xy, DI_REACH)
        if h:
            return h[0], {base}
    if kind in ("road", "tram", "walk"):
        scope.survey(kind, xy, t)
        if scope.at_point is not None:
            return float(scope.at_point), set(scope.last)
    return None, set()


def stations(line):
    """The checker's stations along a route: its vertices and every metre."""
    corner = shapely.line_locate_point(line, shapely.points(np.asarray(line.coords)))
    return np.unique(np.round(np.r_[corner, np.arange(0, line.length, 1.0)], 3))


def rule(scope, kind, rid, line, at):
    """The survey's height at station `at` of a route by the checker's rule (the docstring's):
    (height or None, line ids, "point" | "between" | "copied")."""
    st = stations(line)
    near = st[(st >= at - GAP - 1.01) & (st <= at + GAP + 1.01)]
    own, two = {}, set()
    for s in near:
        q = np.array(line.interpolate(s).coords[0])
        # (Its rules reach open ground only: on or under a structure the evidence is as before.)
        scope.two = False
        own[s] = (None, set()) if shapely.contains_xy(scope.shut, *q) else own_rule(scope, kind, rid, q, direction(line, s))
        if own[s][0] is None and getattr(scope, "two", False):
            two.add(s)
    got = np.array([s for s in near if own[s][0] is not None])
    doubt = np.array(sorted(two))

    def at_station(s):
        h, ids = own[s]
        if h is not None:
            return h, ids, "point"
        q = np.array(line.interpolate(s).coords[0])
        if shapely.contains_xy(scope.shut, *q):
            return None, set(), "structure"
        if s in two:
            # (Its edges disagree: two levels, today's rule there.)
            return None, set(), "two levels"
        if scope.picked(q):
            # (Today's pick stays there: the survey's rule gives it no height.)
            return None, set(), "pick"
        lo = got[(got <= s) & (s - got <= GAP)] if len(got) else got
        hi = got[(got >= s) & (got - s <= GAP)] if len(got) else got
        # (Never across a station of two levels, nor between two stations that disagree.)
        if len(lo) and ((doubt > lo[-1]) & (doubt < s)).any():
            lo = lo[:0]
        if len(hi) and ((doubt > s) & (doubt < hi[0])).any():
            hi = hi[:0]
        if len(lo) and len(hi) and abs(own[hi[0]][0] - own[lo[-1]][0]) > V.STEEP * (hi[0] - lo[-1]) + V.SLACK:
            return None, own[lo[-1]][1] | own[hi[0]][1], "two levels"
        if len(lo) and len(hi):
            a, b = lo[-1], hi[0]
            return float(np.interp(s, [a, b], [own[a][0], own[b][0]])) if b > a else own[a][0], own[a][1] | own[b][1], "between"
        for x in ([lo[-1]] if len(lo) and s - lo[-1] <= SLAB else []) + ([hi[0]] if len(hi) and hi[0] - s <= SLAB else []):
            return own[x][0], own[x][1], "copied"
        return None, set(), None
    k = int(np.searchsorted(st, at))
    if k < len(st) and abs(st[k] - at) < 1e-6:
        return at_station(st[k])
    a, b = st[max(k - 1, 0)], st[min(k, len(st) - 1)]
    ha, ia, wa = at_station(a)
    hb, ib, wb = at_station(b)
    if ha is None or hb is None:
        return None, ia | ib, None
    return float(np.interp(at, [a, b], [ha, hb])) if b > a else ha, ia | ib, wa if wa == wb else "between"


def pick_near(scope, line, at, xy):
    """Today's pick at a point, or else at the checker's station on either side of it where it
    keeps it (the checker reads between its stations), or None."""
    pick = scope.pick(xy)
    if pick is None and line is not None:
        st = stations(line)
        k = int(np.searchsorted(st, at))
        for s_ in (st[max(k - 1, 0)], st[min(k, len(st) - 1)]):
            q = np.array(line.interpolate(s_).coords[0])
            if pick is None and scope.picked(q):
                pick = scope.pick(q)
    return pick


def station_value(scope, kind, rid, line, s):
    """(what, height) the checker has at one of its stations off every structure: "survey" (its
    rule, `rule`), "pick" (today's pick where it is kept: the weighted middle of the nearest
    in-scope edge points, within 1 m of LiDAR, else LiDAR), "lidar" (open steady LiDAR), or
    (None, None) where it has none it is sure of (it then judges by the ends)."""
    q = np.array(line.interpolate(s).coords[0])
    z, _, how = rule(scope, kind, rid, line, s)
    if z is not None:
        return "survey", z
    if shapely.contains_xy(scope.shut, *q) or not scope.steady(q) or not np.isfinite(scope.lidar(q)):
        return None, None
    L = scope.lidar(q)
    if how == "pick" or how == "two levels" and scope.picked(q):
        p = scope.pick(q)
        if p is not None and abs(p - L) < 1.0:
            return "pick", p
    return "lidar", L


def blend(scope, kind, rid, line, at, reach=READ):
    """The checker's height at `at` read between its stations along the route: the nearest
    station on each side that has a value (`station_value`; a station it is not sure of, such as
    one where LiDAR is not steady, is passed over: the checker reads across it, `through`), within
    `reach` m; with one side only, that one. (height, [what each is by]) or (None, by)."""
    st = stations(line)
    k = int(np.searchsorted(st, at))
    if k < len(st) and abs(st[k] - at) < 1e-6:
        v = station_value(scope, kind, rid, line, st[k])
        if v[0] is not None:
            return v[1], [v[0]]
    got = []
    for rng in (range(k - 1, -1, -1), range(k, len(st))):
        hit = None
        for m in rng:
            if abs(st[m] - at) > reach:
                break
            v = station_value(scope, kind, rid, line, st[m])
            if v[0] is not None:
                hit = (st[m], *v)
                break
        got.append(hit)
    have = [g for g in got if g is not None]
    by = [g[1] for g in have]
    if not have:
        return None, by
    if len(have) == 1 or have[1][0] <= have[0][0]:
        return have[0][2], by
    return float(np.interp(at, [have[0][0], have[1][0]], [have[0][2], have[1][2]])), by


def test(scope, kind, rid, xy, t, floors, line=None, at=None):
    """(passes, heights, envelope, why) of a point with its floors: given its route's line and
    station, the survey's height by the checker's rule (`rule`); else the rule at the point alone;
    a rail track by its own in-scope DI within DI_ALONG (their envelope)."""
    scope.last = set()
    h = []
    if kind in ("road", "tram", "walk"):
        z, ids, _ = rule(scope, kind, rid, line, at) if line is not None else own_rule(scope, kind, rid, xy, t) + (None,)
        scope.last = ids
        h = [z] if z is not None else []
    if kind in ("rail", "tram") and not h:
        h = [z - OVER.get(kind, 0.0) for z in scope.own_di(rid.split("#")[0], xy, kept=kind == "rail")]
    return judge_heights(kind, h, floors)


def judge_heights(kind, h, floors):
    if not h:
        return False, [], None, "no attributed in-scope survey"
    lim = LIMIT[kind]
    env = (min(h) - lim, max(h) + lim)
    if not floors:
        return False, h, env, "no floor"
    # (Within ROUND of the limit is within it: the checker tells an offset to the centimetre
    # and reads its heights between its stations, this test at the point itself.)
    bad = [f for f in floors if not env[0] - ROUND <= f <= env[1] + ROUND]
    return (not bad), h, env, "floor within the limit of in-scope survey by the checker's rule" if not bad else f"floor {bad[0]:.2f} outside [{env[0]:.2f}, {env[1]:.2f}]"


def open_explain(scope, kind, rid, line, at, xy, fl, h):
    """An explanation for a point off every structure where the survey's rule gives no height
    (`h` empty), or None. Each is listed by its name apart from the plain passes:
      - "next sample": between a station the survey gives a height and one by today's pick or open
        steady LiDAR, the floor within the limit of the line between them (the checker's own
        reading between its stations);
      - "today's pick": both stations by today's pick (an in-scope edge within OPEN_PICK that no
        area attributes, within 1 m of LiDAR) or one by it and the other by LiDAR;
      - LiDAR at both stations, for a reason of the records only: "released" (a stretch the
        verdict sets aside lies within ASIDE_NEAR: no longer evidence), "another area's edge"
        (the in-scope edge within OPEN_PICK lies only on the outlines of other areas than the
        one holding the point), "open LiDAR" (no in-scope edge within OPEN_PICK at all);
      - "released, LiDAR unsteady": a set-aside stretch within ASIDE_NEAR and LiDAR not steady
        (never read there: the checker judges by the ends, as before)."""
    if len(fl) != 1 or kind not in ("road", "walk", "tram") or h:
        return None
    L = scope.lidar(xy)
    gone = scope.aside_near(xy)
    near_, foreign_ = scope.nearest_edge(xy)
    want, by = blend(scope, kind, rid, line, at)
    if want is not None and abs(fl[0] - want) <= LIMIT[kind]:
        base = dict(passes=True, want=round(want, 2), by=by, lidar=round(L, 2) if np.isfinite(L) else None)
        if "survey" in by:
            return dict(base, explained="next sample", why="between a station the survey gives a height by the checker's rule and one by today's pick or open steady LiDAR: the floor is within the limit of the line between them")
        if "pick" in by:
            return dict(base, explained="today's pick", why="no area attributes an in-scope edge to it, and one lies within OPEN_PICK (today's pick, within 1 m of LiDAR): the floor is within the limit of the checker's height between its stations")
        if gone:
            return dict(base, explained="released", why="set-aside survey along it is no longer evidence; the floor is within the limit of open LiDAR", aside=gone)
        if foreign_:
            return dict(base, explained="another area's edge", why="the in-scope edge within OPEN_PICK lies only on the outline of other areas than the one holding the point (it does not speak for it): the floor is within the limit of open LiDAR, today's rule with no edge")
        if not near_:
            return dict(base, explained="open LiDAR", why="no in-scope survey within OPEN_PICK: the floor is within the limit of open LiDAR (the rule there, as before)")
    if gone and not scope.steady(xy):
        return dict(passes=True, explained="released, LiDAR unsteady", why="set-aside survey along it is no longer evidence, and LiDAR is not steady there (never read there, as before)", aside=gone, lidar=round(L, 2) if np.isfinite(L) else None)
    return None


def floors_at(mesh, xy):
    return [float(h) for h, k in mesh.heights(*xy) if not mesh.under[k]]


def statuses(rep):
    """{route: status} of a report, with untold."""
    out = {}
    for f in rep.get("features", []):
        out[f["route"]] = f["status"]
    for p in rep.get("problems", []):
        if p[2] == "evidence" and "nothing says how high" in str(p[-2]):
            out[p[0]] = "untold"
    return out


def verify(unit, b, a, load, solved):
    """The findings for one unit. `load()`: (its records with the verdict attached, its output
    boxes); `solved(data, boxes)`: its finished mesh (oracle.Mesh)."""
    out = {"unit": unit, "lost": [], "routes": [], "status": [], "unplaced": [], "grew": []}
    if b.get("status") not in ("clean", "faults") or a.get("status") not in ("clean", "faults"):
        if b.get("status") != a.get("status"):
            out["status"].append({"route": None, "before": b.get("status"), "after": a.get("status"), "why": "unit status"})
        return out
    jb, ja = b.get("judged"), a.get("judged")
    grew = []
    if jb is None or ja is None:
        out["routes"].append({"route": None, "why": "a report has no judged notes"})
    else:
        for rid in sorted(set(jb) | set(ja)):
            x, y = jb.get(rid), ja.get(rid)
            if x is None or y is None:
                out["routes"].append({"route": rid, "why": "judged in one run only", "before": x, "after": y})
                continue
            if abs((x.get("length") or 0) - (y.get("length") or 0)) > 0.05:
                out["routes"].append({"route": rid, "why": "judged length changed", "before": x.get("length"), "after": y.get("length")})
            if (y.get("metres judged by its ends") or 0) > (x.get("metres judged by its ends") or 0) + 0.05:
                grew.append({"route": rid, "why": "metres judged by its ends grew", "before": x.get("metres judged by its ends"), "after": y.get("metres judged by its ends")})
    sb, sa = statuses(b), statuses(a)
    for rid in sorted(set(sb) | set(sa)):
        if sb.get(rid) != sa.get(rid):
            out["status"].append({"route": rid, "before": sb.get(rid), "after": sa.get(rid)})
    pb, pa = b.get("problems", []), a.get("problems", [])
    placed = lambda p: len(p) >= 9
    unplaced = collections.Counter((p[0], p[2]) for p in pb if not placed(p)) - collections.Counter((p[0], p[2]) for p in pa if not placed(p))
    out["unplaced"] = [list(k) + [n] for k, n in unplaced.items()]
    by = collections.defaultdict(list)
    for p in pa:
        if placed(p):
            by[p[0]].append((p[3], p[4]))
    trees = {rid: cKDTree(np.array(v)) for rid, v in by.items()}
    lost = [p for p in pb if placed(p) and (p[0] not in trees or not np.isfinite(trees[p[0]].query((p[3], p[4]), distance_upper_bound=LOST)[0]))]
    if not lost and not grew:
        return out
    data, boxes = load()
    scope = Scope(data)
    # A route whose metres judged by its ends grew is explained only where a stretch the verdict
    # sets aside lies along it (within ASIDE_NEAR, inside the boxes): it is no longer evidence,
    # and is listed with its reason. Otherwise the growth is unexplained.
    if grew:
        box = shapely.union_all([shapely.box(*x) for x in boxes])
        geo = {l["id"]: l for l in data["lines"]}
        aside = []
        for lid, e in data["verdict"]["lines"].items():
            for s0, s1, c in e["st"]:
                if c > V.COVERED and lid in geo and s1 - s0 > 1e-6:
                    aside.append((lid, V.reason_of(c), V.stretch_geometry(geo[lid]["pts"], s0, s1)))
        tree = shapely.STRtree([g for _, _, g in aside]) if aside else None
        for g_ in grew:
            line, _ = geometry(g_["route"], data)
            why = []
            if line is not None and tree is not None:
                for k in tree.query(line.intersection(box), predicate="dwithin", distance=ASIDE_NEAR):
                    why.append([aside[k][0], aside[k][1]])
            two = two_levels(scope, line.intersection(box)) if line is not None else []
            if why:
                g_["explained"] = "set-aside survey along it is no longer evidence"
                g_["aside"] = sorted(map(list, {tuple(w) for w in why}))
                out["grew"].append(g_)
            elif two:
                # (The old checker dropped edges more than 1.5 m over LiDAR: a LiDAR test of the
                # survey, gone. Beside the route now lie edges of two levels, and today's pick
                # beside it says no height of its own: the route is judged by its ends there.)
                g_["explained"] = "survey of two levels beside it: today's pick mixes them, so it no longer speaks for it"
                g_["places"] = two[:5]
                out["grew"].append(g_)
            else:
                out["routes"].append(g_)
    streets = {w["id"]: w["tags"].get("highway") for w in data["ways"]}
    mesh, net, anchored = None, None, {}
    inner = shapely.union_all([shapely.box(*x) for x in boxes]).buffer(-0.1, join_style="mitre")
    for p in lost:
        rid, check, xy, z = p[0], p[2], np.array([p[3], p[4]], float), p[5]
        mode = (jb or {}).get(rid, {}).get("mode")
        kind = route_kind(rid, mode, streets)
        line, tags = geometry(rid, data)
        rec = {"route": rid, "kind": kind, "check": check, "at": [round(float(c), 2) for c in (*xy, z)], "detail": p[7]}
        if sa.get(rid) == "untold":
            # (Still a fault, told once: nothing says how high it is.)
            rec.update(passes=True, explained="untold", why="the route is told untold: still a fault")
            out["lost"].append(rec)
            continue
        if kind not in LIMIT or line is None:
            rec.update(passes=False, why=f"no test for a {kind} route" if line is not None else "route not in the records")
            out["lost"].append(rec)
            continue
        at = line.project(shapely.Point(xy))
        t = direction(line, at)
        if check in FLOORED:
            fl = [float(z)]
        else:
            if mesh is None:
                mesh = solved(data, boxes)
            q = line.interpolate(at)
            fl = floors_at(mesh, (q.x, q.y))
        structure = bool(shapely.contains_xy(scope.shut, *xy)) or off_level(tags)
        ok, h, env, why = test(scope, kind, rid, xy, t, fl, line, at)
        rec.update(structure=structure, floors=[round(f, 2) for f in fl], survey=[round(min(h), 2), round(max(h), 2)] if h else None,
                   envelope=[round(e, 2) for e in env] if env else None, why=why)
        own = h
        if not structure:
            rec["passes"] = ok
            if not ok:
                rec.update(open_explain(scope, kind, rid, line, at, xy, fl, h) or {})
        ends = not structure and not rec["passes"] and not own and "between its ends" in str(p[7])
        if structure or ends:
            # Never by itself: the anchors its height between known ends leans on, the nearest
            # points off every structure along the network of streets and trams, either way.
            # (A point off the structures judged by its ends, with no attributed survey of its
            # own: the nearest points that have some, as the checker's ends.)
            if mesh is None:
                mesh = solved(data, boxes)
            if net is None:
                net = Net(data)
            key = (rid, int(at // 5), ends)
            if ends:
                def stop(q, li):
                    k_ = route_kind(net.ids[li], "tram" if net.ids[li].startswith("DI/") else "way", streets)
                    return not shapely.contains_xy(scope.shut, *q) and not off_level(net.tags[li]) and k_ in LIMIT and bool(test(scope, k_, net.ids[li], np.array(q), net.direction(li, net.geo[li].project(shapely.Point(q))), [])[1])
            else:
                stop = lambda q, li: not shapely.contains_xy(scope.shut, *q) and not off_level(net.tags[li])
            if key not in anchored:
                found = []
                for li, s, q in net.anchors(rid.split("#")[0], at, stop):
                    g = floors_at(mesh, q)
                    k_ = route_kind(net.ids[li], "tram" if net.ids[li].startswith("DI/") else "way", streets)
                    a_ok, a_h, a_env, a_why = test(scope, k_, net.ids[li], np.array(q), net.direction(li, s), g)
                    if not a_ok and not a_h and g:
                        L = scope.lidar(np.array(q))
                        if np.isfinite(L) and all(abs(x - L) <= LIMIT.get(k_, 0.35) for x in g):
                            a_ok, a_why = True, "no attributed survey: the floor is within the limit of open LiDAR (as before)"
                    if not a_ok and g:
                        e_ = open_explain(scope, k_, net.ids[li], net.geo[li], s, np.array(q), g, a_h)
                        if e_ and e_.get("passes"):
                            a_ok, a_why = True, e_["explained"] + ": " + e_["why"]
                    if not g:
                        a_ok, a_why = None, "outside what was built: no floor to compare (not counted)"
                    if not a_ok and net.ids[li] in trees and np.isfinite(trees[net.ids[li]].query(q, distance_upper_bound=LOST)[0]):
                        a_ok, a_why = True, "a fault is told there"
                    found.append({"route": net.ids[li], "at": [round(q[0], 2), round(q[1], 2)], "floors": [round(x, 2) for x in g], "passes": a_ok, "why": a_why})
                anchored[key] = found
            anchors = anchored[key]
            rec["anchors"] = anchors if anchors else [{"passes": False, "why": "no anchor off the structures"}]
            counted = [x for x in anchors if x["passes"] is not None]
            rec["passes"] = bool(counted) and all(x["passes"] for x in counted)
            rec["why"] = ("judged by its ends, no attributed survey of its own: " if ends else "on or under a structure: ") + ("every anchor passes" if rec["passes"] else "an anchor fails")
            if ends:
                rec["explained"] = "ends"
        out["lost"].append(rec)
    return out


HIDDEN_SLACK = 1.2  # m: how far a floor may be from a height between known ends (the checker's)
MOVED = 10.0  # m: a new cluster this near one of the same route before is that fault, moved
KEPT = 0.25   # m: a new cluster's worst point this near a fault point BEFORE told the same is that point, kept


def held(scope, rid, xy):
    """A track's height as the checker reads it past its kept DI vertices (it holds the outermost
    one on along the axis), less OVER: (height, metres to the nearest kept vertex) or None."""
    if rid not in scope.di_kept:
        return None
    line, s, z, _ = scope.di_kept[rid]
    if not len(s):
        return None
    at = line.project(shapely.Point(xy))
    return float(np.interp(at, s, z)) - OVER["rail"], float(np.min(np.abs(s - at)))


def attribution_doubt(scope, ids, xy, how, t):
    """Why the survey's height at a point is not one the survey records there, by the records
    alone, or None: "copied" or "between" (the rule's own fill), or "its edges disagree" (in
    the point's cross-section, within ALONG along and LATERAL across, in-scope points of two of
    the attributing lines more than LEAN of the way between them apart)."""
    if how in ("copied", "between"):
        return how
    if not ids or not len(scope.pts):
        return None
    d = scope.pts[:, :2] - xy
    k = np.flatnonzero(np.isin(scope.pid, list(ids)) & (np.abs(d @ t) <= ALONG) & (np.abs(t[0] * d[:, 1] - t[1] * d[:, 0]) <= LATERAL))
    if len(k) < 2:
        return None
    p, who = scope.pts[k], scope.pid[k]
    gap = np.abs(p[:, None, 2] - p[None, :, 2]) - (V.LEAN[0] * np.hypot(p[:, None, 0] - p[None, :, 0], p[:, None, 1] - p[None, :, 1]) + V.LEAN[1])
    return "its edges disagree" if ((gap > 0) & (who[:, None] != who[None, :])).any() else None


def added(unit, b, a, load, solved):
    """Every cluster of AFTER that BEFORE lacks (the diff's matching: route, kind, checks, 2 m),
    with the attributed in-scope survey S (and its line ids), open LiDAR L, the floor h, and
    what the floor lies on; classed:
      - "kept": its worst point was a fault point before (same route, check and detail, within
        KEPT m): the cluster split or joined anew round it;
      - "moved": a cluster of the same route was within MOVED m before (the same fault, moved
        or with other checks);
      - "told hidden fault": the floor is within the limit of LiDAR, or between it and S, and
        outside the limit of S;
      - "told fault": the floor is off S and off LiDAR by more than the limit, not between;
      - "attribution in doubt": one of the two above, but S is not a height the survey records
        there (by the records alone, counted apart from faults): the rule's height is a copy
        from a station within SLAB or the line between two stations within GAP, or the lines
        that attribute it disagree among themselves (two of their in-scope points within
        LATERAL of the point more than LEAN of the way between them apart);
      - "told by a remaining offset pick": no attributed survey; today's pick (rule 3) on
        in-scope survey is what it is told against, the floor on LiDAR or between;
      - "told fault (rail: DI held past its kept vertices)": no kept DI vertex of the track within
        DI_ALONG; the checker holds the outermost kept one on along the axis, and the floor is off
        it (listed with the metres to that vertex: a told fault to look at, not a defect of the
        checker's rule);
      - anything else is a checker defect to look at ("defect?").
    S is the checker's height there (the floor less the told offset) only where it is one of
    the attributed in-scope heights within SLAB along (or the pick), within 5 cm."""
    from terrain3_compare import diff as D
    cb, ca = D.clusters(b), D.clusters(a)
    new = []
    for k in D.KINDS:
        new += D.match([c for c in cb if c[1] == k], [c for c in ca if c[1] == k], 2.0)[2]
    if not new:
        return []
    data, boxes = load()
    scope = Scope(data)
    streets = {w["id"]: w["tags"].get("highway") for w in data["ways"]}
    mesh = None
    modes = {f["route"]: f.get("mode") for f in a.get("features", [])}
    out = []
    old = collections.defaultdict(list)
    for p in b.get("problems", []):
        if len(p) >= 9:
            old[p[0]].append(p)
    for c in new:
        rid, kind_, checks, x, y, worst, n = c
        rec = {"route": rid, "kind": kind_, "checks": list(checks), "at": [round(x, 2), round(y, 2)], "worst": worst, "n": n}
        # The very fault point BEFORE had (same route, check and detail, within KEPT m): a
        # cluster split or joined anew round a point that was told before, not a new fault.
        mine = [p for p in a.get("problems", []) if p[0] == rid and len(p) >= 9 and abs(p[3] - x) < 0.01 and abs(p[4] - y) < 0.01]
        was = [q for p in mine for q in old.get(rid, []) if q[2] == p[2] and str(q[7]) == str(p[7]) and np.hypot(q[3] - p[3], q[4] - p[4]) <= KEPT]
        if mine and was:
            rec.update({"class": "kept", "before": {"at": [round(was[0][3], 2), round(was[0][4], 2)], "detail": was[0][7]}, "detail": mine[0][7]})
            out.append(rec)
            continue
        before = [d for d in cb if d[0] == rid and np.isfinite(d[3]) and np.hypot(d[3] - x, d[4] - y) <= MOVED]
        if before:
            d = min(before, key=lambda d: np.hypot(d[3] - x, d[4] - y))
            rec.update({"class": "moved", "before": {"checks": list(d[2]), "at": [round(d[3], 2), round(d[4], 2)], "worst": d[5], "n": d[6]}, "distance": round(float(np.hypot(d[3] - x, d[4] - y)), 2)})
            out.append(rec)
            continue
        kind = route_kind(rid, modes.get(rid), streets)
        line, tags = geometry(rid, data)
        xy = np.array([x, y], float)
        pt = [p for p in a.get("problems", []) if p[0] == rid and len(p) >= 9 and abs(p[3] - x) < 0.01 and abs(p[4] - y) < 0.01]
        if kind not in LIMIT or line is None or not np.isfinite(x):
            rec.update({"class": "defect?", "why": "no test for this route"})
            out.append(rec)
            continue
        at = line.project(shapely.Point(xy))
        if pt and pt[0][2] in FLOORED:
            h = float(pt[0][5])
        else:
            if mesh is None:
                mesh = solved(data, boxes)
            f = floors_at(mesh, xy)
            h = f[0] if f else float("nan")
        S = test(scope, kind, rid, xy, direction(line, at), [h], line, at)[1]
        ids = sorted(scope.last)
        how = rule(scope, kind, rid, line, at)[2] if kind in ("road", "tram", "walk") else None
        scope.last = set(ids)
        # The survey's height at the point by the checker's rule; at the edge of what it speaks
        # for, the line between its station and the next by open LiDAR (`blend`).
        Sp = S[0] if S and kind in ("road", "tram", "walk") else None
        mixed = None
        if kind in ("road", "tram", "walk"):
            # (The checker reads between its stations: at the edge of what the survey speaks
            # for, the line between a station by the survey and the next by open LiDAR.)
            mixed, _ = blend(scope, kind, rid, line, at)
            if mixed is not None and Sp is None:
                Sp, S = mixed, [mixed]
            elif mixed is not None:
                S = list(S) + [mixed]
        L = scope.lidar(xy)
        lim = LIMIT[kind]
        rec.update({"S": None if Sp is None else round(Sp, 2), "S only between a survey station and a LiDAR one": bool(mixed is not None and not test(scope, kind, rid, xy, direction(line, at), [h], line, at)[1]), "S by": how, "S (rail: own DI envelope)": [round(min(S), 2), round(max(S), 2)] if S else None, "ids": ids, "L": None if not np.isfinite(L) else round(L, 2), "h": round(h, 2),
                    "structure": bool(shapely.contains_xy(scope.shut, *xy)) or off_level(tags), "detail": pt[0][7] if pt else None})
        # The checker's height there, from what it told: the floor less the offset.
        m = re.match(r"([+-][0-9.]+) m from the surveyed height", str(rec["detail"] or ""))
        Sc = h - float(m.group(1)) if m else None
        # Which survey it can be: attributed (the rule's height at the point, or any within SLAB
        # along: the checker reads between its samples), or else today's pick (rule 3).
        near = ([Sp] if Sp is not None else []) + list(S)
        pick = pick_near(scope, line, at, xy)  # (what today's rule reads there, where the checker keeps it: off open ground too, as before)
        rec.update({"checker": None if Sc is None else round(Sc, 2), "pick": None if pick is None else round(pick, 2)})
        fits = lambda v: v is not None and Sc is not None and min(v) - 0.05 <= Sc <= max(v) + 0.05
        # (Or the checker's height lies between the survey's and open LiDAR: it reads across a
        # station it is not sure of, between the survey's and LiDAR's.)
        if near and np.isfinite(L) and Sc is not None and not fits(near) and fits(near + [float(L)]):
            near = near + [float(L)]
            rec["checker between survey and LiDAR"] = True
        ref = Sc if Sc is not None else Sp
        # (A told offset is over the limit: its two decimals may round it to the limit.)
        offS = ref is not None and abs(h - ref) > lim - (0.006 if ref is Sc else 0.0)
        onL = np.isfinite(L) and abs(h - L) <= lim
        between = ref is not None and np.isfinite(L) and min(ref, L) <= h <= max(ref, L)
        rec["on"] = "survey" if ref is not None and not offS else "LiDAR" if onL else "between" if between else "neither"
        doubt = attribution_doubt(scope, ids, xy, how, direction(line, at))
        if doubt:
            rec["doubt"] = doubt
        if "evidence" not in checks:
            rec["class"] = "other check"
        elif near and fits(near) and offS and doubt:
            rec["class"] = "attribution in doubt"
        elif near and fits(near) and offS and (onL or between):
            rec["class"] = "told hidden fault"
        elif near and fits(near) and offS:
            rec["class"] = "told fault"
        elif pick is not None and fits([pick]) and offS and (onL or between):
            rec["class"] = "told by a remaining offset pick"
        elif kind == "rail" and not S and held(scope, rid, xy) is not None and fits([held(scope, rid, xy)[0]]) and offS:
            rec.update({"class": "told fault (rail: DI held past its kept vertices)", "held": round(held(scope, rid, xy)[0], 2), "from kept vertex": round(held(scope, rid, xy)[1], 1)})
        elif pick is not None and fits([pick]) and offS:
            rec["class"] = "told fault (offset pick)"
        elif "between its ends" in str(rec["detail"]):
            rec["class"] = "judged by its ends"
        elif "nothing says how high" in str(rec["detail"]):
            rec["class"] = "untold"
        else:
            rec["class"] = "defect?"
        out.append(rec)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("before")
    ap.add_argument("after")
    ap.add_argument("--set", required=True, choices=["census", "g1", "squares"])
    ap.add_argument("--mesh", help="kept solves, DIR/<unit>.pkl (else each unit with a lost point is solved again)")
    ap.add_argument("--json")
    ap.add_argument("--only")
    ap.add_argument("--added", help="write every added cluster, classed, to this JSON (added.json)")
    a = ap.parse_args()
    before, after = read(a.before), read(a.after)
    same_telling(before, after)
    verdict = str(V.ensure_site("station") if a.set == "squares" else V.ensure_store())
    units = sorted(set(before) | set(after))
    if a.only:
        units = [u for u in units if u in a.only.split(",")]
    found, news = [], []
    for u in units:
        if u not in before or u not in after:
            found.append({"unit": u, "lost": [], "routes": [{"route": None, "why": "unit in one run only"}], "status": [], "unplaced": []})
            continue
        found.append(verify(u, before[u], after[u], lambda u=u: unit_data(a.set, u, before[u], verdict), lambda d, o, u=u: mesh_of(u, a.mesh, d, o)))
        if a.added and before[u].get("status") in ("clean", "faults") and after[u].get("status") in ("clean", "faults"):
            news += [dict(x, unit=u) for x in added(u, before[u], after[u], lambda u=u: unit_data(a.set, u, before[u], verdict), lambda d, o, u=u: mesh_of(u, a.mesh, d, o))]
    lost = [dict(x, unit=f["unit"]) for f in found for x in f["lost"]]
    bad = [x for x in lost if not x["passes"]]
    routes = [dict(x, unit=f["unit"]) for f in found for x in f["routes"]]
    grew = [dict(x, unit=f["unit"]) for f in found for x in f.get("grew", [])]
    status = [dict(x, unit=f["unit"]) for f in found for x in f["status"]]
    unplaced = [[f["unit"], *x] for f in found for x in f["unplaced"]]
    summary = {"units": len(units), "lost points": len(lost), "pass": len(lost) - len(bad), "unexplained": len(bad),
               "explained": dict(collections.Counter(x.get("explained", "survey" if not x.get("structure") else "anchors") for x in lost if x["passes"])),
               "on structures": sum(x.get("structure", False) for x in lost), "route changes": len(routes), "status changes": len(status), "grown by set-aside survey": len(grew),
               "unplaced lost": len(unplaced), "lost by kind": dict(collections.Counter(x["kind"] for x in lost)),
               "unexplained by kind": dict(collections.Counter(x["kind"] for x in bad)), "unexplained by why": dict(collections.Counter(x["why"].split(" outside")[0] for x in bad))}
    out = {"before": a.before, "after": a.after, "summary": summary, "unexplained": bad, "route changes": routes, "grown by set-aside survey": grew, "status changes": status, "unplaced": unplaced, "lost": lost}
    path = Path(a.json) if a.json else Path(a.after) / "verify_scope.json"
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    if a.added:
        cls = collections.Counter((x["kind"], x["class"]) for x in news)
        Path(a.added).write_text(json.dumps({"summary": {" / ".join(k): v for k, v in sorted(cls.items())}, "added": news}, indent=1, ensure_ascii=False), encoding="utf-8")
        print("added:", json.dumps({" / ".join(k): v for k, v in sorted(cls.items())}, ensure_ascii=False))
    print("->", path)
    sys.exit(0 if not bad and not routes and not unplaced else 1)


if __name__ == "__main__":
    main()
