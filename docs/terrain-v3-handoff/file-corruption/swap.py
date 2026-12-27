"""swap.py DIR N SEED CHUNK: as rb.py; for each wrong file, which pages hold which page's content. CHUNK bytes a write (0: all at once)."""
import os, sys, time
import numpy as np
root, n, seed, chunk = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
r = np.random.default_rng(seed + 1000 * int(time.time())); wrong = swaps = 0
d = os.path.join(root, f"rb-{seed}"); os.makedirs(d, exist_ok=True)
for k in range(n):
    f = os.path.join(d, f"{k % 50}.bin"); b = r.bytes(1 << 20)
    with open(f, "wb", buffering=0) as o:
        if chunk:
            for a in range(0, len(b), chunk): o.write(b[a:a + chunk])
        else: o.write(b)
    with open(f, "rb") as o: x = o.read()
    if x != b:
        wrong += 1; P = [b[a:a + 4096] for a in range(0, len(b), 4096)]; X = [x[a:a + 4096] for a in range(0, len(x), 4096)]
        m = {i: (P.index(X[i]) if X[i] in P else None) for i in range(256) if X[i] != P[i]}
        pure = all(j is not None and m.get(j) == i for i, j in m.items()); swaps += pure
        if not pure or wrong < 3: print("  pages", m, "swapped in pairs" if pure else "NOT pure swaps", flush=True)
print("chunk", chunk, "of", n, "wrong", wrong, "all of it pairs swapped", swaps, flush=True)
