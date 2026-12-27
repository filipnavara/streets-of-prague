"""inputs.py JOBS M[,M]: every tuning tile's inputs, kept."""
import sys, time
from concurrent.futures import ProcessPoolExecutor, as_completed
import common as K
def one(t, m):
    if not (K.P / "in" / f"{t}.{m}.pkl").exists(): K.load(t, m)
    return t, m
if __name__ == "__main__":
    t0 = time.time(); n = 0
    with ProcessPoolExecutor(int(sys.argv[1])) as ex:
        for f in as_completed([ex.submit(one, t, int(m)) for m in sys.argv[2].split(",") for t in K.TUNING]):
            n += 1; print(*f.result(), n, round(time.time() - t0), flush=True)
