"""lost.py keys: lower floors (under the top one) that were there before and are gone, or new; by stack compare on a 1 m grid where anything moved."""
import sys,pickle,numpy as np,shapely,tile as T
from scipy.ndimage import label
from terrain3.oracle import Mesh
from terrain3 import corridors as C
from terrain3.spikes import records as R
import json
IX=json.load(open('B:/streets-of-prague/public/data/praha_now/index.json',encoding='utf-8'))
for k in sys.argv[1].split(','):
    s=T.U[k][0]; i,j=map(int,k.split('_')); b=R.tile_box(i,j,IX); d,t=T.records(k)
    ms=[Mesh(np.array((r:=pickle.load(open(T.N/n/s/'mesh'/f'{k}.pkl','rb'))['r']).mesh.t),list(r.mesh.owner)) for n in('u1-gate/runs/U','p1-check-results/runs/F')]
    X,Y=np.meshgrid(np.arange(b[0]+.51,b[2],1.),np.arange(b[1]+.53,b[3],1.)); xy=np.c_[X.ravel(),Y.ravel()]
    H=[[[v[0] for v in q] for q in m.heights_many(xy)] for m in ms]
    n=np.array([[len(q) for q in h] for h in H]); print('##',k,'points with a lower floor',(n>1).sum(1).tolist(),'none',(n==0).sum(1).tolist())
    lose=((n[0]>1)&(n[1]==1)).reshape(X.shape); new=((n[0]==1)&(n[1]>1)).reshape(X.shape)
    for nm,w in(('lower floor gone',lose),('lower floor new',new)):
        L,m=label(w,np.ones((3,3)))
        for q in range(1,m+1):
            c=(L==q).ravel()
            if c.sum()<6: continue
            p=xy[c]; e=np.argmin(np.hypot(*(p-p.mean(0)).T)); at=np.flatnonzero(c)[e]; g=shapely.Point(xy[at]).buffer(6)
            print('  ',nm,int(c.sum()),'m2 at',xy[at].round(1).tolist(),'before',[round(v,1) for v in H[0][at]],'after',[round(v,1) for v in H[1][at]],'ways',[(v['id'][5:],*(f'{a}={v["tags"][a]}' for a in('highway','railway','layer','level','tunnel','covered','indoor') if a in v['tags'])) for v in d['ways'] if len(v['pts'])>1 and shapely.LineString(v['pts'][:,:2]).intersects(g)][:7])
