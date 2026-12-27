"""open.py keys: moved ground in the open (LiDAR read there): off LiDAR before and after, and places where it got worse."""
import sys,numpy as np,shapely,tile as T
from scipy.ndimage import label
from terrain3 import corridors as C
for k in sys.argv[1].split(','):
    z=np.load(T.N/f'p1-check-results/out/mv-{k}.npz'); a,b,ph,box=z['a'],z['b'],z['ph'],z['box']; d,t=T.records(k)
    Y,X=np.mgrid[0:a.shape[0],0:a.shape[1]]; XY=np.c_[(X.ravel()+.5)*.25+box[0],(Y.ravel()+.5)*.25+box[1]]
    m=(np.abs(a-b)>.1); un=C.unread(d); o=np.zeros(a.shape,bool); o[m]=~shapely.intersects_xy(un.buffer(.5),*XY[m.ravel()].T); L=C.Lidar(d['lidar']); l=np.full(a.shape,np.nan); 
    if not o.any(): print('##',k,'none'); continue
    l[o]=L.at(XY[o.ravel()]); ea,eb=np.abs(a-l),np.abs(b-l)
    print('##',k,'open and moved m2 %.1f | off LiDAR median %.2f -> %.2f p95 %.2f -> %.2f | nearer %.1f further %.1f | over 1 m %.1f -> %.1f'%(o.sum()/16,np.median(ea[o]),np.median(eb[o]),*np.percentile(ea[o],[95]),*np.percentile(eb[o],[95]),(eb<ea-.1)[o].sum()/16,(eb>ea+.1)[o].sum()/16,(ea[o]>1).sum()/16,(eb[o]>1).sum()/16),flush=True)
    G,n=label(o&(eb>ea+.1),np.ones((3,3))); s=np.bincount(G.ravel(),minlength=n+1)[1:]/16
    for q in np.argsort(-s)[:10]:
        if s[q]<1: break
        w=G==q+1; p=XY[w.ravel()]; c=p[np.argmin(np.hypot(*(p-p.mean(0)).T))]
        print('   worse %.1f m2 at %s before %.2f after %.2f lidar %.2f photo %.2f'%(s[q],c.round(1).tolist(),np.median(a[w]),np.median(b[w]),np.median(l[w]),np.nanmedian(ph[w]) if np.isfinite(ph[w]).any() else np.nan))
