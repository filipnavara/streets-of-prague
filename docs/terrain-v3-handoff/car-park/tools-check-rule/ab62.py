import sys,json,numpy as np,shapely,tile as T
from terrain3 import corridors as C
from terrain3.oracle import Mesh
from terrain3_compare import photo as P
from terrain3 import sources as S
from terrain3.spikes import records as R
v=sys.argv[1]; f=C.raised
d,t=T.records('60_62')
bad={'clash':['1000418334275'],'overpav':['1000332517782','1000332517781','1000197744121'],'both':['1000418334275','1000332517782','1000332517781','1000197744121']}.get(v,[])
B=[C.polygon(a) for a in d['areas'] if a['level']>0 and any(b in a['id'] for b in bad)]
if B: C.raised=lambda x:[(g,h) for g,h in f(x) if not any(b.contains(g.representative_point()) for b in B)]
if v=='none': C.raised=lambda x:[]
w=T.work(d,t); r=w.result if hasattr(w.result,'mesh') else w.r; m=Mesh(np.asarray(r.mesh.t,float),list(r.mesh.owner))
IX=json.load(open('B:/streets-of-prague/public/data/praha_now/index.json',encoding='utf-8')); box=R.tile_box(60,62,IX); ph=P.photo(box,S.Frame(R.BBOX).crs)[0]
for n,(x0,y0,x1,y1) in {'foot of the street (-2263..-2245,2571..2583)':(-2263,2571,-2245,2583),'(-2297..-2286,2590..2600)':(-2297,2590,-2286,2600)}.items():
    e=[];h=[]
    for x in range(x0,x1):
        for y in range(y0,y1):
            p=ph[int((y+.5-box[1])/P.CELL),int((x+.5-box[0])/P.CELL)]; q=[a for a,_ in m.heights(x+.513,y+.517)]
            if q and np.isfinite(p) and p<207.5: e.append(max(q)-p);h.append(min(q)-p)
    e=np.array(e);h=np.array(h); print(v,n,'cells where the photo mesh has the low floor: %d m2, top floor over it by median %.2f p90 %.2f, >0.5 m %d m2; lowest median %.2f'%(len(e),np.median(e),np.percentile(e,90),(np.abs(e)>.5).sum(),np.median(h)),flush=True)
