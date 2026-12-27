"""sample.py N SEED: a seeded sample of the clusters that vanish (head against H; each place once over the three sets), with what is known of each place:
the tags, the floors drawn there, the height each checker expects, LiDAR, the photo mesh's top, the survey's edges near by. For a person to judge."""
import sys,json,kit,diffc,numpy as np,shapely,collections
from terrain3_compare.photo import mesh, top
from terrain3.spikes import records as R
n,seed=int(sys.argv[1]),int(sys.argv[2]); every={}
for w in ("nine","regions","census"):
    for k,q in diffc.diff(w,"head","H")[1]: every.setdefault((k,q["route"].split("#")[0],str(q["checks"]),str(q["at"])),(w,k,q))
rows=[every[k] for k in sorted(every)]; print("vanished, each once",len(rows),collections.Counter(q["kind"] for *_,q in rows),collections.Counter("+".join(sorted(q["checks"])) for *_,q in rows))
if n:
    pick=np.random.default_rng(seed).permutation(len(rows))[:n]
    for i,j in enumerate(sorted(pick),1):
        w,k,q=rows[j]; u,d,out,kept=kit.tile(w,k); r=kept["r"]; m=kit.Mesh(r.mesh.t,r.mesh.owner); x,y=q["at"][:2]; p=np.array([x,y]); b=(x-2,y-2,x+2,y+2)
        ts,miss=mesh(b,R.crs() if callable(getattr(R,"crs",None)) else d["manifest"].get("crs") or json.loads((R.MAP/"index.json").read_text(encoding="utf-8")).get("crs") or kit.CRS)
        t=top(ts,b); t=t[np.isfinite(t)] if len(ts) else np.array([]); l=d["lidar"]; li=float(l["z"][int(round(y-l["y0"])),int(round(x-l["x0"]))])
        print(f"\n[{i}] {w} {k} {q['kind']} {q['status']} {q['route']} {q['checks']} worst {q['worst']} span {q['span']} at {q['at']} | {str(q['detail'])[:170]}")
        ids={z.split('#')[0].split('@')[0] for z in q["route"].split("+")}
        for g in d["ways"]:
            if g["id"].split("~")[0] in {s.split("~")[0] for s in ids}: print("   ",g["id"],{a:c for a,c in g["tags"].items() if a in("highway","railway","layer","level","tunnel","bridge","covered","indoor","step_count","incline","access","vehicle","service","conveying")},r.ledger.get(g["id"]))
        for v in("head","H"):
            for rid,mode,g,z,_ in kit.variant(v)[0].evidence(d,shapely.union_all([shapely.box(*o) for o in out])):
                if rid.split("#")[0] in ids and g.distance(shapely.Point(p))<1: print("   ",v,"wants",[round(float(c),2) for c in z(p)])
        print("    floors",[(round(h,2),str(m.owners[a])[:30],"under" if m.under[a] else str(r.mesh.kind[a])) for h,a in m.heights(*p)],"| lidar",round(li,2),"| photo top, 4 m round",[round(float(c),2) for c in np.percentile(t,[5,50,95])] if len(t) else "none")
        e=[(round(float(np.hypot(*(s["pts"][:,:2]-p).T).min()),1),s["kind"],s.get("sort"),s["level"],round(float(s["pts"][int(np.hypot(*(s["pts"][:,:2]-p).T).argmin()),2]),2)) for s in d["lines"] if len(s["pts"]) and np.hypot(*(s["pts"][:,:2]-p).T).min()<5]
        print("    survey",sorted(e)[:5]); print("    crossing",[(g["id"],g["tags"].get("highway") or g["tags"].get("railway"),g["tags"].get("layer"),g["tags"].get("level")) for g in d["ways"] if len(g["pts"])>1 and g["id"].split("~")[0] not in {s.split("~")[0] for s in ids} and ("highway" in g["tags"] or "railway" in g["tags"]) and shapely.LineString(g["pts"][:,:2]).distance(shapely.Point(p))<1.5][:5])
