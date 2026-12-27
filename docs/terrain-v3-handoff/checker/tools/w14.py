import kit,shapely,numpy as np,sys
w,t,i,x,y=sys.argv[1:6]; u,d,out,k=kit.tile(w,t); p=np.array([float(x),float(y)])
for v in "head M A B C F ST L".split():
    for a in kit.variant(v)[0].evidence(d,shapely.box(*out[0])):
        if a[0].split("#")[0]=="OSM/w"+i: print(v,[round(float(c),2) for c in a[3](p)])
E=kit.variant("H")[0]
for q in d["ways"]:
    if len(q["pts"])>1 and q["tags"].get("highway") and shapely.LineString(q["pts"][:,:2]).distance(shapely.Point(p))<45 and (E.below(q["tags"]) or q["tags"]["highway"]=="steps"): 
        g=q["tags"]; print(q["id"],g["highway"],g.get("level"),g.get("layer"),g.get("step_count"),g.get("incline"),g.get("tunnel"),g.get("conveying"),round(shapely.LineString(q["pts"][:,:2]).length,1),np.round(q["pts"][[0,-1],:2],1).tolist(),"climb",E.climb(q),"absent" if E.absent(g) else "",k["r"].ledger.get(q["id"]))
