"""two.py: the same place solved from the records of 60_62 and of 60_63."""
import sys,numpy as np,tile as T,shapely
from concurrent.futures import ProcessPoolExecutor
from terrain3.oracle import Mesh
PL={'border':[-2245,2655,-2185,2705],'car park':[-2245,2695,-2190,2735],'arcade streets':[-2300,2590,-2240,2640]}
def one(a):
    p,k=a; d,_=T.records(k); w=T.work(d,PL[p]); return Mesh(np.asarray(w.result.mesh.t,float),list(w.result.mesh.owner)) if hasattr(w.result,'mesh') else Mesh(np.asarray(w.r.mesh.t,float),list(w.r.mesh.owner))
def col(a):
    m=one(a); x0,y0,x1,y1=PL[a[0]]; return [[(max(h),min(h)) if h else (np.nan,)*2 for h in [[v for v,_ in m.heights(x+.513,y+.517)]]][0] for y in range(y0,y1) for x in range(x0,x1)]
if __name__=='__main__':
    with ProcessPoolExecutor(3) as ex:
        J=[(p,k) for p in PL for k in ('60_62','60_63')]; R=dict(zip(J,ex.map(col,J)))
    for p in PL:
        a,b=np.array(R[p,'60_62']),np.array(R[p,'60_63']); x0,y0,x1,y1=PL[p]
        for i,n in enumerate(('top','lowest')):
            e=np.abs(a[:,i]-b[:,i]); j=int(np.nanargmax(e)); print(p,n,'over 0.1: %d over 0.5: %d of %d m2, max %.2f at'%((e>.1).sum(),(e>.5).sum(),len(e),e[j]),(x0+j%(x1-x0),y0+j//(x1-x0)),'values',a[j,i].round(2),b[j,i].round(2),'none one side',int((np.isfinite(a[:,i])!=np.isfinite(b[:,i])).sum()))
