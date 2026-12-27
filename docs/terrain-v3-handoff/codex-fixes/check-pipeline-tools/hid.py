from common import *
import collections, math
setup("new")
from terrain3_compare import area
import types, numpy as np
res = pickle.loads((C/"twoway.pkl").read_bytes())
def P(p): return types.SimpleNamespace(route=p[0], check=p[1], mesh=p[2], at=p[3], detail=p[4], owner=p[5])
tot = collections.Counter()
for k, info, old, new, st in res:
    o = [P(p) for p in old if p[2] != "render"]; n = [P(p) for p in new]
    def hidden(p): return not any(q.route == p.route and q.check == p.check and math.dist(q.at[:2], p.at[:2]) < 2.0 for q in o if len(q.at) and len(p.at))
    hid = [p for p in n if len(p.at) and hidden(p)]
    # old faults that no mesh has now
    gone = [p for p in o if len(p.at) and not any(q.route == p.route and q.check == p.check and math.dist(q.at[:2], p.at[:2]) < 2 for q in n if len(q.at))]
    by = collections.defaultdict(list)
    for p in hid: by[p.route].append(p)
    ob = collections.defaultdict(list); [ob[p.route].append(p) for p in o]
    cl = lambda b: sum(len(area.clusters(v)) for v in b.values())
    nb = collections.defaultdict(list); [nb[p.route].append(p) for p in n]
    print(k, "hidden points", len(hid), "hidden clusters", cl(by), "| clusters old", cl(ob), "new", cl(nb), "| gone", len(gone))
    for r, v in by.items():
        for c in area.clusters(v):
            d = max(c, key=lambda p: 0); print("    ", r, area.kind(r, st), dict(collections.Counter((p.mesh, p.check, p.owner) for p in c)), c[0].at, c[0].detail, "|", c[len(c)//2].detail)
            tot[area.kind(r, st), tuple(sorted({p.mesh+" "+p.check+" "+(p.owner if p.owner in ("railing","riser","tread","web","head","sleeper","bed") else "mesh") for p in c}))] += 1
print(tot)
