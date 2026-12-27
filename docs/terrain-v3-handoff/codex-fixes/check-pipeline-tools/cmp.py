from common import *
setup("new")
from terrain3 import payload
import hashlib
tot = {}
for k in TILES:
    for n in "whole e2 half corner20cm mm5 cm1 mid wminus3".split():
        a, b = ({f.name.split(".")[0]: f.read_bytes() for f in (C / "out" / t / k / n / "tiles").glob("*")} for t in ("old", "new"))
        same = all(a[f] == b.get(f) for f in a); extra = sorted(set(b) - set(a))
        q = tot.setdefault(n, [0, 0, 0, []]); q[0] += 1; q[1] += same and not extra; q[2] += same
        for f in extra:
            h, dr, st = payload.read(b[f]); q[3].append((k, f, [[round(v[2]-v[0], 3), round(v[3]-v[1], 3)] for v in h["rects"]], len(dr), {l: len(t) for l, t in st}))
        if n == "whole":
            print(k, {f: (len(a[f]), [round(min(r[2]-r[0], r[3]-r[1]), 6) for r in payload.read(a[f])[0]["rects"]], sum(len(t) for _, t in payload.read(a[f])[1])) for f in a}, "IDENT" if same and not extra else "DIFF")
for n, q in tot.items(): print(n, "tiles", q[0], "identical", q[1], "old files kept byte for byte", q[2], "new files", len(q[3])); [print("   ", x) for x in q[3][:30]]
