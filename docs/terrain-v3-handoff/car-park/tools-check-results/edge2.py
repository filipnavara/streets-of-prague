import sys,pickle,json,numpy as np,shapely,tile as T
from terrain3 import corridors as C
from terrain3.spikes import records as R
from terrain3.oracle import Mesh
IX=json.load(open('B:/streets-of-prague/public/data/praha_now/index.json',encoding='utf-8')); b=R.tile_box(60,62,IX); y=b[3]
m={(n,k):Mesh(np.array((r:=pickle.load(open(T.N/n/'regions/mesh'/f'{k}.pkl','rb'))['r']).mesh.t),list(r.mesh.owner)) for n in('u1-gate/runs/U',sys.argv[1]) for k in('60_62','60_63')}
d,_=T.records('60_62'); d3,_=T.records('60_63'); ho=shapely.union_all([C.polygon(a) for a in d['areas'] if a['kind']=='building']); g=shapely.union_all([g for g,_ in C.raised(d)]); g3=shapely.union_all([g for g,_ in C.raised(d3)])
z={k:np.load(T.N/f'p1-check-results/out/mv-{k}.npz')['ph'] for k in('60_62','60_63')}
t=lambda M,x,yy:(M.heights(x,yy)[0] or [np.nan])[0]
for x in np.arange(b[0]+.5,b[2],.5):
    v=[float(t(m[n,k],x,yy)) for n in('u1-gate/runs/U',sys.argv[1]) for k,yy in(('60_62',y-.02),('60_63',y+.02))]
    if abs(v[3]-v[2])>abs(v[1]-v[0])+.05 or abs(v[3]-v[2])<abs(v[1]-v[0])-.05:
        p=shapely.Point(x,y); i=int((x-b[0])*4); print('x %.1f y %.1f before %.2f | %.2f  after %.2f | %.2f  step %.2f -> %.2f %s raised %d %d photo %.2f'%(x,y,*v,abs(v[1]-v[0]),abs(v[3]-v[2]),'building' if ho.intersects(p) else 'open',g.intersects(p),g3.intersects(p),z['60_62'][-1,i]))
