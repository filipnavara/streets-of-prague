import kit,pickle,json,collections
from concurrent.futures import ProcessPoolExecutor
def one(j):
    w,k=j; d=pickle.loads((kit.MESH[w]/f"{k}.pkl").read_bytes())
    if "error" in d: return w,k,None
    r=d["r"]; c=collections.Counter(); x0,y0,x1,y1=kit.units(w)[k][3][0]; b=kit.shapely.box(x0,y0,x1,y1)
    for f in r.found:
        n=len(f.support) if f.support is not None else 0
        if not n or not f.line.intersects(b): continue
        for s in ("ground","covered","deck"): c[f"{f.mode} {s}"]+=int(sum(str(q)==s for q in f.support)*f.line.intersection(b).length/max(f.line.length,1e-9))
    for p in r.walks:
        for q in ([p] if p.steps else p.parts):
            if q.line.intersects(b): c["flight" if p.steps else "under"]+=int(q.line.intersection(b).length)
    c["stretches"]=sum("stretches" in v for v in r.status.values()); c["fallback"]=sum(v["status"]=="fallback" for v in r.status.values())
    return w,k,dict(c)
if __name__=="__main__":
    J=[(w,p.stem) for w in("regions","census") for p in sorted(kit.MESH[w].glob("*_*.pkl"))]
    with ProcessPoolExecutor(1) as ex: R=list(ex.map(one,J,chunksize=8))
    json.dump(R,open(kit.X/"out/scan.json","w"))
    print("no stretches on a fallback",[(w,k) for w,k,c in R if c and c["fallback"]>c["stretches"]])
    for key in("under","flight","road covered","rail covered","tram covered","tram ground","rail ground","road deck"):
        print(key,sorted([(c.get(key,0),k,w[0]) for w,k,c in R if c],reverse=True)[:22])
