"""The car park of 60_63: both levels against the photo mesh (judge only). zones(d); measure(top) -> table"""
import numpy as np,shapely,json,tile as T
from pathlib import Path
from terrain3 import corridors as C, sources as S
from terrain3.spikes import records as R
from terrain3_compare import photo as P
IX=json.loads(Path('B:/streets-of-prague/public/data/praha_now/index.json').read_text(encoding='utf-8')); BOX=R.tile_box(60,63,IX)
PH=P.photo(BOX,S.Frame(R.BBOX).crs)[0]
Y,X=np.mgrid[0:PH.shape[0],0:PH.shape[1]]; XY=np.c_[(X.ravel()+.5)*P.CELL+BOX[0],(Y.ravel()+.5)*P.CELL+BOX[1]]
LINE=shapely.LineString([(-2235.2,2727.3),(-2201,2712)])
def zones(d):
    by=lambda *n:shapely.union_all([C.polygon(a) for a in d['areas'] if any(('/'+a['id']).endswith(k) or k in a['id'] for k in n)])
    low,up,slab=by('2684792/0'),by('2685025/0','2685023/0'),by('2685032/0')
    return {'lower paving, 6 m from the wall':low.intersection(LINE.buffer(6)),'lower paving, all':low,'upper car park':up,'slab along the wall':slab.intersection(LINE.buffer(4.5))}
def table(top,z,name):
    out={}
    for n,g in z.items():
        k=shapely.contains_xy(g.buffer(-.25),*XY.T).reshape(PH.shape)&np.isfinite(PH)
        f=k&np.isfinite(top); own=np.median(PH[k]); open_=f&(np.abs(PH-own)<.6)  # (cars, trees and parapets stand over their own floor's median)
        r=[]
        for m in (f,open_):
            e=np.abs(top[m]-PH[m]); r.append(f"median {np.median(e):.2f} p95 {np.percentile(e,95):.2f} >0.5 {(e>.5).sum()*P.CELL**2:.0f} >1 {(e>1).sum()*P.CELL**2:.0f} of {m.sum()*P.CELL**2:.0f} m2")
        gy,gx=np.gradient(top,P.CELL); s=np.hypot(gx,gy)[f&np.isfinite(gx)&np.isfinite(gy)]
        print(f"{name:28s} {n:32s} open: {r[1]} | all: {r[0]} | floor {np.nanpercentile(top[f],5):.2f}..{np.nanpercentile(top[f],95):.2f} photo median {own:.2f} | slope median {np.median(s):.3f} p95 {np.percentile(s,95):.3f} | none {(k&~f).sum()*P.CELL**2:.0f}",flush=True)
def top(r): return P.top(np.asarray(r.mesh.t,float),BOX)
