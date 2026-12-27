"""drop collision floors, one at a time, on a real tile: does judge see it in both-as-one and in apart?"""
from common import *
setup("new")
import numpy as np, collections, shapely, tempfile
from terrain3 import payload
from terrain3.oracle import Mesh
from terrain3.expect import judge
from terrain3_compare import area
import struct, gzip
def rewrite(blob, drop):
    """the file without floors `drop` (f32 bytes)"""
    head, dr, st = payload.read(blob); raw = gzip.decompress(blob); size = struct.unpack("<I", raw[:4])[0]; at = 4 + size + sum(d["triangles"]*48 for d in head["draw"])
    body = raw[4+size:at]; fl = []; out = b""
    for l, ts in st:
        keep = [x for x in ts if x.tobytes() not in drop]; fl.append({"level": l, "triangles": len(keep)}); out += b"".join(x.tobytes() for x in keep)
    head["floors"] = fl; h = json.dumps(head, separators=(",", ":")).encode(); h += b" " * (-(len(h)+4) % 4)
    return gzip.compress(struct.pack("<I", len(h)) + h + body + out, 1, mtime=0)
for k in ("59_62", "58_60", "54_58"):
    r = kept(k)["r"]; d = data(k); tile = [d["tile"]]
    size, (t, owner, kind) = payload.write(Path(tempfile.mkdtemp(dir=C/"out")), r, d["data"], tile, 250.0, index())
    blobs = [(C/"out/new"/k/"whole/tiles"/f"{x}.solved.bin.gz").read_bytes() for x in size]
    base = judge(d["data"], tile, *(Mesh(*payload.loaded(blobs, t, owner)[n]) for n in ("render", "collision")))
    n0 = collections.Counter((p.check, p.mesh) for p in base["problems"])
    # a street's floor under a point of a route
    roads = [w for w in d["data"]["ways"] if w["tags"].get("highway") in ("residential", "tertiary", "secondary", "footway") and len(w["pts"]) > 1]
    m = Mesh(t, owner); lev = np.array([-99 if l is None else l for l in r.mesh.level] + [-99]*(len(t)-len(r.mesh.level)))
    box = shapely.box(*tile[0]).buffer(-20); done = 0
    rng = np.random.default_rng(1)
    for w in [roads[i] for i in rng.permutation(len(roads))]:
        g = shapely.LineString(w["pts"][:, :2]).intersection(box)
        if g.length < 15 or g.geom_type != "LineString" : continue
        x, y = g.interpolate(.5, normalized=True).coords[0]; hs = [q for q in m.heights(x, y) if lev[q[1]] > -99]
        if len(hs) != 1: continue
        i = hs[0][1]; ar = shapely.Polygon(t[i][:, :2]).area
        drop = {np.asarray(t[i], "<f4").tobytes()}
        g2 = payload.loaded([rewrite(b, drop) for b in blobs], t, owner)
        j = judge(d["data"], tile, *(Mesh(*g2[n]) for n in ("render", "collision"))); n1 = collections.Counter((p.check, p.mesh) for p in j["problems"])
        one = judge(d["data"], tile, *(2*[Mesh(t, owner)])); 
        diff = {k_: v - n0[k_] for k_, v in n1.items() if v != n0[k_]}
        print(k, w["id"], w["tags"]["highway"], "dropped", owner[i], f"{ar:.2f} m2, dims {np.ptp(t[i][:, 0]):.2f}x{np.ptp(t[i][:, 1]):.2f}", "->", diff, flush=True); done += 1
        if done == 5: break
