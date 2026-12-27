import pickle,numpy as np
from pathlib import Path
N=Path(__file__).resolve().parents[2]
for v,f in(('now','s3/runs/G'),('patch','u1-gate/runs/U')):
    m=pickle.load(open(N/f/'regions/mesh/60_63.pkl','rb'))['r'].mesh; t=np.array(m.t,float); c=t.mean(1); n=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]); a=np.linalg.norm(n,axis=1)/2; sl=np.hypot(n[:,0],n[:,1])/np.maximum(abs(n[:,2]),1e-9)
    k=(c[:,0]>-2215)&(c[:,0]<-2140)&(c[:,1]>2680)&(c[:,1]<2770)&(sl>.12)&(sl<3)&(a>.05); by={}
    for i in np.flatnonzero(k):
        o=str(m.owner[i]); 
        if o.startswith(('land','walk','path','foot')): by.setdefault(o,[]).append(i)
    print('##',v)
    for o,q in sorted(by.items(),key=lambda x:-a[x[1]].sum())[:7]:
        q=np.array(q); w=a[q]; print(o,'m2 %.0f'%w.sum(),'centre',np.average(c[q],axis=0,weights=w).round(1),'z %.1f-%.1f'%(t[q][:,:,2].min(),t[q][:,:,2].max()),'slope med %.2f'%np.median(sl[q]))
        cells={}
        for i in q: cells.setdefault((int(c[i,0]//6*6),int(c[i,1]//6*6)),[]).append(i)
        for g,e in sorted(cells.items(),key=lambda x:-a[x[1]].sum())[:6]: print('    ',g,'%.0f m2'%a[e].sum(),'z %.1f-%.1f'%(t[e][:,:,2].min(),t[e][:,:,2].max()))
