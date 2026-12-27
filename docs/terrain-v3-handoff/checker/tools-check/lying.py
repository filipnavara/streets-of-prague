import json, kit, numpy as np, shapely, collections
R=[json.loads(l) for l in open(kit.X/"out/cover.jsonl",encoding="utf-8")]
for w,k,r in R:
    if r is None: continue
    for q in r["rows"]:
        if q[1]=="road": print("ROAD",k,q)
    if not r["lying"]: continue
    u,d,out,s=kit.tile(w,k); E=kit.variant("N")[0]; H=kit.variant("H")[0]; box=shapely.union_all([shapely.box(*b) for b in out]); m=kit.Mesh(s.mesh.t,s.mesh.owner)
    left=dict(getattr(s,"left",[]) or [])
    for i in r["lying"]:
        g=[x for x in d["ways"] if x["id"]==i][0]; l=shapely.LineString(g["pts"][:,:2]).intersection(box)
        if l.length<=0: continue
        p=E.points(shapely.line_merge(l) if l.geom_type!="LineString" else l) if l.geom_type in("LineString",) else np.array([l.interpolate(.5,True).coords[0]])
        z=[v[2] for v in E.evidence(d,box) if 0]
        top=[[(round(h,2),str(m.owners[a])[:24]) for h,a in m.heights(*q)] for q in p[::max(1,len(p)//4)]]
        print(k,i,round(l.length,1),{a:c for a,c in g["tags"].items() if a in("highway","level","layer","tunnel","covered","indoor","access","foot")},top[:4])
