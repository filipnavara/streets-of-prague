"""The same raised surface read from two neighbouring tiles' records: outline and height; and the two solves' top floors on the shared border."""
import pickle,json,numpy as np,shapely,tile as T
from terrain3 import corridors as C
from terrain3.oracle import Mesh
N=T.N
for a,b in (('60_62','60_63'),('54_59','55_59')):
    da,ta=T.records(a); db,tb=T.records(b); A=C.raised(da); B=C.raised(db)
    print('##',a,b,ta,tb,'one-sided surfaces',len(A),len(B))
    for (g,h) in A:
        best=max(B,key=lambda o:o[0].intersection(g).area) if B else None
        q=g.intersection(best[0]) if best else g
        if q.area<4: continue
        x0,y0,x1,y1=q.bounds; X,Y=np.meshgrid(np.arange(x0,x1,1.),np.arange(y0,y1,1.)); P=np.c_[X.ravel(),Y.ravel()]; P=P[shapely.contains_xy(q,*P.T)]
        if not len(P): continue
        u,v=h(P),best[1](P); e=np.abs(u-v); ok=np.isfinite(e)
        dist=[float(shapely.box(*t).distance(shapely.Point(P[np.nanargmax(e)]))) for t in (ta,tb)] if ok.any() and np.nanmax(e)>0 else None
        if (ok.any() and np.nanmax(e)>.02) or (np.isfinite(u)!=np.isfinite(v)).any() or g.symmetric_difference(best[0]).area>1:
            print('   at',np.round(P.mean(0),1),'area',round(g.area),round(best[0].area),'height differs by max %.2f, over 0.1 m on %d m2; NaN on one side only %d m2'%(np.nanmax(e),(e>.1).sum(),(np.isfinite(u)!=np.isfinite(v)).sum()),'metres from the tiles at the worst',dist)
    line=shapely.box(*ta).buffer(.01).intersection(shapely.box(*tb).buffer(.01)); 
    c=shapely.box(*line.bounds).centroid; x0,y0,x1,y1=line.bounds
    s=np.arange(0,max(x1-x0,y1-y0),.5); L=np.c_[np.full(len(s),(x0+x1)/2),y0+s] if y1-y0>x1-x0 else np.c_[x0+s,np.full(len(s),(y0+y1)/2)]
    n=np.array([1,0]) if y1-y0>x1-x0 else np.array([0,1]); sg=np.sign(np.dot(np.array(tb[:2])-np.array(ta[:2]),n))
    G=shapely.union_all([g for g,_ in A+B]).buffer(3)
    for run,p in (('U','u1-gate/runs/U'),('F','p1/runs/F')):
        m=[]
        for k in (a,b):
            s_=T.U[k][0]; r=pickle.load(open(N/p/s_/'mesh'/f'{k}.pkl','rb'))['r']; m.append(Mesh(np.asarray(r.mesh.t,float),list(r.mesh.owner)))
        d=[];near=[]
        for q in L:
            u=[v for v,_ in m[0].heights(*(q-sg*n*.06))]; v=[w for w,_ in m[1].heights(*(q+sg*n*.06))]
            if u and v: d.append((abs(max(u)-max(v)),abs(min(u)-min(v)),*q)); near.append(bool(shapely.contains_xy(G,*q)))
        d=np.array(d); near=np.array(near)
        for nm,k in (('all',np.ones(len(d),bool)),('at raised',near)):
            if k.any(): i=np.argmax(d[k,0]); j=np.argmax(d[k,1]); print('  ',run,nm,'border m %.0f'%(k.sum()/2),'top: >0.1 %.1f m >0.5 %.1f m max %.2f at %s'%((d[k,0]>.1).sum()/2,(d[k,0]>.5).sum()/2,d[k,0][i],d[k][i,2:].round(1)),'| lowest: >0.1 %.1f >0.5 %.1f max %.2f at %s'%((d[k,1]>.1).sum()/2,(d[k,1]>.5).sum()/2,d[k,1][j],d[k][j,2:].round(1)))
