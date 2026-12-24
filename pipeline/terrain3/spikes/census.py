"""Spike (c) of docs/terrain-v3-city.md: today's window solver on ~300 tiles drawn from
the whole map, for the classes of refusal and crash, the cost and size of a tile, and the
faults per km by kind.

    python -m terrain3.spikes.census sample        # fixtures/terrain3_spikes.json["census"]
    python -m terrain3.spikes.census run --out NAME [--jobs 20] [--only 60_62,...]
    python -m terrain3.spikes.census sample --set g1   # ["g1"]: gate G1's fresh and wide tiles
    python -m terrain3.spikes.census run --set g1 --out NAME       # the fresh tiles, at 90 m
    python -m terrain3.spikes.census run --set g1wide --out NAME   # census tiles at 300 m

The sample is stratified from features of the built map (V1) and the survey store: they
choose tiles, never heights. Results: one line per tile in .cache/terrain3/census/NAME/out.jsonl,
its faults uncapped, and a report per tile as terrain3_compare/area.py writes them
(NAME/reports/, NAME/summary.json). The first run's out.jsonl, its fault lists capped at
200, stays where it was, in .cache/terrain3/census/.
"""
import argparse
import collections
import gzip
import json
import os
import random
import tempfile
import time
import traceback
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import shapely

from terrain3_compare import area

from .. import sources as S
from . import records as R

MAP = R.MAP
FIXTURE = S.HERE.parent / "fixtures" / "terrain3_spikes.json"
OUT = S.OUT / "census"
AROUND = 90  # m, as terrain3_compare/area.py
FOOT = {"footway", "steps", "path", "pedestrian", "cycleway", "corridor"}
SEED = 20261222
QUOTA = {"dense centre": 45, "residential": 45, "suburban": 45, "rail": 38, "tram on structures": 22,
         "river and streams": 30, "steep slopes and stairs": 30, "forest and fields": 22, "coverage edge": 23}
R1 = {(i, j) for i in range(58, 66) for j in range(59, 67)}
G1_SEED = 20261223  # gate G1's draws (sample --set g1)
FRESH = 100  # new tiles at AROUND
WIDE, WIDE_TILES = 300, 60  # census tiles again at a WIDE m margin


def _feature(key):
    d = json.loads((MAP / "tiles" / f"{key}.json").read_text(encoding="utf-8"))
    area = lambda kinds: sum(shapely.Polygon(p[0], p[1:]).area for k, polys in d.get("areas", {}).items() if k in kinds for p in polys if len(p[0]) > 2)
    rails = collections.Counter(r["kind"] for r in d.get("rails", []))
    st = collections.Counter(s["kind"] for s in d.get("structures", []))
    return {"key": key, "buildings": len(d.get("buildings", [])), "rail": rails.get("rail", 0), "tram": rails.get("tram", 0),
            "bridges": st.get("bridge", 0), "tunnels": st.get("tunnel", 0), "flights": len(d.get("flights", [])),
            "water": area({"water", "river", "riverbank"}), "wild": area({"forest", "wood", "farmland", "meadow", "grass", "scrub", "farm"}),
            "kinds": sorted(d.get("areas", {}))}


def _covered(boxes):
    """Share of a 10 m lattice with LiDAR, per box."""
    import sys
    sys.path.insert(0, str(S.HERE.parent))
    import ipr_lidar
    at, _ = ipr_lidar.sampler(ipr_lidar.CACHE, S.Frame(R.BBOX).crs)
    out = []
    for b in boxes:
        gx, gy = np.meshgrid(np.linspace(b[0] + 2, b[2] - 2, 25), np.linspace(b[1] + 2, b[3] - 2, 25))
        z = np.asarray(at(gx, gy), float)
        ok = np.isfinite(z)
        out.append((float(ok.mean()), float(np.nanmax(z) - np.nanmin(z)) if ok.any() else 0.0))
    return out


def strata(jobs=24):
    """The sampler's strata: {stratum: sorted tile keys} over the solvable tiles (full LiDAR on
    the 25 x 25 lattice and at least 20 ZPS lines), R1 left out; also the map's index and the
    number of solvable tiles, R1 in."""
    index = json.loads((MAP / "index.json").read_text(encoding="utf-8"))
    keys = [f"{i}_{j}" for i, j, *_ in index["tiles"]]
    with ProcessPoolExecutor(jobs) as ex:
        feats = list(ex.map(_feature, keys, chunksize=64))
        boxes = [R.tile_box(*map(int, k.split("_")), index) for k in keys]
        parts = [boxes[n:n + 200] for n in range(0, len(boxes), 200)]
        cov = [c for part in ex.map(_covered, parts) for c in part]
    # (The survey's own coverage: ZPS lines in the store, by tile.)
    zps = collections.Counter()
    frame = S.Frame(R.BBOX)
    for name, d in R._packs().items():
        if "_DI." in name or not len(d["bounds"]):
            continue
        mid = frame.from_jtsk(np.column_stack([(d["bounds"][:, 0] + d["bounds"][:, 2]) / 2, (d["bounds"][:, 1] + d["bounds"][:, 3]) / 2, np.zeros(len(d["bounds"]))]))
        i = np.floor((mid[:, 0] + index["origin"][0]) / index["tile"]).astype(int)
        j = np.floor((mid[:, 1] + index["origin"][1]) / index["tile"]).astype(int)
        zps.update(f"{a}_{b}" for a, b in zip(i.tolist(), j.tolist()))
    full = {}
    for f, (share, relief) in zip(feats, cov):
        f["lidar"], f["relief"], f["zps"] = share, relief, zps.get(f["key"], 0)
        full[f["key"]] = f
    ok = lambda f: f["lidar"] == 1.0 and f["zps"] >= 20
    covered = {k for k, f in full.items() if ok(f)}

    def stratum(f):
        i, j = map(int, f["key"].split("_"))
        if any(f"{i + a}_{j + b}" not in covered for a in (-1, 0, 1) for b in (-1, 0, 1)):
            return "coverage edge"
        if f["water"] > 0.05 * 62500:
            return "river and streams"
        if f["tram"] and f["bridges"]:
            return "tram on structures"
        if f["rail"]:
            return "rail"
        if f["relief"] > 25 or f["flights"] >= 3:
            return "steep slopes and stairs"
        if f["buildings"] <= 3 and f["wild"] > 0.5 * 62500:
            return "forest and fields"
        return None
    rest = [full[k] for k in covered if stratum(full[k]) is None]
    b = np.array([f["buildings"] for f in rest])
    hi, lo = np.percentile(b, 80), np.percentile(b, 40)
    groups = collections.defaultdict(list)
    for k in sorted(covered):
        if tuple(map(int, k.split("_"))) in R1:
            continue
        f = full[k]
        s = stratum(f) or ("dense centre" if f["buildings"] >= hi else "residential" if f["buildings"] >= lo else "suburban")
        groups[s].append(k)
    return groups, index, len(covered)


def draw(groups, quota, seed):
    rng = random.Random(seed)
    return {s: sorted(rng.sample(groups[s], min(n, len(groups[s])))) for s, n in quota.items()}


def scaled(n):
    """QUOTA scaled to n tiles, the remainders to the largest fractions (ties in QUOTA's order)."""
    total = sum(QUOTA.values())
    exact = {s: q * n / total for s, q in QUOTA.items()}
    out = {s: int(v) for s, v in exact.items()}
    for s in sorted(QUOTA, key=lambda s: -(exact[s] - out[s]))[:n - sum(out.values())]:
        out[s] += 1
    return out


def sample(jobs=24):
    groups, index, covered = strata(jobs)
    chosen = draw(groups, QUOTA, SEED)
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8")) if FIXTURE.exists() else {}
    fixture["census"] = {"seed": SEED, "built map": index["built"], "rule": "terrain3/spikes/census.py sample",
                         "strata sizes": {s: len(groups[s]) for s in QUOTA}, "covered tiles": covered, "tiles": chosen}
    FIXTURE.write_text(json.dumps(fixture, indent=1, ensure_ascii=False), encoding="utf-8")
    print({s: (len(groups[s]), len(c)) for s, c in chosen.items()}, "covered", covered, "of", len(index["tiles"]))


def sample_g1(jobs=24):
    """Gate G1's tiles beside the census: FRESH new ones drawn as the census was (its strata
    and proportions, a seed of their own, none of the census's tiles), and WIDE of the census's
    own tiles again at a WIDE m margin, a stratified draw. The census itself is left as it is."""
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    census = fixture["census"]
    groups, index, covered = strata(jobs)
    # (The same sampler on the same map must give the census back, or "fresh" means nothing.)
    if draw(groups, QUOTA, census["seed"]) != census["tiles"]:
        raise SystemExit("the strata no longer give the census's tiles: the map or the survey changed")
    taken = {k for ks in census["tiles"].values() for k in ks}
    fresh = draw({s: [k for k in ks if k not in taken] for s, ks in groups.items()}, scaled(FRESH), G1_SEED)
    wide = draw(census["tiles"], scaled(WIDE_TILES), G1_SEED)
    fixture["g1"] = {"seed": G1_SEED, "built map": index["built"], "rule": "terrain3/spikes/census.py sample --set g1",
                     "about": "Gate G1: 'fresh' are new tiles drawn as the census was (its strata and proportions, "
                              "R1 and the census's tiles left out) at the census's 90 m margin; 'wide' are census "
                              "tiles again at the margin given per entry (run --set g1 or --set g1wide)",
                     "strata sizes": {s: len(groups[s]) for s in QUOTA}, "covered tiles": covered,
                     "fresh": fresh, "wide": {s: [{"tile": k, "margin": WIDE} for k in ks] for s, ks in wide.items()}}
    FIXTURE.write_text(json.dumps(fixture, indent=1, ensure_ascii=False), encoding="utf-8")
    print("fresh", {s: len(c) for s, c in fresh.items()}, "wide", {s: len(c) for s, c in wide.items()})


def tiles(which):
    """[(key, stratum, margin)] of a set: 'census', or G1's 'g1' (fresh) or 'g1wide'."""
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    part = fixture["census"]["tiles"] if which == "census" else fixture["g1"]["fresh" if which == "g1" else "wide"]
    return [(e, s, AROUND) if isinstance(e, str) else (e["tile"], s, e["margin"]) for s, es in part.items() for e in es]


def kind(route, streets):
    if "/edge" in route:
        return "platform edge"
    way = streets.get(route.split("#")[0])
    return "track" if way is None else "footpath" if way in FOOT else "street"


def one(job):
    key, stratum, chosen, margin, verdict = job
    from terrain3.build import restrict, solve_window
    from terrain3.corridors import Unresolved
    from terrain3.expect import judge, unsurveyed
    from terrain3.fit import Infeasible
    from terrain3.oracle import Mesh
    from terrain3 import payload
    index = json.loads((MAP / "index.json").read_text(encoding="utf-8"))
    i, j = map(int, key.split("_"))
    tile = R.tile_box(i, j, index)
    box = [int(np.floor(tile[0] - margin)), int(np.floor(tile[1] - margin)), int(np.ceil(tile[2] + margin)), int(np.ceil(tile[3] + margin))]
    rec = {"tile": key, "stratum": stratum, **({"margin": margin} if margin != AROUND else {})}
    t0 = time.perf_counter()
    try:
        data = restrict(R.read_box(box, chosen=chosen), box)
        from terrain3.verdict import attach
        attach(data, verdict, box)  # (the survey verdict, read from the store's product: no change to what is solved or judged)
        rec["read s"] = round(time.perf_counter() - t0, 1)
        t1 = time.perf_counter()
        r = solve_window(data, [tile], log=lambda *a: None)
        rec["solve s"] = round(time.perf_counter() - t1, 1)
        rec["ms"] = r.ms
    except (Unresolved, Infeasible) as e:
        rec.update(status="refused", cls=type(e).__name__, why=str(e)[:400], **{"read s": rec.get("read s")})
        return rec
    except Exception as e:
        rec.update(status="crash", cls=type(e).__name__, why=str(e)[:400], where=traceback.format_exc()[-1500:])
        return rec
    try:
        m = Mesh(r.mesh.t, r.mesh.owner)
        judged = judge(data, [tile], m, m)
        found = area.scored([p for p in judged["problems"] if p.mesh != "render"], r)  # (not what isn't drawn)
        streets = {w["id"]: w["tags"].get("highway") for w in data["ways"]}
        rec["faults"] = dict(collections.Counter(kind(p.route, streets) for p in found))
        rec["checks"] = dict(collections.Counter(f"{kind(p.route, streets)} {p.check}" for p in found))
        rec["fault list"] = [[p.route, p.check, *map(lambda v: round(float(v), 2), p.at[:3])] for p in found]
        served = unsurveyed(data, [tile], m, area.service(r))  # (judged apart: unsurveyed track is no fault)
        rep = area.report(data, [tile], r, judged, found, served)
        rec["unsurveyed track"] = {k: v for k, v in rep["unsurveyed track"].items() if k != "features"}
        rec["clusters"], rec["blind"] = rep["clusters"], rep["blind"]
        cell = shapely.box(*tile)
        rec["km"] = {k: round(sum(shapely.LineString(w["pts"][:, :2]).intersection(cell).length for w in data["ways"]
                                  if len(w["pts"]) > 1 and (w["tags"].get("highway") in FOOT) == (k == "footpath") and "highway" in w["tags"]) / 1000, 3)
                     for k in ("footpath", "street")}
        with tempfile.TemporaryDirectory() as tmp:
            sizes, (t, owner, kinds) = payload.write(Path(tmp), r, data, [tile], index["tile"], index)
            rec["payload sha"] = area.files_sha(Path(tmp))
        rec["bytes"] = sizes.get(key)
        rec["mesh sha"] = area.digest(r)
        from terrain3.build import embanked
        rec["embankment"] = embanked(r, shapely.box(*tile))  # (land against deck where solid under it)
        from terrain3.build import crests
        rec["steps"] = crests(r, shapely.box(*tile))  # (wall or kerb by the surveyed line, and steps on none)
        rec["triangles"] = int(len(t))
        rec["status"] = rep["status"]  # (a fallback route is a fault too)
        rec["report"] = {**rep, "stratum": stratum, "box": tile, **({"margin": margin} if margin != AROUND else {}), "cost": {"read s": rec["read s"], "solve s": rec["solve s"], "ms": r.ms}, "bytes": rec["bytes"],
                         "mesh sha": rec["mesh sha"], "payload sha": rec["payload sha"]}
    except Exception as e:
        rec.update(status="crash after solve", cls=type(e).__name__, why=str(e)[:400], where=traceback.format_exc()[-1500:])
    rec["total s"] = round(time.perf_counter() - t0, 1)
    return rec


def run(jobs, only=None, name=None, which="census"):
    todo = [x for x in tiles(which) if not only or x[0] in only]
    folder = OUT / name if name else OUT
    folder.mkdir(parents=True, exist_ok=True)
    out = folder / "out.jsonl"
    done = {json.loads(l)["tile"] for l in out.read_text(encoding="utf-8").splitlines()} if out.exists() and not only else set()
    todo = [x for x in todo if x[0] not in done]
    index = json.loads((MAP / "index.json").read_text(encoding="utf-8"))
    from terrain3.verdict import ensure_store
    verdict = str(ensure_store(jobs))
    print(len(todo), "tiles to do; survey verdict", verdict, flush=True)
    with ProcessPoolExecutor(jobs) as ex, out.open("a", encoding="utf-8") as f:
        futs = {}
        for k, s, m in todo:
            i, j = map(int, k.split("_"))
            tb = R.tile_box(i, j, index)
            box = [tb[0] - m - 2, tb[1] - m - 2, tb[2] + m + 2, tb[3] + m + 2]
            futs[ex.submit(one, (k, s, R.picked(box), m, verdict))] = k
        for n, fu in enumerate(as_completed(futs), 1):
            try:
                rec = fu.result()
            except Exception as e:  # (a worker that died)
                rec = {"tile": futs[fu], "status": "crash", "cls": type(e).__name__, "why": str(e)[:400]}
            rep = rec.pop("report", None)
            if name:
                # (A tile that didn't solve is told as the area's squares are: refused or crashed.)
                rep = rep or {"stratum": rec.get("stratum"), "status": "refused" if rec["status"] == "refused" else "crashed",
                              **{k: rec[k] for k in ("margin", "cls", "why", "where") if k in rec}}
                (folder / "reports").mkdir(exist_ok=True)
                (folder / "reports" / f"{rec['tile']}.json").write_text(json.dumps({"unit": rec["tile"], **rep}, ensure_ascii=False), encoding="utf-8")
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()
            print(n, rec["tile"], rec["status"], rec.get("cls", ""), rec.get("total s", ""), flush=True)
    if name:
        summarise(folder, which)


def summarise(folder, which="census"):
    """folder/summary.json from every report in folder/reports, by stratum too."""
    units = {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in sorted((folder / "reports").glob("*.json"))}
    units = {k: {x: y for x, y in v.items() if x != "unit"} for k, v in units.items()}
    strata = collections.defaultdict(list)
    for v in units.values():
        strata[v.get("stratum")].append(v)
    s = area.write(folder, units, {"census": str(FIXTURE.name), **({"set": which} if which != "census" else {}), "run": area.stamp([]),
                                    "by stratum": {k: {"tiles": len(v), "status": dict(collections.Counter(x["status"] for x in v)), **area.totals(v)} for k, v in sorted(strata.items())}})
    print(s["status"], "clusters:", s["clusters"], "per km:", s["per km"], "blind:", s["blind"], "G1:", s["G1"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["sample", "run"])
    ap.add_argument("--jobs", type=int, help="workers (20 for run, 24 for sample)")
    ap.add_argument("--only")
    ap.add_argument("--out", help="the run's folder in .cache/terrain3/census/, with a report per tile (needed for run)")
    ap.add_argument("--set", default="census", choices=["census", "g1", "g1wide"],
                    help="the census's 300 tiles; G1's fresh tiles (g1) or census tiles at a wide margin (g1wide); sample: census or g1 (both of G1's)")
    a = ap.parse_args()
    if a.what == "sample":
        if a.set == "g1wide":
            ap.error("sample --set g1 draws both of G1's sets")
        (sample_g1 if a.set == "g1" else sample)(a.jobs or 24)
    elif not a.out:
        ap.error("run needs --out NAME")
    else:
        run(a.jobs or 20, set(a.only.split(",")) if a.only else None, a.out, a.set)
