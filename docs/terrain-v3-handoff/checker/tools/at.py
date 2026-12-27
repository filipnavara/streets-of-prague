import kit,sys,numpy as np,shapely
for s in sys.argv[1:]:
    w,k,i,x,y=s.split(","); u,d,out,kept=kit.tile(w,k); r=kept["r"]; m=kit.Mesh(r.mesh.t,r.mesh.owner); p=np.array([float(x),float(y)])
    print("##",s,{a:c for g in d["ways"] if g["id"].split("~")[0]=="OSM/w"+i for a,c in g["tags"].items() if a in("highway","layer","level","tunnel","covered","step_count","incline")},r.ledger.get("OSM/w"+i),"walks" if any("w"+i==str(z).split("/")[-1] or i in str(z) for z in r.walks) else "no walk")
    for v in("head","H"):
        for q in kit.variant(v)[0].evidence(d,shapely.box(*out[0])):
            if q[0].split("#")[0] in("OSM/w"+i,"DI/"+i+"/0","DI/"+i) and q[2].distance(shapely.Point(p))<1: print("  ",v,[round(float(c),2) for c in q[3](p)])
    print("   floors",[(round(h,2),str(m.owners[a])[:28],"under" if m.under[a] else str(r.mesh.kind[a])) for h,a in m.heights(*p)],"lidar",round(float(d["lidar"]["z"][int(round(p[1]-d["lidar"]["y0"])),int(round(p[0]-d["lidar"]["x0"]))]),2))
    for z in r.ledger if False else (): pass
