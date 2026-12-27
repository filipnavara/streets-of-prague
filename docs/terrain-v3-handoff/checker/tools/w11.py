import kit, plantlib as L, numpy as np, collections, json
u,data,out,k=kit.tile("nine","60_62"); r=k["r"]; o=L.owners(r); sub=np.array([x.startswith("walk/subway") for x in o])
q=L.moved(r,sub,-.9); m0=kit.Mesh(r.mesh.t,r.mesh.owner); m=kit.Mesh(q.mesh.t,q.mesh.owner); v="H"
T={w["id"]:w["tags"] for w in data["ways"]}
E=kit.variant(v)[0]; rt={a[0]:a for a in E.evidence(data,shapely.box(*out[0]))} if 0 else {}
import shapely
rt={a[0]:a for a in E.evidence(data,shapely.box(*out[0]))}
for i in("OSM/w431095197","OSM/w1295991727"):
    for xy,w in rt[i][3].meets: print(i,np.round(xy,1),w,{a:b for a,b in T[w].items() if a in("highway","level","step_count","layer","conveying","incline")}, "gone" if w not in rt else "", r.ledger.get(w))
A,B=(kit.judge(v,u,data,out,x,y)["problems"] for x,y in((r,m0),(q,m)))
key=lambda p:(p[0],p[2],p[3],p[4]); have={key(p):p[6] for p in A}
new=[p for p in B if key(p) not in have or abs(p[6] or 0)>abs(have[key(p)] or 0)+.2]
c=collections.Counter((p[0],p[2]) for p in new); print(len(A),len(B),len(new)); print(c.most_common(60))
