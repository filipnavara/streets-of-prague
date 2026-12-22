"""The game script that walks and drives a site's routes both ways, through the seams to the
map around: python -m terrain3_compare.traverse --mode walk --map solved > /tmp/walk.js, then
node scripts/scene.mjs eval --map <map> --stdin < /tmp/walk.js

There are no trains to ride here: the tracks are walked, and `seen` in the answer is a sweep
along each (the game's own floors against the solved heights; a rail is 0.2 m over its bed).
The routes are the solver's result, so this tells whether the game can be walked where the
solver says, and nothing about whether that is right: terrain3.verify does.
"""
import argparse
import json
import pickle
from pathlib import Path

import numpy as np
import shapely

from terrain3.oracle import Mesh
from terrain3.sources import OUT, SITES, load


def chain(ids, ways, heights):
    """One walk over several mapped ways, "A>B>C", each from where it meets the last to where
    it meets the next, at the solver's own heights."""
    out = []
    ids = ids.split(">")
    key = lambda i: [tuple(p) for p in np.round(ways[i][:, :2], 1)]
    for n, i in enumerate(ids):
        k = key(i)
        meet = lambda other: next(j for j, p in enumerate(k) if p in set(key(other)))
        a = meet(ids[n - 1]) if n else 0
        b = meet(ids[n + 1]) if n + 1 < len(ids) else 0 if a == len(k) - 1 or a else len(k) - 1
        line = shapely.LineString(ways[i][:, :2])
        s0, s1 = (line.project(shapely.Point(ways[i][j, :2])) for j in (a, b))
        xy = shapely.get_coordinates(shapely.line_interpolate_point(line, np.linspace(s0, s1, max(int(abs(s1 - s0) / 0.5), 2))))
        out.append(np.column_stack([xy, heights(i, xy, out[-1][-1, 2] if out else None)]))
    p = np.vstack(out)
    return p[np.r_[True, np.hypot(*np.diff(p[:, :2], axis=0).T) > 0.01]]


def lines(site, window, part, past=20.0):
    """The site's `traverse` routes, `past` m beyond what was solved, a point every 2 m."""
    b = pickle.loads((OUT / f"{site['name']}.{window}.pkl").read_bytes())
    box = shapely.union_all([shapely.box(*r) for r in site["output"]]).buffer(past)
    # (A street solved in parts, "…@0", "…@1", is gone along whole.)
    whole = {}
    for i, mode, p, z in b["routes"]:
        whole.setdefault((i.split("@")[0], mode), []).append((int((i.split("@") + [0])[1]), p, z))
    routes = [(i, mode, *(np.concatenate([q[k] for q in sorted(parts, key=lambda q: q[0])]) for k in (1, 2))) for (i, mode), parts in whole.items()]
    if any(">" in k for k in site["traverse"]):
        ways = {w["id"]: w["pts"] for w in load(OUT / f"{site.get('records', site['name'])}.json.gz")["ways"]}
        mesh, below = Mesh(b["t"], b["owner"]), {i: (s, z) for i, s, z in b["walks"]}

        def heights(i, xy, last):
            if i in below:
                return np.interp(shapely.line_locate_point(shapely.LineString(ways[i][:, :2]), shapely.points(xy)), *below[i])
            out = []
            for p in xy:
                z = [h for h, _ in mesh.heights(*p)]
                out.append(min(z, key=lambda h: abs(h - last)) if z and last is not None else max(z) if z else np.nan)
                last = out[-1] if np.isfinite(out[-1]) else last
            out = np.array(out)
            k = np.isfinite(out)
            return np.interp(np.arange(len(out)), np.flatnonzero(k), out[k])
        for ids in site["traverse"]:
            if ">" in ids:
                p = chain(ids, ways, heights)
                routes.append((ids, "walk", p[:, :2], p[:, 2]))
    for rid, name in list(site["traverse"].items())[part]:
        for i, mode, p, z in routes:
            if len(p) < 2 or rid != i and rid not in i.split("+") or not shapely.LineString(p).intersects(box):
                continue
            line = shapely.LineString(p)
            # (Below ground there is nothing to walk on past what was built.)
            s = [line.project(shapely.Point(v)) for v in shapely.get_coordinates(line.intersection(box.buffer(-past - 1, join_style="mitre") if ">" in i else box))]
            along = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
            at = np.arange(min(s), max(s), 2.0)
            q = np.column_stack([p, z])
            yield {"name": name, "mode": "rail" if mode == "rail" else "path" if name.startswith("path") else "road", "pts": np.column_stack([np.interp(at, along, q[:, k]) for k in range(3)]).round(3).tolist()}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--site", default="prague")
    ap.add_argument("--window", default="solve")
    ap.add_argument("--mode", choices=("walk", "drive"), default="walk")
    ap.add_argument("--map", choices=("solved", "v2"), default="solved", help="which one it must find itself on")
    ap.add_argument("--part", default=":", help="first:last of the routes, to split a run over servers")
    a = ap.parse_args()
    site = json.loads(SITES.read_text(encoding="utf-8"))[a.site] | {"name": a.site}
    first, last = (int(v) if v else None for v in a.part.split(":"))
    put = lambda name, v: print(f"const {name}={json.dumps(v)};")
    put("RT", list(lines(site, a.window, slice(first, last))))
    put("MODE", a.mode), put("WANT", a.map == "solved"), put("TILE", site["tile"]), put("START", site["start"]), put("BUILT", site["output"])
    print((Path(__file__).parent / "traverse.js").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
