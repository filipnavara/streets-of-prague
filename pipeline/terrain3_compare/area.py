"""How the solver does over a whole area, a square at a time, each with its surroundings:

    python -m terrain3_compare.area --site station

Per square: solved without faults, solved with (the checker's faults, by route), or refused, and
why. Nothing is written over a map. Only the first of a square's refusals is told. At the end,
the faults by kind of route. A fault is a sampled point, so long ones count many times.
"""
import argparse
import collections
import json
import os
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache

import numpy as np

from terrain3.build import restrict, solve_window
from terrain3.corridors import Unresolved
from terrain3.expect import judge
from terrain3.fit import Infeasible
from terrain3.oracle import Mesh
from terrain3.sources import OUT, SITES, load

AROUND = 90  # m
FOOT = {"footway", "steps", "path", "pedestrian", "cycleway", "corridor"}


@lru_cache(1)
def records(site):
    return load(OUT / f"{site}.json.gz")


def square(job):
    site, box = job
    out = [list(box)]
    try:
        data = restrict(records(site), [box[0] - AROUND, box[1] - AROUND, box[2] + AROUND, box[3] + AROUND])
        r = solve_window(data, out, log=lambda *a: None)
    except (Unresolved, Infeasible) as e:
        return box, "refused", str(e), {}
    m = Mesh(r.mesh.t, r.mesh.owner)
    found = [p for p in judge(data, out, m, m)["problems"] if p.mesh != "render"]
    faults = collections.Counter(f"{p.route} {p.check}" for p in found)
    streets = {w["id"]: w["tags"].get("highway") for w in data["ways"]}
    kinds = collections.Counter(kind(p.route, streets) for p in found)
    return box, "faults" if faults else "clean", dict(faults.most_common(4)), kinds


def kind(route, streets):
    if "/edge" in route:
        return "platform edge"
    way = streets.get(route.split("#")[0])
    return "track" if way is None else "footpath" if way in FOOT else "street"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--site", default="station")
    ap.add_argument("--records", help="records of another name in .cache/terrain3 (default: the site's)")
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 4) // 2))
    a = ap.parse_args()
    x0, y0, x1, y1, size = json.loads(SITES.read_text(encoding="utf-8"))[a.site]["area"]
    jobs = [(a.records or a.site, (x, y, x + size, y + size)) for y in np.arange(y0, y1, size).tolist() for x in np.arange(x0, x1, size).tolist()]
    count, kinds, sound = collections.Counter(), collections.Counter(), 0
    with ProcessPoolExecutor(a.jobs) as ex:
        for box, what, why, by in ex.map(square, jobs):
            count[what] += 1
            kinds.update(by)
            sound += what != "refused" and not (by.get("street") or by.get("track"))
            print(box[:2], what, why or "")
    print(dict(count), "faults by kind:", dict(kinds), "squares with none on streets or tracks:", sound)


if __name__ == "__main__":
    main()
