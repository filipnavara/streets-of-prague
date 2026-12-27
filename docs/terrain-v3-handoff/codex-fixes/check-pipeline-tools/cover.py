from common import *
setup("new")
import numpy as np, shapely
for k in TILES:
    r=kept(k)["r"]; b=shapely.box(*data(k)["tile"]); T=np.asarray(r.mesh.t)[:, :, :2]; l=np.array([-99 if v is None else v for v in r.mesh.level]); g=np.array(r.mesh.ground,bool)
    P=shapely.polygons(T[(l==0)|g]); P=P[shapely.area(P)>1e-9]; u=shapely.union_all(shapely.set_precision(P,1e-4)); e=b.difference(u); rim=b.difference(b.buffer(-.2,join_style="mitre"))
    print(k,"output without level-0 floor m2",round(e.area,2),"in the outer 0.2 m:",round(e.intersection(rim).area,2),"of",round(rim.area,1), flush=True)
