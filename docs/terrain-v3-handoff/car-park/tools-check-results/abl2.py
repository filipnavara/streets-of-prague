import sys,numpy as np,shapely,tile as T
from concurrent.futures import ProcessPoolExecutor
from terrain3 import corridors as C, fill as F
from terrain3.oracle import Mesh
def go(v):
    d,t=T.records('60_62'); Q={a['id']:C.polygon(a) for a in d['areas'] if a['id'].split('/')[1] in('1000332517672','1000332517676')}; u=shapely.union_all([g for g,_ in C.raised(d)])
    L0=F.Land
    if v=='no raised at all (patch 2 alone)': C.raised=lambda d:[]
    if v=='no soft heights': F.Land=lambda *a,pins=(),**q:L0(*a,pins=[p for p in pins if not(len(p)>2 and p[2] is False and 'raised' in getattr(p[1],'__qualname__',''))],**q)
    if v=='patch 1 alone':
        s0=C.sunk; b0=F.beneath
        def b(*a,**q):
            C.sunk=lambda t:False
            try: return b0(*a,**q)
            finally: C.sunk=s0
        F.beneath=b
    w=T.work(d,t); m=Mesh(np.array(w.result.mesh.t),list(w.result.mesh.owner)); out=[]
    for i,g in Q.items():
        g=g.intersection(u); x0,y0,x1,y1=g.bounds; X,Y=np.meshgrid(np.arange(x0,x1,.5)+.01,np.arange(y0,y1,.5)+.02); xy=np.c_[X.ravel(),Y.ravel()]; xy=xy[shapely.contains_xy(g,*xy.T)]
        h=[[z[0] for z in q] for q in m.heights_many(xy)]; out.append((i,'%.0f of %.0f m2 has a floor under the deck'%(sum(any(q[0]-z>2 for z in q[1:]) for q in h)/4,g.area)))
    return v,out
if __name__=='__main__':
    with ProcessPoolExecutor(4) as ex:
        for r in ex.map(go,['both patches','patch 1 alone','no raised at all (patch 2 alone)','no soft heights']): print(r,flush=True)
