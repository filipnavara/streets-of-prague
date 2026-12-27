import sys,pickle,json,numpy as np,shapely,tile as T
from terrain3.oracle import Mesh
from terrain3_compare import photo as P
def st(m,x,y): 
    h=sorted(round(float(v),1) for v in m.heights(x,y)[0][::2]) if 0 else m.heights(x,y); return h
for a in sys.argv[1:]:
    k,w=a.split(':'); d,_=T.records(k); v=[q for q in d['ways'] if q['id']=='OSM/'+w][0]; s='regions' if T.U[k][0]=='regions' else 'census'
    r={n:pickle.load(open(T.N/n/s/'mesh'/f'{k}.pkl','rb'))['r'] for n in('u1-gate/runs/U','p1-check-results/runs/F')}
    ms={n:Mesh(np.array(q.mesh.t),list(q.mesh.owner)) for n,q in r.items()}
    print('##',k,w,{q:x for q,x in v['tags'].items() if q in('highway','layer','level','tunnel','covered','incline','indoor','bridge')},'length %.0f'%shapely.LineString(v['pts'][:,:2]).length)
    z=np.load(T.N/f'p1-check-results/out/mv-{k}.npz'); b=z['box']; l=shapely.LineString(v['pts'][:,:2]); ss=np.arange(.5,l.length,max(2.,l.length/14))
    for q in ss:
        x,y=l.interpolate(q).coords[0]; 
        if not(b[0]<x<b[2] and b[1]<y<b[3]): continue
        f=lambda m:[round(float(h[0] if isinstance(h,(list,tuple,np.ndarray)) else h),2) for h in m.heights(x+.013,y+.017)]
        print('   %5.1f m (%.1f,%.1f) before %s after %s photo %.2f'%(q,x,y,f(ms['u1-gate/runs/U']),f(ms['p1-check-results/runs/F']),z['ph'][int((y-b[1])*4),int((x-b[0])*4)]))
    for n,q in r.items(): print('   ledger',n[:8],q.ledger.get('OSM/'+w) if hasattr(q,'ledger') else None)
