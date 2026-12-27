from common import *
setup("new")
import numpy as np, collections, pickle
from concurrent.futures import ProcessPoolExecutor
from terrain3 import payload
from terrain3.oracle import Mesh
from terrain3.expect import judge
from terrain3_compare import area
def one(k):
    r = kept(k)["r"]; d = data(k); m = Mesh(r.mesh.t, r.mesh.owner); tile = [d["tile"]]
    import tempfile
    size, (t, owner, kind) = payload.write(Path(tempfile.mkdtemp(dir=C / "out")), r, d["data"], tile, 250.0, index())
    files = [(C/"out/new"/k/"whole/tiles"/f"{x}.solved.bin.gz").read_bytes() for x in size]
    g = payload.loaded(files, t, owner); R, Q = (Mesh(*g[n]) for n in ("render", "collision"))
    # is everything there
    lev = np.array([-99 if l is None else l for l in r.mesh.level])
    info = dict(render=len(R.t), collision=len(Q.t), mesh=len(m.t), under=[int(M.under.sum()) for M in (m, R, Q)])
    old = area.scored(judge(d["data"], tile, m, m)["problems"], r); new = area.scored(judge(d["data"], tile, R, Q)["problems"], r)
    pack = lambda ps: [(p.route, p.check, p.mesh, tuple(round(float(v), 1) for v in p.at[:3]), p.detail, str(p.owner)) for p in ps]
    return k, info, pack(old), pack(new), {w["id"]: w["tags"].get("highway") for w in d["data"]["ways"]}
if __name__ == "__main__":
    res = []
    with ProcessPoolExecutor(4) as ex:
        for x in ex.map(one, TILES):
            res.append(x); k, info, old, new, st = x
            c = lambda ps: dict(sorted(collections.Counter((p[2], p[1]) for p in ps).items()))
            print(k, info, "\n   OLD", c(old), "\n   NEW", c(new), flush=True)
    (C / "twoway.pkl").write_bytes(pickle.dumps(res))
