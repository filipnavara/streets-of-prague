import pickle; from pathlib import Path
D = Path(__file__).resolve().parents[1]; T3 = D.parent / "s3/runs/S"; n = []
for s in ("census", "regions"):
    for f in sorted((D / "runs/L" / s / "mesh").glob("*_*.pkl")):
        a, b = (pickle.loads(p.read_bytes()).get("extra", {}).get("mesh sha") for p in (f, T3 / s / "mesh" / f.name)); n.append(a == b)
print("same mesh as the old S", sum(n), "of", len(n))
