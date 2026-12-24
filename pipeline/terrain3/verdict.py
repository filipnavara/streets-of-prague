"""The survey verdict (Terrain V3, Phase 0 step 5, part 1): each survey line judged once, by
its own record and the map, never by LiDAR, as an input product.

    python -m terrain3.verdict store            # the census store's, once (all cores)
    python -m terrain3.verdict site station     # a site record's (.cache/terrain3/<site>.json.gz)
    python -m terrain3.verdict list [--sample 40] [--seed 20261224]   # aside.csv for imagery

Each ZPS level-0 transport edge is cut into stretches, each one of:
  in       open, steady (on a gentle run of its own), level 0: the survey wins over LiDAR there,
           at any offset (owner, 22 December);
  covered  on or under a structure, in a survey building or under cover: not in the open
           ground's contest (it neither votes nor is judged by a vote), used as before (LiDAR
           is never read there anyway);
  aside    set aside, with its reason and up to three ids: never evidence, and listed.
DI rail and tram axes are judged vertex by vertex (V7). Level != 0 lines, walls, the culvert's
course, railings and the classes not read are outside the verdict: neither in nor aside.

Rules (record and map only; the numbers are PARAMS):
  V1 a vertex with no height is aside, "no height" (a line with fewer than two is aside whole);
  V2 a stretch steeper than STEEP between its own vertices (|dz| > STEEP d + SLACK) is aside;
     and so is a run in scope shorter than SHORT between two such stretches of its line (fewer
     than three of its own judged points, which no vote can judge): part of the step, a wall's
     top or a landing, not a street;
  V3 contradiction with the other level-0 transport-edge lines, votes by distinct line, and
     only by the points in scope (in: not covered, not aside) after the previous pass:
     local: at each 1 m point of a gentle run, the lines within NEIGH whose connecting segment
       crosses no level-0 wall line vote, each the median of its points there; with LEAST
       lines or more, a point more than APART from the median of the votes is bad, unless LEVEL
       other lines agree with it within SAME (a level of its own); a run with half or more of
       its points voted, and half or more of those bad, is aside whole; otherwise each stretch
       of voted points (the run split there) with half or more of them bad is aside. Two parts
       that set each other aside (each names the other's line for most of what is against it)
       both stay in; these and the parts on a level of their own are listed as "two levels,
       no wall surveyed between";
     gross: the lines within WIDE vote one each (their height at their point nearest); with
       LEAST or more, a point more than GROSS + STEEP x the distance from more than half of
       them is bad (a slope up to a terrace is no error); a run with half or more of its points
       voted, and half or more of those bad, is aside;
     pair: where a carriageway's two edges (V6) differ by more than LEAN[0] x their distance +
       LEAN[1], both are aside over that stretch (the edge across: the nearest of every in-scope
       point of the area's outline within ACROSS, square to it, the way inside the area);
     outline: a level-0 road or tram area is one surface: a point of its outline (V6) more than
       STEEP x the way + SLACK from the in-scope points of half or more of the other lines on that
       outline within ACROSS[1] (each line's nearest, the way inside the area and over no wall)
       is aside: no surface climbs so, along the outline or across it;
  V4 a carriageway edge (sorts 1, 4) within ON_WALL in plan of a level-0 wall line is aside;
  V5 the structure mask (`mask`): a stretch inside is covered. Tunnels do not cover: the
     ground over a bore is open. A level-0 edge inside the mask, within DECK_ON in plan of a
     level > 0 transport edge or road outline, and within DECK_Z of that survey's height there,
     is a deck's edge recorded at level 0: aside;
  V6 pairing (a product, not a state): each level-0 road and tram area's in-scope carriageway
     edges on its boundary (within ON_RIM);
  V8 blocks: the runs of the lines, joined where a line goes on over a steep stretch and where
     a run's end touches another run (within JOIN), are in groups by the joins whose heights
     agree within GROSS + CLIFF x the way; a join beyond that is broken (no street or path
     jumps so: one side of it is wrong). The groups either side of a broken join are suspects,
     but a group with OUTWEIGH times the other's metres in scope (by V1, V2, V4, V5). A suspect
     is no witness: each suspect group is judged by the gross vote (V3's) of the points in
     scope of no suspect group, over the whole group, and is a block, aside with the lines far
     and across, where half its points or more are voted and half of those bad. (So a group of
     lines in another datum that outnumbers its neighbours, or a fragment of street that it
     jumps to, never votes on the other.) Decided once, before the votes;
  V7 DI vertices: no height, aside; covered as V5 and in a tunnel, hall or covered way; aside
     only if more than DI_OFF from the height its own axis gives it there (its neighbouring
     vertices within DI_OWN, itself left out) and from the median of at least DI_LEAST[0]
     vertices of at least DI_LEAST[1] other axes of its mode within DI_NEAR that agree within
     DI_OFF, with no bore within DI_BORE. A whole axis is aside only by the gross rule (as
     V3's, axis by axis of its mode, for half or more of its vertices). Only vertices in scope
     after the previous pass vote.
The votes (V3, V7) are passed again until nothing in scope changes; after FREEZE passes a
point out of scope stays out of the vote, so they end; the meta tells how many passes.

This module imports numpy, scipy, shapely and the reading code (`sources`, and the census
store for `store`) only: nothing of the solver's or the checker's. It never reads LiDAR.
"""
import argparse
import collections
import csv
import gzip
import hashlib
import json
import os
import random
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np
import shapely
import shapely.ops
from scipy.spatial import cKDTree

from . import sources as S

STEEP, SLACK = 0.3, 0.05      # the one slope: beyond it a line climbs a wall or a step, not a street
SPACING = 1.0                 # m between the points a run is judged at
SHORT = 2.0                   # m: a run shorter than this between two steep stretches has fewer than three judged points (2 SPACING)
NEIGH, LEAST, APART = 5.0, 3, 2.5    # m, lines, m: the local vote (APART as corridors.APART)
SAME, LEVEL = 1.2, 2          # m, lines: a point this many other lines agree with is on a level of its own (SAME as corridors.SAME)
WIDE, GROSS = 40.0, 8.0       # m: the gross vote, and what no wall along a street is
GROSS_EVERY, GROSS_VOTER = 5, 4   # judged at every 5th point; voters every 4th (one vote a line all the same)
ON_WALL = 0.3                 # m: a carriageway edge this near a wall line lies on it
DECK_ON, DECK_Z, DECK_NEAR = 0.5, 1.0, 3.0   # m: a deck's edge at level 0 (DECK_NEAR: the heights round a deck's outline)
ROUND_DECK = 1.5              # m round a survey surface off the ground that is under or on it
ROOFED = 2.0                  # m round a covered way (as the solver's), and a roof street's band
ON_RIM = 0.3                  # m: an edge this near an area's outline is on it
CARRIAGEWAY = ("1", "4")      # the transport edges that bound a carriageway
LEAN = (0.10, 0.15)           # a carriageway's two edges may differ by LEAN[0] x width + LEAN[1]
ACROSS = (2.0, 12.0)          # m: a carriageway's two edges are this far apart
SQUARE = 0.5                  # |cos| of the angle between an edge and the way across to the other
DI_OWN, DI_OFF, DI_NEAR, DI_LEAST, DI_BORE = 30.0, 1.0, (1.5, 14.0), (4, 2), 4.0
DI_COVER = 4.0                # m round a tunnel, hall or covered way an axis is in it
CLIFF = 1.0                   # the steepest anything walked or driven climbs: a jump more than GROSS beyond it is a break
JOIN = 0.1                    # m: a run's end this near another run touches it
OUTWEIGH = 10.0               # a group this many times the metres of the one across a jump is no party to it
FREEZE, MOST_PASSES = 4, 40   # passes after which a line out of scope stays out of the vote; the most there may be
MARGIN = 50.0                 # m: everything any rule of one pass reaches (WIDE) and more
CHUNK = 500.0                 # m: the store pass's pieces
LANE_WIDTH = 3.5
DECK_HALF = {"rail": 2.5, "tram": 2.5, "road": LANE_WIDTH, "walk": 1.5}
DRIVEN = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "living_street", "service",
          "motorway_link", "trunk_link", "primary_link", "secondary_link", "tertiary_link"}
PARAMS = {k: v for k, v in dict(STEEP=STEEP, SLACK=SLACK, SPACING=SPACING, SHORT=SHORT, NEIGH=NEIGH, LEAST=LEAST, APART=APART, SAME=SAME, LEVEL=LEVEL, WIDE=WIDE, GROSS=GROSS,
                                GROSS_EVERY=GROSS_EVERY, GROSS_VOTER=GROSS_VOTER, ON_WALL=ON_WALL, DECK_ON=DECK_ON, DECK_Z=DECK_Z,
                                DECK_NEAR=DECK_NEAR, ROUND_DECK=ROUND_DECK, ROOFED=ROOFED, ON_RIM=ON_RIM, CARRIAGEWAY=CARRIAGEWAY,
                                LEAN=LEAN, ACROSS=ACROSS, SQUARE=SQUARE, DI_OWN=DI_OWN, DI_OFF=DI_OFF, DI_NEAR=DI_NEAR,
                                DI_LEAST=DI_LEAST, DI_BORE=DI_BORE, DI_COVER=DI_COVER, CLIFF=CLIFF, JOIN=JOIN, OUTWEIGH=OUTWEIGH, FREEZE=FREEZE,
                                MOST_PASSES=MOST_PASSES, MARGIN=MARGIN, CHUNK=CHUNK).items()}

# State codes of a point. 0 and 1 are not aside; the rest are, each for its reason.
IN, COVERED, NOHEIGHT, STEEPED, ON_WALL_LINE, DECK_EDGE, GROSSED, CONTRADICTED, PAIRED, SPIKE, BLOCK, OUTLINE, STEP_PART = range(13)
STATE = {IN: "in", COVERED: "covered"}
REASON = {NOHEIGHT: "no height", STEEPED: f"steeper than {STEEP} between its own vertices",
          ON_WALL_LINE: "lies on a surveyed wall line: top or foot not known", DECK_EDGE: "a deck's edge recorded at level 0",
          GROSSED: f"more than {GROSS:g} m (and {STEEP} of the way) from most survey lines within {WIDE:g} m", CONTRADICTED: "contradicts neighbouring survey lines",
          PAIRED: "its carriageway's two edges disagree", SPIKE: "off its own axis and the axes beside it",
          BLOCK: f"in a group joined to the rest only by jumps of more than {GROSS:g} m, and far from most survey lines within {WIDE:g} m that make none",
          OUTLINE: f"steeper than {STEEP} to most other edges of its area's outline within {ACROSS[1]:g} m",
          STEP_PART: f"a stretch under {SHORT:g} m between two steep ones of its line: part of the step"}
COVER_WHY = "on or under a structure, in a survey building or under cover"
TWO = "two levels, no wall surveyed between"
VERDICT = S.OUT / "verdict"


def state_of(code):
    return STATE.get(code, "aside")


def reason_of(code):
    return REASON.get(code, COVER_WHY if code == COVERED else "")


# --- the map's tags (as the solver reads them, written again here: nothing is imported) ---

def layer(tags):
    try:
        return int(float(tags.get("layer", 0)))
    except ValueError:
        return 0


def below(tags):
    def low(v):
        try:
            return min(float(x) for x in str(v).split(";") if x.strip()) < 0
        except ValueError:
            return False
    return layer(tags) < 0 or low(tags.get("level", "0"))


def roofed(tags):
    """Under cover of any class: a tunnel of any value, covered, indoor, or located indoors or underground."""
    return any(tags.get(k, "no") != "no" for k in ("tunnel", "covered", "indoor")) or tags.get("location") in ("indoor", "underground")


def overhead(tags):
    """Under a roof at the ground's level: under cover, and not below the ground (a tunnel but a building passage)."""
    sunk = tags.get("tunnel", "no") not in ("no", "building_passage") or tags.get("location") == "underground" or below(tags)
    return roofed(tags) and not sunk


def on_roof(tags):
    """A street's way on a roof: layer 1 or more, not under cover, not below, not a bridge."""
    return layer(tags) >= 1 and not roofed(tags) and not below(tags) and tags.get("bridge", "no") == "no"


def deck_half(tags):
    for k, f in (("width", 0.5), ("lanes", LANE_WIDTH / 2)):
        try:
            v = float(str(tags.get(k, "")).split(";")[0].replace(",", ".").replace("m", "").strip()) * f
            if v > 0.5:
                return max(v, 1.0)
        except ValueError:
            pass
    kind = tags.get("railway") if tags.get("railway") in ("rail", "tram") else "road" if tags.get("highway") in DRIVEN else "walk"
    return DECK_HALF[kind]


def shape(w):
    p, t = w["pts"][:, :2], w["tags"]
    if len(p) > 3 and np.hypot(*(p[0] - p[-1])) < 0.05 and (t.get("area") == "yes" or t.get("railway") == "platform" or t.get("public_transport") == "platform"):
        g = shapely.make_valid(shapely.Polygon(p))
        return g if g.area > 0 else None
    return None


def polygon(a):
    return shapely.make_valid(shapely.Polygon(a["rings"][0], a["rings"][1:]))


def mask(data):
    """V5: where a level-0 line is covered, as one prepared geometry, from the records and the
    map: the survey's surfaces off the ground (any level but 0) and ROUND_DECK round them; its
    level-0 buildings, but the band of a street on a roof (O2); every mapped bridge, and every
    way at layer 1 or more not under cover, as wide as its deck; and ground-level cover (covered
    ways and areas, building passages, indoor ways) and ROOFED round it. Not tunnels."""
    parts = [polygon(a).buffer(ROUND_DECK) for a in data["areas"] if a["level"] != 0]
    houses = shapely.union_all([polygon(a) for a in data["areas"] if a["level"] == 0 and a["kind"] == "building"])
    ways = [w for w in data["ways"] if len(w["pts"]) > 1 and (w["tags"].get("highway") or w["tags"].get("railway"))]
    band = [shapely.LineString(w["pts"][:, :2]).buffer(ROOFED, cap_style="flat") for w in ways
            if w["tags"].get("highway") in DRIVEN and w["tags"].get("area") != "yes" and on_roof(w["tags"])]
    if band and not houses.is_empty:
        houses = houses.difference(shapely.union_all(band).intersection(houses))
    parts.append(houses)
    for w in ways:
        t = w["tags"]
        if t.get("bridge", "no") != "no" or (layer(t) >= 1 and not roofed(t) and not below(t)):
            parts.append(shape(w) or shapely.LineString(w["pts"][:, :2]).buffer(deck_half(t), cap_style="flat"))
        if overhead(t):
            parts.append((shape(w) or shapely.LineString(w["pts"][:, :2])).buffer(ROOFED))
    g = shapely.union_all(parts) if parts else shapely.Polygon()
    shapely.prepare(g)
    return g


def rail_cover(data):
    """Where a DI axis is in a tunnel, a hall or under cover besides `mask`: any mapped way of
    a railway or a street under cover of any class, DI_COVER round it. And the bores (a
    railway's tunnel or covered way) for V7's spike rule."""
    ways = [w for w in data["ways"] if len(w["pts"]) > 1 and (w["tags"].get("highway") or w["tags"].get("railway"))]
    g = shapely.union_all([shapely.LineString(w["pts"][:, :2]).buffer(DI_COVER) for w in ways if roofed(w["tags"])] or [shapely.Polygon()])
    shapely.prepare(g)
    bores = [shapely.LineString(w["pts"][:, :2]) for w in ways if w["tags"].get("railway") in ("rail", "tram", "subway", "light_rail", "narrow_gauge")
             and (w["tags"].get("tunnel", "no") != "no" or w["tags"].get("covered", "no") != "no")]
    b = shapely.union_all(bores) if bores else shapely.Polygon()
    shapely.prepare(b)
    return g, b


# --- a line's points ---

def judged(l):
    """Whether the verdict judges a line: a ZPS transport edge at level 0."""
    return l["kind"] == "transport edge" and l["level"] == 0 and len(l["pts"]) > 1


def sample(p):
    """A line's runs and points: {s: vertex stations, L, runs: [(s0, s1)], pts: [n, 3] at the
    runs' points (every SPACING and every vertex), run: [n] the run of each, ds: [n, 2] the
    line's direction there, steep: [(s0, s1)], nohead: [(s0, s1)] (a vertex with none: s0 == s1)}.
    A run is a stretch whose own vertices are each within STEEP of the next (V2); heights
    between vertices are read as the survey's line between them."""
    xy = p[:, :2]
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T))]
    out = {"s": s, "L": float(s[-1]), "runs": [], "steep": [], "nohead": []}
    f = np.isfinite(p[:, 2])
    idx = np.flatnonzero(f)
    if len(idx) < 2:
        out["nohead"].append((0.0, float(s[-1])))
        out.update(pts=np.empty((0, 3)), run=np.empty(0, int), ds=np.empty((0, 2)), at=np.empty(0))
        return out
    if s[idx[0]] > 0:
        out["nohead"].append((0.0, float(s[idx[0]])))
    if s[idx[-1]] < s[-1]:
        out["nohead"].append((float(s[idx[-1]]), float(s[-1])))
    out["nohead"] += [(float(s[k]), float(s[k])) for k in np.flatnonzero(~f) if idx[0] < k < idx[-1]]
    d, dz = np.diff(s[idx]), np.diff(p[idx, 2])
    ok = np.abs(dz) <= STEEP * d + SLACK
    out["steep"] = [(float(s[idx[m]]), float(s[idx[m + 1]])) for m in np.flatnonzero(~ok)]
    cut = np.flatnonzero(np.diff(np.r_[False, ok, False].astype(int)))
    pts, run, ds, at = [], [], [], []
    for a, b in zip(cut[::2], cut[1::2]):
        s0, s1 = float(s[idx[a]]), float(s[idx[b]])
        st = np.unique(np.round(np.r_[s[idx[a:b + 1]], np.arange(s0, s1, SPACING)], 3))
        st = st[(st >= round(s0, 3)) & (st <= round(s1, 3))]
        x, y = np.interp(st, s, xy[:, 0]), np.interp(st, s, xy[:, 1])
        z = np.interp(st, s[idx], p[idx, 2])
        e = np.column_stack([np.interp(np.minimum(st + 0.5, s1), s, xy[:, 0]) - np.interp(np.maximum(st - 0.5, s0), s, xy[:, 0]),
                             np.interp(np.minimum(st + 0.5, s1), s, xy[:, 1]) - np.interp(np.maximum(st - 0.5, s0), s, xy[:, 1])])
        e /= np.maximum(np.hypot(*e.T), 1e-9)[:, None]
        out["runs"].append((s0, s1))
        pts.append(np.column_stack([x, y, z])), run.append(np.full(len(st), len(out["runs"]) - 1)), ds.append(e), at.append(st)
    if not pts:
        out.update(pts=np.empty((0, 3)), run=np.empty(0, int), ds=np.empty((0, 2)), at=np.empty(0))
        return out
    out.update(pts=np.vstack(pts), run=np.concatenate(run), ds=np.vstack(ds), at=np.concatenate(at))
    return out


def _medians(key, z):
    """(keys, medians, counts) of z grouped by key."""
    o = np.lexsort((z, key))
    k, z = key[o], z[o]
    start = np.flatnonzero(np.r_[True, k[1:] != k[:-1]])
    n = np.diff(np.r_[start, len(k)])
    return k[start], 0.5 * (z[start + (n - 1) // 2] + z[start + n // 2]), n


def _blocked(a, b, walls):
    """Whether each segment a[k] -> b[k] crosses a wall line (an STRtree of them)."""
    out = np.zeros(len(a), bool)
    if walls is None or not len(a):
        return out
    hit = walls.query(shapely.linestrings(np.stack([a, b], 1)), predicate="crosses")
    out[np.unique(hit[0])] = True
    return out


def _top(counter, n=3):
    return [k for k, _ in sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))[:n]]


# --- the passes ---
#
# Pass 0 (`statics`, by pieces): what no vote decides: the base state (in or covered, V5), a
# carriageway edge on a wall line (V4), a deck's edge (V5), and the block graph's runs and links.
# The blocks (`blocks`, over the whole): from the graph, once.
# Then passes of the votes until nothing changes (`settle`): V3 local and gross and V7 (`votes`,
# by pieces), the mutual release (`second`, over the whole), V3 pair and V6 (`third`, by pieces).
# Only the points in scope after the previous pass vote (in: not covered, not aside); after
# FREEZE passes a point out of scope stays out of the vote, so the passes end.


def statics(data, owners, rail_owners=()):
    """Pass 0 for the lines `owners` (ids) and the axes `rail_owners`: {"lines": {id: {base,
    code, ids, runs: [metres], links: [(line, run, line, run, broken)]}}, "rails": {id: code}}.
    `code`: in or covered at each point, or aside on a wall line or as a deck's edge; `runs`:
    each run's metres in scope by this pass; `links`:
    each run to the next of its line over a steep stretch, and each run's ends to the runs they
    touch (within JOIN), `broken` where the heights jump more than GROSS + CLIFF x the way."""
    lines = [l for l in data["lines"] if judged(l)]
    smp = {l["id"]: sample(l["pts"]) for l in lines}
    wl = [l for l in data["lines"] if l["kind"] == "wall" and l["level"] == 0 and len(l["pts"]) > 1]
    walls = shapely.STRtree([shapely.LineString(l["pts"][:, :2]) for l in wl]) if wl else None
    wall_ids = np.array([l["id"] for l in wl], object)
    cover = mask(data)
    ups = [l for l in data["lines"] if l["kind"] == "transport edge" and l["level"] > 0 and np.isfinite(l["pts"][:, 2]).sum() >= 1 and len(l["pts"]) > 1]
    up_pts, up_id = [np.empty((0, 3))], []
    for l in ups:
        q = _along(l["pts"], 0.5)
        up_pts.append(q), up_id.extend([l["id"]] * len(q))
    up_pts, up_id = np.vstack(up_pts), np.array(up_id, object)
    up_tree = cKDTree(up_pts[:, :2]) if len(up_pts) else None
    rims = [a for a in data["areas"] if a["kind"] == "road" and a["level"] > 0]
    rim_tree = shapely.STRtree([polygon(a).boundary for a in rims]) if rims else None
    # The runs, as 3D lines, for the touches.
    run_geo, run_of = [], []
    for l in lines:
        m = smp[l["id"]]
        for r in range(len(m["runs"])):
            q = m["pts"][m["run"] == r]
            if len(q) > 1:
                run_geo.append(shapely.LineString(q)), run_of.append((l["id"], r))
    run_tree = shapely.STRtree(run_geo) if run_geo else None
    out = {"lines": {}, "rails": {}}
    for l in lines:
        if l["id"] not in owners:
            continue
        m = smp[l["id"]]
        n = len(m["pts"])
        xy, z = m["pts"][:, :2], m["pts"][:, 2]
        base = np.where(shapely.contains_xy(cover, *xy.T), COVERED, IN).astype(np.int8) if n else np.empty(0, np.int8)
        code = base.copy()
        ids = collections.defaultdict(collections.Counter)
        rec = {"base": base, "code": code, "ids": ids, "runs": [], "links": []}
        out["lines"][l["id"]] = rec
        if not n:
            continue
        # V4: a carriageway edge on a wall line.
        if walls is not None and l["sort"] in CARRIAGEWAY:
            hit = walls.query(shapely.points(xy), predicate="dwithin", distance=ON_WALL)
            if len(hit[0]):
                on = np.zeros(n, bool)
                on[hit[0]] = True
                code[on] = ON_WALL_LINE
                ids[ON_WALL_LINE].update(wall_ids[hit[1]])
        # V5: a deck's edge recorded at level 0.
        deck = np.zeros(n, bool)
        if up_tree is not None:
            d, k = up_tree.query(xy, distance_upper_bound=DECK_ON)
            hit = np.isfinite(d)
            hit[hit] &= np.abs(up_pts[k[hit], 2] - z[hit]) <= DECK_Z
            hit &= base == COVERED  # (a deck's edge only where a deck is: V5)
            deck |= hit
            ids[DECK_EDGE].update(up_id[k[hit]])
        if rim_tree is not None and up_tree is not None:
            hit = rim_tree.query(shapely.points(xy), predicate="dwithin", distance=DECK_ON)
            for p_ in np.unique(hit[0]):
                if deck[p_] or base[p_] != COVERED:
                    continue
                near = up_tree.query_ball_point(xy[p_], DECK_NEAR)
                if near and abs(np.median(up_pts[near, 2]) - z[p_]) <= DECK_Z:
                    deck[p_] = True
                    ids[DECK_EDGE].update({rims[a].get("id", "a level > 0 road outline") for a in hit[1][hit[0] == p_]})
        code[deck & (code < ON_WALL_LINE)] = DECK_EDGE
        run, at = m["run"], m["at"]
        # V2: a run in scope shorter than SHORT with a steep stretch at both its ends (the line's
        # last stretch too) is part of the step.
        ups, downs = {round(b, 6) for a, b in m["steep"]}, {round(a, 6) for a, b in m["steep"]}
        for r, (s0, s1) in enumerate(m["runs"]):
            if s1 - s0 < SHORT and round(s0, 6) in ups and round(s1, 6) in downs:
                code[(run == r) & (code == IN)] = STEP_PART
        # The block graph: each run's weight and links.
        rec["runs"] = [float((s1 - s0) * (code[run == r] == IN).mean()) for r, (s0, s1) in enumerate(m["runs"])]
        for r in range(len(m["runs"]) - 1):
            a, b = np.flatnonzero(run == r)[-1], np.flatnonzero(run == r + 1)[0]
            rec["links"].append((l["id"], r, l["id"], r + 1, bool(abs(z[b] - z[a]) > GROSS + CLIFF * (at[b] - at[a]))))
        if run_tree is not None:
            for r in range(len(m["runs"])):
                ends = np.flatnonzero(run == r)[[0, -1]]
                for e in ends:
                    pt = shapely.Point(xy[e])
                    for c in run_tree.query(pt, predicate="dwithin", distance=JOIN):
                        if run_of[c] == (l["id"], r):
                            continue
                        g = run_geo[c]
                        zo = g.interpolate(g.project(pt)).z
                        rec["links"].append((l["id"], r, run_of[c][0], run_of[c][1], bool(abs(z[e] - zo) > GROSS + CLIFF * g.distance(pt))))
    if rail_owners:
        more, _ = rail_cover(data)
        for r in data["rails"]:
            if r["id"] in rail_owners:
                p = r["pts"]
                code = np.where(shapely.contains_xy(cover, *p[:, :2].T) | shapely.contains_xy(more, *p[:, :2].T), COVERED, IN).astype(np.int8)
                code[~np.isfinite(p[:, 2])] = NOHEIGHT
                out["rails"][r["id"]] = code
    return out


def groups(stat):
    """The block graph over the whole, from every line's pass-0 record (`stat`: {id: rec}):
    ({(line, run): group}, {group: Counter of the lines across its jumps}) of the suspects.
    The runs joined by links that do not break are one group. Two groups with a broken link
    between them are each a party to a jump no street or path makes (one side of it is wrong),
    a suspect, unless it has OUTWEIGH times the other's metres in scope: a network that much
    larger is not what is wrong."""
    node, weight = {}, []
    for lid in sorted(stat):
        for r, w in enumerate(stat[lid]["runs"]):
            node[(lid, r)] = len(node)
            weight.append(w)
    parent = list(range(len(node)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    broken = []
    for lid in sorted(stat):
        for a, ra, b, rb, cut in stat[lid]["links"]:
            if (b, rb) not in node:
                continue
            u, v = node[(a, ra)], node[(b, rb)]
            if cut:
                broken.append((u, v))
            else:
                pu, pv = find(u), find(v)
                if pu != pv:
                    parent[max(pu, pv)] = min(pu, pv)
    names = {v: k for k, v in node.items()}
    group = {names[a]: find(a) for a in range(len(node))}
    total = collections.Counter()
    for a, w in enumerate(weight):
        total[find(a)] += w
    across = collections.defaultdict(collections.Counter)
    for u, v in broken:
        gu, gv = find(u), find(v)
        if gu == gv:
            continue
        if total[gu] < OUTWEIGH * total[gv]:
            across[gu][names[v][0]] += 1
        if total[gv] < OUTWEIGH * total[gu]:
            across[gv][names[u][0]] += 1
    return group, dict(across)


def block_votes(data, owners, suspect, voters, mine):
    """The block vote for the suspect runs of the lines `owners` (`suspect`: {line: [run]}),
    by the points of `voters` ({line: [n] bool}: in scope by pass 0 and in no suspect group):
    the gross vote (V3's) at every GROSS_EVERY-th point of each in scope by pass 0 (`mine`:
    {line: [n] bool}; a covered point is not judged). {(line, run): (points, voted, bad,
    Counter of the lines far)}."""
    lines = [l for l in data["lines"] if judged(l)]
    smp = {l["id"]: sample(l["pts"]) for l in lines}
    index = {l["id"]: k for k, l in enumerate(lines)}
    vx = [smp[l["id"]]["pts"][voters[l["id"]]] for l in lines]
    vline = np.concatenate([np.full(len(v), index[l["id"]]) for l, v in zip(lines, vx)]) if lines else np.empty(0, int)
    vrank = np.concatenate([np.flatnonzero(voters[l["id"]]) for l in lines]) if lines else np.empty(0, int)
    vx = np.vstack(vx) if lines else np.empty((0, 3))
    vs = np.flatnonzero(vrank % GROSS_VOTER == 0)
    wide = cKDTree(vx[vs, :2]) if len(vs) else None
    out = {}
    for l in lines:
        if l["id"] not in owners or not suspect.get(l["id"]):
            continue
        m = smp[l["id"]]
        for r in suspect[l["id"]]:
            k = np.flatnonzero((m["run"] == r) & mine[l["id"]])[::GROSS_EVERY]
            xy, z = m["pts"][k, :2], m["pts"][k, 2]
            voted, bad, far_ids = 0, 0, collections.Counter()
            if wide is not None:
                res = cKDTree(xy).sparse_distance_matrix(wide, WIDE, output_type="ndarray")
                i, j, dist = res["i"].astype(int), vs[res["j"].astype(int)], res["v"]
                keep = vline[j] != index[l["id"]]
                i, j, dist = i[keep], j[keep], dist[keep]
                if len(i):
                    key = i.astype(np.int64) * (len(lines) + 1) + vline[j]
                    o = np.lexsort((dist, key))
                    o = o[np.r_[True, key[o][1:] != key[o][:-1]]]
                    gk, gm, gd = key[o], vx[j[o], 2], dist[o]
                    gi, gl = gk // (len(lines) + 1), gk % (len(lines) + 1)
                    far = np.abs(gm - z[gi]) > GROSS + STEEP * gd
                    cnt = np.bincount(gi, minlength=len(k))
                    nfar = np.bincount(gi, weights=far, minlength=len(k))
                    ok = cnt >= LEAST
                    no = ok & (nfar > 0.5 * cnt)
                    voted, bad = int(ok.sum()), int(no.sum())
                    far_ids.update(lines[x]["id"] for x in gl[far & no[gi]])
            out[(l["id"], r)] = (len(k), voted, bad, far_ids)
    return out


def blocks(group, across, tallies):
    """{line: {run: lines across}} of the runs in a block: a suspect group whose points the
    block vote covers half or more of, and finds half or more of those bad."""
    n, voted, bad, far = collections.Counter(), collections.Counter(), collections.Counter(), collections.defaultdict(collections.Counter)
    for key, (a, b, c, ids) in tallies.items():
        g = group[key]
        n[g] += a
        voted[g] += b
        bad[g] += c
        far[g].update(ids)
    out = collections.defaultdict(dict)
    for key in sorted(tallies):
        g = group[key]
        if voted[g] and voted[g] >= 0.5 * n[g] and bad[g] >= 0.5 * voted[g]:
            out[key[0]][key[1]] = far[g] + across[g]
    return dict(out)


def with_blocks(rec, runs, smp):
    """A pass-0 record's `code` with the in-scope points of the runs `runs` ({run: lines
    across}) in a block."""
    code = rec["code"].copy()
    for r, across in runs.items():
        k = (smp["run"] == r) & (code == IN)
        code[k] = BLOCK
        rec["ids"][BLOCK].update(across)
    return code


def votes(data, owners, live, mine, rail_owners=(), rail_live=None):
    """One pass of the votes for the lines `owners` and the axes `rail_owners`, by the points in
    scope (`live`: {line: [n] bool} of every judged line of `data`; `rail_live`: {axis: [n]
    bool}), on the points of each owner in scope by pass 0 (`mine`: {line: [n] bool}; a covered
    point is outside the contest: it neither votes nor is judged): V3 local and gross, and V7.
    {"lines": {id: {flags, ids, local, two}}, "rails": {id: code}}. `flags`: CONTRADICTED or
    GROSSED where a vote sets a point aside (`second` may
    release CONTRADICTED); `local`: {(run, first, last): {line: votes against}} of the parts the
    local vote sets aside; `two`: [((run, first, last), lines)] of the parts on a level of their
    own."""
    lines = [l for l in data["lines"] if judged(l)]
    smp = {l["id"]: sample(l["pts"]) for l in lines}
    index = {l["id"]: k for k, l in enumerate(lines)}
    vx = [smp[l["id"]]["pts"][live[l["id"]]] for l in lines]
    vline = np.concatenate([np.full(len(v), index[l["id"]]) for l, v in zip(lines, vx)]) if lines else np.empty(0, int)
    vrank = np.concatenate([np.flatnonzero(live[l["id"]]) for l in lines]) if lines else np.empty(0, int)
    vx = np.vstack(vx) if lines else np.empty((0, 3))
    tree = cKDTree(vx[:, :2]) if len(vx) else None
    vs = np.flatnonzero(vrank % GROSS_VOTER == 0)
    wide = cKDTree(vx[vs, :2]) if len(vs) else None
    wl = [l for l in data["lines"] if l["kind"] == "wall" and l["level"] == 0 and len(l["pts"]) > 1]
    walls = shapely.STRtree([shapely.LineString(l["pts"][:, :2]) for l in wl]) if wl else None
    out = {"lines": {}, "rails": {}}
    for l in lines:
        if l["id"] not in owners:
            continue
        m = smp[l["id"]]
        n = len(m["pts"])
        xy, z = m["pts"][:, :2], m["pts"][:, 2]
        ids = collections.defaultdict(collections.Counter)
        flags = np.zeros(n, np.int8)
        rec = {"flags": flags, "ids": ids, "local": {}, "two": []}
        out["lines"][l["id"]] = rec
        if not n or tree is None:
            continue
        me = index[l["id"]]
        runs = m["run"]
        # V3 local: the lines within NEIGH, by line, past no wall.
        res = cKDTree(xy).sparse_distance_matrix(tree, NEIGH, output_type="ndarray")
        i, j = res["i"].astype(int), res["j"].astype(int)
        keep = vline[j] != me
        i, j = i[keep], j[keep]
        if walls is not None and len(i):
            near = np.zeros(n, bool)
            near[np.unique(walls.query(shapely.points(xy), predicate="dwithin", distance=NEIGH)[0])] = True
            test = near[i]
            cut = np.zeros(len(i), bool)
            cut[test] = _blocked(xy[i[test]], vx[j[test], :2], walls)
            i, j = i[~cut], j[~cut]
        if len(i):
            key = i.astype(np.int64) * (len(lines) + 1) + vline[j]
            gk, gm, _ = _medians(key, vx[j, 2])
            gi, gl = gk // (len(lines) + 1), gk % (len(lines) + 1)
            pi, pm, pn = _medians(gi, gm)
            voted = np.zeros(n, bool)
            med = np.full(n, np.nan)
            ok = pn >= LEAST
            voted[pi[ok]], med[pi[ok]] = True, pm[ok]
            voted &= mine[l["id"]]
            bad = voted & (np.abs(z - np.where(voted, med, z)) > APART)
            # (A point at least LEVEL lines agree with, within SAME, is on a level of its own:
            # two levels, no wall surveyed between, not a contradiction.)
            same = np.bincount(gi, weights=np.abs(gm - z[gi]) <= SAME, minlength=n)
            level = bad & (same >= LEVEL)
            bad &= ~level
            for r in np.unique(runs[voted]):
                whole = runs == r
                v = voted & whole
                # (The whole run only where the votes cover half of it or more, as the gross
                # rule; else each stretch of voted points, the run split there.)
                if v.sum() >= 0.5 * whole.sum() and bad[v].mean() >= 0.5:
                    k = np.flatnonzero(whole)
                    parts, out_ = [(k[0], k[-1])], {(k[0], k[-1])}
                else:
                    parts = _spans(np.flatnonzero(v), runs)
                    out_ = {(a, b) for a, b in parts if bad[a:b + 1].mean() >= 0.5}
                for a, b in parts:
                    span = np.zeros(n, bool)
                    span[a:b + 1] = True
                    part = (int(r), int(a), int(b))
                    if (a, b) in out_:
                        sel = bad[gi] & span[gi] & (np.abs(gm - z[gi]) > APART)
                        against = collections.Counter(lines[k]["id"] for k in gl[sel])
                        rec["local"][part] = dict(against)
                        flags[span] = CONTRADICTED
                        ids[CONTRADICTED].update(against)
                    elif level[span].any():
                        sel = level[gi] & span[gi] & (np.abs(gm - z[gi]) > APART)
                        rec["two"].append((part, _top(collections.Counter(lines[k]["id"] for k in gl[sel]))))
        # V3 gross: the lines within WIDE, one vote each.
        if wide is None:
            continue
        start = np.r_[0, np.flatnonzero(np.diff(runs) != 0) + 1]
        q = np.flatnonzero((np.arange(n) - np.repeat(start, np.diff(np.r_[start, n]))) % GROSS_EVERY == 0)
        res = cKDTree(xy[q]).sparse_distance_matrix(wide, WIDE, output_type="ndarray")
        i, j, dist = res["i"].astype(int), vs[res["j"].astype(int)], res["v"]
        keep = vline[j] != me
        i, j, dist = i[keep], j[keep], dist[keep]
        if len(i):
            # Each line's vote: its height at its point nearest, and STEEP of the way to it
            # allowed (a slope up to a terrace is no error).
            key = i.astype(np.int64) * (len(lines) + 1) + vline[j]
            o = np.lexsort((dist, key))
            o = o[np.r_[True, key[o][1:] != key[o][:-1]]]
            gk, gm, gd = key[o], vx[j[o], 2], dist[o]
            gi, gl = gk // (len(lines) + 1), gk % (len(lines) + 1)
            far = np.abs(gm - z[q][gi]) > GROSS + STEEP * gd
            cnt = np.bincount(gi, minlength=len(q))
            nfar = np.bincount(gi, weights=far, minlength=len(q))
            voted = (cnt >= LEAST) & mine[l["id"]][q]
            bad = voted & (nfar > 0.5 * cnt)
            rq = runs[q]
            for r in np.unique(rq[voted]):
                v = voted & (rq == r)
                # (Only where the vote covers the run: half its points voted or more.)
                if bad[v].mean() >= 0.5 and v.sum() >= 0.5 * (rq == r).sum():
                    flags[runs == r] = GROSSED
                    ids[GROSSED].update(lines[k]["id"] for k in gl[far & bad[gi] & (rq[gi] == r)])
    if rail_owners:
        out["rails"] = rails_votes(data, rail_owners, rail_live)
    return out


def _along(p, step):
    """A line's points with heights, and between them every `step` (NaN heights left out)."""
    p = p[np.isfinite(p[:, 2])]
    if len(p) < 2:
        return p.reshape(-1, 3)
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))]
    at = np.unique(np.r_[s, np.arange(0, s[-1], step)])
    return np.column_stack([np.interp(at, s, p[:, k]) for k in range(3)])


def rails_votes(data, owners, live):
    """V7 for the axes `owners`, by the vertices in scope (`live`: {axis: [n] bool} of every
    axis of `data`), on its vertices in scope (a covered vertex neither votes nor is judged):
    {id: (code, [(k, x, y, z, code, ids)] of the vertices not in)}."""
    cover = mask(data)
    more, bores = rail_cover(data)
    out = {}
    for mode in ("rail", "tram"):
        axes = [r for r in data["rails"] if r["mode"] == mode]
        if not axes:
            continue
        allp = np.vstack([r["pts"] for r in axes])
        who = np.concatenate([np.full(len(r["pts"]), k) for k, r in enumerate(axes)])
        ok = np.isfinite(allp[:, 2]) & np.concatenate([live.get(r["id"], np.ones(len(r["pts"]), bool)) for r in axes])
        allp, who = allp[ok], who[ok]
        tree = cKDTree(allp[:, :2]) if len(allp) else None
        for a, r in enumerate(axes):
            if r["id"] not in owners:
                continue
            p = r["pts"]
            s = np.r_[0, np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))]
            f = np.isfinite(p[:, 2])
            code = np.where(shapely.contains_xy(cover, *p[:, :2].T) | shapely.contains_xy(more, *p[:, :2].T), COVERED, IN).astype(np.int8)
            code[~f] = NOHEIGHT
            ids = [[] for _ in p]
            fi = np.flatnonzero(f)
            fin = fi[code[fi] == IN]
            # The gross rule, for the whole axis: one vote an axis within WIDE.
            gross_bad, gross_voted, gross_ids = 0, 0, collections.Counter()
            for k in fin:
                if tree is None:
                    break
                near = np.array([j for j in tree.query_ball_point(p[k, :2], WIDE) if who[j] != a], int)
                if not len(near):
                    continue
                dd = np.hypot(*(allp[near, :2] - p[k, :2]).T)
                o = np.lexsort((dd, who[near]))
                o = o[np.r_[True, who[near][o][1:] != who[near][o][:-1]]]
                gk, gm, gd = who[near][o], allp[near[o], 2], dd[o]
                if len(gk) >= LEAST:
                    gross_voted += 1
                    far = np.abs(gm - p[k, 2]) > GROSS + STEEP * gd
                    if far.sum() > 0.5 * len(gk):
                        gross_bad += 1
                        gross_ids.update(axes[x]["id"] for x in gk[far])
            if gross_voted and gross_bad >= 0.5 * gross_voted and gross_voted >= 0.5 * len(fin):
                for k in fin:
                    code[k] = GROSSED
                    ids[k] = _top(gross_ids)
            elif tree is not None:
                for n_, k in enumerate(fi):
                    # Its own axis: the neighbouring vertices with heights within DI_OWN, itself left out.
                    lo = [fi[n_ - 1]] if n_ > 0 and s[k] - s[fi[n_ - 1]] <= DI_OWN else []
                    hi = [fi[n_ + 1]] if n_ + 1 < len(fi) and s[fi[n_ + 1]] - s[k] <= DI_OWN else []
                    if lo and hi:
                        own = np.interp(s[k], [s[lo[0]], s[hi[0]]], [p[lo[0], 2], p[hi[0], 2]])
                    elif lo or hi:
                        own = p[(lo or hi)[0], 2]
                    else:
                        continue
                    if abs(p[k, 2] - own) <= DI_OFF:
                        continue
                    near = [j for j in tree.query_ball_point(p[k, :2], DI_NEAR[1]) if who[j] != a and np.hypot(*(allp[j, :2] - p[k, :2])) >= DI_NEAR[0]]
                    if len(near) < DI_LEAST[0]:
                        continue
                    zz = allp[near, 2]
                    agree = np.abs(zz - np.median(zz)) <= DI_OFF
                    if agree.sum() < DI_LEAST[0] or len(set(who[np.array(near)[agree]])) < DI_LEAST[1]:
                        continue
                    if abs(p[k, 2] - np.median(zz[agree])) <= DI_OFF:
                        continue
                    if not bores.is_empty and shapely.distance(bores, shapely.Point(p[k, :2])) < DI_BORE:
                        continue
                    if code[k] == IN:
                        code[k] = SPIKE
                        ids[k] = sorted({axes[x]["id"] for x in who[np.array(near)[agree]]})[:3]
            out[r["id"]] = (code, [(int(k), float(p[k, 0]), float(p[k, 1]), None if not f[k] else float(p[k, 2]), int(code[k]), ids[k]) for k in range(len(p)) if code[k] != IN])
    return out


def second(recs):
    """The mutual release, over the whole: a part the local vote set aside stays in when the
    lines that name its line back (a part of theirs set aside with it among what is against
    them) hold half or more of what is against it: two levels, no wall surveyed between. Sets
    `mutual` ([(part, lines)]) of each line's record afresh."""
    names = collections.defaultdict(set)
    for lid, rec in recs.items():
        for part, against in rec["local"].items():
            names[lid].update(against)
    for lid, rec in recs.items():
        rec["mutual"] = []
        own = {x for x, _ in rec["two"]}
        for part, against in rec["local"].items():
            total = sum(against.values())
            back = {b: c for b, c in against.items() if lid in names.get(b, ())}
            if total and sum(back.values()) >= 0.5 * total and part not in own:
                rec["mutual"].append((part, _top(back)))
    return recs


def combined(code, flags):
    """A line's codes after a pass of the votes: its pass-0 codes, and where they are in,
    GROSSED or CONTRADICTED as the votes flag them (covered stays covered)."""
    code = code.copy()
    free = code == IN
    code[free & (flags == GROSSED)] = GROSSED
    code[free & (flags == CONTRADICTED)] = CONTRADICTED
    return code


def released(code, base, rec):
    """`code` after the release: the parts on a level of their own or released by `second`
    back to their base state where the local vote set them aside."""
    code = code.copy()
    for (r, a, b), _ in rec["two"] + rec.get("mutual", []):
        k = np.zeros(len(code), bool)
        k[a:b + 1] = True
        k &= code == CONTRADICTED
        code[k] = base[k]
    return code


def third(data, owners, codes):
    """Pass 3 for the lines `owners`: V3 pair and outline, and V6, given every line's points' codes
    after the release (`codes`: {id: array}, of the lines of the window). {id: (code, pair ids,
    on, outline ids)} (a point both rules set aside is told as the pair's),
    `on`: [(s0, s1, area id)] of its in-scope stretches on a level-0 road or tram area's outline."""
    lines = [l for l in data["lines"] if judged(l) and l["sort"] in CARRIAGEWAY and l["id"] in codes]
    smp = {l["id"]: sample(l["pts"]) for l in lines}
    areas = [a for a in data["areas"] if a["level"] == 0 and a["kind"] in ("road", "tram")]
    wl = [l for l in data["lines"] if l["kind"] == "wall" and l["level"] == 0 and len(l["pts"]) > 1]
    walls = shapely.STRtree([shapely.LineString(l["pts"][:, :2]) for l in wl]) if wl else None
    out = {lid: (codes[lid].copy(), collections.Counter(), [], collections.Counter()) for lid in owners if lid in codes}
    if not areas or not lines:
        return out
    pts = np.vstack([smp[l["id"]]["pts"] for l in lines])
    ds = np.vstack([smp[l["id"]]["ds"] for l in lines])
    who = np.concatenate([np.full(len(smp[l["id"]]["pts"]), k) for k, l in enumerate(lines)])
    rank = np.concatenate([np.arange(len(smp[l["id"]]["pts"])) for l in lines])
    code = np.concatenate([codes[l["id"]] for l in lines])
    live = code == IN
    rims = [polygon(a) for a in areas]
    tree = shapely.STRtree([g.boundary for g in rims])
    pi, ai = tree.query(shapely.points(pts[:, :2]), predicate="dwithin", distance=ON_RIM)
    on_area = collections.defaultdict(list)
    for p_, a in zip(pi, ai):
        if live[p_]:
            on_area[a].append(p_)
    bad = collections.defaultdict(collections.Counter)  # point -> partner lines
    outl = collections.defaultdict(collections.Counter)  # point -> lines of its outline it is too steep to
    mine_line = np.array([l["id"] in owners for l in lines])
    for a, ps in on_area.items():
        ps = np.array(sorted(ps))
        if len(ps) < 2:
            continue
        kd = cKDTree(pts[ps, :2])
        mine = ps[mine_line[who[ps]]]
        if not len(mine):
            continue
        # (Every point of the outline within ACROSS[1], not only the nearest few: on a wide street
        # the line's own points along it are nearer than the edge across.)
        near = kd.query_ball_point(pts[mine, :2], ACROSS[1])
        inside = rims[a].buffer(ON_RIM)
        shapely.prepare(inside)
        for row, p_ in enumerate(mine):
            j = np.asarray(near[row], int)
            j = j[who[ps[j]] != who[p_]]
            if not len(j):
                continue
            dd = np.hypot(*(pts[ps[j], :2] - pts[p_, :2]).T)
            o = np.argsort(dd, kind="stable")
            j, dd = j[o], dd[o]
            # Outline: the other lines' nearest points, the way inside the area and over no wall.
            first = np.unique(who[ps[j]], return_index=True)[1]
            u = ps[j[np.sort(first)]]
            du = dd[np.sort(first)]
            seg_u = shapely.linestrings(np.stack([np.repeat(pts[p_:p_ + 1, :2], len(u), 0), pts[u, :2]], 1))
            fine = shapely.covered_by(seg_u, inside) & ~_blocked(np.repeat(pts[p_:p_ + 1, :2], len(u), 0), pts[u, :2], walls)
            if fine.any():
                steep_ = np.abs(pts[u[fine], 2] - pts[p_, 2]) > STEEP * du[fine] + SLACK
                if steep_.sum() >= 0.5 * fine.sum():
                    for o_ in u[fine][steep_]:
                        outl[p_][lines[who[o_]]["id"]] += 1
            k = dd >= ACROSS[0]
            if not k.any():
                continue
            q = ps[j[k]]
            v = pts[q, :2] - pts[p_, :2]
            cos = np.abs((v * ds[p_]).sum(1)) / np.maximum(np.hypot(*v.T), 1e-9)
            q = q[cos <= SQUARE]
            if not len(q):
                continue
            seg = shapely.linestrings(np.stack([np.repeat(pts[p_:p_ + 1, :2], len(q), 0), pts[q, :2]], 1))
            ok = shapely.covered_by(seg, inside) & ~_blocked(np.repeat(pts[p_:p_ + 1, :2], len(q), 0), pts[q, :2], walls)
            if not ok.any():
                continue
            o = q[ok][0]  # (the nearest that is across the carriageway)
            width = float(np.hypot(*(pts[o, :2] - pts[p_, :2])))
            if abs(pts[o, 2] - pts[p_, 2]) > LEAN[0] * width + LEAN[1]:
                bad[p_][lines[who[o]]["id"]] += 1
    for p_, partners in bad.items():
        lid = lines[who[p_]]["id"]
        if lid in out:
            out[lid][0][rank[p_]] = PAIRED
            out[lid][1].update(partners)
    for p_, partners in outl.items():
        lid = lines[who[p_]]["id"]
        if lid in out and p_ not in bad:
            out[lid][0][rank[p_]] = OUTLINE
            out[lid][3].update(partners)
    # V6: what is still in, on each area's outline.
    for a, ps in on_area.items():
        for lid in {lines[who[p_]]["id"] for p_ in ps}:
            if lid not in out:
                continue
            k = np.array(sorted(rank[p_] for p_ in ps if lines[who[p_]]["id"] == lid))
            k = k[out[lid][0][k] == IN]
            name = areas[a].get("id") or "@{:.1f},{:.1f}".format(*areas[a]["rings"][0][0][:2])
            out[lid][2].extend((int(x), int(y), name) for x, y in _spans(k, smp[lid]["run"]))
    return out


def _spans(k, run):
    """Consecutive point indices on one run, as (first, last) pairs."""
    if not len(k):
        return []
    cut = np.flatnonzero((np.diff(k) != 1) | (run[k[1:]] != run[k[:-1]]))
    starts, ends = np.r_[k[0], k[cut + 1]], np.r_[k[cut], k[-1]]
    return list(zip(starts.tolist(), ends.tolist()))


def stretches(smp, code):
    """[[s0, s1, code]] of a line from its points' codes, its steep stretches and those with
    no height: each point stands for half the way to its neighbours on its run."""
    out = [[a, b, NOHEIGHT] for a, b in smp["nohead"]] + [[a, b, STEEPED] for a, b in smp["steep"]]
    at, run = smp["at"], smp["run"]
    for r, (s0, s1) in enumerate(smp["runs"]):
        k = np.flatnonzero(run == r)
        a = at[k]
        edges = np.r_[s0, (a[1:] + a[:-1]) / 2, s1]
        c = code[k]
        cut = np.flatnonzero(np.r_[True, c[1:] != c[:-1], True])
        for x, y in zip(cut[:-1], cut[1:]):
            out.append([round(float(edges[x]), 3), round(float(edges[y]), 3), int(c[x])])
    return sorted(out, key=lambda v: (v[0], v[1], v[2]))


def entry(l, smp, code, ids, two, on):
    """A line's record in the product."""
    st = stretches(smp, code)
    by = {}
    for c in {v[2] for v in st if v[2] > COVERED}:
        by[str(c)] = _top(ids.get(c, collections.Counter()))
    return {"sort": l["sort"], "L": round(smp["L"], 3), "st": st, "ids": by,
            "two": [[round(float(smp["at"][a]), 3), round(float(smp["at"][b]), 3), names] for (r, a, b), names in two],
            "on": [[round(float(smp["at"][x]), 3), round(float(smp["at"][y]), 3), a] for x, y, a in on]}


# --- the passes over pieces: the same for a window (one piece) and for the store (many) ---

def _job0(job):
    name, data, owners, rail_owners = job
    one = statics(data, set(owners), set(rail_owners))
    for rec in one["lines"].values():
        rec["ids"] = {k: dict(v) for k, v in rec["ids"].items()}
    return name, one


def _jobb(job):
    name, data, owners, suspect, voters, mine = job
    return name, block_votes(data, set(owners), suspect, voters, mine)


def _job1(job):
    name, data, owners, live, mine, rail_owners, rail_live = job
    one = votes(data, set(owners), live, mine, set(rail_owners), rail_live)
    for rec in one["lines"].values():
        rec["ids"] = {k: dict(v) for k, v in rec["ids"].items()}
    return name, one


def _job3(job):
    name, data, owners, codes = job
    return name, third(data, set(owners), codes)


def settle(names, context, owners, rail_owners, run, log=print):
    """The verdict over pieces: `names` the pieces, `context(n)` the records reaching piece n
    (all a rule of one pass reaches from its lines and axes), `owners[n]` and `rail_owners[n]`
    the ids it judges, `run(fn, jobs)` a map (built in, or a pool's). Every pass is over every
    piece, but a piece is judged again only where its context changed. {"lines": {id: (code,
    ids, two, on)}, "rails": {id: vertices not in}, "passes": n, "blocks": [...]}."""
    ctx_ids = {}
    smp = {}

    def ctx(n):
        d = context(n)
        if n not in ctx_ids:
            ctx_ids[n] = ({l["id"] for l in d["lines"] if judged(l)}, {r["id"] for r in d["rails"]})
            for l in d["lines"]:
                if judged(l) and l["id"] in owners_all and l["id"] not in smp:
                    smp[l["id"]] = sample(l["pts"])
        return d
    owners_all = {lid for n in names for lid in owners[n]}
    stat, rail0 = {}, {}
    for n, one in run(_job0, ((n, ctx(n), owners[n], rail_owners[n]) for n in names)):
        for lid, rec in one["lines"].items():
            rec["ids"] = collections.defaultdict(collections.Counter, {c: collections.Counter(v) for c, v in rec["ids"].items()})
            stat[lid] = rec
        rail0.update(one["rails"])
    group, across = groups(stat)
    suspect = collections.defaultdict(list)
    for (lid, r), g in sorted(group.items()):
        if g in across:
            suspect[lid].append(r)
    voters = {}
    for lid, rec in stat.items():
        v = rec["code"] == IN
        for r in suspect.get(lid, []):
            v = v & (smp[lid]["run"] != r)
        voters[lid] = v
    tallies = {}
    jobs = ((n, ctx(n), owners[n], {k: suspect[k] for k in owners[n] if k in suspect}, {k: voters[k] for k in ctx_ids[n][0]},
             {k: stat[k]["code"] == IN for k in owners[n] if k in suspect})
            for n in names if any(k in suspect for k in owners[n]))
    for n, got in run(_jobb, jobs):
        tallies.update(got)
    blk = blocks(group, across, tallies)
    code0 = {lid: with_blocks(rec, blk.get(lid, {}), smp[lid]) for lid, rec in stat.items()}
    log(f"  pass 0 done: {len(across)} suspect groups ({sum(map(len, suspect.values()))} runs), {sum(len(v) for v in blk.values())} runs of {len(blk)} lines in blocks")
    live = {lid: c == IN for lid, c in code0.items()}
    mine = dict(live)
    rail_live = {rid: c == IN for rid, c in rail0.items()}
    vote, rails_v, threes, codes = {}, {}, {}, {}
    todo1, todo3 = set(names), set(names)
    passes = 0
    while True:
        passes += 1
        if passes > MOST_PASSES:
            raise RuntimeError(f"the verdict did not settle in {MOST_PASSES} passes")
        jobs = ((n, ctx(n), owners[n], {k: live[k] for k in ctx_ids[n][0]}, {k: mine[k] for k in owners[n]}, rail_owners[n], {k: rail_live[k] for k in ctx_ids[n][1] if k in rail_live})
                for n in names if n in todo1)
        for n, one in run(_job1, jobs):
            for lid, rec in one["lines"].items():
                rec["ids"] = {c: collections.Counter(v) for c, v in rec["ids"].items()}
                vote[lid] = rec
            rails_v.update(one["rails"])
        second(vote)
        new_codes = {lid: released(combined(code0[lid], vote[lid]["flags"]), stat[lid]["base"], vote[lid]) for lid in stat}
        moved = {lid for lid in new_codes if lid not in codes or not np.array_equal(new_codes[lid], codes[lid])}
        codes = new_codes
        todo3 = {n for n in names if (ctx_ids[n][0] & moved) or n in todo3}
        jobs = ((n, ctx(n), owners[n], {l["id"]: codes[l["id"]] for l in ctx(n)["lines"] if judged(l) and l["sort"] in CARRIAGEWAY and l["id"] in codes})
                for n in names if n in todo3)
        for n, three in run(_job3, jobs):
            threes.update(three)
        todo3 = set()
        new_live = {lid: threes.get(lid, (codes[lid],))[0] == IN for lid in stat}
        new_rail = {rid: rails_v[rid][0] == IN if rid in rails_v else rail_live[rid] for rid in rail0}
        if passes >= FREEZE:
            new_live = {lid: v & live[lid] for lid, v in new_live.items()}
            new_rail = {rid: v & rail_live[rid] for rid, v in new_rail.items()}
        changed = {lid for lid in new_live if not np.array_equal(new_live[lid], live[lid])}
        changed_r = {rid for rid in new_rail if not np.array_equal(new_rail[rid], rail_live[rid])}
        log(f"  pass {passes}: {len(changed)} lines and {len(changed_r)} axes changed what votes")
        if not changed and not changed_r:
            break
        live.update({k: new_live[k] for k in changed})
        rail_live.update({k: new_rail[k] for k in changed_r})
        todo1 = {n for n in names if (ctx_ids[n][0] & changed) or (ctx_ids[n][1] & changed_r)}
    out = {"lines": {}, "rails": {rid: v[1] for rid, v in rails_v.items()}, "passes": passes, "blocks": blk}
    for lid, rec in stat.items():
        code, partners, on, steeps = threes.get(lid, (codes[lid], collections.Counter(), [], collections.Counter()))
        ids_ = collections.defaultdict(collections.Counter, {c: collections.Counter(v) for c, v in rec["ids"].items()})
        for c, v in vote[lid]["ids"].items():
            ids_[c].update(v)
        ids_[PAIRED] = collections.Counter(partners)
        ids_[OUTLINE] = collections.Counter(steeps)
        out["lines"][lid] = (code, ids_, vote[lid]["two"] + vote[lid]["mutual"], on)
    return out


def judge(data):
    """The verdict of a window's records, every pass over it as one piece (for a site, a test
    or a check of the store's): {"lines": {id: entry}, "rails": {id: [vertex]}, "passes": n}."""
    lines = [l for l in data["lines"] if judged(l)]
    got = settle(["all"], lambda n: data, {"all": [l["id"] for l in lines]}, {"all": [r["id"] for r in data["rails"]]},
                 lambda fn, jobs: map(fn, jobs), log=lambda *a: None)
    out = {"lines": {}, "rails": got["rails"], "passes": got["passes"]}
    for l in lines:
        code, ids_, two, on = got["lines"][l["id"]]
        out["lines"][l["id"]] = entry(l, sample(l["pts"]), code, ids_, two, on)
    return out


# --- the store pass, in pieces ---

def _chunk_of(xy):
    return f"{int(np.floor(xy[0] / CHUNK))}_{int(np.floor(xy[1] / CHUNK))}"


def _context(whole, box, trees):
    """The records reaching a box."""
    g = shapely.box(*box)
    pick = lambda name: [whole[name][k] for k in sorted(trees[name].query(g))] if trees[name] is not None else []
    return {"lines": pick("lines"), "areas": pick("areas"), "ways": pick("ways"), "rails": pick("rails")}


def _trees(whole):
    t = {}
    def geom(x):
        p = x["pts"][:, :2]
        return shapely.LineString(p) if len(p) > 1 else shapely.Point(p[0]) if len(p) else shapely.Point()
    for name in ("lines", "areas", "ways", "rails"):
        geoms = [shapely.Polygon(x["rings"][0]) if name == "areas" else geom(x) for x in whole[name]]
        t[name] = shapely.STRtree(geoms) if geoms else None
    return t


def build(whole, folder, jobs=24, log=print):
    """The verdict of a whole record (`whole`: lines, areas, ways, rails; `whole["pack"]`, the
    package of each line or axis, optional), in CHUNK pieces with MARGIN round each, written to
    `folder`: chunks/<i>_<j>.json.gz (the lines and axes whose first point is in it, and the
    axis vertices not in that lie in it). The blocks and the release are over the whole; the
    passes go on until nothing changes. Returns (by chunk, {passes, blocks})."""
    folder = Path(folder)
    (folder / "chunks").mkdir(parents=True, exist_ok=True)
    trees = _trees(whole)
    lines = [l for l in whole["lines"] if judged(l)]
    owners = collections.defaultdict(list)
    for l in lines:
        owners[_chunk_of(l["pts"][0, :2])].append(l)
    rails = collections.defaultdict(list)
    for r in whole["rails"]:
        if len(r["pts"]) > 1:
            rails[_chunk_of(r["pts"][0, :2])].append(r)
    names = sorted(set(owners) | set(rails))

    def box_of(name):
        xs = [x["pts"][:, :2] for x in owners.get(name, []) + rails.get(name, [])]
        lo, hi = np.min([p.min(0) for p in xs], 0), np.max([p.max(0) for p in xs], 0)
        return [lo[0] - MARGIN, lo[1] - MARGIN, hi[0] + MARGIN, hi[1] + MARGIN]
    boxes = {n: box_of(n) for n in names}
    log(f"verdict: {len(lines)} lines, {len(whole['rails'])} axes, {len(names)} pieces")
    with ProcessPoolExecutor(jobs) as ex:
        got = settle(names, lambda n: _context(whole, boxes[n], trees), {n: [l["id"] for l in owners.get(n, [])] for n in names},
                     {n: [r["id"] for r in rails.get(n, [])] for n in names}, lambda fn, work: ex.map(fn, work, chunksize=1), log)
    pack = whole.get("pack", {})
    by_chunk = collections.defaultdict(lambda: {"lines": {}, "rails": {}, "points": []})
    for n in names:
        for l in owners.get(n, []):
            code, ids_, two, on = got["lines"][l["id"]]
            e = entry(l, sample(l["pts"]), code, ids_, two, on)
            if l["id"] in pack:
                e["pack"] = pack[l["id"]]
            by_chunk[n]["lines"][l["id"]] = e
        for r in rails.get(n, []):
            v = got["rails"].get(r["id"], [])
            by_chunk[n]["rails"][r["id"]] = {"mode": r["mode"], "n": len(r["pts"]), "pack": pack.get(r["id"]), "not in": len(v)}
            for k, x, y, z, c, ids in v:
                by_chunk[_chunk_of((x, y))]["points"].append([r["id"], r["mode"], k, round(x, 3), round(y, 3), z, c, ids])
    for n, d in by_chunk.items():
        d["points"].sort(key=lambda v: (v[0], v[2]))
        with gzip.GzipFile(folder / "chunks" / f"{n}.json.gz", "wb", mtime=0) as f:
            f.write(json.dumps(d, sort_keys=True).encode())
    info = {"passes": got["passes"], "blocks": {lid: {str(r): _top(c) for r, c in sorted(runs.items())} for lid, runs in sorted(got["blocks"].items())}}
    (folder / "settle.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    return by_chunk, info


def product_sha(folder):
    h = hashlib.sha256()
    for f in sorted((Path(folder) / "chunks").glob("*.json.gz")):
        h.update(f.name.encode()), h.update(f.read_bytes())
    return h.hexdigest()


def _sha_files(paths):
    h = hashlib.sha256()
    for p in sorted(paths, key=lambda p: Path(p).name):
        h.update(Path(p).name.encode())
        with open(p, "rb") as f:
            while part := f.read(1 << 22):
                h.update(part)
    return h.hexdigest()


def key_of(store_sha, map_sha):
    """The product's key: the store, the map, this code and its parameters."""
    code = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    parts = {"store": store_sha, "map": map_sha, "verdict.py": code, "params": PARAMS}
    return hashlib.sha256(json.dumps(parts, sort_keys=True, default=list).encode()).hexdigest()[:16], parts


def summarise(folder, parts, log=print):
    """meta.json: the key's parts, the product's sha, totals, and the city count by package."""
    folder = Path(folder)
    m, n, by_pack = collections.Counter(), collections.Counter(), collections.defaultdict(collections.Counter)
    for f in sorted((folder / "chunks").glob("*.json.gz")):
        d = json.loads(gzip.decompress(f.read_bytes()))
        for lid, e in d["lines"].items():
            for s0, s1, c in e["st"]:
                key = state_of(c) if c <= COVERED else f"aside: {REASON[c]}"
                m[key] += s1 - s0
                if c > COVERED:
                    by_pack[e.get("pack") or "?"][REASON[c]] += s1 - s0
            n["two levels"] += len(e["two"])
        for p in d["points"]:
            n[f"axis vertices {state_of(p[6])}" if p[6] <= COVERED else f"axis vertices aside: {REASON[p[6]]}"] += 1
    settled = json.loads((folder / "settle.json").read_text(encoding="utf-8")) if (folder / "settle.json").exists() else {}
    meta = {"key parts": parts, "product sha": product_sha(folder), "passes": settled.get("passes"), "metres": {k: round(v, 1) for k, v in sorted(m.items())}, "counts": dict(sorted(n.items())),
            "aside by package": {k: {r: round(v, 1) for r, v in sorted(c.items())} for k, c in sorted(by_pack.items())}}
    (folder / "meta.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
    log(json.dumps({k: meta[k] for k in ("product sha", "passes", "metres", "counts")}, ensure_ascii=False))
    return meta


# --- whole records: the census store, and a site's ---

def store_whole():
    """The census store as one record in the census's frame (`spikes.records`, as `read_box`
    reads it: same frame, rounding and cleaning), with the map's ways."""
    from .spikes import records as R
    frame = S.Frame(R.BBOX)
    lines, areas, rails, pack = {}, {}, {}, {}
    for name, d in R._packs().items():
        if "_DI." in name:
            for r in d["items"]:
                if r["id"] not in rails:
                    rails[r["id"]] = dict(r, pts=np.round(frame.from_jtsk(r["pts"]), 4))
                    pack[r["id"]] = name.split(".")[0]
            continue
        for table, i, level, sort, wkb in d["items"]:
            kind = S.LINES.get(table) or S.AREAS.get(table)
            if table in S.LINES and not (kind == "transport edge" or (kind == "wall" and level == 0)):
                continue
            if table in S.AREAS and not ((level == 0 and kind in ("road", "tram", "building")) or level != 0):
                continue
            g = shapely.from_wkb(wkb)
            for n, q in enumerate(shapely.get_parts(g)):
                c = shapely.get_coordinates(q, include_z=True)
                if table in S.LINES and q.geom_type == "LineString":
                    if f"{i}/{n}" in lines:
                        continue
                    c = frame.from_jtsk(c)
                    c[~(c[:, 2] > S.LOWEST), 2] = np.nan
                    lines[f"{i}/{n}"] = {"id": f"{i}/{n}", "kind": kind, "sort": sort, "level": level, "pts": np.round(c, 4)}
                    pack[f"{i}/{n}"] = name.split(".")[0]
                elif table in S.AREAS and q.geom_type == "Polygon" and f"{i}/{n}" not in areas:
                    rings = [np.round(frame.from_jtsk(shapely.get_coordinates(r)), 4) for r in (q.exterior, *q.interiors)]
                    areas[f"{i}/{n}"] = {"id": f"{i}/{n}", "kind": kind, "level": level, "rings": rings}
    d = {"rails": list(rails.values()), "lines": list(lines.values()), "areas": list(areas.values()), "ways": [], "rooms": [], "manifest": {}}
    d["areas"], _ = S.mended(d["areas"])
    d["rails"], _ = S.pointed(d["rails"])
    d["rails"], _ = S.once(d["rails"])
    lon0, lat0, lon1, lat1 = R.BBOX
    ways = S.osm_ways(S.CACHE / "osm" / "praha.osm.pbf", (lon0, lat0, lon1, lat1))
    keep = ("bridge", "layer", "tunnel", "covered", "indoor", "location", "area")
    for w in ways:
        if any(k in w["tags"] for k in ("highway", "railway")) and any(k in w["tags"] for k in keep) and len(w["pts"]) > 1:
            w["pts"] = np.round(np.column_stack(frame.wgs.transform(*w["pts"].T)), 4)
            d["ways"].append(w)
    d["pack"] = pack
    return d


def store_key():
    from .spikes import records as R
    return key_of(_sha_files(sorted(R.STORE.glob("*.pkl"))), S.digest(S.CACHE / "osm" / "praha.osm.pbf"))


def ensure_store(jobs=24, log=print):
    """The census store's product folder, computed if it isn't there."""
    key, parts = store_key()
    folder = VERDICT / f"store-{key}"
    if not (folder / "meta.json").exists():
        whole = store_whole()
        build(whole, folder, jobs, log)
        summarise(folder, parts, log)
    return folder


def ensure_site(site, jobs=16, log=print):
    """A site record's product folder (.cache/terrain3/<site>.json.gz, as `sources.load` reads
    it), computed if it isn't there."""
    path = S.OUT / f"{site}.json.gz"
    key, parts = key_of(S.digest(path), S.digest(path))
    folder = VERDICT / f"{site}-{key}"
    if not (folder / "meta.json").exists():
        whole = S.load(path)
        build(whole, folder, jobs, log)
        summarise(folder, parts, log)
    return folder


# --- a window's share ---

@lru_cache(64)
def _read_chunk(folder, name):
    f = Path(folder) / "chunks" / f"{name}.json.gz"
    return json.loads(gzip.decompress(f.read_bytes())) if f.exists() else {"lines": {}, "rails": {}, "points": []}


def attach(data, folder, box):
    """`data` with data["verdict"]: of its level-0 transport edges, their records from the
    product in `folder`, and the axis vertices not in that lie in `box` (the window read).
    Lines the product lacks are listed under "missing" (never silently judged in)."""
    folder = str(folder)
    meta = json.loads((Path(folder) / "meta.json").read_text(encoding="utf-8"))
    lines, missing = {}, []
    for l in data["lines"]:
        if not judged(l):
            continue
        e = _read_chunk(folder, _chunk_of(l["pts"][0, :2]))["lines"].get(l["id"])
        if e is None:
            missing.append(l["id"])
        else:
            lines[l["id"]] = e
    points = []
    lo, hi = np.array(box[:2], float), np.array(box[2:], float)
    if True:
        seen = set()
        for i in range(int(np.floor(lo[0] / CHUNK)), int(np.floor(hi[0] / CHUNK)) + 1):
            for j in range(int(np.floor(lo[1] / CHUNK)), int(np.floor(hi[1] / CHUNK)) + 1):
                for p in _read_chunk(folder, f"{i}_{j}")["points"]:
                    if lo[0] <= p[3] <= hi[0] and lo[1] <= p[4] <= hi[1] and (p[0], p[2]) not in seen:
                        seen.add((p[0], p[2]))
                        points.append(p)
    data["verdict"] = {"product": meta["product sha"], "folder": Path(folder).name, "lines": lines, "points": sorted(points, key=lambda v: (v[0], v[2])), "missing": sorted(missing)}
    return data


def cut(verdict, data, box):
    """`verdict` for the records `data` as `build.restrict` leaves them for `box`: the lines
    kept (whole, with their stretches), the axis vertices in the box."""
    keep = {l["id"] for l in data["lines"]}
    lo, hi = box[:2], box[2:]
    return {**verdict, "lines": {k: v for k, v in verdict["lines"].items() if k in keep},
            "points": [p for p in verdict["points"] if lo[0] <= p[3] <= hi[0] and lo[1] <= p[4] <= hi[1]],
            "missing": [k for k in verdict.get("missing", []) if k in keep]}


# --- what a report tells of it ---

def stretch_geometry(pts, s0, s1):
    line = shapely.LineString(pts[:, :2])
    if s1 - s0 < 1e-6:
        return line.interpolate(s0)
    return shapely.ops.substring(line, s0, s1)


def told(data, output):
    """What a unit's report says of the verdict inside its boxes: "survey set aside" [{line,
    kind, sort, m inside, reason, ids}], "survey verdict m" {in, covered, aside: {reason: m},
    axis vertices: {...}, missing}, and "two levels, no wall surveyed between" [{lines, m}]."""
    v = data.get("verdict")
    if v is None:
        return {}
    box = shapely.union_all([shapely.box(*b) for b in output])
    shapely.prepare(box)
    geo = {l["id"]: l for l in data["lines"]}
    aside, m, two = collections.defaultdict(float), collections.Counter(), []
    for lid, e in sorted(v["lines"].items()):
        l = geo.get(lid)
        if l is None or not shapely.LineString(l["pts"][:, :2]).intersects(box):
            continue
        for s0, s1, c in e["st"]:
            g = stretch_geometry(l["pts"], s0, s1)
            inside = g.intersection(box).length if g.geom_type != "Point" else 0.0
            if c > COVERED:
                if inside > 0 or (g.geom_type == "Point" and box.contains(g)):
                    aside[(lid, c)] += inside
            else:
                m[state_of(c)] += inside
        for s0, s1, names in e["two"]:
            g = stretch_geometry(l["pts"], s0, s1)
            inside = g.intersection(box).length if g.geom_type != "Point" else 0.0
            if inside > 0:
                two.append({"line": lid, "lines": names, "m": round(inside, 1)})
    listed = []
    by = collections.Counter()
    for (lid, c), metres in sorted(aside.items()):
        e = v["lines"][lid]
        listed.append({"line": lid, "kind": "transport edge", "sort": e["sort"], "m inside": round(metres, 1), "reason": REASON[c], "ids": e["ids"].get(str(c), [])})
        by[REASON[c]] += metres
    axes = collections.defaultdict(lambda: collections.Counter())
    for rid, mode, k, x, y, z, c, ids in v["points"]:
        if box.contains(shapely.Point(x, y)):
            if c > COVERED:
                listed.append({"line": rid, "kind": mode, "sort": None, "vertex": k, "m inside": 0.0, "reason": REASON[c], "ids": ids})
            axes[mode][state_of(c) if c <= COVERED else f"aside: {REASON[c]}"] += 1
    return {"survey set aside": listed,
            "survey verdict m": {"in": round(m["in"], 1), "covered": round(m["covered"], 1), "aside": {k: round(x, 1) for k, x in sorted(by.items())},
                                 "axis vertices not in": {k: dict(x) for k, x in sorted(axes.items())}, "missing": len(v.get("missing", [])), "product": v["product"][:16]},
            TWO: two}


def totals(reps):
    """Sums of "survey verdict m" over reports."""
    m, aside, n, two, axes = collections.Counter(), collections.Counter(), collections.Counter(), 0, collections.Counter()
    for rep in reps:
        t = rep.get("survey verdict m")
        if not t:
            continue
        m["in"] += t["in"]
        m["covered"] += t["covered"]
        aside.update(t["aside"])
        n["missing"] += t.get("missing", 0)
        for mode, c in t.get("axis vertices not in", {}).items():
            for k, x in c.items():
                axes[f"{mode} {k}"] += x
        two += len(rep.get(TWO, []))
        n["set aside entries"] += len(rep.get("survey set aside", []))
    if not m and not aside:
        return {}
    return {"survey verdict m": {"in": round(m["in"], 1), "covered": round(m["covered"], 1), "aside": {k: round(x, 1) for k, x in sorted(aside.items())},
                                 "axis vertices not in": dict(sorted(axes.items())), "missing": n["missing"], "set aside entries": n["set aside entries"], "two levels": two}}


# --- the imagery list ---

def listing(folder, out, sample_n=40, seed=20261224, frame_bbox=None):
    """aside.csv: every set-aside stretch of the product (id, kind, sort, level, length,
    reason, ids, centre, lat/lon and links), with a seeded sample of `sample_n` per reason
    marked for the imagery check."""
    from .spikes import records as R
    frame = S.Frame(frame_bbox or R.BBOX)
    rows = []
    for f in sorted((Path(folder) / "chunks").glob("*.json.gz")):
        d = json.loads(gzip.decompress(f.read_bytes()))
        for lid, e in d["lines"].items():
            for s0, s1, c in e["st"]:
                if c > COVERED:
                    rows.append({"id": lid, "kind": "transport edge", "sort": e["sort"], "level": 0, "length": round(s1 - s0, 1), "reason": REASON[c],
                                 "ids": " ".join(e["ids"].get(str(c), [])), "s0": s0, "s1": s1, "chunk": f.stem, "pack": e.get("pack")})
        for rid, mode, k, x, y, z, c, ids in d["points"]:
            if c > COVERED:
                rows.append({"id": rid, "kind": mode, "sort": "", "level": "", "length": 0.0, "reason": REASON[c], "ids": " ".join(ids), "x": x, "y": y, "vertex": k})
    # Centres: from the store's lines (the product keeps stations, not places).
    need = {r["id"] for r in rows if "x" not in r}
    geo = {}
    if need:
        whole_lines = _store_lines(need)
        geo.update(whole_lines)
    for r in rows:
        if "x" not in r:
            p = geo.get(r["id"])
            if p is None:
                r["x"] = r["y"] = None
                continue
            g = stretch_geometry(p, r["s0"], r["s1"])
            c = g.interpolate(0.5, normalized=True) if g.geom_type != "Point" else g
            r["x"], r["y"] = round(c.x, 1), round(c.y, 1)
    rng = random.Random(seed)
    by = collections.defaultdict(list)
    for k, r in enumerate(rows):
        by[r["reason"]].append(k)
    chosen = set()
    for reason, ks in sorted(by.items()):
        chosen |= set(rng.sample(ks, min(sample_n, len(ks))))
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["sample", "id", "kind", "sort", "level", "length m", "reason", "ids", "x", "y", "lat", "lon", "at", "spot", "maps", "package"])
        for k, r in enumerate(rows):
            lat = lon = None
            if r["x"] is not None:
                lon, lat = frame.wgs.transform(r["x"], r["y"], direction="INVERSE")
            ll = f"{lat:.6f},{lon:.6f}" if lat is not None else ""
            w.writerow([int(k in chosen), r["id"], r["kind"], r["sort"], r["level"], r["length"], r["reason"], r["ids"], r["x"], r["y"],
                        f"{lat:.6f}" if lat else "", f"{lon:.6f}" if lon else "", f"?at={ll}" if ll else "", f"?spot={ll},0" if ll else "",
                        f"https://www.google.com/maps/@{ll},40m/data=!3m1!1e3" if ll else "", r.get("pack") or ""])
    return len(rows), len(chosen)


def _store_lines(ids):
    from .spikes import records as R
    frame = S.Frame(R.BBOX)
    out = {}
    for name, d in R._packs().items():
        if "_DI." in name:
            continue
        for table, i, level, sort, wkb in d["items"]:
            if table not in S.LINES or S.LINES[table] != "transport edge":
                continue
            g = shapely.from_wkb(wkb)
            for n, q in enumerate(shapely.get_parts(g)):
                lid = f"{i}/{n}"
                if lid in ids and lid not in out:
                    out[lid] = np.round(frame.from_jtsk(shapely.get_coordinates(q, include_z=True)), 4)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("what", choices=["store", "site", "list"])
    ap.add_argument("name", nargs="?")
    ap.add_argument("--jobs", type=int, default=24)
    ap.add_argument("--sample", type=int, default=40)
    ap.add_argument("--seed", type=int, default=20261224)
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.what == "store":
        print(ensure_store(a.jobs))
    elif a.what == "site":
        print(ensure_site(a.name or "station", a.jobs))
    else:
        folder = ensure_store(a.jobs)
        out = Path(a.out) if a.out else folder / "aside.csv"
        print(listing(folder, out, a.sample, a.seed), "->", out)


if __name__ == "__main__":
    main()
