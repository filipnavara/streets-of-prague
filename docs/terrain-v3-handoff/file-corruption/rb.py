"""rb.py DIR N SEED MODE: 1 MB files written and read back. MODE over: 50 names overwritten in turn; once: 50 names, the old file's
content kept to compare. For each wrong one: what the wrong bytes are (zeros, the file's earlier content, else), and whether a second
read, and one a second later, are right. Files are left in DIR/rb-SEED, 50 MB, overwritten by the next run."""
import os, sys, time
import numpy as np

root, n, seed = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
r = np.random.default_rng(seed + 1000 * int(time.time())); before = {}; wrong = 0; t0 = time.time()
d = os.path.join(root, f"rb-{seed}"); os.makedirs(d, exist_ok=True)


def read(f):
    with open(f, "rb") as o:
        return o.read()


for k in range(n):
    f = os.path.join(d, f"{k % 50}.bin")
    b = r.bytes(1 << 20); keep = np.frombuffer(b, np.uint8).copy()
    with open(f, "wb") as o:
        o.write(b)
    x = read(f)
    if x != b:
        wrong += 1; X = np.frombuffer(x, np.uint8)
        if len(X) != len(keep):
            print(k, "LENGTH", len(X), flush=True); continue
        i = np.flatnonzero(X != keep); a, z = int(i[0]), int(i[-1]) + 1; s = X[a:z]
        old = before.get(f)
        what = "zeros" if not s.any() else "the file's earlier content" if old is not None and np.array_equal(s, old[a:z]) else "else"
        again = read(f) == b; time.sleep(1); later = read(f) == b
        print(k, f"at page {a // 4096} + {a % 4096}, span {z - a}, differing {len(i)}: {what}; elsewhere in this file at {b.find(s[:64].tobytes())}; "
              f"source in memory unchanged {keep.tobytes() == b}; second read right {again}, a second later {later}", flush=True)
    before[f] = keep
print(root[:2], "of", n, "wrong", wrong, f"{time.time() - t0:.0f} s", flush=True)
