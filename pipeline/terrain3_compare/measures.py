"""What a gate measures of a finished run beside the judge's reports (terrain3_compare/gate.py
compares two runs by it):

    python -m terrain3_compare.measures SOLVES OUT [--tiles 60_62,...] [--jobs 5] [--reports FOLDER]

SOLVES: a folder of kept solves, as the runner's cache.py keeps them: <i>_<j>.pkl of one tile, or
<name>.pkl of a block, with "tiles": [[i, j], ...] beside "r". OUT/<i>_<j>.json and .npz are written per tile:

- "land": the open land against LiDAR, on a 1 m lattice (one place is one m2): the floor of
  the land at level 0 where nothing of the solve is over it, outside survey buildings and HOUSE m
  round them, where LiDAR is not steep (under STEEP m over the 3 x 3 m round it). m2 looked at, and off by over
  0.5, 1 and 2 m. The .npz has the difference place by place. (LiDAR is the judge here, never read under a
  structure: land with a floor or a roof over it is told as "under a floor", and not judged.)
- "folds": pairs of pieces of ground that LiDAR sees and `faces.Faces` put in one patch, within NEAR_BY
  of each other, whose planes differ by over FOLD m: two levels taken for one surface.

With --reports it also judges each tile and writes the runner's report of it (<i>_<j>.json) to FOLDER.
That is for blocks: a block's own report has its routes and faults over all its tiles, and with it a tile
is judged as one solved alone is, on its own records and its own part of the mesh (`part`).

The ruler does not move with what it measures: its numbers are its own copies, not the solver's.
"""
import argparse
import collections
import json
import pickle
import types
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import shapely
from scipy.ndimage import map_coordinates
from scipy.spatial import cKDTree

from . import area, seams

RULER = 2                # told with every measure: two rulers are never compared
OFF = (0.5, 1.0, 2.0)    # m
HOUSE = 2.0              # m
STEEP = 1.0              # m
NEAR_BY = 1.5            # m
FOLD, REACH = 0.7, 5.0   # m: as faces.STEP and faces.NEAR were on 26 December 2026
AROUND = 90              # m, as the census and terrain3_compare/area.py
LAND, UNDER, NONE, HOLE = 1, 2, 3, 4  # what the lattice's "what" says: judged; under a floor or a roof; another's floor and no land; no floor at all (0: not looked at)


# ---------------------------------------------------------------- open land against LiDAR
def lidar_at(d, xy):
    """(height, spread over the 3 x 3 m round) of the records' LiDAR; NaN where it has none."""
    z = np.asarray(d["z"], float)
    pad = np.pad(z, 1, mode="edge")
    around = np.stack([pad[1 + i:pad.shape[0] - 1 + i, 1 + j:pad.shape[1] - 1 + j] for i in (-1, 0, 1) for j in (-1, 0, 1)])
    at = [xy[:, 1] - d["y0"], xy[:, 0] - d["x0"]]
    return tuple(map_coordinates(v, at, order=1, mode="nearest") for v in (z, around.max(0) - around.min(0)))


def lattice(box):
    """The middles of the tile's 1 m squares, row by row from its south-west corner."""
    n = seams.TILE
    x, y = np.meshgrid(box[0] + 0.5 + np.arange(n), box[1] + 0.5 + np.arange(n))
    return np.column_stack([x.ravel(), y.ravel()])


def over(t, xy):
    """The highest height of triangles over each point; NaN where there is none."""
    out = np.full(len(xy), -np.inf)
    if len(t):
        lo, hi = xy.min(0), xy.max(0)
        t = t[(t[:, :, :2].max(1) >= lo).all(1) & (t[:, :, :2].min(1) <= hi).all(1)]
    if len(t):
        p, g = shapely.STRtree(shapely.polygons(t[:, [0, 1, 2, 0], :2])).query(shapely.points(xy), predicate="intersects")
        a, b, c = t[g, 0], t[g, 1], t[g, 2]
        u, v, e = b[:, :2] - a[:, :2], c[:, :2] - a[:, :2], xy[p] - a[:, :2]
        det = u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
        ok = np.abs(det) > 1e-9
        r, s = (e[ok, 0] * v[ok, 1] - e[ok, 1] * v[ok, 0]) / det[ok], (u[ok, 0] * e[ok, 1] - u[ok, 1] * e[ok, 0]) / det[ok]
        np.maximum.at(out, p[ok], a[ok, 2] + r * (b[ok, 2] - a[ok, 2]) + s * (c[ok, 2] - a[ok, 2]))
    return np.where(np.isfinite(out), out, np.nan)


def land(mesh, data, box):
    """({m2 ...}, what, off): see "land" above. `off`: floor less LiDAR, NaN where not judged."""
    xy = lattice(box)
    z, spread = lidar_at(data["lidar"], xy)
    houses = shapely.union_all([shapely.make_valid(shapely.Polygon(a["rings"][0], a["rings"][1:])) for a in data["areas"] if a["kind"] == "building"]).buffer(HOUSE)
    shapely.prepare(houses)
    look = np.isfinite(z) & (spread < STEEP) & ~shapely.intersects_xy(houses, *xy.T)
    t = np.asarray(mesh.t, float).reshape(-1, 3, 3)
    level = np.array([-1 if l is None else l for l in mesh.level], int)
    ground = (level == 0) & np.array([seams.is_land(o) for o in mesh.owner], bool)
    flat = (level >= 0) | (np.asarray(mesh.kind, object) == "soffit")
    floor, top = over(t[ground], xy), over(t[flat], xy)
    what = np.zeros(len(xy), np.uint8)
    what[look] = np.where(np.isnan(floor[look]), np.where(np.isnan(over(t[level >= 0], xy[look])), HOLE, NONE), np.where(top[look] > floor[look] + 0.01, UNDER, LAND))
    off = np.where(what == LAND, floor - z, np.nan)
    hidden = np.abs(np.where(what == UNDER, floor - z, 0))
    a = np.abs(off[what == LAND])
    return {"m2": int(len(a)), **{f"over {v:g} m": int((a > v).sum()) for v in OFF}, "max": round(float(a.max()), 2) if len(a) else None,
            "under a floor m2": int((what == UNDER).sum()), "under a floor, over 1 m": int((hidden > 1).sum()), "no land m2": int((what == NONE).sum()), "no floor at all m2": int((what == HOLE).sum())}, what, off


# ---------------------------------------------------------------- folds
def plane(p, z, at):
    """The height at `at` of ground seen at points beside it (faces.plane, as it was)."""
    d = p - at
    if len(p) >= 5 and np.linalg.svd(d - d.mean(0), compute_uv=False)[-1] > 1.0:
        A = np.column_stack([d, np.ones(len(d))])
        w = np.ones(len(d))
        for _ in range(4):
            c = np.linalg.lstsq(A * w[:, None], z * w, rcond=None)[0]
            w = 1 / np.sqrt(1 + ((A @ c - z) / 0.15) ** 2)
        if np.hypot(*c[:2]) < 0.7:
            return float(c[2])
    return float(np.median(z))


def seen_by_atom(faces, atoms):
    """{atom: (its LiDAR points, its heights)} of a kept `Faces`, which has them by patch."""
    out = {}
    tree = shapely.STRtree(atoms)
    for have in faces.seen:
        if have is None:
            continue
        xy, z = np.asarray(have[0].data), np.asarray(have[1])
        p, k = tree.query(shapely.points(xy), predicate="within")
        for a in np.unique(k):
            m = p[k == a]
            out[int(a)] = (xy[m], z[m])
    return out


def folds(faces, boxes):
    """[{step, m, at, gap, touching}] of the pairs whose widest step lies in one of the boxes."""
    atoms, of = np.asarray(faces.tree.geometries, object), np.asarray(faces.of)
    seen = seen_by_atom(faces, atoms)
    trees = {k: cKDTree(v[0]) for k, v in seen.items()}
    out = []
    for a, b in zip(*shapely.STRtree(atoms).query(atoms, predicate="dwithin", distance=NEAR_BY)):
        a, b = int(a), int(b)
        if a >= b or of[a] != of[b] or a not in seen or b not in seen:
            continue
        near = shapely.intersection(atoms[a].boundary, atoms[b].buffer(NEAR_BY))
        steps, where = [], []
        for part in shapely.get_parts(shapely.line_merge(near) if near.geom_type == "MultiLineString" else near):
            if part.geom_type != "LineString" or part.length <= 0:
                continue
            for s in np.arange(min(1.0, part.length / 2), part.length, 2.0):
                p = shapely.get_coordinates(shapely.line_interpolate_point(part, s))[0]
                side = [plane(seen[k][0][i], seen[k][1][i], p) for k in (a, b) for i in [trees[k].query_ball_point(p, REACH)] if i]
                if len(side) == 2:
                    steps.append(abs(side[0] - side[1]))
                    where.append(p)
        steps = np.array(steps)
        wide = steps > FOLD
        if len(steps) and wide.sum() * 2.0 >= min(2.0, near.length) and wide.mean() > 0.1:
            at = where[int(steps.argmax())]
            if any(x0 <= at[0] < x1 and y0 <= at[1] < y1 for x0, y0, x1, y1 in boxes):
                out.append({"step": round(float(steps.max()), 2), "m": round(float(2.0 * wide.sum()), 1), "at": [round(float(v), 1) for v in at],
                            "gap": round(float(shapely.distance(atoms[a], atoms[b])), 2), "touching": bool(shapely.intersection(atoms[a], atoms[b]).length > 0.05)})
    return sorted(out, key=lambda f: -f["step"])


# ---------------------------------------------------------------- one tile of a block
def part(r, key, box, data):
    """A tile's own part of a block's result, as the reports read a tile solved alone: the
    mesh cut at the tile's edges, and what is told by place or by metres told for the tile.
    A blind route is known only by the ways it came from, so its metres here are those ways' own."""
    from terrain3 import build
    m = r.mesh
    whole = seams.TileMesh(0, 0, np.asarray(m.t, float) + [*seams.ORIGIN, 0], m.owner, m.kind, m.level)
    mine = seams.cut(whole, [key])[key]
    out = types.SimpleNamespace(**vars(r))
    t = mine.t - [*seams.ORIGIN, 0]
    out.mesh = types.SimpleNamespace(t=t, owner=list(mine.owner), kind=list(mine.kind), level=[int(l) if f else None for f, l in zip(mine.floor, mine.level)])
    cell = shapely.box(*box)
    out.status = build.status(r.found, [], r.absent, cell)
    lines = {x["id"]: shapely.LineString(np.asarray(x["pts"])[:, :2]) for x in [*data["ways"], *data["rails"]] if len(x["pts"]) > 1}
    out.blind = []
    for rid, v in r.status.items():
        if v["status"] == "blind":
            inside = [g for w in v["sources"] if w in lines for g in [lines[w].intersection(cell)] if g.length > 0]
            v = {**v, "inside": round(sum(g.length for g in inside), 1)}
            at = max(inside, key=lambda g: g.length).interpolate(0.5, normalized=True).coords[0] if inside else v["at"]
            out.status[rid] = v
            out.blind.append((rid, v["mode"], v["length"], v["inside"], v["why"], *(round(float(c), 1) for c in at[:2])))
        elif v["status"] == "not drawn" and ("pieces" in v or rid not in out.status):
            # (What the build kept with its blind routes, and so is not in `found`: by its own pieces, or its ways'.)
            of = [shapely.LineString(p) for p in v["pieces"] if len(p) > 1] if "pieces" in v else [lines[w] for w in v["sources"] if w in lines]
            out.status[rid] = {**v, "inside": round(sum(g.intersection(cell).length for g in of), 1)}
    return out


def judge(r, data, box):
    """The report the runner's cache.py writes of a tile (its judge, less its timings)."""
    from terrain3.expect import judge as judged_, unsurveyed
    from terrain3.oracle import Mesh
    m = Mesh(r.mesh.t, r.mesh.owner)
    judged = judged_(data, [box], m, m)
    found = area.scored([p for p in judged["problems"] if p.mesh != "render"], r)
    return {**area.report(data, [box], r, judged, found, unsurveyed(data, [box], m, area.service(r))), "box": list(box)}


def records(key, index, verdict=None):
    """A tile's records at AROUND m, as the census reads them."""
    from terrain3.build import restrict
    from terrain3.spikes import records as R
    tile = R.tile_box(*key, index)
    m = AROUND
    box = [int(np.floor(tile[0] - m)), int(np.floor(tile[1] - m)), int(np.ceil(tile[2] + m)), int(np.ceil(tile[3] + m))]
    data = restrict(R.read_box(box, chosen=R.picked([tile[0] - m - 2, tile[1] - m - 2, tile[2] + m + 2, tile[3] + m + 2])), box)
    if verdict:
        from terrain3.verdict import attach
        attach(data, verdict, box)
    return data, tile


def strata():
    """{tile: its test region} for the reports. Some regions share tiles: each has the first region that
    lists it, as the runner's cache.py takes R1 before R2 and before any other."""
    from .photo_drawn import REGIONS, tiles
    out = {}
    for r in REGIONS:
        for i, j in tiles(r):
            out.setdefault(f"{i}_{j}", r)
    return out


def tiles_of(name, kept):
    return [tuple(map(int, t)) for t in kept["tiles"]] if "tiles" in kept else [tuple(map(int, name.split("_")))]


def one(job):
    """Measures a kept solve: [(tile, status)]."""
    path, out, only, reports, verdict, where = job
    from terrain3.spikes import records as R
    kept = pickle.loads(Path(path).read_bytes())
    index = json.loads((R.MAP / "index.json").read_text(encoding="utf-8"))
    told = []
    for key in tiles_of(Path(path).stem, kept):
        name = "%d_%d" % key
        if only and name not in only:
            continue
        if "error" in kept:
            rep, rec = {"status": "refused", "cls": kept.get("cls"), "why": kept["error"]}, {"status": "refused", "why": kept["error"]}
        else:
            r = kept["r"]
            if not len(getattr(getattr(r, "mesh", None), "t", ())):
                raise ValueError(f"{path}: no mesh in it: only a full solve is measured")
            data, box = records(key, index, verdict if reports else None)
            mine = part(r, key, box, data) if "tiles" in kept else r
            metres, what, off = land(mine.mesh, data, box)
            found = folds(r.faces, [box])
            sha = kept.get("extra", {}).get("mesh sha") or area.digest(r)
            rec = {"status": "ok", "mesh sha": sha, "box": box, "land": metres, "folds": {"pairs": len(found), "m": round(sum(f["m"] for f in found), 1), "list": found}}
            np.savez_compressed(Path(out) / f"{name}.npz", what=what, off=off.astype(np.float32))
            rep = {**judge(mine, data, box), "mesh sha": sha} if reports else None
        if reports:
            (Path(reports) / f"{name}.json").write_text(json.dumps({"unit": name, **rep, "stratum": where.get(name)}, ensure_ascii=False), encoding="utf-8")
        (Path(out) / f"{name}.json").write_text(json.dumps({"unit": name, "ruler": RULER, "solve": Path(path).stem, **rec}, ensure_ascii=False), encoding="utf-8")
        told.append((name, rec["status"], rec.get("land", {}).get("over 1 m"), rec.get("folds", {}).get("pairs")))
    return told


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("solves", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--tiles", help="only these, i_j,...")
    ap.add_argument("--jobs", type=int, default=5)
    ap.add_argument("--reports", type=Path, help="judge each tile too, and write its report to this folder")
    a = ap.parse_args()
    files = sorted(a.solves.glob("*.pkl"))
    only = set(a.tiles.split(",")) if a.tiles else None
    if only:
        files = [f for f in files if f.stem in only or "-" in f.stem or not f.stem.replace("_", "").isdigit()]
    if not files:
        raise SystemExit(f"no kept solve in {a.solves}")
    a.out.mkdir(parents=True, exist_ok=True)
    verdict, where = None, {}
    if a.reports:
        from terrain3.verdict import ensure_store
        a.reports.mkdir(parents=True, exist_ok=True)
        verdict = str(ensure_store(a.jobs))
        where = strata()
    done = set()
    with ProcessPoolExecutor(a.jobs) as ex:
        for fu in as_completed([ex.submit(one, (str(f), str(a.out), only, a.reports and str(a.reports), verdict, where)) for f in files]):
            for name, *said in fu.result():
                if name in done:
                    raise SystemExit(f"{name} is in two of the kept solves: measure them into two folders")
                done.add(name)
                print(len(done), name, *said, flush=True)
    if only and only - done:
        raise SystemExit(f"not in {a.solves}: {sorted(only - done)}")


if __name__ == "__main__":
    main()
