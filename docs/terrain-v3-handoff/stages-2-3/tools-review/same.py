"""same.py MINE THEIRS: every set-tile's mesh of my run against a kept run of s3-fix, by the gate's digest computed afresh from both"""
import pickle, sys; from pathlib import Path
from terrain3_compare.area import digest
N = Path(__file__).resolve().parents[2]; n = same = 0; bad = []
for s in ("census", "regions"):
    for f in sorted((N / "review-2-3/runs" / sys.argv[1] / s / "mesh").glob("*_*.pkl")):
        a = pickle.loads(f.read_bytes()); b = pickle.loads((N / "s3-fix/runs" / sys.argv[2] / s / "mesh" / f.name).read_bytes()); n += 1
        if "error" in a or "error" in b: bad.append((s, f.stem, a.get("error"), b.get("error"))); continue
        da, db = digest(a["r"]), digest(b["r"]); ok = da == db and a["extra"]["mesh sha"] == da and b.get("extra", {}).get("mesh sha", db) == db
        same += ok
        if not ok: bad.append((s, f.stem, da[:8], db[:8]))
print(sys.argv[1], "against s3-fix", sys.argv[2], ":", n, "set-tiles, same mesh", same, bad[:10])
