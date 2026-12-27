"""The fresh draw (seed 27122026) and a check of its inputs by reading only. Nothing is solved."""
import json,pickle,sys,traceback
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np, shapely
from terrain3.spikes import census as C, records as R
from terrain3 import verdict as V, sources as SRC
O=Path(__file__).resolve().parent; SEED=27122026; N=24
def used():
    fx=json.loads(C.FIXTURE.read_text(encoding="utf-8")); rd=lambda f:{l.split()[-1] if f=="tt.txt" else l.split()[0] for l in (O/f).read_text().splitlines() if l.strip()}
    u={"census 300":{k for v in fx["census"]["tiles"].values() for k in v},"R1 and R2":{f"{i}_{j}" for a,b,c,d in((58,65,59,66),(52,55,54,61)) for i in range(a,b+1) for j in range(c,d+1)},
       "gate G1 fresh 100":{k for v in fx["g1"]["fresh"].values() for k in v},"spike reach centres":{k for v in fx["reach"]["centres"].values() for k in v},
       "named by a kept file":rd("named-tiles.txt"),"told in a kept log or report":rd("tt.txt")-rd("rt.txt")}
    return u
def photo(a):
    k,box=a
    from terrain3_compare import photo as P
    t,miss=P.mesh(tuple(box),SRC.Frame(R.BBOX).crs); g=P.top(t,box) if len(t) else np.full((2,2),-np.inf); return k,round(float(np.isfinite(g).mean()),4)
def read(a):
    k,b,chosen=a
    try:
        m=150; box=[int(np.floor(b[0]-m)),int(np.floor(b[1]-m)),int(np.ceil(b[2]+m)),int(np.ceil(b[3]+m))]
        from terrain3.build import restrict
        d=restrict(R.read_box(box,chosen=chosen),box); V.attach(d,str(V.VERDICT/f"store-{V.store_key()[0]}"),box)
        z=d["lidar"]["z"]; x0,y0=d["lidar"]["x0"],d["lidar"]["y0"]; cell=shapely.box(*b); f=np.isfinite(z)
        def share(p): i0,i1=int(np.ceil(b[0]-p-x0)),int(np.floor(b[2]+p-x0)); j0,j1=int(np.ceil(b[1]-p-y0)),int(np.floor(b[3]+p-y0)); return round(float(f[max(j0,0):j1+1,max(i0,0):i1+1].mean()),4)
        km=lambda foot:round(sum(shapely.LineString(w["pts"][:,:2]).intersection(cell).length for w in d["ways"] if len(w["pts"])>1 and "highway" in w["tags"] and (w["tags"]["highway"] in C.FOOT)==foot)/1000,3)
        ln=[l for l in d["lines"] if len(l["pts"])>1 and shapely.LineString(l["pts"][:,:2]).intersects(cell)]
        return k,dict(ok=True,lidar={"tile":share(0),"tile + 100 m":share(100),"tile + 150 m":share(150)},lines=len(ln),wall_or_edge_lines=sum(l["kind"] in("transport edge","wall") for l in ln),areas=sum(shapely.Polygon(q["rings"][0]).intersects(cell) for q in d["areas"] if len(q["rings"][0])>3),
            rail_axes=sum(shapely.LineString(r["pts"][:,:2]).intersects(cell) for r in d["rails"]),street_km=km(False),footpath_km=km(True))
    except Exception as e: return k,dict(ok=False,why=f"{type(e).__name__}: {e}"[:300],where=traceback.format_exc()[-500:])
if __name__=="__main__":
    pool=json.loads((O/"pool.json").read_text()); assert pool["gives the census back"]
    u=used(); taken=set().union(*u.values()); g={s:[k for k in ks if k not in taken] for s,ks in pool["groups"].items()}
    q=C.scaled(N); d=C.draw(g,q,SEED); ts=[k for v in d.values() for k in v]; print("quota",q); print("draw",d,len(ts)); assert len(ts)==N and not set(ts)&taken
    ix=json.loads((C.MAP/"index.json").read_text(encoding="utf-8")); box=lambda k:R.tile_box(*map(int,k.split("_")),ix)
    reg=json.loads((C.FIXTURE.parent/"terrain3_regions.json").read_text(encoding="utf-8"))["regions"]; dev={t:r for r,v in reg.items() for t in (v.get("tiles") or [])}
    other=sorted(t for t in dev if t not in u["census 300"] and t not in u["R1 and R2"])
    with ProcessPoolExecutor(2) as ex:
        rd=dict(ex.map(read,[(k,box(k),R.picked([box(k)[0]-152,box(k)[1]-152,box(k)[2]+152,box(k)[3]+152])) for k in ts]))
        ph=dict(ex.map(photo,[(k,box(k)) for k in ts+other],chunksize=8))
    for k in ts: rd[k]["photo mesh share"]=ph[k]; rd[k]["development region"]=dev.get(k); print(k,rd[k])
    out=dict(seed=SEED,quota=q,strata=d,tiles=ts,pool={s:len(v) for s,v in g.items()},pool_before={s:len(v) for s,v in pool["groups"].items()},taken={k:len(v) for k,v in u.items()},taken_total=len(taken),inputs=rd,dev={k:[r,ph[k],k in taken] for k,r in dev.items() if k in ph})
    (O/"fresh.json").write_text(json.dumps(out,indent=1,default=str))
    print("other region tiles",len(other),"with photo mesh over half",sum(ph[t]>.5 for t in other),"of these never solved",sum(ph[t]>.5 and t not in taken for t in other)); print({k:len(v) for k,v in u.items()},len(taken))
