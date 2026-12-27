"""look.py WHICH TILE WAY V [every]: a way's tags, the checker's height, its slack and the floors with owners along it."""
import sys,kit,numpy as np,shapely
w,t,i,v=sys.argv[1:5]; ev=int(sys.argv[5]) if len(sys.argv)>5 else 6
u,d,out,k=kit.tile(w,t); r=k["r"]; m=kit.Mesh(r.mesh.t,r.mesh.owner); E,_=kit.variant(v)
i="OSM/w"+i if not i.startswith(("OSM","DI")) else i
for x in d["ways"]:
    if x["id"].split("~")[0]==i: print(x["id"],x["tags"],round(shapely.LineString(x["pts"][:,:2]).length,1),"ledger",r.ledger.get(x["id"]))
for rid,mode,g,z,_ in E.evidence(d,shapely.union_all([shapely.box(*b) for b in out])):
    if rid.split("#")[0]!=i: continue
    print(rid,mode,round(g.length,1),"meets",getattr(z,"meets",None))
    l=d["lidar"]
    for p in E.points(g)[::ev]: print("  ",np.round(p,1),"want",round(z(p)[0],2),"slack",round(z(p)[1],2),"how",z.how(p) if hasattr(z,"how") else "","lidar",round(float(l["z"][int(round(p[1]-l["y0"])),int(round(p[0]-l["x0"]))]),2),[(round(h,2),str(m.owners[q])[:26],"under" if m.under[q] else str(r.mesh.kind[q])) for h,q in m.heights(*p)])
