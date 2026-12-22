"""The floor the game draws on each tile of a test region, for terrain3_compare.photo:

    python -m terrain3_compare.photo_drawn R1 --out DIR [--url http://127.0.0.1:5262]

Each tile is loaded in the game (scene.mjs, with `nosolved`, so the map is V1 wherever
a solved overlay exists), its drawn meshes are read out by dump.js, and the highest
floor at each 0.25 m cell is kept as DIR/<i>_<j>.npy (float32, rows north from the
tile's south edge). Props and roofs (render order 0 and up: canopies, benches, fences)
aren't floors; neither is what dump.js's reader leaves out. A tile already there is
skipped. One game, one tile at a time: about 2-4 s a tile.
"""
import argparse
import json
import subprocess
import time
from pathlib import Path

import numpy as np
from pyproj import Transformer

from terrain3 import sources as S
from terrain3.spikes.records import BBOX, MAP, tile_box

from .drawn import triangles
from .photo import top
from .photo_fetch import REGIONS

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def tiles(region):
    return [(i, j) for i0, i1, j0, j1 in REGIONS[region] for i in range(i0, i1 + 1) for j in range(j0, j1 + 1)]


def floor(dump, box):
    """The highest drawn floor of a dump.js answer in a box."""
    t, owner = triangles(dump, [box], past=0.5)
    floors = np.array([float(o.split(" order ")[1].split()[0]) < 0 for o in owner], bool)
    return top(t[floors], box).astype(np.float32)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("region", choices=sorted(REGIONS))
    ap.add_argument("--out", required=True)
    ap.add_argument("--url", default=None, help="the dev server scene.mjs plays from (default: its own choice)")
    ap.add_argument("--only", help="i_j,… instead of the whole region")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    index = json.loads((MAP / "index.json").read_text(encoding="utf-8"))
    wgs = Transformer.from_crs(S.Frame(BBOX).crs, 4326, always_xy=True)
    dump = (HERE / "dump.js").read_text(encoding="utf-8")
    todo = [tuple(map(int, k.split("_"))) for k in a.only.split(",")] if a.only else tiles(a.region)
    for i, j in todo:
        k = f"{i}_{j}"
        if (out / f"{k}.npy").exists():
            continue
        t = time.time()
        box = tile_box(i, j, index)
        lon, lat = wgs.transform((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
        script = f"const AT=[{lat:.7f},{lon:.7f}],TILES=['{k}'],BOX={json.dumps([round(v, 2) for v in box])};\n{dump}"
        cmd = ["node", str(ROOT / "scripts" / "scene.mjs"), "eval", "--stdin", "--extra", "&nosolved"] + (["--url", a.url] if a.url else [])
        raw = out / f"{k}.json"
        with open(raw, "w", encoding="utf-8") as f:
            r = subprocess.run(cmd, input=script, stdout=f, stderr=subprocess.PIPE, text=True, encoding="utf-8", cwd=ROOT)
        if r.returncode:
            print(k, "failed:", r.stderr.strip()[-500:], flush=True)
            continue
        if any(m.get("missing") for m in json.loads(raw.read_text(encoding="utf-8"))["out"]):
            print(k, "not drawn in time", flush=True)
            continue
        np.save(out / f"{k}.npy", floor(raw, box))
        raw.unlink()
        print(k, f"{time.time() - t:.0f} s", flush=True)


if __name__ == "__main__":
    main()
