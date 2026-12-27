"""sound.py RUN..: each kept solve of s3-fix's runs read back: the mesh digest computed now against the one the solve stored"""
import pickle, sys; from pathlib import Path
from terrain3_compare.area import digest
N = Path(__file__).resolve().parents[2]
for r in sys.argv[1:]:
    n = ok = 0
    for f in sorted((N / "s3-fix/runs" / r).glob("*/mesh/*_*.pkl")):
        k = pickle.loads(f.read_bytes()); n += 1; ok += "extra" in k and digest(k["r"]) == k["extra"]["mesh sha"] and bool(k["extra"]["switches"]) 
    k = pickle.loads(f.read_bytes()); print(r, n, "kept solves, digest as stored", ok, "switches of the last", k.get("extra", {}).get("switches"))
