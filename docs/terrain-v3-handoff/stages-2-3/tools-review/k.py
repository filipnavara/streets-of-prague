import pickle; from pathlib import Path
N = Path(__file__).resolve().parents[2]
a = pickle.loads((N / "review-2-3/runs/off/census/mesh/102_88.pkl").read_bytes()); b = pickle.loads((N / "s3-fix/runs/G/census/mesh/102_88.pkl").read_bytes())
print(sorted(set(vars(a["r"].land)) ^ set(vars(b["r"].land))), a["extra"]["dropped"], b.get("extra", {}).get("dropped"))
