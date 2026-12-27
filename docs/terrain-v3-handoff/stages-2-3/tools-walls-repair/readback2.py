"""what differs: how many bytes, where in the file and page, which bits; does reading again, or writing past the file cache, mend it"""
import os, sys, tempfile, numpy as np
from pathlib import Path
r = np.random.default_rng(int(sys.argv[2])); n = 0; wrong = 0
with tempfile.TemporaryDirectory() as d:
    for k in range(int(sys.argv[1])):
        f = Path(d) / f"{k % 50}.bin"; b = np.frombuffer(r.bytes(1 << 20), np.uint8)
        with open(f, "wb") as o: o.write(b.tobytes()); o.flush(); (os.fsync(o.fileno()) if sys.argv[3] == "sync" else None)
        x = np.frombuffer(f.read_bytes(), np.uint8); i = np.flatnonzero(x != b)
        if len(i): wrong += 1; print(k, "bytes", len(i), "at", i[:3].tolist(), "in page", (i[:3] % 4096).tolist(), "span", int(i[-1] - i[0]), "xor", [hex(v) for v in (x[i] ^ b[i])[:4]], flush=True)
print(sys.argv[3], "of", k + 1, "wrong", wrong)
