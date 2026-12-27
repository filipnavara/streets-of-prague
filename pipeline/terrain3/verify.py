"""Check a built window (build.py's file) against the evidence: python -m terrain3.verify

What is checked is what the game loads (payload.py): the triangles it draws and the floors it
stands on, each on its own. A street that is drawn and has no floor is a fault."""
import argparse
import collections
import json
import pickle

import numpy as np

from .expect import judge
from .oracle import Mesh
from .sources import OUT, SITES, load


def summary(result):
    kinds = collections.Counter((p.check, p.mesh) for p in result["problems"])
    lines = [f"{len(result['routes'])} routes, {len(result['order'])} crossings, {len(result['joins'])} joins; problems: {dict(kinds) or 'none'}"]
    seen = collections.Counter()
    for p in result["problems"]:
        seen[p.check, p.route, p.owner] += 1
        if seen[p.check, p.route, p.owner] == 1:
            lines.append("  " + str(p))
    return lines


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--site", default="prague")
    ap.add_argument("--window", default="solve")
    ap.add_argument("--report")
    a = ap.parse_args()
    site = json.loads(SITES.read_text(encoding="utf-8"))[a.site]
    b = pickle.loads((OUT / f"{a.site}.{a.window}.pkl").read_bytes())
    if "game" not in b:
        raise SystemExit(f"{a.site}.{a.window}.pkl was built before the drawn and the stood-on triangles were kept apart: build it again")
    render, collision = (Mesh(*b["game"][k]) for k in ("render", "collision"))
    result = judge(load(OUT / f"{site.get('records', a.site)}.json.gz"), site["output"], render, collision)
    print("\n".join(summary(result)))
    if a.report:
        with open(a.report, "w", encoding="utf-8") as f:
            json.dump({**result, "problems": [str(p) for p in result["problems"]]}, f, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
    raise SystemExit(bool(result["problems"]))


if __name__ == "__main__":
    main()
