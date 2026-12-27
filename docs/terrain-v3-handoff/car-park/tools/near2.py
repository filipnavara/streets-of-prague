"""near.py RUN keys [png]: top floors of U and RUN against the photo mesh, in the raised surfaces and within 10 m of them, and all moved ground."""
import sys,pickle,json,numpy as np,shapely,tile as T
from terrain3 import corridors as C, sources as S
from terrain3.spikes import records as R
from terrain3_compare import photo as P
IX=json.load(open('B:/streets-of-prague/public/data/praha_now/index.json',encoding='utf-8')); CRS=S.Frame(R.BBOX).crs
RUN=T.N/'p1/runs'/sys.argv[1]
def top(run,s,k,box): return P.top(np.asarray(pickle.load(open(run/s/'mesh'/f'{k}.pkl','rb'))['r'].mesh.t,float),box)
def st(e): return f"median {np.median(e):.2f} p95 {np.percentile(e,95):.2f} >0.5 {(e>.5).sum()/16:.0f} >1 {(e>1).sum()/16:.0f} of {len(e)/16:.0f} m2" if len(e) else 'none'
for k in sys.argv[2].split(','):
    s=T.U[k][0]; i,j=map(int,k.split('_')); box=R.tile_box(i,j,IX); d,t=T.records(k); rs=C.raised(d); rs=rs[0] if isinstance(rs,tuple) else rs; g=shapely.union_all([a for a,_ in rs])
    ph,_=P.photo(box,CRS); a,b=top(T.N/'u1-gate/runs/U',s,k,box),top(RUN,s,k,box)
    Y,X=np.mgrid[0:ph.shape[0],0:ph.shape[1]]; XY=np.c_[(X.ravel()+.5)*P.CELL+box[0],(Y.ravel()+.5)*P.CELL+box[1]]
    inn=shapely.contains_xy(g,*XY.T).reshape(ph.shape); near=shapely.contains_xy(g.buffer(10),*XY.T).reshape(ph.shape)&~inn
    ok=np.isfinite(ph)&np.isfinite(a)&np.isfinite(b); 
    print('##',k,'raised',round(g.intersection(shapely.box(*box)).area),'photo cover %.2f'%np.isfinite(ph).mean(),'moved>0.05 m2',round((np.abs(a-b)>.05).sum()/16),'none before/after',round((~np.isfinite(a)).sum()/16),round((~np.isfinite(b)).sum()/16))
    for n,m in (('raised',inn),('beside, 10 m',near),('further',~inn&~near)):
        m=m&ok; mv=m&(np.abs(a-b)>.05); ea,eb=np.abs(a-ph),np.abs(b-ph); lim=ph-np.fmax(a,b)<.8
        print(f"  {n:13s} before {st(ea[m])} | after {st(eb[m])} | moved: nearer {(eb<ea-.05)[mv].sum()/16:.0f} further {(eb>ea+.05)[mv].sum()/16:.0f}; without cars, trees, roofs (mesh under 0.8 m over both): nearer {(eb<ea-.05)[mv&lim].sum()/16:.0f} further {(eb>ea+.05)[mv&lim].sum()/16:.0f}")
    if len(sys.argv)>3:
        w=(eb>ea+.05)&ok&(np.abs(a-b)>.05)&lim
        from scipy.ndimage import label
        L,n=label(w,np.ones((3,3))); z=np.bincount(L.ravel())[1:]/16
        for q in np.argsort(-z)[:8]:
            m=L==q+1
            if z[q]>=2: print('   worse %.0f m2 at'%z[q],XY[m.ravel()].mean(0).round(1).tolist(),'before %.2f after %.2f photo %.2f'%(np.median(a[m]),np.median(b[m]),np.median(ph[m])))
    np.savez_compressed(T.N/f'p1/out/near-{sys.argv[1]}-{k}.npz',a=a,b=b,ph=ph,inn=inn,box=box)
