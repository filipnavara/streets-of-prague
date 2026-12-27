from common import *
import time, sys
from concurrent.futures import ProcessPoolExecutor
SH = {"whole": (0, 0), "e2": (2, 0), "half": (.5, 0), "corner20cm": (.2, .2), "mm5": (.005, 0), "cm1": (.01, 0), "mid": (125, 125), "wminus3": (-3, -3)}
def one(a):
    tree, k = a
    setup(tree)
    from terrain3 import payload
    r = kept(k)["r"]; d = data(k); ix = index(); res = {}
    for n, (dx, dy) in SH.items():
        f = C / "out" / tree / k / n; t0 = time.time()
        f.mkdir(parents=True, exist_ok=True)
        i2 = dict(ix, origin=[ix["origin"][0] + dx, ix["origin"][1] + dy])
        res[n] = payload.write(f, r, d["data"], [d["tile"]], ix["tile"], i2)[0]
    return k, res, round(time.time() - t0, 1)
if __name__ == "__main__":
    tree = sys.argv[1]
    with ProcessPoolExecutor(2) as ex:
        for k, res, t in ex.map(one, [(tree, k) for k in TILES]): print(tree, k, t, json.dumps(res), flush=True)
