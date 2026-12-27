"""digest.py A B: meshes of run A and run B, by the digest each solve stored"""
import pickle, sys; from pathlib import Path
R = Path(__file__).resolve().parents[1] / "runs"; n = same = 0
from terrain3_compare.area import digest
for s in ("census", "regions"):
    for f in sorted((R / sys.argv[1] / s / "mesh").glob("*_*.pkl")):
        k = [pickle.loads((R / r / s / "mesh" / f.name).read_bytes()) for r in sys.argv[1:3]]; n += 1
        if any("error" in q for q in k): print(f.stem, [q.get("error") for q in k]); same += k[0].get("error") == k[1].get("error"); continue
        same += digest(k[0]["r"]) == k[1]["extra"]["mesh sha"] == digest(k[1]["r"])
print(sys.argv[1:], n, "set-tiles, same mesh", same)
