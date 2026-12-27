from common import *
setup("new")
from terrain3 import payload
import struct, gzip
def rewrite(blob, drop):
    """the file without floors `drop` (f32 bytes)"""
    head, dr, st = payload.read(blob); raw = gzip.decompress(blob); size = struct.unpack("<I", raw[:4])[0]; at = 4 + size + sum(d["triangles"]*48 for d in head["draw"])
    body = raw[4+size:at]; fl = []; out = b""
    for l, ts in st:
        keep = [x for x in ts if x.tobytes() not in drop]; fl.append({"level": l, "triangles": len(keep)}); out += b"".join(x.tobytes() for x in keep)
    head["floors"] = fl; h = json.dumps(head, separators=(",", ":")).encode(); h += b" " * (-(len(h)+4) % 4)
    return gzip.compress(struct.pack("<I", len(h)) + h + body + out, 1, mtime=0)
