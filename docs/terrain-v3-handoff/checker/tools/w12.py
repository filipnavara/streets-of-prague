import kit, plantlib as L, numpy as np, collections, sys, shapely
w,t=sys.argv[1:3]; u,data,out,k=kit.tile(w,t); r=k["r"]; o=L.owners(r); sub=np.array([x.startswith("walk/subway") for x in o])
E=kit.variant("H")[0]; T={w["id"]:w["tags"] for w in data["ways"]}; J=E.joints
for dz in(0,-.6,-.9,.6,.9):
    q=L.moved(r,sub,dz); m=kit.Mesh(q.mesh.t,q.mesh.owner); keep={}
    def spy(rd): keep.update(rd); return J(rd)
    E.joints=spy; E.judge(data,out,m,m); E.joints=J
    flat={i for i in keep if T.get(i.split("#")[0],{}).get("highway") in E.WALKS and E.below(T[i.split("#")[0]])=="flat"}
    c=collections.Counter(); ex=[]
    for i in keep:
        g=T.get(i.split("#")[0],{})
        if g.get("highway")!="steps": continue
        for xy,ot in keep[i][1].meets:
            if not any(ot==f.split("#")[0] for f in flat): continue
            p=keep[i][0]; 
            if not len(p) or np.hypot(*(p[:,:2]-xy).T).min()>.6: c["no point"]+=1; continue
            n=[float(d.split()[0]) for ch,at,_,d in keep[i][2] if ch=="step" and np.hypot(*(np.asarray(at)[:2]-xy))<=E.MEETS]
            j=np.hypot(*(p[:,:2]-xy).T).argsort()[:6]
            c["step" if n else "none"]+=1; ex.append((i,n[:2],np.round(np.sort(p[j,2]-.0),2).tolist()))
    print(dz,dict(c)); print("   ",ex[:5])
