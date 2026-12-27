import kit, plantlib as L, numpy as np, shapely, sys, collections
u,data,out,k=kit.tile("nine","60_62"); r=k["r"]; o=L.owners(r); sub=np.array([x.startswith("walk/subway") for x in o])
W={w["id"]:w for w in data["ways"]}
ids=["OSM/w431095197","OSM/w1295991727","OSM/w431095424"]
m0=kit.Mesh(r.mesh.t,r.mesh.owner); q=L.moved(r,sub,-.9); m1=kit.Mesh(q.mesh.t,q.mesh.owner)
rep={(v,n):kit.judge(v,u,data,out,x,m) for v in("head","s1b") for n,x,m in(("as",r,m0),("-0.9",q,m1))}
for i in ids:
    print("==",i,W[i]["tags"],"len",round(shapely.LineString(W[i]["pts"][:,:2]).length,1))
    for v in("head","s1b"):
        rt={a[0]:a for a in kit.variant(v)[0].evidence(data,shapely.box(*out[0]))}
        for n in("as","-0.9"):
            ps=[p for p in rep[v,n]["problems"] if p[0].split("#")[0]==i]; print(v,n,collections.Counter(p[2] for p in ps), [p[7] for p in ps][:3])
        for rid,a in rt.items():
            if rid.split("#")[0]!=i: continue
            p=kit.variant(v)[0].points(a[2])[::4]
            print(v,rid,[(round(a[3](x)[0],2),round(a[3](x)[1],1),[round(h,2) for h,_ in m0.heights(*x)]) for x in p])
