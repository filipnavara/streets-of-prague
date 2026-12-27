import kit, sys, numpy as np, shapely
E=kit.variant("Z2")[0]
for s in sys.argv[1:]:
    w,k,i=s.split(","); u,d,out,kept=kit.tile(w,k); r=kept["r"]; m=kit.Mesh(r.mesh.t,r.mesh.owner); box=shapely.box(*out[0]); L=d["lidar"]
    x=[g for g in d["ways"] if g["id"]=="OSM/w"+i][0]; l=shapely.LineString(x["pts"][:,:2]); p=E.points(l)
    print("##",k,i,x["tags"],r.ledger.get("OSM/w"+i)); 
    z={q[0]:q[3] for q in E.evidence(d,box)}; h={q[0]:q[3] for q in kit.variant("head")[0].evidence(d,box)}
    for q in p[::max(1,len(p)//6)]:
        if not box.contains(shapely.Point(q)): continue
        li=lambda a: round(float(L["z"][int(round(a[1]-L["y0"])),int(round(a[0]-L["x0"]))]),1)
        a=[(round(b,1),str(m.owners[c])[:26]) for b,c in m.heights(*q)]
        print("  ",q.round(1).tolist(),"floors",a,"lidar",li(q),"new",[round(float(v),2) for v in z.get("OSM/w"+i,lambda _:(np.nan,0))(q)],"head",[round(float(v),2) for v in h.get("OSM/w"+i,lambda _:(np.nan,0))(q)])
    e=[tuple(np.round(x["pts"][n][:2],1)) for n in(0,-1)]
    for g in d["ways"]:
        if g is not x and len(g["pts"]) and "highway" in g["tags"] and any(tuple(np.round(v[:2],1)) in e for v in g["pts"]): print("   joins",g["id"],{a:b for a,b in g["tags"].items() if a in("highway","level","layer","tunnel","covered","bridge","incline","step_count")},r.ledger.get(g["id"]))
    for g in d["ways"]:
        if g is not x and len(g["pts"])>1 and (g["tags"].get("highway") or g["tags"].get("railway")) and shapely.LineString(g["pts"][:,:2]).crosses(l): print("   crosses",g["id"],{a:b for a,b in g["tags"].items() if a in("highway","railway","level","layer","tunnel","bridge")})
