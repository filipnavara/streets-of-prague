"""The independent check on what the game really draws (V2's tiles as well as solved ones):

    node scripts/scene.mjs eval --stdin < pipeline/terrain3_compare/dump.js > /tmp/drawn.json
    python -m terrain3_compare.drawn /tmp/drawn.json
"""
import argparse
import base64
import collections
import json

import numpy as np

from terrain3.expect import judge
from terrain3.oracle import Mesh
from terrain3.sources import OUT, SITES, load

EDGE = 0.6  # m from the edge of the solved boxes that is the seam to the map around


def triangles(path, boxes, past=7.0):
    t, owner = [], []
    for m in json.loads(open(path, encoding="utf-8").read())["out"]:
        # (Depth-only passes and what is hidden draw nothing.)
        if m.get("missing") or m["order"] <= -3000 or m["order"] == -800 or not m["vis"]:
            continue
        a = np.frombuffer(base64.b64decode(m["p"]), "<f4").reshape(-1, 3, 3).astype(float)
        t.append(a)
        owner += [f"{m['k']} order {m['order']} {m['name']}".strip()] * len(a)
    t, owner = np.concatenate(t), np.array(owner, object)
    b = np.array(boxes, float)
    lo, hi = b[:, :2].min(0) - past, b[:, 2:].max(0) + past
    near = (t[:, :, :2].max(1) > lo).all(1) & (t[:, :, :2].min(1) < hi).all(1)
    area = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1)
    keep = near & (area > 2e-9)  # (what was folded away is still in the index, as points)
    return t[keep], owner[keep]


def seam(p, boxes):
    """Whether a point is by the edge of what was solved (not where two boxes meet)."""
    inside = lambda x, y: any(a <= x <= c and b <= y <= d for a, b, c, d in boxes)
    return not all(inside(p[0] + i * EDGE, p[1] + j * EDGE) for i in (-1, 1) for j in (-1, 1))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("dump")
    ap.add_argument("--site", default="prague")
    a = ap.parse_args()
    site = json.loads(SITES.read_text(encoding="utf-8"))[a.site]
    m = Mesh(*triangles(a.dump, site["output"]))
    r = judge(load(OUT / f"{site.get('records', a.site)}.json.gz"), site["output"], m, m)
    # (The drawn mesh stands for both: each fault once.)
    faults = [p for p in r["problems"] if p.mesh != "render"]
    apart = {w: collections.Counter(p.check for p in faults if (len(p.at) > 1 and seam(p.at, site["output"])) == w) for w in (False, True)}
    print(f"{len(m.t)} triangles, {len(r['routes'])} routes, {len(r['order'])} crossings")
    print("inside:", dict(apart[False]) or "no faults", "| at the seam:", dict(apart[True]) or "no faults")
    raise SystemExit(bool(apart[False]))


if __name__ == "__main__":
    main()
