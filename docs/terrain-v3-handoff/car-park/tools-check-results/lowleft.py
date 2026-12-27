"""what of the two levels of the car park and of all raised surfaces is still not flat: against the photo mesh and against the survey's own edges"""
import numpy as np,shapely,json,tile as T
from scipy.ndimage import label
from terrain3 import corridors as C
import park
d,_=T.records('60_63'); z=park.zones(d); q=np.load(T.N/'p1-check-results/out/mv-60_63.npz')
for n,g in z.items():
    k=shapely.contains_xy(g.buffer(-.25),*park.XY.T).reshape(park.PH.shape); own=np.median(park.PH[k&np.isfinite(park.PH)])
    w=k&(np.abs(q['b']-park.PH)>.4)&(np.abs(park.PH-own)<.6); L,m=label(w,np.ones((3,3)))
    print(n,'still over 0.4 m off, open cells:',[(round((L==i+1).sum()/16,1),park.XY[(L==i+1).ravel()].mean(0).round(1).tolist(),'after %.2f photo %.2f before %.2f'%tuple(np.median(q[s][L==i+1]) for s in('b','ph','a'))) for i in range(m) if (L==i+1).sum()>=16])
for key in ('60_63','60_62','57_55','55_59','54_59','54_57','94_40'):
    d,t=T.records(key); q=np.load(T.N/f'p1-check-results/out/mv-{key}.npz'); b=q['box']; rs=C.raised(d); Y,X=np.mgrid[0:q['a'].shape[0],0:q['a'].shape[1]]; XY=np.c_[(X.ravel()+.5)*.25+b[0],(Y.ravel()+.5)*.25+b[1]]
    print('##',key)
    for g,f in rs:
        m=shapely.contains_xy(g.buffer(-.3),*XY.T); 
        if m.sum()<64: continue
        h=f(XY[m]); A,B,Pp=(q[s].ravel()[m] for s in('a','b','ph')); ok=np.isfinite(h); st=lambda v:'%.2f/%.2f'%(np.nanmedian(v),np.nanpercentile(v,95)) if np.isfinite(v).any() else '-'
        big=ok&(np.abs(B-h)>.5)
        print('  raised %6.0f m2 at %s edges %.2f..%.2f | off its edges before %s after %s, over 0.5 m %.1f -> %.1f m2 | off the photo %s -> %s; edges themselves off the photo %s'%(m.sum()/16,np.round(g.representative_point().coords[0],1).tolist(),np.nanmin(h),np.nanmax(h),st(np.abs(A-h)),st(np.abs(B-h)),(ok&(np.abs(A-h)>.5)).sum()/16,big.sum()/16,st(np.abs(A-Pp)),st(np.abs(B-Pp)),st(np.abs(h-Pp))), 'worst at',XY[m][np.nanargmax(np.where(ok,np.abs(B-h),0))].round(1).tolist())
