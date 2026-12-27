"""abl.py key x0 y0 x1 y1 : top floor in a box after removing one part of patch 1 at a time."""
import sys,numpy as np,tile as T
from concurrent.futures import ProcessPoolExecutor
from terrain3 import corridors as C, fill as F, faces as FA, build as B
from terrain3_compare import photo as P
import terrain3.ground as G
k=sys.argv[1]; A=list(map(float,sys.argv[2:6]))
def go(v):
    d,t=T.records(k)
    if v=='no raised at all': C.raised=lambda d:[]
    L0=F.Land
    if v=='no soft heights on the land':
        F.Land=lambda *a,pins=(),**q:L0(*a,pins=[p for p in pins if not(len(p)>2 and p[2] is False and 'raised' in getattr(p[1],'__qualname__',''))],**q)
    if v=='lines at the wall kept in the dark':
        old=FA.Faces.__init__
        def init(self,*a,**q): old(self,*a,**q); import shapely; self.brinks=shapely.LineString()
        FA.Faces.__init__=init
    if v=='no heights in Faces':
        old=FA.Faces.__init__
        FA.Faces.__init__=lambda self,data,*a,**q: old(self,{**data,'raised':()},*a,**q)
    w=T.work(d,t); top=P.top(np.asarray(w.result.mesh.t,float),A); return v,top
if __name__=='__main__':
    with ProcessPoolExecutor(5) as ex:
        for v,top in ex.map(go,['as patched','no raised at all','no soft heights on the land','lines at the wall kept in the dark','no heights in Faces']):
            print(v); 
            for r in top[::-1][::4]: print('   ',' '.join('%6.2f'%x for x in r[::4]))
