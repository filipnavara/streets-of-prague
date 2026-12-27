"""readback.py N: random arrays written to a file and read back N times: how often the bytes read differ, first or second time; and the same in memory only"""
import sys, tempfile, hashlib, numpy as np, zlib
from pathlib import Path
r = np.random.default_rng(1); bad = []; mem = 0
with tempfile.TemporaryDirectory() as d:
    f = Path(d) / "a.bin"
    for n in range(int(sys.argv[1])):
        b = r.bytes(1 << 20); h = zlib.crc32(b); mem += zlib.crc32(bytes(bytearray(b))) != h; f.write_bytes(b); x, y = zlib.crc32(f.read_bytes()), zlib.crc32(f.read_bytes())
        if x != h or y != h: bad.append((n, x != h, y != h))
print("MB", n + 1, "read back otherwise", len(bad), bad[:5], "in memory", mem)
