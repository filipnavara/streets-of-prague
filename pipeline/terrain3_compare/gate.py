"""The verdict of one finished run against the run before it, whole:

    python -m terrain3_compare.gate BEFORE AFTER [--sets census,regions,squares] [--accept NAMES.json] [--json OUT]
    python -m terrain3_compare.gate W0 F1 --rule grid --second F2 --sets census,regions [--accept ...] [--json OUT]

BEFORE, AFTER and F2 are runs: a folder as the landing gate's run.sh leaves it, with what
terrain3_compare/measures.py measured beside it in measures/census and measures/regions, or a .json that
says where each part is (`Run`). A part that was not run never passes: what one run has and the other
lacks leaves the verdict open. --sets names the sets this run is judged on (the squares, say, judge only
a change on today's path); the others are left out, and the verdict says which it was.

Rule "same" (a change seen alone: both runs on one grid phase, so there is no noise to excuse):
- strata: no stratum of the census, no region and no square's site has more clusters of faults on
  track, streets or footpaths; no tile is refused or crashes that was not;
- clusters, one by one: every new cluster over OVER m is fixed or accepted by name; smaller ones are listed;
- labels (what the build tells of a route: `fallback`, `blind`, solid under a deck) the same, under a heading of
  their own: they have no size, and are matched within their tile;
- land: no tile has more open land over 1 m off LiDAR; each patch it gains is fixed or accepted by name;
- routes: no tile gains metres of `fallback` or of `not drawn`; `blind` is told;
- photo mesh: no class is worse, and open streets still meet the bar;
- folds: no tile gains pairs of levels in one patch.
And told: where the top floors moved, near tile edges and further in.

A tile that two sets have (the census and the regions share some) is judged in both, for the strata and the
regions are each their own; what is new in it is named once, in the first, and the totals count it once.

Both runs tell places in the map's metres, whatever they were solved in; two frames are refused.

Rule "grid" (run F1: the grid moves, F2 moves it again; its thresholds were set before any run):
- clusters: for each kind and set, new less gone is at most 2 sqrt(new + gone), and so for F2 against F1;
- land over 1 m off, by set, and the photo mesh's figures get worse by no more than F1 and F2 differ,
  and open streets meet the bar in both;
- no route is newly `fallback` or `not drawn` in both F1 and F2;
- a new cluster over OVER m in both is real: fixed or accepted by name. In one of them only it is
  noise, and listed. (Where F2 did not run a tile, nothing says it is noise: it needs its name.)

NAMES.json: {"accepted": [{"key": as printed, "why": ..., "by": ...}]}. It is for clusters, labels and patches of
land only; nothing else can be accepted. Exits 0 if all passes, 1 if anything fails, 2 if the verdict is open.
"""
import argparse
import collections
import json
import re
import types
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import shapely
from scipy.ndimage import label
from scipy.optimize import linear_sum_assignment
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

from . import area
from .measures import HOLE, LAND, NONE, UNDER, lattice

KINDS = ("track", "street", "footpath")
OVER = 0.5      # m: a new cluster over this is fixed or accepted by name
NEAR = area.NEAR  # m: faults of one route this near each other are one fault's
SLIP = 0.05     # m: a fault that crosses OVER by less than this has not grown
BAD = 1.0       # m: land this far off LiDAR
OFF = 9         # (in `patches`: land that was over BAD off before)
PATCH = 4       # m2: a patch of land that is new, or over BAD worse, needs a name from here on, whatever the tile's sum says
JUDGED, TOLD = ("fallback", "not drawn"), ("blind", "unsurveyed", "solid under a deck")
FIGURES = (("p95 |d|", 3), ("over 0.5 m", 4))  # of the photo mesh's classes, with their decimals
MOVED, EDGE = 0.05, 60.0  # m: a floor that moved; how near a tile's edge
PLACED = ("under deck",)  # the one label that is told of a place, not of a route
TOLD_TO = 0.1   # m: what a stretch may differ by where nothing changed (a report has its places to 0.01 m, its metres to this)
ACROSS = 1.0    # m: two solves' axes of one route may lie this far apart, side by side, and are one stretch
NUMBERS = re.compile(r"[-+]?\d+(?:\.\d+)?")


# ---------------------------------------------------------------- a run
class Run:
    """Where a run's parts are. From a folder (run.sh's layout), or from a .json:
    {"name", "sets": {set: {"reports": folder, "measures": folder, "units": [only these]}}, "photo": folder,
    "floors": folder}, its paths absolute or from the .json's folder. A block judged apart from the regions
    (as the one that lies across them) is a set of its own, in both runs."""

    def __init__(self, path, only=None):
        path = Path(path)
        if path.is_dir():
            sets = {"census": ("census/gate-300/reports", "measures/census"), "regions": ("regions/gate-regions/reports", "measures/regions"), "squares": ("squares/reports", None)}
            d = {"name": path.name, "sets": {k: {"reports": r, **({"measures": m} if m else {})} for k, (r, m) in sets.items() if (path / r).is_dir()}, "photo": "photo", "floors": "photo/floors"}
            at = path
        else:
            d, at = json.loads(path.read_text(encoding="utf-8")), path.parent
        self.name = d.get("name", path.stem)
        if only:
            if only - set(d["sets"]):
                raise SystemExit(f"{path}: has no {', '.join(sorted(only - set(d['sets'])))}")
            d["sets"] = {k: v for k, v in d["sets"].items() if k in only}
        self.where = lambda p: None if p is None or not (at / p).is_dir() else at / p
        self.sets, self.photo, self.floors = d["sets"], self.where(d.get("photo")), self.where(d.get("floors"))
        self._reports, self._measures = {}, {}
        if not self.sets:
            raise SystemExit(f"{path}: no reports in it")

    def _read(self, name, part):
        s = self.sets.get(name, {})
        folder = self.where(s.get(part))
        only = set(s["units"]) if "units" in s else None
        return {} if folder is None else {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in sorted(folder.glob("*.json")) if only is None or f.stem in only}

    def reports(self, name):
        if name not in self._reports:
            self._reports[name] = self._read(name, "reports")
        return self._reports[name]

    def measures(self, name):
        if name not in self._measures:
            self._measures[name] = self._read(name, "measures")
        return self._measures[name]

    def lattice(self, name, unit):
        with np.load(self.where(self.sets[name]["measures"]) / f"{unit}.npz") as z:
            return z["what"], z["off"]

    def strata(self, name):
        """{stratum: [unit]}"""
        out = collections.defaultdict(list)
        for u, r in self.reports(name).items():
            out[r.get("stratum") or name].append(u)
        return out


ran = lambda rep: rep.get("status") in ("clean", "faults")


# ---------------------------------------------------------------- faults
@dataclass
class Fault:
    """A cluster of a report. `points`: (x, y, size). `size`: m, the most of them; infinite where it
    has no measure (no floor at all, a route that fell back)."""
    unit: str
    kind: str
    route: str
    checks: tuple
    points: np.ndarray
    at: tuple
    ways: frozenset
    status: bool = False   # what the build tells of a route (fallback, blind, solid under a deck), not the checker
    note: str = ""
    stretches: tuple = ()  # what of the route a fallback is told of: [coordinates]
    size: float = field(init=False)

    def __post_init__(self):
        self.size = float(self.points[:, 2].max())

    def key(self, name):
        return f"{name}/{self.unit} {self.route} {'+'.join(self.checks)} @{self.at[0]:.1f},{self.at[1]:.1f}"


def size_of(check, value, detail):
    """How far off a fault is, in metres; infinite where its words give no such measure. (A
    clearance's number is the room there is: what counts is how much is missing.)"""
    n = [float(v) for v in NUMBERS.findall(detail)]
    if check == "clearance" and len(n) >= 2:
        return max(n[1] - n[0], 0.0)
    return abs(float(value)) if check in ("evidence", "support", "step") and value is not None else np.inf


ways_of = lambda route: frozenset(re.sub(r"@\d+$| \(not drawn\)$", "", w) for w in re.sub(r" \(not drawn\)$", "", route).split("+"))


def clusters(points, want):
    """The clusters a report counted of one route's points, which it tells to 0.01 m: two of
    them NEAR apart to within that may be on either side of the limit, so its own count settles it."""
    at = np.array([p.at[:2] for p in points if len(p.at) >= 2], float).reshape(-1, 2)
    bare = [[p] for p in points if len(p.at) < 2]
    placed = [p for p in points if len(p.at) >= 2]
    for near in (NEAR, NEAR + 0.015, NEAR - 0.015):
        k = cKDTree(at).query_pairs(near, output_type="ndarray") if len(at) else np.empty((0, 2), int)
        n, of = connected_components(coo_matrix((np.ones(len(k)), (k[:, 0], k[:, 1])), (len(at), len(at))), directed=False)
        if n + len(bare) == want:
            break
    return [[p for p, c in zip(placed, of) if c == q] for q in range(n)] + bare


def faults_of(unit, rep):
    """Every cluster a report counts on KINDS, with all its points."""
    if not ran(rep):
        return []
    want = {(f["route"], f["kind"]): len(f["clusters"]) for f in rep["features"] if f["status"] in ("clean", "faults")}
    out, by = [], collections.defaultdict(list)
    for route, kind, check, *at, value, detail, mesh in rep["problems"]:
        by[route, kind].append(types.SimpleNamespace(at=at, check=check, size=size_of(check, value, detail), detail=detail))
    for (route, kind), ps in by.items():
        for c in clusters(ps, want.get((route, kind), 0)):
            p = max(c, key=lambda q: q.size)
            xy = lambda q: (*q.at[:2], q.size) if len(q.at) >= 2 else (np.nan, np.nan, q.size)
            out.append(Fault(unit, kind, route, tuple(sorted({q.check for q in c})), np.array([xy(q) for q in c], float), tuple(xy(p)[:2]), frozenset({route.split("#")[0]}), note=p.detail))
    for f in rep["features"]:
        if f["status"] not in ("clean", "faults"):
            for c in f.get("clusters", []):
                at = (c["at"] or [np.nan, np.nan])[:2]
                out.append(Fault(unit, f["kind"], f["route"], tuple(sorted(c["checks"])), np.array([[*at, np.inf]], float), tuple(at), ways_of(f["route"]), True, c.get("detail", "")[:160],
                                 tuple(np.asarray(g, float)[:, :2] for g in f.get("stretches", ()))))
    counted = collections.Counter(f.kind for f in out)
    if any(counted[k] != rep["clusters"].get(k, 0) for k in area.KINDS):
        raise ValueError(f"{unit}: its report counts {rep['clusters']}, its faults make {dict(counted)}")
    return [f for f in out if f.kind in KINDS]


def apart(a, b):
    """How far two clusters of one route are from each other, or None if they are not one fault."""
    if a.status != b.status or not a.ways & b.ways:
        return None
    if a.status:
        # (Told once for a route and tile, at its middle, which lies elsewhere in a larger window: that the
        # next tile had it excuses nothing here. What is solid under a deck is told for each place.)
        if a.checks != b.checks:
            return None
        if a.checks != PLACED:
            return 0.0 if a.unit == b.unit else None
    elif a.route.split("#")[0] != b.route.split("#")[0]:
        return None
    if np.isnan(a.points).any() or np.isnan(b.points[:, 0]).any():
        return 0.0 if a.checks == b.checks else None
    d = float(cKDTree(a.points[:, :2]).query(b.points[:, :2])[0].min())
    return d if d <= NEAR else None


def matched(before, after):
    """([(old, new)], gone, new): clusters paired one to one, as many as can be and the nearest
    first, so new less gone is the change in their number."""
    groups = collections.defaultdict(lambda: ([], []))
    for side, fs in enumerate((before, after)):
        for f in fs:
            groups[(f.kind, f.checks, f.unit if f.checks != PLACED else None) if f.status else (f.kind, f.route.split("#")[0])][side].append(f)
    pairs, gone, new = [], [], []
    for a, b in groups.values():
        cost = np.full((len(a), len(b)), 1e6)
        for i, x in enumerate(a):
            for j, y in enumerate(b):
                d = apart(x, y)
                if d is not None:
                    # (Of those that touch, the one whose worst place is nearest.)
                    cost[i, j] = d + 1e-3 * min(np.nan_to_num(np.hypot(x.at[0] - y.at[0], x.at[1] - y.at[1])), 1e4)
        met = [(i, j) for i, j in zip(*linear_sum_assignment(cost)) if cost[i, j] < 1e6] if cost.size else []
        pairs += [(a[i], b[j]) for i, j in met]
        gone += [x for i, x in enumerate(a) if i not in {i for i, _ in met}]
        new += [y for j, y in enumerate(b) if j not in {j for _, j in met}]
    return pairs, gone, new


def longer(fault, before, after):
    """Whether a route fell back on more than it did in its tile: a stretch of the fault reaches a place over
    NEAR from all that fell back before, or lies on new ground and is part of more metres than there were
    where it runs into the old ones (within NEAR of each other: told in two, or as one, they are the same).
    One that only slipped along by up to NEAR is the one it was. `before`, `after`: the labels of the route."""
    whole = lambda fs: shapely.union_all([shapely.linestrings(g) for f in fs for g in f.stretches])
    was, now = whole(before), whole(after)
    around = shapely.get_parts(shapely.union_all([was, now]).buffer(NEAR / 2))
    for g in map(shapely.linestrings, fault.stretches):
        if g.difference(was.buffer(NEAR)).length > TOLD_TO:
            return True
        if g.difference(was.buffer(ACROSS, cap_style="flat")).length > TOLD_TO:
            here = shapely.union_all([p for p in around if p.intersects(g)])
            if now.intersection(here).length - was.intersection(here).length > TOLD_TO:
                return True
    return False


def fresh(fault, before, after=()):
    """The most any point of a cluster is off where the run before had nothing like it on that
    route within NEAR, or None: nothing there, or a fault that has grown past OVER, or by more than OVER.
    A fault without a measure (no floor at all) says nothing of how far off the floor there was: what
    has a measure is compared with what had one, and what has none with what had none. (`after`: this
    run's labels on the ways of those before, for a fallback told in several.)"""
    if fault.status:
        same = [b for b in before if apart(b, fault) is not None]
        if not same or not fault.stretches:
            return None if same else fault.size
        # (A route has one label in a tile, however many places in it fell back: each is asked for.)
        return fault.size if longer(fault, same, [fault] + [a for a in after if a is not fault and any(apart(b, a) is not None for b in same)]) else None
    old = [b.points for b in before if not b.status and b.route.split("#")[0] == fault.route.split("#")[0] and b.kind == fault.kind]
    old = np.vstack(old) if old else np.empty((0, 3))
    placed = old[~np.isnan(old[:, 0])]
    tree = cKDTree(placed[:, :2]) if len(placed) else None
    worst = None
    for x, y, s in fault.points:
        if s <= OVER:
            continue
        was = [placed[i, 2] for i in tree.query_ball_point((x, y), NEAR)] if tree is not None and not np.isnan(x) else old[np.isnan(old[:, 0]), 2].tolist() if np.isnan(x) else []
        blank, was = any(np.isinf(was)), max([w for w in was if np.isfinite(w)], default=0.0)
        grown = not blank if np.isinf(s) else s - was > OVER or was <= OVER and s - was > SLIP
        if grown and (worst is None or s > worst):
            worst = s
    return worst


def was_blank(fault, before):
    """Whether the run before had a fault without a measure within NEAR of this one, on its route."""
    old = [b.points[np.isinf(b.points[:, 2]) & ~np.isnan(b.points[:, 0]), :2] for b in before if not b.status and b.route.split("#")[0] == fault.route.split("#")[0] and b.kind == fault.kind]
    old, here = np.vstack(old) if old else np.empty((0, 2)), fault.points[~np.isnan(fault.points[:, 0]), :2]
    return bool(len(old) and len(here) and cKDTree(old).query(here)[0].min() <= NEAR)


def same_frame(before, after):
    """Refuses two runs whose places are not in one frame (one in the map's metres, one in the
    tiles'): each fault would look new, and each one gone."""
    middle = lambda fs: {u: np.mean(v, 0) for u, v in fs.items()}
    where = []
    for faults in (before, after):
        by = collections.defaultdict(list)
        for f in faults:
            by[f.unit] += [p[:2] for p in f.points if not f.status and not np.isnan(p[0])]
        where.append(middle({u: v for u, v in by.items() if v}))
    far = [u for u in where[0].keys() & where[1].keys() if np.hypot(*(where[0][u] - where[1][u])) > 1000]
    if far:
        raise SystemExit(f"{', '.join(sorted(far)[:5])}: the two runs tell places in different frames: write both in the map's metres")


def same_telling(before, after):
    """Refuses a run whose fallbacks are told of whole routes against one that tells the stretches."""
    how = {bool(f.stretches) for f in [*before, *after] if f.checks == ("fallback",)}
    if len(how) > 1:
        raise SystemExit("one run tells a fallback of the whole route and the other of the stretch that fell back: tell the older run again (solve and judge its tiles that have one)")


def compare_faults(before, after):
    """{pairs, gone, new, named: [(fault, "new" or "grown", how far off)], small: [new, not to be named]}
    (A measured fault where there was one without a measure is told as that: it may be the better of the two.)"""
    same_frame(before, after)
    same_telling(before, after)
    pairs, gone, new = matched(before, after)
    by, now = collections.defaultdict(list), collections.defaultdict(list)
    for fs, of in ((before, by), ([f for f in after if f.stretches], now)):
        for f in fs:
            for w in f.ways:
                of[w].append(f)
    named, small = [], []
    for f, what in [(f, "new") for f in new] + [(b, "grown") for _, b in pairs]:
        old = list({id(o): o for w in f.ways for o in by[w]}.values())
        too = list({id(o): o for b in old for w in b.ways for o in now[w]}.values()) if f.stretches else ()
        s = fresh(f, old, too)
        if s is not None and s > OVER:
            named.append((f, what + (", without a measure before" if np.isfinite(s) and was_blank(f, old) else ""), s))
        elif what == "new":
            small.append(f)
    return {"pairs": pairs, "gone": gone, "new": new, "named": sorted(named, key=lambda v: -v[2]), "small": small}


def chance(new, gone):
    """The most new less gone may be when the grid moves: what chance alone keeps to about 98
    times in 100, each change as likely to be one as the other."""
    return 2 * float(np.sqrt(new + gone))


# ---------------------------------------------------------------- the verdict
class Verdict:
    """Items, each "pass", "fail", "open" (something it needs was not run) or "told"."""

    def __init__(self, before, after, rule, accepted=(), sets=()):
        self.head = {"before": before, "after": after, "rule": rule, "sets": list(sets)}
        self.items = []
        self.accepted = {e["key"]: e for e in accepted}
        self.first = {}  # {what is new in a solve: the key it was named by first}
        for e in accepted:
            if not e.get("why") or not e.get("by"):
                raise SystemExit(f"accepted without a reason or a name: {e}")
        self.used = set()

    def add(self, name, state, line, **more):
        if state == "open" and any(i["item"] == name and i["told"] == line for i in self.items):
            return  # (land and folds both miss a run's measures: told once)
        self.items.append({"item": name, "state": state, "told": line, **more})

    def may(self, key):
        if key in self.accepted:
            self.used.add(key)
            return True
        return False

    def once(self, name, key, solves):
        """The key a new thing in set `name` is named by: its own, or, where a set before had the same two
        solves of the same tile (`solves`: their meshes), the one it has there."""
        return self.first.setdefault((solves, key.replace(f"{name}/", "", 1)), key) if all(solves) else key

    def end(self):
        left = sorted(set(self.accepted) - self.used)
        if left:
            self.add("accepted names", "told", f"{len(left)} match nothing in this run", names=left)
        states = [i["state"] for i in self.items]
        self.head["verdict"] = "fail" if "fail" in states else "open" if "open" in states else "pass"
        return self.head["verdict"]

    def text(self, most=40):
        out = [f"{self.head['before']} -> {self.head['after']}, rule \"{self.head['rule']}\", on {', '.join(self.head['sets'])}"]
        for i in self.items:
            out.append(f"[{i['state'].upper():4}] {i['item']}: {i['told']}")
            for k in ("names", "listed"):
                rows = i.get(k, [])
                out += [f"         {'- ' if k == 'names' else '  '}{r}" for r in rows[:most]] + ([f"         ... and {len(rows) - most} more (all are in the --json)"] if len(rows) > most else [])
        n = collections.Counter(i["state"] for i in self.items)
        return "\n".join([*out, f"VERDICT: {self.head['verdict'].upper()} ({n['pass']} pass, {n['fail']} fail, {n['open']} open, {n['told']} told)"])


def common(v, before, after, part):
    """[(set, units both have)] of the runs' reports or measures; what one lacks is told."""
    out = []
    for name in dict.fromkeys([*before.sets, *after.sets]):
        if part == "measures" and name == "squares":
            continue  # (solved as windows of their own: they judge by their clusters only)
        a, b = getattr(before, part)(name), getattr(after, part)(name)
        lack = sorted(set(a) ^ set(b))
        if not a and not b or lack and not (set(a) & set(b)):
            v.add(f"{part} of {name}", "open", f"not in {' nor '.join(r.name for r, x in ((before, a), (after, b)) if not x) or 'both'}")
            continue
        if lack:
            v.add(f"{part} of {name}", "open", f"{len(lack)} tiles are in one run only", listed=lack)
        out.append((name, sorted(set(a) & set(b))))
    return out


def judge_status(v, name, units, a, b):
    lost = [u for u in units if ran(a[u]) and not ran(b[u])]
    v.add(f"{name}: tiles solved", "fail" if lost else "pass", f"{sum(ran(a[u]) for u in units)} -> {sum(ran(b[u]) for u in units)} of {len(units)}", names=[f"{u}: {b[u]['status']} {b[u].get('why', '')[:120]}" for u in lost])


def judge_counts(v, name, run, units, a, b):
    """No stratum (or region) worse on track, street or footpath."""
    total = lambda reps, us: {k: sum(reps[u].get("clusters", {}).get(k, 0) for u in us if ran(reps[u])) for k in KINDS}
    worse, rows = [], []
    for s, us in sorted(run.strata(name).items()):
        us = [u for u in us if u in set(units)]
        if not us:
            continue
        x, y = total(a, us), total(b, us)
        rows.append(f"{s} ({len(us)} tiles): " + ", ".join(f"{k} {x[k]} -> {y[k]}" for k in KINDS))
        worse += [f"{s}: {k} {x[k]} -> {y[k]}" for k in KINDS if y[k] > x[k]]
    x, y = total(a, units), total(b, units)
    v.add(f"{name}: no stratum worse", "fail" if worse else "pass", " / ".join(f"{k} {x[k]} -> {y[k]}" for k in KINDS), names=worse, listed=rows, counts={"before": x, "after": y})


def told_fault(f, name, what=None, s=None):
    size = f.size if s is None else s
    return f"{f.key(name)}{f' [{what}]' if what else ''} {f.kind}, {'no measure' if np.isinf(size) else f'{size:.2f} m'}, {len(f.points)} points: {f.note}"


solves_of = lambda a, b: (a.get("mesh sha"), b.get("mesh sha"))


def named_once(v, name, found, a, b):
    """([(fault, what, how far off)] to name here, how many need a name, those of them named in a set before)
    of `found`, less what is accepted."""
    need, here, before = 0, [], collections.Counter()
    for f, w, s in found:
        key = f.key(name)
        first = v.once(name, key, solves_of(a[f.unit], b[f.unit]))
        if v.may(first) or v.may(key):
            continue
        need += 1
        if first == key:
            here.append((f, w, s))
        else:
            before[first.split("/")[0]] += 1
    return here, need, before


def judge_clusters(v, name, units, a, b):
    """New clusters of the checker's faults, and new labels of the build's, each under its own heading."""
    d = compare_faults([f for u in units for f in faults_of(u, a[u])], [f for u in units for f in faults_of(u, b[u])])
    for status, new, small, less, gone in ((False, f"new clusters over {OVER:g} m", "smaller new clusters", f"up to {OVER:g} m, or parted from a fault that was there", "gone clusters"),
                                           (True, "new labels", "labels told apart", "of a route that had the label in its tile, now told in more parts", "gone labels")):
        of = lambda w: [f for f in d[w] if f.status == status]
        named = [x for x in d["named"] if x[0].status == status]
        here, need, before = named_once(v, name, named, a, b)
        n = {k: [sum(f.kind == k for f in of(w)) for w in ("new", "gone")] for k in KINDS}
        v.add(f"{name}: {new}", "fail" if need else "pass",
              "; ".join(f"{k} {p} new, {g} gone" for k, (p, g) in n.items()) + f"; to be fixed or accepted by name: {need}" + "".join(f", {m} of them named under {s}" for s, m in before.items())
              + (f", accepted: {len(named) - need}" if len(named) > need else ""),
              names=[told_fault(f, name, w, s) for f, w, s in here], changes=n, need=need)
        if of("small"):
            v.add(f"{name}: {small}", "told", f"{len(of('small'))} ({less})", listed=[told_fault(f, name) for f in of("small")])
        if of("gone"):
            v.add(f"{name}: {gone}", "told", str(len(of("gone"))), listed=[told_fault(f, name) for f in of("gone")])


def tell_once(v, before, after):
    """The totals over all sets with each tile once: where two sets have the same two solves of a tile."""
    seen, once, twice, n, land, fell = set(), 0, 0, collections.Counter(), [0, 0], [0.0, 0.0]
    for name in after.sets:
        if name == "squares":
            continue
        a, b = before.reports(name), after.reports(name)
        ma, mb = before.measures(name), after.measures(name)
        for u in sorted(set(a) & set(b)):
            key = (u, *solves_of(a[u], b[u]))
            if all(key) and key in seen:
                twice += 1
                continue
            seen.add(key)
            once += 1
            for side, (rep, m) in enumerate(((a[u], ma.get(u)), (b[u], mb.get(u)))):
                if ran(rep):
                    n.update({(k, side): rep["clusters"].get(k, 0) for k in KINDS})
                    fell[side] += metres(rep)["fallback"][0]
                land[side] += ((m or {}).get("land") or {}).get(f"over {BAD:g} m", 0)
    if twice:
        named = [sum(len(i["names"]) for i in v.items if i["item"].endswith(s)) for s in (f": new clusters over {OVER:g} m", ": new labels")]
        v.add("all sets, each tile once", "told", f"{once} tiles ({twice} more are the same solves in another set); " + " / ".join(f"{k} {n[k, 0]} -> {n[k, 1]}" for k in KINDS)
              + f"; to be fixed or accepted by name: {named[0]} clusters, {named[1]} labels; open land over {BAD:g} m off LiDAR {land[0]} -> {land[1]} m2; fallback {fell[0]:.1f} -> {fell[1]:.1f} m")


# ---- land
def same_ruler(name, unit, *measured):
    if len({m["ruler"] for m in measured}) > 1:
        raise SystemExit(f"{name}/{unit}: measured with two rulers {[m['ruler'] for m in measured]}: measure both runs again")


def one_mesh(run, name, unit):
    """Refuses measures of another solve than the report's: what they say would be the run's before."""
    rep, m = run.reports(name).get(unit), run.measures(name)[unit]
    if rep is None:
        return
    if ran(rep) != (m["status"] == "ok") or rep.get("mesh sha") != m.get("mesh sha"):
        raise SystemExit(f"{run.name}, {name}/{unit}: the report ({rep['status']}, mesh {rep.get('mesh sha')}) and the measures ({m['status']}, mesh {m.get('mesh sha')}) are not of one solve: measure it again")


def patches(new, box, off, was):
    """[{m2, at, off, was}] of the places side by side, largest first."""
    n = int(round(np.sqrt(len(new))))
    ids, k = label(new.reshape(n, n), np.ones((3, 3)))
    ids, xy, out = ids.ravel(), lattice(box), []
    for q in range(1, k + 1):
        m = np.flatnonzero(ids == q)
        w = m[np.abs(off[m]).argmax()]
        before = collections.Counter({LAND: "land within a metre", UNDER: "land under a floor", NONE: "no land floor", HOLE: "no floor at all", OFF: "land over a metre off, but less"}.get(int(x), "not looked at") for x in was[m]).most_common(1)[0][0]
        out.append({"m2": len(m), "at": [round(float(c), 1) for c in xy[w]], "off": round(float(off[w]), 2), "was": before})
    return sorted(out, key=lambda p: -p["m2"])


def land_change(before, after, name, unit):
    a, b = before.measures(name)[unit], after.measures(name)[unit]
    same_ruler(name, unit, a, b)
    one_mesh(before, name, unit), one_mesh(after, name, unit)
    if a["status"] != "ok" or b["status"] != "ok":
        return None
    if np.abs(np.subtract(a["box"], b["box"])).max() > 1e-3:
        raise SystemExit(f"{name}/{unit}: measured in two boxes, {a['box']} and {b['box']}: write both runs in the map's metres")
    (wa, oa), (wb, ob) = before.lattice(name, unit), after.lattice(name, unit)
    bad = lambda w, o: (w == LAND) & (np.abs(np.nan_to_num(o)) > BAD)
    x, y = bad(wa, oa), bad(wb, ob)
    deeper = x & y & (np.abs(np.nan_to_num(ob)) - np.abs(np.nan_to_num(oa)) > BAD)
    hole = (wb == HOLE) & (wa != HOLE)
    return {"before": int(x.sum()), "after": int(y.sum()), "patches": patches(y & ~x | deeper, b["box"], np.nan_to_num(ob), np.where(x, OFF, wa)), "holes": patches(hole, b["box"], np.nan_to_num(ob), wa),
            "left": int((x & (wb != LAND)).sum()), "judged": [int((wa == LAND).sum()), int((wb == LAND).sum())]}


def judge_land(v, before, after):
    for name, units in common(v, before, after, "measures"):
        need, rows, quiet, tot, left, judged, gained, twice = [], [], [], [0, 0], 0, [0, 0], 0, 0
        for u in units:
            c = land_change(before, after, name, u)
            if c is None:
                continue
            tot = [tot[0] + c["before"], tot[1] + c["after"]]
            left += c["left"]
            judged = [judged[0] + c["judged"][0], judged[1] + c["judged"][1]]
            say = [(f"land {name}/{u} @{p['at'][0]:.1f},{p['at'][1]:.1f}", f": {p['m2']} m2, up to {p['off']:+.2f} m off LiDAR; before: {p['was']}") for p in c["patches"]]
            pair = solves_of(before.measures(name)[u], after.measures(name)[u])
            first = lambda k: v.once(name, k, pair)
            may = lambda k: v.may(first(k)) or v.may(k)
            told = lambda k: 0 if first(k) == k else 1  # (named in a set before, which has this very tile)
            for p in c["holes"]:
                k = f"hole {name}/{u} @{p['at'][0]:.1f},{p['at'][1]:.1f}"
                if not may(k):
                    twice += told(k)
                    need += [] if told(k) else [f"{k}: {p['m2']} m2 with no floor at all; before: {p['was']}"]
            if c["after"] > c["before"] or c["patches"] and c["patches"][0]["m2"] >= PATCH:
                gained += c["after"] > c["before"]
                open_ = [(k, t) for (k, t), p in zip(say, c["patches"]) if (c["after"] > c["before"] or p["m2"] >= PATCH) and not may(k)]
                rows.append(f"{name}/{u}: {c['before']} -> {c['after']} m2" + ("" if open_ else " (every patch accepted)"))
                twice += sum(told(k) for k, _ in open_)
                need += [k + t for k, t in open_ if not told(k)]
            else:
                quiet += [k + t for k, t in say]
        v.add(f"{name}: open land over {BAD:g} m off LiDAR", "fail" if need or twice else "pass", f"{tot[0]} -> {tot[1]} m2 of {judged[0]} -> {judged[1]} judged; {gained} of {len(units)} tiles gain" + (f"; {twice} patches named under a set before" if twice else ""),
              names=need, listed=rows, m2=tot)
        if quiet:
            v.add(f"{name}: new patches in tiles that do not gain", "told", str(len(quiet)), listed=quiet)
        if left:
            v.add(f"{name}: land that was over {BAD:g} m off and is judged no more", "told", f"{left} m2 (under a floor now, or no land)")


# ---- routes
def metres(rep):
    """{status: [metres inside the tile, routes, {way}]} of the routes not solved as surveyed."""
    out = collections.defaultdict(lambda: [0.0, 0, set()])
    for f in rep.get("features", []):
        if f["status"] in (*JUDGED, *TOLD):
            m = f.get("inside") if f["status"] != "solid under a deck" else f["length"] if f.get("clusters") else 0
            if m:
                s = out[f["status"]]
                s[0], s[1] = s[0] + m, s[1] + 1
                s[2] |= ways_of(f["route"])
    return out


def judge_routes(v, before, after):
    for name, units in common(v, before, after, "reports"):
        if name == "squares":
            continue
        a, b = before.reports(name), after.reports(name)
        tot = {s: [0.0, 0.0] for s in (*JUDGED, *TOLD)}
        need, listed = [], []
        for u in units:
            if not (ran(a[u]) and ran(b[u])):
                continue
            x, y = metres(a[u]), metres(b[u])
            for s in tot:
                (ma, na, wa), (mb, nb, wb) = x[s], y[s]
                tot[s][0] += ma
                tot[s][1] += mb
                # (Each route's metres are rounded to 0.1 m in a report.)
                if mb - ma > 0.05 * (na + nb) + 1e-6:
                    (need if s in JUDGED else listed).append(f"{name}/{u} {s}: {ma:.1f} -> {mb:.1f} m; newly: {', '.join(sorted(wb - wa)[:8]) or 'no other way'}")
        v.add(f"{name}: route status, metres inside each tile", "fail" if need else "pass", "; ".join(f"{s} {p:.1f} -> {q:.1f}" for s, (p, q) in tot.items()), names=need, listed=listed)


# ---- photo mesh
def photo_of(run):
    """{region: the photo mesh's report}"""
    return {f.stem.split("-")[-1]: json.loads(f.read_text(encoding="utf-8")) for f in sorted(run.photo.glob("photo-v4-*.json"))} if run.photo else {}


def figures(rep):
    """{(class, figure): (value, decimals)}; larger is worse."""
    return {(c, k): (n[k], d) for c, n in rep["classes"].items() if n for k, d in FIGURES}


def judge_photo(v, before, after, second=None):
    """`second`: F2, for the rule "grid": its distance from F1 is what a figure may lose."""
    a, b = photo_of(before), photo_of(after)
    c = photo_of(second) if second else {}
    if not a or not b:
        v.add("photo mesh", "open", f"not in {before.name if not a else after.name}")
        return
    for r in sorted(set(a) | set(b)):
        if r not in a or r not in b:
            v.add(f"photo mesh, {r}", "open", "in one run only")
            continue
        x, y, z = figures(a[r]), figures(b[r]), figures(c[r]) if r in c else {}
        worse = []
        for k in sorted(set(x) | set(y)):
            if k not in x or k not in y:
                worse.append(f"{k[0]}: {k[1]} in one run only")
                continue
            d = y[k][1]
            spare = abs(y[k][0] - z[k][0]) if k in z else 0.0
            if round(y[k][0] - x[k][0] - spare, d + 2) > 0:
                worse.append(f"{r} {k[0]}: {k[1]} {x[k][0]:.{d}f} -> {y[k][0]:.{d}f}" + (f" (F1 and F2 differ by {spare:.{d}f})" if z else ""))
        for run, rep in ((after, b), *([(second, c)] if r in c else [])):
            if not rep[r]["classes"]["open streets"]["meets the open-floor bar"]:
                worse.append(f"{r}: open streets do not meet the bar in {run.name}")
        if a[r].get("tiles") != b[r].get("tiles"):
            worse.append(f"{r}: {a[r].get('tiles')} tiles -> {b[r].get('tiles')}")
        s = lambda f, c_: f"open streets p95 {f[c_, 'p95 |d|'][0]:.3f} m, over 0.5 m {100 * f[c_, 'over 0.5 m'][0]:.2f} %; decks over 0.5 m {100 * f['decks', 'over 0.5 m'][0]:.1f} %" if ("decks", "over 0.5 m") in f else ""
        no_noise = second is not None and r not in c
        v.add(f"photo mesh, {r}", ("open" if no_noise else "fail") if worse else "pass", f"{s(x, 'open streets')} -> {s(y, 'open streets')}" + (f"; {second.name} has no photo mesh of {r}, so nothing says how much is noise" if no_noise and worse else ""),
              names=worse, listed=[f"{r} {k[0]}, {k[1]}: {x[k][0]:.{x[k][1]}f} -> {y[k][0]:.{y[k][1]}f}" for k in sorted(set(x) & set(y)) if x[k][0] != y[k][0]])


# ---- folds and floors
def judge_folds(v, before, after, told=False):
    for name, units in common(v, before, after, "measures"):
        need, tot = [], np.zeros((2, 2))
        for u in units:
            a, b = before.measures(name)[u], after.measures(name)[u]
            same_ruler(name, u, a, b)
            if a["status"] != "ok" or b["status"] != "ok":
                continue
            p, q = a["folds"], b["folds"]
            tot += [[p["pairs"], q["pairs"]], [p["m"], q["m"]]]
            if q["pairs"] > p["pairs"]:
                old = [f["at"] for f in p["list"]]
                more = [f for f in q["list"] if not any(np.hypot(f["at"][0] - x, f["at"][1] - y) <= NEAR for x, y in old)]
                need.append(f"{name}/{u}: {p['pairs']} ({p['m']:g} m) -> {q['pairs']} ({q['m']:g} m); not there before: " + ("; ".join(f"{f['step']} m over {f['m']:g} m @{f['at'][0]:.1f},{f['at'][1]:.1f}" for f in more[:6]) or "none, one parted"))
        state = "told" if told else "fail" if need else "pass"
        v.add(f"{name}: two levels in one patch", state, f"pairs {tot[0, 0]:.0f} -> {tot[0, 1]:.0f}, metres {tot[1, 0]:g} -> {tot[1, 1]:g}", names=need)


def tell_moved(v, before, after):
    """Where the top floors of the regions moved over MOVED, near tile edges and further in."""
    if not before.floors or not after.floors:
        return
    near = far = seen = 0.0
    rows, cell = [], None
    for f in sorted(after.floors.glob("*.npy")):
        g = before.floors / f.name
        if not g.exists():
            continue
        p, q = np.load(g).astype(float), np.load(f).astype(float)
        cell = 250 / p.shape[0]
        d = np.abs(q - p)
        ok = np.isfinite(d)
        s = (np.arange(p.shape[0]) + 0.5) * cell
        rim = np.minimum(s, 250 - s)
        edge = np.minimum(*np.meshgrid(rim, rim)) <= EDGE
        moved = ok & (d > MOVED)
        near, far, seen = near + moved[edge].sum() * cell ** 2, far + moved[~edge].sum() * cell ** 2, seen + ok.sum() * cell ** 2
        ids, k = label(moved)
        if k:
            most = np.bincount(ids.ravel())
            top = np.zeros(k + 1)
            np.maximum.at(top, ids[moved], d[moved])
            for n in range(1, k + 1):
                if most[n] * cell ** 2 >= 1 and top[n] > 0.3:
                    y, x = np.argwhere(ids == n)[d[ids == n].argmax()]
                    rows.append((most[n] * cell ** 2 * top[n], f"{f.stem}: {most[n] * cell ** 2:.0f} m2, up to {top[n]:.2f} m, {x * cell:.0f} m east and {y * cell:.0f} m north in the tile"))
    v.add(f"top floors that moved over {100 * MOVED:g} cm", "told", f"{near:.0f} m2 within {EDGE:g} m of a tile's edge and {far:.0f} m2 further in, of {seen:.0f} m2", listed=[r for _, r in sorted(rows, reverse=True)[:20]])


# ---------------------------------------------------------------- the two rules
def same(before, after, accepted=(), tell_folds=False):
    v = Verdict(before.name, after.name, "same", accepted, after.sets)
    for name, units in common(v, before, after, "reports"):
        a, b = before.reports(name), after.reports(name)
        judge_status(v, name, units, a, b)
        judge_counts(v, name, before, units, a, b)
        judge_clusters(v, name, units, a, b)
    judge_land(v, before, after)
    judge_routes(v, before, after)
    judge_photo(v, before, after)
    judge_folds(v, before, after, tell_folds)
    tell_moved(v, before, after)
    tell_once(v, before, after)
    v.end()
    return v


def groups_of(run, name, units):
    """The sets the rule "grid" judges by: the census whole, each region."""
    if name != "regions":
        return {name: units}
    return {s: [u for u in us if u in set(units)] for s, us in sorted(run.strata(name).items())}


def grid(before, f1, f2, accepted=()):
    v = Verdict(before.name, f"{f1.name}, with {f2.name} for its noise", "grid", accepted, f1.sets)
    for name, units in common(v, before, f1, "reports"):
        if name == "squares":
            continue  # (they judge a change on today's path only)
        a, b, c = before.reports(name), f1.reports(name), f2.reports(name)
        judge_status(v, name, units, a, b)
        if not set(c) & set(units):
            v.add(f"{name}: {f2.name}", "open", "not run on any of its tiles: nothing says how much is noise")
        for s, us in groups_of(before, name, units).items():
            fa, fb = ([f for u in us for f in faults_of(u, r[u])] for r in (a, b))
            both = [u for u in us if u in c and ran(c[u])]
            failed = [f"{name}/{u}: {c[u]['status']} {c[u].get('why', '')[:120]}" for u in us if u in c and not ran(c[u]) and ran(b[u])]
            if failed:
                v.add(f"{s}: tiles solved in {f2.name}", "fail", f"{len(failed)} solved in {f1.name} are not: nothing says how much is noise there", names=failed)
            fb2, fc = ([f for u in both for f in faults_of(u, r[u])] for r in (b, c))
            d = compare_faults(fa, fb)
            e = compare_faults([f for f in fa if f.unit in set(both)], fc)
            for what, x, where in ((f"{f1.name} against {before.name}", d, us), (f"{f2.name} against {f1.name}", compare_faults(fb2, fc), both)):
                if not where:
                    continue
                rows, bad = [], False
                for k in KINDS:
                    p, g = (sum(f.kind == k for f in x[w]) for w in ("new", "gone"))
                    fails = p - g > chance(p, g) + 1e-9
                    bad |= fails
                    rows.append(f"{k} +{p} -{g} (at most {chance(p, g):.1f} more){' TOO MANY' if fails else ''}")
                v.add(f"{s}: clusters, {what}", "fail" if bad else "pass", f"{len(where)} tiles; " + "; ".join(rows))
            real, noise = [], []
            for f, w, size in d["named"]:
                twin = any(apart(f, g) is not None for g, *_ in e["named"])
                (real if twin or f.unit not in both else noise).append((f, w, size))
            only = [x for x in e["named"] if not any(apart(x[0], g) is not None for g, *_ in d["named"])]
            for status, new in ((False, f"new clusters over {OVER:g} m"), (True, "new labels")):
                of = lambda found: [x for x in found if x[0].status == status]
                here, need, twice = named_once(v, name, of(real), a, b)
                v.add(f"{s}: {new} in both", "fail" if need else "pass", f"{len(of(real))} in {f1.name} and {f2.name}, or where {f2.name} did not run ({len(us) - len(both)} tiles); to be fixed or accepted by name: {need}"
                      + "".join(f", {m} of them named under {k}" for k, m in twice.items()), names=[told_fault(f, name, w, z) for f, w, z in here])
                for run, found in ((f1, noise), (f2, only)):
                    if of(found):
                        v.add(f"{s}: {new} in {run.name} only", "told", f"{len(of(found))}, noise", listed=[told_fault(f, name, w, z) for f, w, z in of(found)])
            # Routes: new in both.
            need, where = [], []
            for u in both:
                x, y, z = metres(a[u]), metres(b[u]), metres(c[u])
                for st in JUDGED:
                    w = (y[st][2] - x[st][2]) & (z[st][2] - x[st][2])
                    if w:
                        need.append(f"{name}/{u} {st}: {', '.join(sorted(w))}")
            for u in sorted(set(us) - set(both)):
                x, y = metres(a[u]), metres(b[u])
                where += [f"{name}/{u} {st}: {', '.join(sorted(y[st][2] - x[st][2]))}" for st in JUDGED if y[st][2] - x[st][2]]
            v.add(f"{s}: routes newly {' or '.join(JUDGED)} in both", "fail" if need else "open" if where else "pass", f"{len(need)} tiles" + (f"; {len(where)} more where {f2.name} did not run" if where else ""), names=need, listed=where)
    for name, units in common(v, before, f1, "measures"):
        c = f2.measures(name)
        for s, us in groups_of(before, name, units).items():
            for part, here in (("", [u for u in us if u in c]), (f", where {f2.name} did not run", [u for u in us if u not in c])):
                if not here:
                    continue
                got = [land_change(before, f1, name, u) for u in here]
                gain = sum(g["after"] - g["before"] for g in got if g)
                spare = abs(sum(g["after"] - g["before"] for g in (land_change(f1, f2, name, u) for u in here) if g)) if not part else 0
                state = "pass" if gain <= spare else "open" if part else "fail"
                v.add(f"{s}: open land over {BAD:g} m off LiDAR{part}", state, f"{len(here)} tiles, {sum(g['before'] for g in got if g)} -> {sum(g['after'] for g in got if g)} m2" + (f"; F1 and F2 differ by {spare}" if not part else "; nothing says how much is noise"),
                      listed=[f"{name}/{u}: {g['before']} -> {g['after']} m2" for u, g in zip(here, got) if g and g["after"] > g["before"]])
    judge_photo(v, before, f1, f2)
    judge_folds(v, before, f1, told=True)
    tell_moved(v, before, f1)
    v.end()
    return v


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("before", type=Path)
    ap.add_argument("after", type=Path)
    ap.add_argument("--rule", choices=("same", "grid"), default="same")
    ap.add_argument("--second", type=Path, help="run F2, for --rule grid")
    ap.add_argument("--sets", help="the sets judged, by a comma (all the runs have, unless given)")
    ap.add_argument("--accept", type=Path)
    ap.add_argument("--tell-folds", action="store_true", help="folds are told, not judged")
    ap.add_argument("--json", type=Path)
    a = ap.parse_args()
    if (a.rule == "grid") != bool(a.second):
        ap.error("--rule grid needs --second, and nothing else does")
    names = json.loads(a.accept.read_text(encoding="utf-8"))["accepted"] if a.accept else []
    only = set(a.sets.split(",")) if a.sets else None
    run = lambda p: Run(p, only)
    v = grid(run(a.before), run(a.after), run(a.second), names) if a.second else same(run(a.before), run(a.after), names, a.tell_folds)
    print(v.text())
    if a.json:
        a.json.write_text(json.dumps({**v.head, "items": v.items}, indent=1, ensure_ascii=False), encoding="utf-8")
    return {"pass": 0, "fail": 1, "open": 2}[v.head["verdict"]]


if __name__ == "__main__":
    raise SystemExit(main())
