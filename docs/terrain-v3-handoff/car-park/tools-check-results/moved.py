"""moved.py: every connected place over 4 m2 where the top floor moved over 0.1 m, HEAD (run U) to the patched run, by the photo mesh and the survey."""
import sys,pickle,json,numpy as np,shapely,tile as T
from scipy.ndimage import label
from terrain3 import corridors as C, sources as S
from terrain3.spikes import records as R
from terrain3_compare import photo as P
IX=json.load(open('B:/streets-of-prague/public/data/praha_now/index.json',encoding='utf-8')); CRS=S.Frame(R.BBOX).crs
RUN=T.N/sys.argv[1]
def top(run,s,k,box): return P.top(np.asarray(pickle.load(open(run/s/'mesh'/f'{k}.pkl','rb'))['r'].mesh.t,float),box)
tot={}
for k in sys.argv[2].split(','):
    s=T.U[k][0]; i,j=map(int,k.split('_')); box=R.tile_box(i,j,IX); d,t=T.records(k); rs=C.raised(d); g=shapely.union_all([a for a,_ in rs])
    ho=shapely.union_all([C.polygon(a) for a in d['areas'] if a['kind']=='building']); al=C.aloft(d)
    lp=[(l['level'],shapely.LineString(l['pts'][:,:2]),l['pts']) for l in d['lines'] if len(l['pts'])>1]
    ph,_=P.photo(box,CRS); a,b=top(T.N/'u1-gate/runs/U',s,k,box),top(RUN,s,k,box)
    a[~np.isfinite(a)]=np.nan; b[~np.isfinite(b)]=np.nan; ph[~np.isfinite(ph)]=np.nan
    Y,X=np.mgrid[0:ph.shape[0],0:ph.shape[1]]; XY=np.c_[(X.ravel()+.5)*P.CELL+box[0],(Y.ravel()+.5)*P.CELL+box[1]]
    inn=shapely.contains_xy(g,*XY.T).reshape(ph.shape); hh=shapely.contains_xy(ho,*XY.T).reshape(ph.shape); aa=shapely.contains_xy(al,*XY.T).reshape(ph.shape)
    mv=(np.abs(a-b)>.1); L,n=label(mv,np.ones((3,3))); z=np.bincount(L.ravel(),minlength=n+1)
    # split a place into raised / not
    print('##',k,'moved m2',round(mv.sum()/16,1),'nan before/after',np.isnan(a).sum()/16,np.isnan(b).sum()/16,flush=True)
    out=[]
    for q in range(1,n+1):
        if z[q]/16<4: continue
        for nm,sel in (('raised',inn),('ground',~inn)):
            m=(L==q)&sel
            if m.sum()/16<4: continue
            c=XY[m.ravel()].mean(0); ea,eb=np.abs(a-ph)[m],np.abs(b-ph)[m]; ok=np.isfinite(ea)&np.isfinite(eb)
            low=ok&((ph-np.fmax(a,b))[m]<.8)
            # nearest actual cell to the middle
            w=XY[m.ravel()]; c=w[np.argmin(np.hypot(*(w-c).T))]
            v=lambda x:round(float(np.nanmedian(x)),2) if np.isfinite(x).any() else None
            out.append(dict(tile=k,at=c.round(1).tolist(),part=nm,m2=round(m.sum()/16,1),before=v(a[m]),after=v(b[m]),photo=v(ph[m]),d_med=v((b-a)[m]),nearer=round((eb<ea-.05)[low].sum()/16,1),further=round((eb>ea+.05)[low].sum()/16,1),unseen=round((~low).sum()/16,1),house=round(hh[m].mean(),2),aloft=round(aa[m].mean(),2),over1a=round((ea[low]>1).sum()/16,1),over1b=round((eb[low]>1).sum()/16,1)))
    out.sort(key=lambda r:-r['m2'])
    for r in out: print('  ',json.dumps(r))
    np.savez_compressed(T.N/f'p1-check-results/out/mv-{k}.npz',a=a,b=b,ph=ph,inn=inn,house=hh,aloft=aa,box=box,L=L)
