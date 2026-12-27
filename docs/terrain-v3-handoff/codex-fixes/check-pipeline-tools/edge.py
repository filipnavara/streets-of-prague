from common import *
setup("new")
import numpy as np, types, tempfile, shapely
from terrain3 import payload
from terrain3.oracle import Mesh
sys.path.insert(0, str(C/"new/pipeline")); import test_terrain3_payload as T
def game(tris, owners, levels, output=[[50,40,150,60]], ground=None):
    r = T.solved(tris); r.mesh.owner = owners; r.mesh.level = levels
    if ground: r.mesh.ground = ground
    files, t, owner = T.written(r, output); return files, payload.loaded(files.values(), t, owner)
q = T.flat(50,40,150,60)
f, g = game(q+q, ["a","a","b","b"], [0,0,0,0]); print("duplicate with two owners:", len(g["render"][0]), g["render"][1], len(g["collision"][0]), g["collision"][1])
f, g = game(q+q, ["a","a","b","b"], [0,0,1,1]); print("duplicate on two levels:", g["collision"][1])
f, g = game(q, ["a","a"], [1,1], ground=[True,True]); print("a deck that is the ground, levels in file", [l for l,_ in payload.read(f["0_0"])[2]], "loaded once:", len(g["collision"][0]))
z = [np.array([[60.,50,200],[60,50,200],[60,50,200]]), np.array([[60.,50,200],[70,50,200],[80,50,200]])]
f, g = game(q+z, ["a"]*2+["pt","line"], [0]*4); print("degenerate:", g["collision"][1], len(Mesh(*g["collision"]).t))
big = [np.array([[5000.123456789,4000.1,210.00001],[5000.12349,4000.1,210.00001],[5000.2,4000.3,210.0]])]*1
f, g = game(q+big, ["a","a","far"], [0]*3); print("rounding", [o for o in g["collision"][1]])
eps = [q[0]+1e-6, q[0]]; f, g = game(eps+[q[1]], ["x","y","z"], [0]*3); print("equal after float32, two owners:", len(g["collision"][0]), g["collision"][1])
# a tile's own file lacks the floors whose middle is in the next tile: the game has a hole, loaded does not see it
import gzip, struct
from neg_rewrite import rewrite
tot=[0,0,0]
for k in TILES[:6]:
    r = kept(k)["r"]; d = data(k); o=[v+125 for v in index()["origin"]]; t=np.asarray(r.mesh.t); names=None
    fs = {x.name.split(".")[0]: x.read_bytes() for x in (C/"out/new"/k/"mid/tiles").glob("*")}
    cut={}; hole=0
    for n, b in fs.items():
        a_, b_ = map(int, n.split("_")); bx=[a_*250-o[0], b_*250-o[1]]; bb=shapely.box(bx[0],bx[1],bx[0]+250,bx[1]+250).intersection(shapely.box(*d["tile"]))
        ts=np.concatenate([x for _,x in payload.read(b)[2]]); c=ts.astype(float).mean(1); out=(c[:,0]<bx[0])|(c[:,0]>=bx[0]+250)|(c[:,1]<bx[1])|(c[:,1]>=bx[1]+250)
        hole += shapely.union_all(shapely.polygons(ts[out][:, :, :2].astype(float))).intersection(bb).area; cut[n]=rewrite(b, {x.tobytes() for x in ts[out]})
    keys=lambda fs:{x.tobytes() for b in fs.values() for _,ts in payload.read(b)[2] for x in ts}
    print(k, "hole m2 inside the window along the tile edges", round(hole,1), "loaded's floors the same:", keys(fs)==keys(cut), flush=True)
