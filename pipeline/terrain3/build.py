"""A window from its survey records to solved surfaces: `solve_window`, `Result`.

The stages are in evidence.py, plan.py and fill.py; this module has their order, and every name
of theirs that the tools, the tests and the docs use as `build.NAME`. (To put another function in
one's place, as a test does, set it in the module that calls it.)"""
import argparse
import json
from pathlib import Path

import numpy as np
import shapely

from .corridors import MODES, SAME
from .evidence import BEYOND, PAST, WORST, Result, Work, contradicted, evidence, on_axis, status, ungraded
from .fill import (ADRIFT, ALONG, BESIDE, FLIGHT, REACH, STAIR, STAIRS, STOREY, adrift, afoot, below_deck, beneath, columns, crest, crests, embanked,
                   joined, land, layers, outlines, shell, solid_gap)
from .plan import (BED, CLEARANCE, CLIFF, GRADE, JOINT, LANE, LEAN, OUT_OF_LANE, SHAPE, SPARE, clear_of, grounded, group_nearest, group_rough, groups,
                   limits_of, names_mode, nearer_seen, nearest_of, off_level, passes, plan, polygons_of, rows_of, spans, surfaces, transport, voronoi)
from .sources import OUT, SITES, load


def restrict(data, box):
    """The records as if only a box of them had been read. (A way that is cut keeps its `whole`
    course: what it is, a deck or an area, is told of all of it, whatever the box holds.)"""
    x0, y0, x1, y1 = box
    window = shapely.box(*box)

    def runs(p):
        ok = (p[:, 0] >= x0) & (p[:, 0] <= x1) & (p[:, 1] >= y0) & (p[:, 1] <= y1)
        cut = np.flatnonzero(np.diff(np.r_[False, ok, False].astype(int)))
        return [p[a:b] for a, b in zip(cut[::2], cut[1::2]) if b - a > 1]

    def known(p):
        """The run's ends at the height the whole line has there: a track cut between two of
        its surveyed points is no track without a height."""
        s, ok = np.r_[0, np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))], np.isfinite(p[:, 2])
        parts = runs(np.column_stack([p, np.interp(s, s[ok], p[ok, 2]) if ok.any() else p[:, 2]]))
        for q in parts:
            q[[0, -1], 2] = q[[0, -1], 3]
        return [q[:, :3] for q in parts]
    out = {"manifest": data["manifest"]}
    # (An outline is one or it is none.)
    whole = [w for w in data["ways"] if w["tags"].get("railway") == "platform"]
    for k, items in (("rails", data["rails"]), ("ways", [w for w in data["ways"] if w["tags"].get("railway") != "platform"])):
        out[k] = []
        for r in items:
            full = dense(r["pts"])
            for n, p in enumerate((known if k == "rails" and r["mode"] == "rail" else runs)(full)):
                cut = {"whole": r.get("whole", full)} if k == "ways" and len(p) < len(full) else {}
                out[k].append({**r, "id": r["id"] if n == 0 else f"{r['id']}~{n}", "pts": p, **cut})
    out["ways"] += [w for w in whole if len(w["pts"]) > 1 and shapely.LineString(w["pts"][:, :2]).intersects(window)]
    out["rooms"] = [w for w in data.get("rooms", ()) if len(w["pts"]) > 1 and shapely.LineString(w["pts"][:, :2]).intersects(window)]
    if "tall" in data:
        out["tall"] = {w["id"]: data["tall"][w["id"].split("~")[0]] for w in out["ways"] if w["id"].split("~")[0] in data["tall"]}
    out["lines"] = [l for l in data["lines"] if shapely.LineString(l["pts"][:, :2]).intersects(window)]
    out["areas"] = [a for a in data["areas"] if shapely.Polygon(a["rings"][0]).intersects(window)]
    d = data["lidar"]
    i, j = int(x0 - d["x0"]), int(y0 - d["y0"])
    out["lidar"] = {"x0": x0, "y0": y0, "z": d["z"][j:j + int(y1 - y0) + 1, i:i + int(x1 - x0) + 1]}
    if "verdict" in data:
        # (The survey verdict, an input product: the lines kept with their stretches.)
        from .verdict import cut
        out["verdict"] = cut(data["verdict"], out, box)
    return out


def dense(p, step=5.0):
    """A line with a point at least every `step` m; the added ones have no height."""
    out = [p[0]]
    for a, b in zip(p[:-1], p[1:]):
        n = int(np.hypot(*(b - a)[:2]) // step)
        for k in range(1, n + 1):
            q = a + (b - a) * k / (n + 1)
            if len(q) > 2:
                q[2] = np.nan
            out.append(q)
        out.append(b)
    return np.array(out)


def solve_window(data, output, log=print, transport_only=False, fixed=None, past=PAST, weld=True):
    """`fixed`: transport decided by tiles solved before (terrain3/spikes/pinned.py): its
    `shifts(corridor, SHAPE)` puts each strip's knots on global stations and its
    `values(found, strips)` gives {unknown: value} that `fit.solve` eliminates.
    `past`: metres past the output that Faces and the land reach (`Work`). `weld`: no slivers
    (`Work`); on since the owner accepted it, off for comparing."""
    w = Work(data, output, past, fixed, weld)
    evidence(w)
    plan(w)
    transport(w)
    if transport_only:
        w.r.status = status(w.found, w.blind, w.r.absent, w.out)
        return w.r
    surfaces(w)
    land(w)
    afoot(w)
    outlines(w)
    r = shell(w, w.out)
    log(f"{len(w.found)} routes, {r.fit['unknowns']} unknowns, {r.fit['observations']} observations, {len(w.limits)} limits ({len(r.fit['active'])} binding), {len(r.cells)} cells, {len(r.mesh.t)} triangles", r.ms)
    return r


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--site", default="prague")
    ap.add_argument("--window", default="solve")
    ap.add_argument("--map", type=Path, help="write the tiles, and an index that lists them, over this built map ...")
    ap.add_argument("--data", type=Path, help="... into this folder, for scripts/scene.mjs --map")
    a = ap.parse_args()
    site = json.loads(SITES.read_text(encoding="utf-8"))[a.site]
    data = restrict(load(OUT / f"{site.get('records', a.site)}.json.gz"), site[a.window])
    r = solve_window(data, site["output"])
    import pickle
    import tempfile
    from .payload import loaded, write
    if a.data:
        index = json.loads((a.map / "index.json").read_text(encoding="utf-8"))
        folder = a.data / a.map.name
        size, (r.mesh.t, r.mesh.owner, r.mesh.kind) = write(folder, r, data, site["output"], index["tile"], index)
        r.mesh.t, r.mesh.owner, r.mesh.kind = list(r.mesh.t), list(r.mesh.owner), list(r.mesh.kind)
        r.mesh.level += [None] * (len(r.mesh.t) - len(r.mesh.level))
        index["solved"] = sorted(size)
        (folder / "index.json").write_text(json.dumps(index, separators=(",", ":")), encoding="utf-8")
        print("wrote", size, "bytes to", folder)
        files = [folder / "tiles" / f"{k}.solved.bin.gz" for k in size]
        game = loaded([f.read_bytes() for f in files], r.mesh.t, r.mesh.owner)
    else:
        # (The same files, for terrain3.verify: what the game would draw and stand on.)
        with tempfile.TemporaryDirectory() as to:
            size, (t, owner, _) = write(Path(to), r, data, site["output"], 250, {"origin": [0.0, 0.0]})
            game = loaded([f.read_bytes() for f in sorted(Path(to).glob("tiles/*"))], t, owner)
    (OUT / f"{a.site}.{a.window}.pkl").write_bytes(pickle.dumps({
        "t": np.array(r.mesh.t), "owner": r.mesh.owner, "kind": r.mesh.kind, "level": r.mesh.level, "game": game,
        "routes": [(p.c.id, p.c.mode, p.c.at(p.c.s), p.running(p.c.s)) for p in r.profiles],
        "walks": [(p.id, p.s, p.z) for w in r.walks for p in ([w] if w.steps else w.parts)], "platforms": [(p.name, p.told, round(p.over, 3)) for p in r.platforms], "unwalked": r.unwalked, "short": r.short, "crossings": r.crossings, "roofs": r.roofs, "ledger": r.ledger, "assumed": r.assumed, "ms": r.ms,
        "active": r.fit["active"]}))
    for c in sorted(r.crossings, key=lambda c: c["spare"]):
        print(c)
    print("assumed widths", r.assumed)


if __name__ == "__main__":
    main()
