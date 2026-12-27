"""place.py SET TILE WAY...: tags, build's word, floors, wants (H,N), LiDAR, photo top, ways met."""
import sys,json,kit,numpy as np,shapely
from terrain3_compare.photo import mesh, top
from terrain3.spikes import records as R
def crs(d): return json.loads((R.MAP/"index.json").read_text(encoding="utf-8"))["crs"] if "crs" in json.loads((R.MAP/"index.json").read_text(encoding="utf-8")) else d["manifest"].get("crs")
def ph(b,c):
    try:
        ts,_=mesh(b,c); t=top(ts,b); t=t[np.isfinite(t)]; return [round(float(v),2) for v in np.percentile(t,[5,50,95])] if len(t) else None
    except Exception as e: return type(e).__name__
if __name__=="__main__":
    w,k=sys.argv[1:3]; u,d,out,r=kit.tile(w,k); m=kit.Mesh(r.mesh.t,r.mesh.owner); box=shapely.union_all([shapely.box(*b) for b in out]); c=crs(d)
    ev={t:{q[0]:q for q in kit.variant(t)[0].evidence(d,box)} for t in("H","N")}
    print("attrs",[a for a in dir(r) if a[0]!="_"])
    for i in sys.argv[3:]:
        for g in [x for x in d["ways"] if x["id"].split("~")[0]=="OSM/w"+i]:
            print("##",g["id"],g["tags"],"built:",[q for q in getattr(r,"passages",getattr(r,"left",[])) or [] if i in str(q)][:3],"ledger",r.ledger.get(g["id"]))
            l=shapely.LineString(g["pts"][:,:2])
            for s in np.linspace(0.02,.98,min(6,max(2,int(l.length//4)))):
                p=np.array(l.interpolate(s,True).coords[0]); li=d["lidar"]; b=(p[0]-1.5,p[1]-1.5,p[0]+1.5,p[1]+1.5)
                try: lz=round(float(li["z"][int(round(p[1]-li["y0"])),int(round(p[0]-li["x0"]))]),2)
                except Exception: lz=None
                want={t:next(([round(float(v),2) for v in q[3](p)] for q in ev[t].values() if q[0].split("#")[0]==g["id"]),None) for t in ev}
                print("  ",np.round(p,1).tolist(),[(round(h,2),str(m.owners[a])[:26],str(r.mesh.kind[a])) for h,a in m.heights(*p)],"want",want,"lidar",lz,"photo",ph(b,c),"in" if box.contains(shapely.Point(p)) else "OUT")
            for x in d["ways"]:
                if x["id"]!=g["id"] and len(x["pts"])>1 and "highway" in x["tags"] and shapely.LineString(x["pts"][:,:2]).distance(l)<.3: print("     meets",x["id"],{a:v for a,v in x["tags"].items() if a in("highway","level","layer","tunnel","covered","indoor","step_count","incline","bridge")})
