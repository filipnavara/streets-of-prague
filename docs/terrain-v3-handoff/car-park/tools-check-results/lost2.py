import sys,pickle,numpy as np,shapely,tile as T
from terrain3.oracle import Mesh
from terrain3 import corridors as C
k=sys.argv[1]; x0,y0,x1,y1=map(float,sys.argv[2:6]); st=float(sys.argv[6]); d,t=T.records(k)
o=[Mesh(np.array((r:=pickle.load(open(T.N/n/'regions/mesh'/f'{k}.pkl','rb'))['r']).mesh.t),list(r.mesh.owner)) for n in('u1-gate/runs/U','p1-check-results/runs/F')]; own=[m.owner if hasattr(m,'owner') else None for m in o]
ar=[(a,C.polygon(a)) for a in d['areas']]; ws=[(w,shapely.LineString(w['pts'][:,:2])) for w in d['ways'] if len(w['pts'])>1]
for y in np.arange(y1,y0-.1,-st):
    for x in np.arange(x0,x1+.1,st):
        q=[m.heights(x+.01,y+.02) for m in o]; h=[[round(v[0],1) for v in p] for p in q]
        if len(h[0])!=len(h[1]) or any(abs(a-b)>.3 for a,b in zip(*h)):
            p=shapely.Point(x,y); print('(%.1f,%.1f)'%(x,y),h[0],'->',h[1],[str(own[1][v[1]])[:30] for v in q[1]] if own[1] is not None else '',' '.join(f"{a['kind']}{a['level']}" for a,g in ar if g.intersects(p)),'| ways',[w['id'][5:] for w,g in ws if g.distance(p)<2.5 and (w['tags'].get('highway') or w['tags'].get('railway'))])
