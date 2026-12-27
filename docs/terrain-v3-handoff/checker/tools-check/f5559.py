import kit
u,d,out,r=kit.tile("regions","55_59")
for g in d["ways"]:
    t=g["tags"]
    if t.get("highway") in("steps",) and any(abs(p[0]+3335)<45 and abs(p[1]-1790)<45 for p in g["pts"]):
        import shapely; L=shapely.LineString(g["pts"][:,:2]).length; print(g["id"],{a:v for a,v in t.items() if a in("level","layer","tunnel","step_count","incline","conveying")},round(L,1),"tread",round(L/int(t["step_count"]),2) if t.get("step_count","").isdigit() else None,str(r.ledger.get(g["id"]))[:40])
