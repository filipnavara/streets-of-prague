import kit, plantlib as L, numpy as np, collections,sys
u,data,out,k=kit.tile("nine","60_62"); r=k["r"]; o=L.owners(r); sub=np.array([x.startswith("walk/subway") for x in o])
m0=kit.Mesh(r.mesh.t,r.mesh.owner)
for dz in(None,.6,-.6,.9,-.9,1.6,-1.6):
    q=L.moved(r,sub,dz); m=kit.Mesh(q.mesh.t,q.mesh.owner)
    for v in sys.argv[1].split(","):
        rep=kit.judge(v,u,data,out,q,m); c=rep.get("problems",[])
        print(dz,v,rep.get("clusters"),{i:len([1 for p in c if p[0].split("#")[0]=="OSM/w"+i]) for i in("431095197","1295991727","431095424")})
