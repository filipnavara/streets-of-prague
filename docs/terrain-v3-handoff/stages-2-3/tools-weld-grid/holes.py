"""holes.py RUN [-v]: the clusters of 1 to 3 points with no floor (fx-causes' "hair"), counted by kind and set from the reports; with -v each point's
too-steep triangles from the kept mesh: width, rise, owner, and what is on both sides"""
import json, pickle, sys, collections
from pathlib import Path
import numpy as np
from terrain3_compare import gate as GA
O = Path(__file__).resolve().parents[1] / "runs" / sys.argv[1]
hair = lambda f: not f.status and len(f.points) <= 3 and np.isinf(f.points[:, 2]).all()  # fx-causes' count: it also has faults without a measure that are no hole ("missing", "order", "nothing says how high")


def hole(f, bare):
    """every point of it is told "no floor at all" """
    return hair(f) and all((f.route, round(x, 2), round(y, 2)) in bare for x, y, _ in f.points)


n, m = collections.Counter(), collections.Counter()  # by set: fx-causes' count; every point with no floor, in holes of any size


def all_of(O):
    out = []
    for s in ("census", "regions"):
        for f in sorted((O / s / "reports").glob("*.json")):
            rep = json.loads(f.read_text(encoding="utf-8"))
            bare = {(p[0], round(p[3], 2), round(p[4], 2)) for p in rep["problems"] if p[7] == "no floor at all"}
            wide = {(p[0], round(p[3], 2), round(p[4], 2)) for p in rep["problems"] if p[7] != "no floor at all"}
            out += [(s, f.stem, x) for x in GA.faults_of(f.stem, rep) if hole(x, bare - wide)]
            n[s] += sum(map(hair, GA.faults_of(f.stem, rep)))
            m[s] += len(bare)
    return out


if __name__ == "__main__":
    hs = all_of(O)
    print(sys.argv[1], len(hs), "holes of 1-3 points;", dict(collections.Counter((s, x.kind) for s, _, x in hs)), "points", sum(len(x.points) for *_, x in hs), "| fx-causes' count", dict(n), "| all points with no floor", dict(m))
    if "-v" in sys.argv:
        last, c = None, collections.Counter()
        for s, t, x in hs:
            if last != (s, t):
                r = pickle.loads((O / s / "mesh" / f"{t}.pkl").read_bytes())["r"]
                T = np.asarray(r.mesh.t, float); own = np.array(r.mesh.owner, object); kind = np.array(r.mesh.kind, object)
                n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); up = n[:, 2] / np.maximum(np.linalg.norm(n, axis=1), 1e-12)
                lo, hi = T[:, :, :2].min(1), T[:, :, :2].max(1)
                last = (s, t)
            for px, py, _ in x.points:
                p = np.array([px, py])
                k = np.flatnonzero((lo <= p + .011).all(1) & (hi >= p - .011).all(1))
                rows = []
                for i in k:
                    q = T[i]
                    a = abs((q[1, 0] - q[0, 0]) * (q[2, 1] - q[0, 1]) - (q[2, 0] - q[0, 0]) * (q[1, 1] - q[0, 1])) / 2
                    e = max(np.hypot(*(q[j] - q[(j + 1) % 3])[:2]) for j in range(3))
                    if a > 1e-9 and kind[i] not in ("wall", "kerb", "lining") and up[i] < .5:
                        rows.append((own[i], kind[i], f"up {up[i]:.2f} width {2 * a / e:.4f} long {e:.2f} rise {np.ptp(q[:, 2]):.3f}", (q - [px, py, 0]).round(3).tolist()))
                walls = {(own[i], kind[i]) for i in k if kind[i] in ("wall", "kerb", "lining")}
                c["steep sliver" if rows else "nothing steep"] += 1
                print(s, t, x.kind, x.route, (px, py), "walls near", walls)
                for w in rows[:3]:
                    print("    ", *w)
        print(c)
