import pickle,numpy as np,shapely,tile as T
from scipy.ndimage import label
from terrain3 import corridors as C
from terrain3.oracle import Mesh
for k in ('60_62','60_63','55_59','57_55','94_40','54_59','54_57'):
    s=T.U[k][0]; r={n:pickle.load(open(T.N/p/s/'mesh'/f'{k}.pkl','rb'))['r'] for n,p in (('U','u1-gate/runs/U'),('F','p1/runs/F'))}
    d,t=T.records(k); W={n:{v.id:np.asarray(v.z) for q in x.walks for v in ([q] if q.steps else q.parts)} for n,x in r.items()}
    print('##',k,'subways',len(W['U']),len(W['F']),'moved over 0.5 m:',[(i,W['U'][i][[0,-1]].round(2).tolist(),W['F'][i][[0,-1]].round(2).tolist()) for i in W['U'] if i in W['F'] and np.abs(W['U'][i]-W['F'][i]).max()>.5],'gone',set(W['U'])^set(W['F']))
    M={n:Mesh(np.asarray(x.mesh.t,float),list(x.mesh.owner)) for n,x in r.items()}; rs=C.raised(d); G=shapely.union_all([g for g,_ in rs]); al=C.aloft(d); ho=shapely.union_all([C.polygon(a) for a in d['areas'] if a['kind']=='building'])
    X,Y=np.meshgrid(np.arange(np.ceil(t[0]),t[2]),np.arange(np.ceil(t[1]),t[3])); P=np.c_[X.ravel()+.013,Y.ravel()+.017]; near=shapely.dwithin(G,shapely.points(P),15)&~shapely.contains_xy(G,*P.T)
    D=np.zeros(len(P)); lo={}
    for i in np.flatnonzero(near):
        h=[[v for v,_ in M[n].heights(*P[i])] for n in 'UF']
        if all(h): D[i]=min(h[1])-min(h[0]); lo[i]=(min(h[0]),min(h[1]))
    for sg,nm in ((1,'rose'),(-1,'fell')):
        L,n=label((D*sg>.5).reshape(X.shape),np.ones((3,3)))
        for q in sorted(range(1,n+1),key=lambda q:-(L==q).sum())[:6]:
            m=np.flatnonzero(L.ravel()==q)
            if len(m)>3: print('  lowest floor',nm,len(m),'m2 at',P[m].mean(0).round(1).tolist(),'median %.2f -> %.2f'%tuple(np.median([lo[i] for i in m],0)),'aloft %.0f%% building %.0f%%'%(100*shapely.intersects_xy(al,*P[m].T).mean(),100*shapely.intersects_xy(ho,*P[m].T).mean()))
