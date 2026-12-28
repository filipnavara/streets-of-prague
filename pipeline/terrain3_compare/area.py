"""How the solver does over a whole area, a square at a time, each with its surroundings:

    python -m terrain3_compare.area --site station [--records station-1130] [--json [DIR]]

Per square: solved without faults, solved with (the checker's faults, by route), or refused, and
why. Nothing is written over a map. Only the first of a square's refusals is told. At the end,
the faults by kind of route. A fault is a sampled point, so long ones count many times.

`--json` also writes a report per square (`report`: every route judged, with its fault
clusters, none left out) to DIR/reports/, and DIR/summary.json with the totals and what they
were run on. terrain3/spikes/census.py writes the same report per tile; terrain3_compare/diff.py
compares two such sets.
"""
import argparse
import collections
import datetime
import hashlib
import json
import os
import re
import subprocess
import tempfile
import time
import traceback
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np
import shapely
from scipy.spatial import cKDTree

from terrain3.build import restrict, solve_window
from terrain3.corridors import Unresolved
from terrain3.expect import judge, unsurveyed
from terrain3.fit import Infeasible
from terrain3.oracle import Mesh
from terrain3.sources import HERE, OUT, SITES, load
from terrain3 import by_photo, verdict as V
from terrain3.verdict import attach

AROUND = 90  # m
FOOT = {"footway", "steps", "path", "pedestrian", "cycleway", "corridor"}
KINDS = ("track", "street", "footpath", "platform edge")
NEAR = 5.0  # m: faults of one route this near each other are one cluster
NUMBER = re.compile(r"[-+]?\d+(?:\.\d+)?")
# What a report keeps of each judged route's notes (the fields expect.judge writes).
JUDGED = ("mode", "length", "metres judged by its ends", "metres by attributed survey", "metres by a remaining offset pick", "metres by its own DI",
          "metres where its edges disagree (two levels)", by_photo.AT_SURVEY, by_photo.AT_LIDAR, by_photo.AT_NEITHER, by_photo.LIDAR, by_photo.SURVEY, by_photo.OPEN)


@lru_cache(1)
def records(site):
    return load(OUT / f"{site}.json.gz")


def square(job):
    site, box, full, verdict = job
    out = [list(box)]
    t0 = time.perf_counter()
    try:
        around = [box[0] - AROUND, box[1] - AROUND, box[2] + AROUND, box[3] + AROUND]
        data = attach(restrict(records(site), around), verdict, around)  # (the survey verdict: carried, not read by the solver or the checker)
        r = solve_window(data, out, log=lambda *a: None)
    except (Unresolved, Infeasible) as e:
        return box, "refused", str(e), {}, full and {"box": list(box), "status": "refused", "cls": type(e).__name__, "why": str(e)}
    except Exception as e:
        return box, "crashed", f"{type(e).__name__}: {e}", {}, full and {"box": list(box), "status": "crashed", "cls": type(e).__name__, "why": str(e), "where": traceback.format_exc()}
    solved = time.perf_counter() - t0
    m = Mesh(r.mesh.t, r.mesh.owner)
    judged = judge(data, out, m, m)
    found = scored([p for p in judged["problems"] if p.mesh != "render"], r)
    served = unsurveyed(data, out, m, service(r))
    faults = collections.Counter(f"{p.route} {p.check}" for p in found)
    streets = {w["id"]: w["tags"].get("highway") for w in data["ways"]}
    kinds = collections.Counter(kind(p.route, streets) for p in found)
    rep = None
    if full:
        rep = {"box": list(box), **report(data, out, r, judged, found, served), "cost": {"solve s": round(solved, 1), "ms": r.ms}}
        rep["bytes"], rep["payload sha"] = written(r, data, out)
        rep["mesh sha"] = digest(r)
    return box, "faults" if faults else "clean", dict(faults.most_common(4)), kinds, rep


def service(r):
    """{route: (mode, plan)} of the service track the build drew with no surveyed axis (status
    "unsurveyed", from the map alone), for `expect.unsurveyed`. (A surveyed axis the build told
    unsurveyed in a hall is ridden as every axis is.)"""
    return {c.id: (c.mode, shapely.get_coordinates(c.line)) for c in getattr(r, "found", [])
            if c.status == "unsurveyed" and not any(s.startswith("DI/") for s in c.sources)}


def apart(served):
    """What `expect.unsurveyed` found, told apart from the faults (unsurveyed track is no fault:
    owner): {routes, m, clusters, checks (clusters with each check), features}."""
    by = collections.defaultdict(list)
    for p in served["findings"]:
        by[p.route].append(p)
    features, checks = [], collections.Counter()
    for rid, v in sorted(served["routes"].items()):
        groups = []
        for ps in clusters(by.get(rid, [])):
            p, worst_ = worst(ps)
            groups.append({"checks": dict(collections.Counter(q.check for q in ps)), "n": len(ps), "worst": worst_, "detail": p.detail,
                           "at": [round(float(c), 2) for c in p.at[:3]], "station": None if not np.isfinite(p.station) else round(float(p.station), 1)})
            checks.update(set(q.check for q in ps))
        features.append({"route": rid, **v, "clusters": groups})
    return {"routes": len(features), "m": round(sum(f["length"] for f in features), 1), "clusters": sum(len(f["clusters"]) for f in features),
            "checks": dict(sorted(checks.items())), "features": features}


def undrawn(r):
    """The routes the build lists as not drawn (service track in a tunnel, a hall or a covered
    yard): not scored, but listed with their metres (build.status). Those drawn but in part
    (owner, 23 December: E4) are not among them: see `parts_undrawn`."""
    return {w for v in getattr(r, "status", {}).values() if v["status"] == "not drawn" and "pieces" not in v for w in v["sources"]}


ASIDE = 1.5  # m from what of a route is not drawn that a fault of it is that part's


def parts_undrawn(r):
    """{route: what of it is not drawn} of the routes drawn but in part (`build.status`)."""
    out = {}
    for v in getattr(r, "status", {}).values():
        if v["status"] == "not drawn" and "pieces" in v:
            g = shapely.union_all([shapely.LineString(np.asarray(p)[:, :2]) for p in v["pieces"] if len(p) > 1])
            for w in v["sources"]:
                out[w] = shapely.union_all([out[w], g]) if w in out else g
    return out


def scored(found, r):
    """The checker's faults but those on routes the build does not draw (`undrawn`), or on the
    part of a route it does not draw (`parts_undrawn`): only the part drawn is judged."""
    gone, part = undrawn(r), parts_undrawn(r)
    off = lambda p: p.route.split("#")[0] in part and len(p.at) >= 2 and part[p.route.split("#")[0]].distance(shapely.Point(*p.at[:2])) < ASIDE
    return [p for p in found if p.route.split("#")[0] not in gone and not off(p)]


def walked(r, way):
    """Whether the build has given a mapped walk a floor a storey down (`afoot.subways`). What is under a deck
    is asked for its height before that is known, so "nothing gives its height" is not the last word on it."""
    return any(way == q.id for p in getattr(r, "walks", ()) for q in ([p] if p.steps else p.parts))


def kind(route, streets):
    if "/edge" in route:
        return "platform edge"
    way = streets.get(route.split("#")[0])
    return "track" if way is None else "footpath" if way in FOOT else "street"


def value(p):
    """The number a fault is measured by, from its words (None for "no floor at all")."""
    n = NUMBER.findall(p.detail)
    return float(n[0]) if n else None


def clusters(faults):
    """Faults of one route within NEAR of each other, chained: [[fault]]. Those with no place
    are a cluster each."""
    placed = [p for p in faults if len(p.at) >= 2]
    out = [[p] for p in faults if len(p.at) < 2]
    if not placed:
        return out
    xy = np.array([p.at[:2] for p in placed], float)
    parent = list(range(len(placed)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for a, b in cKDTree(xy).query_pairs(NEAR):
        parent[root(a)] = root(b)
    by = collections.defaultdict(list)
    for i, p in enumerate(placed):
        by[root(i)].append(p)
    return list(by.values()) + out


def worst(ps):
    """The worst fault of a cluster: the least headroom if it is all clearance, otherwise the
    largest number."""
    told = [(p, value(p)) for p in ps if value(p) is not None]
    if not told:
        return ps[0], None
    least = all(p.check == "clearance" for p in ps)
    return max(told, key=lambda pv: -pv[1] if least else abs(pv[1]))


def km(data, box):
    """Kilometres of each kind of route inside the box."""
    cell = shapely.box(*box)
    out = collections.Counter()
    for w in data["ways"]:
        h = w["tags"].get("highway")
        if h and len(w["pts"]) > 1:
            out["footpath" if h in FOOT else "street"] += shapely.LineString(w["pts"][:, :2]).intersection(cell).length
    for t in data["rails"]:
        if len(t["pts"]) > 1:
            out["track"] += shapely.LineString(t["pts"][:, :2]).intersection(cell).length
    return {k: round(out[k] / 1000, 3) for k in ("track", "street", "footpath")}


def report(data, output, r, judged, found, served=None):
    """What the checker found in a solved window, route by route, uncapped:
    {status, points, checks, clusters, km, per km, blind, features, blind corridors, problems}.
    `served` (`expect.unsurveyed`): what is found of the unsurveyed service track, told apart
    as "unsurveyed track", never in the faults, the clusters or the status."""
    streets = {w["id"]: w["tags"].get("highway") for w in data["ways"]}
    routes = judged["routes"]
    by = collections.defaultdict(list)
    for p in found:
        by[p.route].append(p)
    features, count = [], collections.Counter()
    gone = undrawn(r)
    for rid in sorted(set(routes) | set(by)):
        if rid.split("#")[0] in gone:
            continue  # (not drawn: told below with its metres, not scored)
        k = kind(rid, streets)
        groups = []
        for ps in clusters(by.get(rid, [])):
            p, v = worst(ps)
            xy = np.array([q.at[:2] for q in ps if len(q.at) >= 2], float)
            groups.append({"checks": dict(collections.Counter(q.check for q in ps)), "n": len(ps), "worst": v, "detail": p.detail,
                           "at": [round(float(c), 2) for c in p.at[:3]], "station": None if not np.isfinite(p.station) else round(float(p.station), 1),
                           "span": round(float(np.ptp(xy, 0).max()) if len(xy) else 0.0, 1)})
        count[k] += len(groups)
        features.append({"route": rid, "kind": k, "mode": routes.get(rid, {}).get("mode"), "status": "faults" if groups else "clean",
                         "length": routes.get(rid, {}).get("length"), "clusters": groups})
    # A route the build cannot place (blind) is a fault of its kind where it reaches inside:
    # one cluster, and its metres told.
    blind = [{"route": c[0], "kind": "track" if c[1] != "road" else "street", "mode": c[1], "status": "blind", "length": c[2], "inside": c[3], "why": c[4], "at": list(c[5:]),
              **({"clusters": [{"checks": {"blind": 1}, "n": 1, "worst": None, "detail": c[4], "at": list(c[5:]), "station": None, "span": 0.0}]} if c[3] > 0 else {})}
             for c in getattr(r, "blind", [])]
    for b in blind:
        count[b["kind"]] += len(b.get("clusters", []))
    # Routes not solved as surveyed (build.status). A fallback inside is a fault of its kind,
    # one cluster; unsurveyed service track and what isn't drawn are told apart, no fault.
    others, routed = [], collections.defaultdict(lambda: {"routes": 0, "m": 0.0})
    for rid, v in sorted(getattr(r, "status", {}).items()):
        if v["status"] == "blind":
            continue
        f = {"route": rid, **{k: v[k] for k in ("kind", "mode", "status", "length", "inside", "why", "at")}, **({"stretches": v["stretches"]} if "stretches" in v else {})}
        if v["status"] == "fallback" and (v["inside"] or 0) > 0:
            f["clusters"] = [{"checks": {"fallback": 1}, "n": 1, "worst": None, "detail": v["why"], "at": v["at"], "station": None, "span": 0.0}]
            count[v["kind"]] += 1
        others.append(f)
        routed[v["status"]]["routes"] += 1
        routed[v["status"]]["m"] = round(routed[v["status"]]["m"] + (v["inside"] or 0), 1)
    # What is mapped and not drawn at all (`expect.absent`) is a missing floor: a fault of its kind, one cluster
    # for each way, with its metres. But walks two storeys down or more, and the metro, stay undrawn for now
    # (owner; `expect.postponed`, which says what the work on the metro stations has to change here): a class of their
    # own, "undrawn", with their metres, in no count. One that the build has given a floor all the same is counted: nothing judges that floor.
    # (`there`: whether what is there fits it. gate.py takes a label with another check for a new one.)
    missing = judged.get("absent", {})
    later = collections.defaultdict(lambda: {"routes": 0, "m": 0.0})
    for rid, (m, at, why, there, late) in missing.items():
        k = kind(rid, streets)
        if late and not walked(r, rid):
            others.append({"route": rid, "kind": k if late == "deep walk" else late, "class": late, "status": "undrawn", "length": m, "inside": m, "why": why, "at": at, "there": there})
            later[late]["routes"] += 1
            later[late]["m"] = round(later[late]["m"] + m, 1)
            continue
        if late:
            there, why = "built", f"it has a floor now, and is judged by nothing: take it out of what stays undrawn (expect.postponed). {why}"
        others.append({"route": rid, "kind": k, "status": "absent", "length": m, "inside": m, "why": why, "at": at,
                       "clusters": [{"checks": {there: 1}, "n": 1, "worst": None, "detail": why, "at": at, "station": None, "span": 0.0}]})
        count[k] += 1
        routed["absent"]["routes"] += 1
        routed["absent"]["m"] = round(routed["absent"]["m"] + m, 1)
    # What is below a deck with nothing to give its height, or solved as high as the deck,
    # is kept solid under it (build.beneath): a fault of its kind where it is inside, told.
    box_ = shapely.union_all([shapely.box(*b) for b in output])
    for u in getattr(r, "unheighted", []):
        if u["way"].split("~")[0] in missing:
            continue  # (told already, with all its metres)
        if walked(r, u["way"]):
            continue  # (it has a floor, and is judged on it: what it meets says whether that is as high as it should be)
        k = kind(u["way"].split("@")[0].split("+")[0], streets)
        f = {"route": u["way"], "kind": k, "status": "solid under a deck", "length": u["m"], "why": u["why"], "at": u["at"]}
        if box_.contains(shapely.Point(u["at"])):
            f["clusters"] = [{"checks": {"under deck": 1}, "n": 1, "worst": None, "detail": u["why"], "at": u["at"], "station": None, "span": 0.0}]
            count[k] += 1
            routed[f["status"]]["routes"] += 1
            routed[f["status"]]["m"] = round(routed[f["status"]]["m"] + u["m"], 1)
        others.append(f)
    falls = sum(len(f.get("clusters", [])) for f in others)
    lengths = km(data, output[0]) if len(output) == 1 else {}
    box = shapely.union_all([shapely.box(*b) for b in output])
    told = [b for b in blind if b["inside"] > 0]
    return {
        "status": "faults" if found or falls or told else "clean",
        "points": dict(collections.Counter(kind(p.route, streets) for p in found)),
        "checks": dict(collections.Counter(f"{kind(p.route, streets)} {p.check}" for p in found)),
        "clusters": {k: count[k] for k in KINDS if count[k]},
        "km": lengths,
        "per km": {k: round(count[k] / lengths[k], 2) for k in lengths if lengths[k] > 0},
        "blind": {"corridors": len(told), "m": round(sum(b["inside"] for b in told), 1), "around": len(blind) - len(told)},
        "routes": {k: dict(v) for k, v in sorted(routed.items())},
        # (Told apart: what stays undrawn for now, by its class. No fault, and in no count above.)
        "undrawn": {k: dict(v) for k, v in sorted(later.items())},
        "features": features + blind + others,
        "checker": checker(),  # (gate.py compares no two runs that were judged by different ones)
        "problems": [[p.route, kind(p.route, streets), p.check, *[round(float(c), 2) for c in p.at[:3]], value(p), p.detail, p.mesh] for p in found],
        "triangles": int(len(r.mesh.t)),
        "area m2": round(box.area),
        # (Under each deck: what of its routes is over open space, and what over solid ground:
        # owner, 23 December, E1.)
        "under decks": getattr(r, "underdeck", []),
        **({"unsurveyed track": apart(served)} if served is not None else {}),
        # (Where survey and LiDAR disagree on an open street: which of them it is measured against (`by_photo.setting`),
        # the metres at each and at neither, and the ways.)
        **({"disputed": judged["disputed"]} if "disputed" in judged else {}),
        # Every route the checker judged: its mode, its length and the metres it judged by its
        # ends (to compare what two checkers judged).
        "judged": {rid: {k: v[k] for k in JUDGED if k in v} for rid, v in sorted(routes.items()) if "mode" in v},
        # The survey verdict inside (terrain3/verdict.py): every line set aside, with its reason.
        **V.told(data, output),
    }


def size(r, data, output):
    """Bytes of the payload the solved window would write, by the built map's tiles."""
    return written(r, data, output)[0]


def written(r, data, output):
    """(bytes, a hash of the files) of the payload the solved window would write."""
    from terrain3 import payload
    from terrain3.spikes.records import MAP
    index = json.loads((MAP / "index.json").read_text(encoding="utf-8"))
    try:
        with tempfile.TemporaryDirectory() as tmp:
            sizes, _ = payload.write(Path(tmp), r, data, output, index["tile"], index)
            return sum(sizes.values()), files_sha(Path(tmp))
    except Exception as e:
        return f"{type(e).__name__}: {e}", None


def files_sha(folder):
    """A hash of every file under a folder, by its path in it and its bytes."""
    h = hashlib.sha256()
    for f in sorted(p for p in Path(folder).rglob("*") if p.is_file()):
        h.update(f.relative_to(folder).as_posix().encode()), h.update(f.read_bytes())
    return h.hexdigest()[:16]


def digest(r):
    """A hash of the solved mesh: its triangles, their owners, kinds, levels and ground, and
    its steps. Two solves that drew the same have the same."""
    m = r.mesh
    h = hashlib.sha256()
    h.update(np.ascontiguousarray(np.asarray(m.t, np.float64)).tobytes())
    h.update(json.dumps([m.owner, m.kind, m.level, getattr(m, "ground", None), getattr(m, "steps", None)], default=str).encode())
    return h.hexdigest()[:16]


def code_files():
    """The solver's and the checker's code: terrain3 (sources.HERE is that folder) and this one."""
    return sorted(HERE.rglob("*.py")) + sorted(Path(__file__).resolve().parent.rglob("*.py"))


# (What says that a floor is wrong, and how it is told: the heights a route should have and the ride on the
# floors, with the survey verdict and the sorts of edge they read; the checks; the clusters and labels made of what is found.)
CHECKER = (HERE / "expect.py", HERE / "oracle.py", HERE / "verdict.py", HERE / "sources.py", Path(__file__).resolve(),
           HERE / "by_photo.py", Path(__file__).resolve().parent / "photo.py", HERE.parent / "photomesh.py")


def checker(files=CHECKER):
    """A name for the checker a report was made by: a hash of its code, and how it judges a disputed street."""
    return f"{code_name(files)}-{by_photo.setting()}"


@lru_cache(None)
def code_name(files):
    """A hash of the code, whatever its line ends."""
    h = hashlib.sha256()
    for f in files:
        h.update(Path(f).name.encode() + b"\0" + Path(f).read_bytes().replace(b"\r\n", b"\n") + b"\0")
    return h.hexdigest()[:12]


def stamp(inputs):
    """What a set of reports was run on: the commit, a hash of what isn't committed, the inputs'
    hashes and a hash of the solver's and checker's code."""
    git = lambda *a: subprocess.run(["git", *a], cwd=HERE, capture_output=True, text=True, encoding="utf-8").stdout
    sha = lambda b: hashlib.sha1(b).hexdigest()[:12]
    code = hashlib.sha1()
    for f in code_files():
        code.update(f.read_bytes())
    dirty = git("status", "--porcelain") + git("diff", "HEAD")
    return {"commit": git("rev-parse", "HEAD").strip(), "dirty": sha(dirty.encode()) if dirty else None, "code": code.hexdigest()[:12],
            "inputs": {Path(p).name: sha(Path(p).read_bytes()) for p in inputs}, "when": datetime.datetime.now().isoformat(timespec="seconds")}


def totals(reps):
    """Clusters and kilometres by kind over a set of reports, clusters per km, and the routes
    not solved as surveyed, by status."""
    n, length, routes, later = collections.Counter(), collections.Counter(), collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter)
    for rep in reps:
        if rep.get("status") in ("clean", "faults"):
            n.update(rep["clusters"])
            length.update(rep["km"])
            for k, v in rep.get("routes", {}).items():
                routes[k].update(v)
            for k, v in rep.get("undrawn", {}).items():
                later[k].update(v)
    decks = [d for rep in reps if rep.get("status") in ("clean", "faults") for d in rep.get("under decks", [])]
    served = [rep["unsurveyed track"] for rep in reps if rep.get("status") in ("clean", "faults") and "unsurveyed track" in rep]
    checks = sum((collections.Counter(v["checks"]) for v in served), collections.Counter())
    return {"clusters": dict(n), "km": {k: round(v, 3) for k, v in length.items()},
            **({"under decks": {"decks": len(decks), "bridge m": round(sum(d["bridge m"] for d in decks), 1), "embankment m": round(sum(d["embankment m"] for d in decks), 1),
                                "all embankment": sum(d["bridge m"] == 0 for d in decks)}} if decks else {}),
            "per km": {k: round(n[k] / length[k], 2) for k in length if length[k] > 0},
            **({"routes": {k: {"routes": v["routes"], "m": round(v["m"], 1)} for k, v in sorted(routes.items())}} if routes else {}),
            # (Told apart: no fault, and in no count above.)
            **({"undrawn": {k: {"routes": v["routes"], "m": round(v["m"], 1)} for k, v in sorted(later.items())}} if later else {}),
            **({"unsurveyed track": {"routes": sum(v["routes"] for v in served), "m": round(sum(v["m"] for v in served), 1), "clusters": sum(v["clusters"] for v in served),
                                     "checks": dict(sorted(checks.items()))}} if served else {}),
            **V.totals([rep for rep in reps if rep.get("status") in ("clean", "faults")]),
            **judged_m(reps)}


def judged_m(reps):
    """The checker's metres by how they are judged, summed by mode (reporting only): by
    attributed survey, by a remaining offset pick, by a track's own DI, by their ends."""
    m = collections.defaultdict(collections.Counter)
    for rep in reps:
        if rep.get("status") in ("clean", "faults"):
            for v in rep.get("judged", {}).values():
                m[v.get("mode")].update({k: v[k] for k in JUDGED[1:] if k in v})
    return {"judged m": {k: {a: round(b, 1) for a, b in sorted(v.items())} for k, v in sorted(m.items(), key=str)}} if m else {}


def gate(reps):
    """Gate G1's rate both ways: units refused or crashed, and those plus the units that solve
    with a route the build cannot place inside (blind), which count as refused (owner, 23
    December)."""
    n = len(reps)
    refused = sum(rep["status"] not in ("clean", "faults") for rep in reps)
    blind = sum(rep["status"] in ("clean", "faults") and rep.get("blind", {}).get("corridors", 0) > 0 for rep in reps)
    rate = lambda k: round(k / n, 4) if n else None
    return {"refused": refused, "refused rate": rate(refused), "with blind": blind, "refused or blind": refused + blind, "refused or blind rate": rate(refused + blind)}


def write(folder, units, extra):
    """`units`: {name: report}. Writes folder/reports/<name>.json and folder/summary.json."""
    (folder / "reports").mkdir(parents=True, exist_ok=True)
    for name, rep in units.items():
        (folder / "reports" / f"{name}.json").write_text(json.dumps({"unit": name, **rep}, ensure_ascii=False), encoding="utf-8")
    reps = list(units.values())
    blind = collections.Counter()
    for rep in reps:
        blind.update(rep.get("blind", {}))
    summary = {**extra, "units": len(reps), "status": dict(collections.Counter(rep["status"] for rep in reps)), "G1": gate(reps),
               "points": dict(sum((collections.Counter(rep.get("points", {})) for rep in reps), collections.Counter())),
               **totals(reps), "blind": {k: round(v, 1) for k, v in blind.items()},
               "by unit": {name: {"status": rep["status"], "clusters": rep.get("clusters", {}), "points": rep.get("points", {})} for name, rep in units.items()}}
    (folder / "summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False), encoding="utf-8")
    return summary


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--site", default="station")
    ap.add_argument("--records", help="records of another name in .cache/terrain3 (default: the site's)")
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 4) // 2))
    ap.add_argument("--json", nargs="?", const="", help="write the reports to this folder (default .cache/terrain3/reports/<records>)")
    a = ap.parse_args()
    x0, y0, x1, y1, size = json.loads(SITES.read_text(encoding="utf-8"))[a.site]["area"]
    name = a.records or a.site
    full = a.json is not None
    verdict = str(V.ensure_site(name, a.jobs))
    jobs = [(name, (x, y, x + size, y + size), full, verdict) for y in np.arange(y0, y1, size).tolist() for x in np.arange(x0, x1, size).tolist()]
    count, kinds, sound, units = collections.Counter(), collections.Counter(), 0, {}
    with ProcessPoolExecutor(a.jobs) as ex:
        for box, what, why, by, rep in ex.map(square, jobs):
            count[what] += 1
            kinds.update(by)
            sound += what not in ("refused", "crashed") and not (by.get("street") or by.get("track"))
            print(box[:2], what, why or "")
            if full:
                units[f"{box[0]:g}_{box[1]:g}"] = {"stratum": a.site, **rep}
    print(dict(count), "faults by kind:", dict(kinds), "squares with none on streets or tracks:", sound)
    if full:
        folder = Path(a.json) if a.json else OUT / "reports" / name
        summary = write(folder, units, {"site": a.site, "records": name, "printed": {"squares": dict(count), "faults by kind": dict(kinds), "none on streets or tracks": sound},
                                        "run": stamp([OUT / f"{name}.json.gz"]), "survey verdict": Path(verdict).name})
        print("clusters:", summary["clusters"], "per km:", summary["per km"], "blind:", summary["blind"], "->", folder)


if __name__ == "__main__":
    main()
