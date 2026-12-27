import json,sys,kit,numpy as np,shapely,warnings; warnings.filterwarnings("ignore")
from place import ph, crs
base=lambda r:r.split("#")[0].split("~")[0].split("@")[0]; D=json.load(open(kit.X/"out/sample.json")); want=[int(a) for a in sys.argv[1].split(",")]
for n in want:
    w,k,q,near,els,st=D[n-1]; u,d,out,r=kit.tile(w,k); m=kit.Mesh(r.mesh.t,r.mesh.owner); box=shapely.union_all([shapely.box(*b) for b in out]); c=crs(d); x=np.array(q["at"][:2]); b=kit.builder("2H",w,k)
    print(f"\n[{n}] {w} {k} {q['kind']} {q['route']} {q['checks']} {q['worst']} span {q['span']} at {q['at']} {q['detail'][:80]}")
    ids=[base(q["route"])]+([base(q["detail"].split(' from ')[1].split(',')[0])] if "order" in q["checks"] and " from " in q["detail"] else [])
    ev={t:kit.variant(t)[0].evidence(d,box) for t in("H","N")}
    for i in ids:
        for g in [y for y in d["ways"] if y["id"].split("~")[0]==i and len(y["pts"])>1]:
            l=shapely.LineString(g["pts"][:,:2])
            if l.distance(shapely.Point(x))>3: continue
            print("  way",g["id"],{a:v for a,v in g["tags"].items() if a in("highway","level","layer","tunnel","covered","indoor","step_count","incline","bridge","access","location")},"len",round(l.length,1),"ledger",str(r.ledger.get(g["id"]))[:90]); a=l.project(shapely.Point(x))
            for s in sorted({max(0,a-12),max(0,a-5),a,min(l.length,a+5),min(l.length,a+12)}):
                p=np.array(l.interpolate(s).coords[0]); li=d["lidar"]; lz=round(float(li["z"][int(round(p[1]-li["y0"])),int(round(p[0]-li["x0"]))]),2)
                W={t:next(([round(float(v),2) for v in e[3](p)] for e in ev[t] if e[0].split("#")[0]==g["id"]),None) for t in ev}
                print("     s",round(s,1),[(round(h,2),str(m.owners[a_])[:22]) for h,a_ in m.heights(*p)],W,"lidar",lz,"photo",ph((p[0]-1,p[1]-1,p[0]+1,p[1]+1),c))
        print("   N says",[(f["route"],f["status"],f.get("why"),[(z["checks"],z["worst"],z["at"]) for z in f.get("clusters",[])][:3]) for f in b["features"] if base(f["route"])==i])
    e=[(round(float(np.hypot(*(s["pts"][:,:2]-x).T).min()),1),s["kind"],str(s.get("sort")),s["level"],round(float(s["pts"][int(np.hypot(*(s["pts"][:,:2]-x).T).argmin()),2]),2)) for s in d["lines"] if len(s["pts"]) and np.hypot(*(s["pts"][:,:2]-x).T).min()<5]
    print("   survey",sorted(e)[:6]); print("   meets",[(g["id"],{a:v for a,v in g["tags"].items() if a in("highway","railway","level","layer","tunnel","step_count","incline")}) for g in d["ways"] if len(g["pts"])>1 and g["id"].split("~")[0] not in ids and shapely.LineString(g["pts"][:,:2]).distance(shapely.Point(x))<2][:7])
