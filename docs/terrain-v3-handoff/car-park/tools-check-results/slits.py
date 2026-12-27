"""slits.py keys: narrow gaps (closing of the raised surfaces by 1.5 m, less the surfaces) where the floor is over 1 m under the raised surface beside it: before and after; and new slivers of pit or spike anywhere (narrower than 1 m, over 0.7 m off both sides)."""
import sys,json,numpy as np,shapely,tile as T
from scipy.ndimage import label,grey_closing,grey_opening,distance_transform_edt
from terrain3 import corridors as C
for k in sys.argv[1].split(','):
    z=np.load(T.N/f'p1-check-results/out/mv-{k}.npz'); a,b,ph,box,hh,aa=z['a'],z['b'],z['ph'],z['box'],z['house'],z['aloft']; d,t=T.records(k)
    g=shapely.union_all([x for x,_ in C.raised(d)]); Y,X=np.mgrid[0:a.shape[0],0:a.shape[1]]; XY=np.c_[(X.ravel()+.5)*.25+box[0],(Y.ravel()+.5)*.25+box[1]]
    inn=shapely.contains_xy(g,*XY.T).reshape(a.shape); gap=shapely.contains_xy(g.buffer(1.5).buffer(-1.5).difference(g.buffer(.05)),*XY.T).reshape(a.shape)
    ii=distance_transform_edt(~inn,return_distances=False,return_indices=True); hb,ha=b[tuple(ii)],a[tuple(ii)]
    da,db=ha-a,hb-b
    print('##',k,'gaps between raised surfaces m2 %.1f; over 1 m below the surface: before %.1f after %.1f'%(gap.sum()/16,(gap&(da>1)).sum()/16,(gap&(db>1)).sum()/16),flush=True)
    L,n=label(gap&(db>1)&~(da>1),np.ones((3,3))); s=np.bincount(L.ravel())[1:]/16
    for q in np.argsort(-s)[:12]:
        if s[q]<1: break
        m=L==q+1; w=XY[m.ravel()]; c=w[np.argmin(np.hypot(*(w-w.mean(0)).T))]
        print('   new gap %.1f m2 at %s before %.2f after %.2f surface beside %.2f photo %.2f house %.1f aloft %.1f'%(s[q],c.round(1).tolist(),np.median(a[m]),np.median(b[m]),np.median(hb[m]),np.nanmedian(ph[m]) if np.isfinite(ph[m]).any() else np.nan,hh[m].mean(),aa[m].mean()))
    for nm,f in (('pit',lambda v:grey_closing(v,(5,5))-v),('spike',lambda v:v-grey_opening(v,(5,5)))):
        pa,pb=f(np.nan_to_num(a,nan=0))>.7,f(np.nan_to_num(b,nan=0))>.7
        L,n=label(pb&~pa&(np.abs(a-b)>.1),np.ones((3,3))); s=np.bincount(L.ravel(),minlength=n+1)[1:]/16
        print('  narrow',nm,'m2 before %.1f after %.1f new %.1f'%(pa.sum()/16,pb.sum()/16,s.sum()),'largest',[(round(s[q],1),XY[(L==q+1).ravel()].mean(0).round(1).tolist()) for q in np.argsort(-s)[:8] if s[q]>.5])
