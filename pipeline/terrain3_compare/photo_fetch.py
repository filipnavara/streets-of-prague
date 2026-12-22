"""IPR's photo mesh over the test regions of docs/terrain-v3-city.md, and nothing else:

    python -m terrain3_compare.photo_fetch R1 R2 [--dry]

A region is its target tiles plus 50 m. Only the index of the tree and the level-16
geometry of the nodes that reach a region are downloaded, never a texture: the judge
reads heights only. Everything lands in photomesh's cache (the main checkout's, which
every worktree shares).
"""
import argparse
import json
import time

import photomesh
from pyproj import Transformer

from terrain3 import sources as S
from terrain3.spikes.records import BBOX, MAP, tile_box

# Target tiles as inclusive ranges [i0, i1, j0, j1], from the fixture, never from code.
REGIONS = {k: r["ranges"] for k, r in json.loads((S.HERE.parent / "fixtures" / "terrain3_regions.json")
                                                 .read_text(encoding="utf-8"))["regions"].items() if r.get("ranges")}
MARGIN = 50.0  # m
LEVEL = 16
WORKERS = 4  # a few requests at a time: it is someone else's server

# nodes_over walks the index with fetch_all's default; keep that polite too.
photomesh.fetch_all.__defaults__ = (WORKERS,)


def box(region, index=None):
    """A region's box in the map's metres, with its margin."""
    index = index or json.loads((MAP / "index.json").read_text(encoding="utf-8"))
    ends = [tile_box(i0, j0, index)[:2] + tile_box(i1, j1, index)[2:] for i0, i1, j0, j1 in REGIONS[region]]
    x0, y0, x1, y1 = (f(e[k] for e in ends) for k, f in enumerate((min, min, max, max)))
    return x0 - MARGIN, y0 - MARGIN, x1 + MARGIN, y1 + MARGIN


def web(b):
    """A box in the map's metres as EPSG:3857 bounds."""
    return Transformer.from_crs(S.Frame(BBOX).crs, 3857, always_xy=True).transform_bounds(*b, densify_pts=21)


def cache():
    files = [f for f in photomesh.NODES.glob("*") if f.is_file() and not f.name.endswith(".part")]
    kinds = {k: [f for f in files if f.name.endswith(f"_{k}_0")] for k in ("geometries", "textures")}
    return {"files": len(files), "bytes": sum(f.stat().st_size for f in files),
            **{k: len(v) for k, v in kinds.items()}, "geometry bytes": sum(f.stat().st_size for f in kinds["geometries"])}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("regions", nargs="+", choices=sorted(REGIONS))
    ap.add_argument("--dry", action="store_true", help="walk the index only; download no geometry")
    a = ap.parse_args()
    before = cache()
    print("cache before:", before)
    for r in a.regions:
        t = time.time()
        nodes = photomesh.nodes_over(web(box(r)), LEVEL)
        levels = sorted({n.get("level") for n in nodes})
        print(f"{r}: box {[round(v, 1) for v in box(r)]}, {len(nodes)} nodes at levels {levels}, index walked in {time.time() - t:.0f} s")
        if not a.dry:
            t = time.time()
            new = photomesh.fetch_all([f"nodes/{n['id']}/geometries/0" for n in nodes])
            print(f"{r}: {new} geometries downloaded in {time.time() - t:.0f} s")
    after = cache()
    print("cache after:", after, f"(+{(after['bytes'] - before['bytes']) / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
