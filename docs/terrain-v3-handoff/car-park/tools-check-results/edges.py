"""edges.py RUN: steps at shared edges between solved tuning tiles next to those that moved: floors 0.02 m either side of the edge, before (U) and after."""
import sys,pickle,json,numpy as np,tile as T
from terrain3.spikes import records as R
from terrain3.oracle import Mesh
IX=json.load(open('B:/streets-of-prague/public/data/praha_now/index.json',encoding='utf-8'))
def mesh(run,k):
    f=[run/s/'mesh'/f'{k}.pkl' for s in ('regions','census') if (run/s/'mesh'/f'{k}.pkl').exists()]
    r=pickle.load(open(f[0],'rb'))['r']; return Mesh(np.array(r.mesh.t),list(r.mesh.owner))
c={}
def M(run,k):
    if (run,k) not in c: c[run,k]=mesh(run,k)
    return c[run,k]
U,F=T.N/'u1-gate/runs/U',T.N/sys.argv[1]
def top(m,x,y):
    h=m.heights(x,y)[0]; return h[0] if len(h) else np.nan
done=set()
for k in '60_63,60_62,55_59,57_55,94_40,54_59,54_57'.split(','):
    i,j=map(int,k.split('_')); b=R.tile_box(i,j,IX)
    for di,dj in ((1,0),(-1,0),(0,1),(0,-1)):
        o=f'{i+di}_{j+dj}'
        if o not in T.TUNING or (o,k) in done: continue
        done.add((k,o)); s=np.arange(.5,b[2]-b[0],.5); e=.02
        if di: x=b[2] if di>0 else b[0]; P=[(x-di*e,b[1]+v) for v in s]; Q=[(x+di*e,b[1]+v) for v in s]
        else: y=b[3] if dj>0 else b[1]; P=[(b[0]+v,y-dj*e) for v in s]; Q=[(b[0]+v,y+dj*e) for v in s]
        d=[np.array([abs(top(M(r,k),*p)-top(M(r,o),*q)) for p,q in zip(P,Q)]) for r in (U,F)]
        worse=np.flatnonzero(d[1]>d[0]+.05)
        print(k,o,'edge m',len(s)/2,'steps over 0.1 m: %.1f -> %.1f m; over 0.5 m: %.1f -> %.1f m; over 1: %.1f -> %.1f; max %.2f -> %.2f'%tuple(q for lim in(.1,.5,1) for q in ((d[0]>lim).sum()/2,(d[1]>lim).sum()/2))+('' ,) if 0 else (k,o,*[round(float(q),2) for lim in(.1,.5,1) for q in ((d[0]>lim).sum()/2,(d[1]>lim).sum()/2)],round(float(np.nanmax(d[0])),2),round(float(np.nanmax(d[1])),2)),'worse at',[(np.round(P[q],1).tolist(),round(float(d[0][q]),2),round(float(d[1][q]),2)) for q in worse[:12]],len(worse)/2,'m',flush=True)
