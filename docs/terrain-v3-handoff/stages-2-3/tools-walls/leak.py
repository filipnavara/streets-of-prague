import numpy as np, shapely, common as K
W=K.walls(); a,b=K.load("62_64",100),K.load("62_64",150); A,B=(W.Walls(d["data"],d["lidar"],d["box"],d["over"]) for d in(a,b))
k=~((A.step==B.step)|(np.isnan(A.step)&np.isnan(B.step))); print("not bit-equal",k.sum(),"max",np.nanmax(abs(A.step-B.step)))
j=np.flatnonzero(np.abs(np.nan_to_num(A.step-B.step))>1e-3); print(np.c_[A.p[j],A.step[j],B.step[j],A.kind[j],A.side[j],B.side[j]].round(3))
bx=shapely.box(*A.p[j].min(0)-8,*A.p[j].max(0)+8); print("over diff",a["over"].intersection(bx).symmetric_difference(b["over"].intersection(bx)).area,"cover diff",A.cover.intersection(bx).symmetric_difference(B.cover.intersection(bx)).area)
s=lambda w:{(x,y):z for (x,y),z in zip(map(tuple,w.q),w.z)}; p,q=s(A),s(B); m=[(x,p.get(x),q.get(x)) for x in set(p)|set(q) if p.get(x)!=q.get(x) and bx.contains(shapely.Point(x))]; print("nodes",m[:10])
la,lb=a["lidar"],b["lidar"]
for x,*_ in m[:5]:
    print(x,[ (round(float(l.z[int(x[1]-l.y0),int(x[0]-l.x0)]),2),round(float(l.range[int(x[1]-l.y0),int(x[0]-l.x0)]),3)) for l in(la,lb)], [l.filled[int(x[1]-l.y0)-1:int(x[1]-l.y0)+2,int(x[0]-l.x0)-1:int(x[0]-l.x0)+2].round(2).tolist() for l in (la,lb)])
print("whole tile: over diff in rec",a["over"].symmetric_difference(b["over"].intersection(shapely.box(*a["rec"]))).area)
g=a["over"].symmetric_difference(b["over"].intersection(shapely.box(*a["rec"]))); print([ (round(x.area,1),[round(v) for v in x.bounds]) for x in shapely.get_parts(g) if x.area>.5][:8], "tile",a["box"])
