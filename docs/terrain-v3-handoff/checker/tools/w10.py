import kit, plantlib as L, numpy as np, collections
u,data,out,k=kit.tile("nine","60_62"); r=k["r"]; o=L.owners(r); sub=np.array([x.startswith("walk/subway") for x in o])
q=L.moved(r,sub,None); m=kit.Mesh(q.mesh.t,q.mesh.owner)
for v in "head","H":
    rep=kit.judge(v,u,data,out,q,m)
    for f in rep["features"]:
        if f["kind"]=="track":
            for c in f["clusters"][:2]: print(v,f["route"],c["checks"],c["at"],str(c["detail"])[:140])
