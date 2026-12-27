import sys
tree=sys.argv[1]; C="$S/codex/check-pipe/"
sys.path[:0]=[C+tree+"/pipeline", C+"new/pipeline"] if tree=="old" else [C+"new/pipeline"]
import types, tempfile, gzip, struct, json
from pathlib import Path
import numpy as np
from terrain3 import payload
def flat(x0,y0,x1,y1,z=200.0):
    a,b,c,d=(x0,y0,z),(x1,y0,z),(x1,y1,z),(x0,y1,z); return [np.array([a,b,c],float),np.array([a,c,d],float)]
def go(tris, out):
    n=len(tris); r=types.SimpleNamespace(mesh=types.SimpleNamespace(t=tris,owner=["land/1"]*n,kind=["earth"]*n,level=[0]*n,ground=[False]*n),profiles=[],decks=[])
    to=Path(tempfile.mkdtemp(dir=C+"out")); payload.write(to,r,{"lines":[],"ways":[]},out,100,{"origin":[0.,0.]}); res={}
    for f in sorted(to.glob("tiles/*")):
        b=gzip.decompress(f.read_bytes()); n=struct.unpack("<I",b[:4])[0]; h=json.loads(b[4:4+n]); res[f.name[:3]]=(h["rects"],len(h["draw"]),h["floors"])
    return res
print(tree, "floor ends exactly on the edge, output 50 m past:", go(flat(0,0,100,90), [[0,0,150,90]]))
print(tree, "floor ends 1 cm short:", go(flat(0,0,99.99,90), [[0,0,150,90]]))
print(tree, "a big face's box reaches in, the face does not:", go([np.array([[0,0,200],[100,0,200],[0,190,200]],float)], [[0,0,100,100],[60,100,100,190]]))
