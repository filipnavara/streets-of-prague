"""Which of two runs' floors is nearer IPR's photo mesh, by area: the judge of `gate.py --rule floors`.

    python -m terrain3_compare.photo_nearer draw SOLVES FLOORS [--jobs 3]
    python -m terrain3_compare.photo_nearer BEFORE AFTER OUT.json [--sets regions,...] [--jobs 3]

`draw` writes the top floors of a folder of kept solves (as measures.py takes them) to FLOORS: <i>_<j>.npy, and
beside it <i>_<j>.json, which says of which mesh it is. Floors that do not say so, or are of another
mesh than the run's report, are refused: they would be judged as this run's, and are not.

BEFORE and AFTER are runs as gate.py reads them, each with its top floors drawn ("floors": a 0.25 m grid of
the highest floor per tile). Every tile of a set whose top floors differ is read cell by cell:

- a cell counts as moved where the two floors differ by over DIFF, or only one run has a floor;
- the photo mesh can judge a cell where it has a height, is flat (its spread over the 3 x 3 cells round it
  under FLAT) and is at most COVER over the higher of the two floors. Higher is a tree, a car or a roof, or
  both floors are too low: nobody can tell which, so nothing is said;
- a floor is nearer where it lies within FIT of the mesh and the other is further off by over MARGIN; "even"
  where both lie as well; "both off" where neither is within FIT. A run with no floor there is infinitely far.
  Swapping the two runs swaps the answer and changes nothing else;
- the area over FAR off is counted over all cells the mesh can judge, moved or not, before and after.

The mesh is no input of the solver. It is the top of everything: it says nothing of a floor under another, in a
tunnel or a subway, and next to nothing under a building's outline. That is told as "cannot be judged".

Classes come from the survey, the first that holds a cell: under a building's outline; deck (a transport area
over ground); track (TRACK m round a surveyed rail that lies within RAIL of either run's top floor: a tunnel under
a street makes it no track); street; footpath (paving, or WALK m round a mapped path); land, which is all the rest.

OUT.json has for each set and tile the m2 by class (`summed` adds them), by how far the floors are apart, the places
where the new floor is worse, and those of decks, streets and tracks that moved where the mesh cannot judge ("unseen"). `spread` draws the solves again: a block's tiles are one solve, so the unit is what was
solved together in either run, not the tile.
"""
import argparse
import hashlib
import json
import pickle
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import shapely
from scipy import ndimage

CELL = 0.25     # m, as photo.CELL
DIFF = 0.1      # m: floors less apart than this are the same floor
FIT = 0.3       # m
MARGIN = 0.05   # m
COVER = 0.8     # m (photo.VEHICLE_LOW: the lowest car's roof)
FLAT = 0.35     # m
FAR = 1.0       # m: the owner's "over 1 m off"
WORSE = 0.5     # m: a place where the new floor is further off by more than this is listed
PLACE = 1.0     # m2: ... from this size on
TRACK, RAIL, WALK = 1.35, 3.0, 1.0  # m
LIMITS = {"differ": DIFF, "fit": FIT, "margin": MARGIN, "cover": COVER, "flat": FLAT, "far": FAR, "worse": WORSE, "place m2": PLACE, "cell": CELL}
CLASSES = ("track", "street", "footpath", "deck", "land", "building")
FIRST = ("building", "deck", "track", "street", "footpath")  # the first that holds a cell has it; land has the rest
HIDDEN = ("track", "street", "deck")  # the classes whose places are told where the mesh cannot judge
SAID = ("new nearer", "old nearer", "even", "both off", "not judged")
SIZES = (0.25, 0.5, 1.0, 3.0)  # m apart: up to each, and over the last
APART = ("to 0.25 m", "to 0.5 m", "to 1 m", "to 3 m", "over 3 m", "one has no floor")
DRIVEN = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "service", "living_street", "motorway_link", "trunk_link", "primary_link", "secondary_link", "tertiary_link", "road", "busway", "track"}
TRANSPORT = ("road", "rail", "bridge", "tram", "pavement", "median")


# ---------------------------------------------------------------- cell by cell
def usable(old, new, seen):
    """Where the mesh `seen` can judge two floors (grids; NaN: nothing there)."""
    fill = lambda v: np.where(np.isfinite(seen), seen, v)
    spread = ndimage.maximum_filter(fill(1e5), 3, mode="nearest") - ndimage.minimum_filter(fill(-1e5), 3, mode="nearest")
    with np.errstate(invalid="ignore"):
        return np.isfinite(seen) & (spread < FLAT) & (seen - np.fmax(old, new) <= COVER)


def errors(old, new, seen):
    """How far each floor is from the mesh; infinite where there is no floor."""
    return tuple(np.where(np.isnan(f), np.inf, np.abs(f - seen)) for f in (old, new))


def moved(old, new):
    with np.errstate(invalid="ignore"):
        return (np.abs(old - new) > DIFF) | (np.isnan(old) != np.isnan(new))


def judge(old, new, seen, ok):
    """What the mesh says of each cell: an index of SAID."""
    a, b = errors(old, new, seen)
    with np.errstate(invalid="ignore"):
        gain = np.where(np.isinf(a) & np.isinf(b), 0.0, a - b)
    best = np.minimum(a, b)
    out = np.full(np.shape(old), 4)
    out[ok & (best > FIT)] = 3
    fits = ok & (best <= FIT)
    out[fits] = 2
    out[fits & (gain > MARGIN)] = 0
    out[fits & (gain < -MARGIN)] = 1
    return out


def apart(old, new):
    """An index of APART for each cell."""
    d = np.abs(old - new)
    return np.where(np.isnan(d), len(SIZES) + 1, np.digitize(d, SIZES, right=True))


def of_tile(old, new, seen, classes, box=(0.0, 0.0)):
    """A tile's m2 by class, its places, and those nobody can judge. `classes(k)`: the class (an index of CLASSES) of the cells `k`."""
    m2 = CELL ** 2
    old, new, seen = (np.where(np.isfinite(v), v, np.nan).astype(float) for v in (old, new, seen))
    ok, gone = usable(old, new, seen), moved(old, new)
    a, b = errors(old, new, seen)
    far = ok & ((a > FAR) | (b > FAR))
    k = np.flatnonzero(gone | far)
    cls = np.full(old.shape, -1)
    cls.ravel()[k] = classes(k)
    said, size = judge(old, new, seen, ok), apart(old, new)
    with np.errstate(invalid="ignore"):
        worse = ok & gone & (b - a > WORSE)
        hidden = ~ok & gone & ~(np.abs(new - old) <= WORSE)
    out, places, unseen = {}, [], []

    def spots(where):
        ids, n = ndimage.label(where, np.ones((3, 3)))
        got = (np.nonzero(ids == q) for q in range(1, n + 1))
        return [g for g in got if len(g[0]) * m2 >= PLACE]
    middle = lambda j, i: [round(box[0] + (i + 0.5) * CELL, 1), round(box[1] + (j + 0.5) * CELL, 1)]
    for c, name in enumerate(CLASSES):
        here = cls == c
        if not here.any():
            continue
        at = here & gone
        by = np.zeros((len(APART), len(SAID)), int)
        np.add.at(by, (size[at], said[at]), 1)
        over = lambda e, w=True: float((here & ok & w & (e > FAR)).sum() * m2)
        out[name] = {"differs": float(at.sum() * m2), **{s: float(by[:, i].sum() * m2) for i, s in enumerate(SAID)}, "by size": {s: [float(v * m2) for v in by[i]] for i, s in enumerate(APART) if by[i].any()},
                     "over 1 m": [over(a), over(b)], "over 1 m, where they differ": [over(a, at), over(b, at)],
                     "newly over 1 m": over(b, (a <= FAR)), "newly over 1 m, by under 0.1 m": over(b, (a <= FAR) & (b - a <= DIFF))}
        for j, i in spots(worse & here):
            w = int(np.argmax(np.where(np.isinf(b[j, i]), 1e6, b[j, i])))
            mid = lambda e: None if np.isinf(e := float(np.median(e[j, i]))) else round(e, 2)
            places.append({"class": name, "m2": round(len(j) * m2, 1), "at": middle(j[w], i[w]), "off before": mid(a), "off now": mid(b)})
        for j, i in spots(hidden & here) if name in HIDDEN else ():
            up = np.median((new - old)[j, i])
            unseen.append({"class": name, "m2": round(len(j) * m2, 1), "at": middle(j[0], i[0]), "up": None if np.isnan(up) else round(float(up), 2)})
    return out, *(sorted(p, key=lambda p: -p["m2"]) for p in (places, unseen))


# ---------------------------------------------------------------- sums
def summed(tiles):
    """{class: its numbers over tiles}, the classes the mesh was asked about at all."""
    out = {}
    for t in tiles:
        for c, n in t["classes"].items():
            s = out.setdefault(c, {})
            for k, v in n.items():
                if k == "by size":
                    d = s.setdefault(k, {})
                    for z, w in v.items():
                        d[z] = [x + y for x, y in zip(d.get(z, [0.0] * len(SAID)), w)]
                elif isinstance(v, list):
                    s[k] = [x + y for x, y in zip(s.get(k, [0.0] * len(v)), v)]
                else:
                    s[k] = s.get(k, 0.0) + v
    return out


def units(tiles):
    """[[tile]]: the tiles solved together in either run (`solved`: the solve's name in each)."""
    up = {}

    def root(x):
        while up.setdefault(x, x) != x:
            x = up[x]
        return x
    for t, v in tiles.items():
        for side, name in enumerate(v["solved"]):
            up[root(("tile", t))] = root((side, name))
    out = {}
    for t in tiles:
        out.setdefault(root(("tile", t)), []).append(t)
    return sorted(out.values())


def spread(tiles, of, draws=4000):
    """The share of the decided area where the new floor is nearer, over the solves drawn again with
    replacement: (2.5th, 97.5th percentile), or None where too few decide. `of`: the classes added."""
    w = np.array([[sum(tiles[t]["classes"].get(c, {}).get(s, 0.0) for t in u for c in of) for s in SAID[:2]] for u in units(tiles)]).reshape(-1, 2)
    if (w.sum(1) > 0).sum() < 2:
        return None
    pick = np.random.default_rng(1).integers(0, len(w), (draws, len(w)))
    s = w[pick].sum(1)
    s = s[s.sum(1) > 0]
    return tuple(float(v) for v in np.percentile(s[:, 0] / s.sum(1), (2.5, 97.5)))


# ---------------------------------------------------------------- what a cell is
def shapes(d, rails):
    """{class: geometry} of a tile's records. `rails`: points of the rails at the top."""
    A = d["areas"]
    polys = lambda f: shapely.union_all([shapely.make_valid(shapely.Polygon(a["rings"][0], a["rings"][1:])) for a in A if f(a)] or [shapely.Polygon()])
    walks = [shapely.LineString(w["pts"][:, :2]) for w in d["ways"] if len(w["pts"]) > 1 and w["tags"].get("highway") and w["tags"]["highway"] not in DRIVEN]
    return {"building": polys(lambda a: a["kind"] == "building" and a["level"] == 0), "deck": polys(lambda a: a["kind"] in TRANSPORT and a["level"] >= 1),
            "track": shapely.union_all(shapely.points(rails)).buffer(TRACK) if len(rails) else shapely.Polygon(), "street": polys(lambda a: a["kind"] in ("road", "tram", "median") and a["level"] <= 0),
            "footpath": shapely.union_all([polys(lambda a: a["kind"] == "pavement" and a["level"] <= 0), *(w.buffer(WALK) for w in walks)])}


def rails_at_the_top(d, box, floors):
    """Points each half metre of the surveyed rails near a top floor of either run (a tram's with no height too)."""
    out = [np.empty((0, 2))]
    ny, nx = floors[0].shape
    for r in d["rails"]:
        p = np.asarray(r["pts"], float)
        if r["mode"] not in ("rail", "tram") or len(p) < 2:
            continue
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))]
        q, known = np.arange(0, s[-1], 0.5), np.isfinite(p[:, 2])
        xy = np.column_stack([np.interp(q, s, p[:, i]) for i in (0, 1)])
        z = np.interp(q, s[known], p[known, 2]) if known.any() else np.full(len(q), np.nan)
        i, j = np.floor((xy[:, 1] - box[1]) / CELL).astype(int), np.floor((xy[:, 0] - box[0]) / CELL).astype(int)
        inside = (i >= 0) & (j >= 0) & (i < ny) & (j < nx)
        near = np.zeros(len(q), bool)
        with np.errstate(invalid="ignore"):
            for f in floors:
                near[inside] |= np.abs(f[i[inside], j[inside]] - z[inside]) < RAIL
        out.append(xy[near | (np.isnan(z) & (r["mode"] == "tram"))])
    return np.vstack(out)


def class_of(shape, xy):
    out = np.full(len(xy), CLASSES.index("land"))
    for name in reversed(FIRST):
        if not shape[name].is_empty:
            shapely.prepare(shape[name])
            out[shapely.intersects_xy(shape[name], *xy.T)] = CLASSES.index(name)
    return out


# ---------------------------------------------------------------- a tile, and a run
sha = lambda f: hashlib.sha256(np.ascontiguousarray(f).tobytes()).hexdigest()[:16]


def draw(job):
    """The top floors of a kept solve, each tile's with the mesh it is of: [tile]. Of a tile that was refused none is left."""
    path, out = Path(job[0]), Path(job[1])
    from terrain3.spikes import records as R
    from . import area, measures, photo
    kept, index = pickle.loads(path.read_bytes()), json.loads((R.MAP / "index.json").read_text(encoding="utf-8"))
    told = []
    for key in measures.tiles_of(path.stem, kept):
        f = out / ("%d_%d.npy" % key)
        f.unlink(missing_ok=True), f.with_suffix(".json").unlink(missing_ok=True)
        if "error" in kept:
            continue
        mesh, said = area.digest(kept["r"]), kept.get("extra", {}).get("mesh sha")
        if said not in (None, mesh):
            raise SystemExit(f"{path}: says it is mesh {said}, and holds {mesh}")
        z = photo.top(np.asarray(kept["r"].mesh.t, float), R.tile_box(*key, index)).astype(np.float32)
        np.save(f, z)
        f.with_suffix(".json").write_text(json.dumps({"mesh sha": mesh, "floor": sha(z)}), encoding="utf-8")
        told.append(f.stem)
    return told


def drawn_from(path, floor):
    """The mesh a tile's floors say they were drawn from, or None: they do not say, or were changed since."""
    f = Path(path).with_suffix(".json")
    said = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    return said.get("mesh sha") if said.get("floor") == sha(floor) else None


def one(job):
    key, before, after = job
    old, new = np.load(before), np.load(after)
    rec = {"floors": [sha(old), sha(new)], "drawn from": [drawn_from(before, old), drawn_from(after, new)], "missing photo nodes": 0, "classes": {}, "places": [], "unseen": []}
    if np.array_equal(old, new, equal_nan=True):
        return key, {**rec, "status": "same floors"}
    from terrain3 import sources as S
    from terrain3.spikes.records import BBOX, MAP
    from . import measures, photo
    d, box = measures.records(tuple(map(int, key.split("_"))), json.loads((MAP / "index.json").read_text(encoding="utf-8")))
    seen, rec["missing photo nodes"] = photo.photo(box, S.Frame(BBOX).crs)
    old, new = (np.where(np.isfinite(f), f, np.nan).astype(float) for f in (old, new))
    shape, nx = shapes(d, rails_at_the_top(d, box, (old, new))), old.shape[1]
    rec["classes"], rec["places"], rec["unseen"] = of_tile(old, new, seen, lambda k: class_of(shape, np.column_stack([box[0] + (k % nx + 0.5) * CELL, box[1] + (k // nx + 0.5) * CELL])), box)
    return key, {**rec, "status": "judged" if np.isfinite(seen).any() else "no photo mesh"}


def draw_all(argv):
    ap = argparse.ArgumentParser(prog="photo_nearer draw")
    ap.add_argument("solves", type=Path)
    ap.add_argument("floors", type=Path)
    ap.add_argument("--jobs", type=int, default=3)
    a = ap.parse_args(argv)
    files = sorted(a.solves.glob("*.pkl"))
    if not files:
        raise SystemExit(f"no kept solve in {a.solves}")
    a.floors.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(a.jobs) as ex:
        for f, told in zip(files, ex.map(draw, [(str(f), str(a.floors)) for f in files])):
            print(f.stem, *(told or ["refused: no floors"]), flush=True)


def main():
    if sys.argv[1:2] == ["draw"]:
        return draw_all(sys.argv[2:])
    from . import gate as G
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("before", type=Path)
    ap.add_argument("after", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--sets", help="only these, by a comma (all that have floors in both runs, unless given)")
    ap.add_argument("--jobs", type=int, default=3)
    a = ap.parse_args()
    only = set(a.sets.split(",")) if a.sets else None
    runs = [G.Run(p, only) for p in (a.before, a.after)]
    out = {"before": runs[0].name, "after": runs[1].name, "limits": LIMITS, "sets": {}}
    with ProcessPoolExecutor(a.jobs) as ex:
        for name in runs[1].sets:
            where = [r.floors_of(name) for r in runs]
            if name not in runs[0].sets or None in where:
                continue
            ts = sorted(set(runs[0].reports(name)) & set(runs[1].reports(name)))
            jobs = [(t, *(str(w / f"{t}.npy") for w in where)) for t in ts if all((w / f"{t}.npy").exists() for w in where)]
            got = out["sets"][name] = {}
            for t, rec in ex.map(one, jobs):
                of = [r.reports(name)[t].get("mesh sha") for r in runs]
                for run, mesh, drawn in zip(runs, of, rec["drawn from"]):
                    if drawn is None or drawn != mesh:
                        raise SystemExit(f"{run.name}, {name}/{t}: its report is of mesh {mesh}, its floors " + (f"were drawn from {drawn}" if drawn else "do not say of which mesh they are") + ": draw them again (photo_nearer draw)")
                got[t] = {**rec, "mesh sha": of, "solved": [r.measures(name).get(t, {}).get("solve", t) for r in runs]}
                print(name, len(got), "of", len(jobs), t, rec["status"], flush=True)
            for c, n in summed(got.values()).items():
                print(f"{name} {c}: {n['differs']:.0f} m2 differ; " + ", ".join(f"{s} {n[s]:.0f}" for s in SAID) + f"; over {FAR:g} m off {n['over 1 m'][0]:.0f} -> {n['over 1 m'][1]:.0f}")
    a.out.write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
