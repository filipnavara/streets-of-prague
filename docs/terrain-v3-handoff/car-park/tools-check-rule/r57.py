import pickle,numpy as np,shapely,tile as T
from terrain3 import corridors as C
from terrain3.oracle import Mesh
k='57_55'; s=T.U[k][0]; d,t=T.records(k); M={}
for n,p in (('U','u1-gate/runs/U'),('F','p1/runs/F')):
    r=pickle.load(open(T.N/p/s/'mesh'/f'{k}.pkl','rb'))['r']; M[n]=Mesh(np.asarray(r.mesh.t,float),list(r.mesh.owner))
un=C.unread(d); L=d['lidar']; z=L['z']; print(z.shape,L['x0'],L['y0'])
X,Y=np.meshgrid(np.arange(-2850,-2795),np.arange(875,920)); P=np.c_[X.ravel(),Y.ravel()].astype(float)+.013
f={n:[[v for v,_ in M[n].heights(*q)] for q in P] for n in M}
rs=C.raised(d); G=shapely.union_all([g for g,_ in rs]); hs=shapely.union_all([C.polygon(a) for a in d['areas'] if a['kind']=='building'])
rows=[]
for i,q in enumerate(P):
    if f['U'][i] and f['F'][i]:
        l=z[int(round(q[1]-L['y0'])),int(round(q[0]-L['x0']))]
        rows.append((*q,max(f['U'][i]),min(f['U'][i]),max(f['F'][i]),min(f['F'][i]),l,shapely.intersects_xy(un,*q),shapely.contains_xy(G,*q),shapely.contains_xy(hs,*q)))
R=np.array(rows,float); mv=np.abs(R[:,3]-R[:,5])>.3
for nm,m in (('readable open',mv&(R[:,7]==0)),('unread, not raised',mv&(R[:,7]==1)&(R[:,8]==0)),('raised',mv&(R[:,8]==1))):
    q=R[m]
    if len(q): print(nm,len(q),'m2; lowest U %.2f F %.2f lidar %.2f; |U-lidar| med %.2f p95 %.2f, |F-lidar| med %.2f p95 %.2f'%(*np.median(q[:,[3,5,6]],0),np.median(abs(q[:,3]-q[:,6])),np.percentile(abs(q[:,3]-q[:,6]),95),np.median(abs(q[:,5]-q[:,6])),np.percentile(abs(q[:,5]-q[:,6]),95)))
mv2=np.abs(R[:,2]-R[:,4])>.3; print('top moved',mv2.sum(),[ (R[mv2&(R[:,8]==v)][:,[2,4]].mean(0).round(2).tolist(),int((mv2&(R[:,8]==v)).sum())) for v in (0,1) if (mv2&(R[:,8]==v)).any()])
for y in (886,890,896,902): print(y,[(int(a[0]),round(a[3],1),round(a[5],1),round(a[6],1),int(a[7]),int(a[8]),int(a[9])) for a in R[np.abs(R[:,1]-y)<.1][::4]])
