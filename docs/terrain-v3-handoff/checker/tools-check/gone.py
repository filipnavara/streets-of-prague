import json,sys,kit,collections,math,numpy as np,shapely
base=lambda r:r.split("#")[0].split("~")[0].split("@")[0]
def cl(rep): return [dict(q,route=f["route"],kind=f["kind"],status=f["status"]) for f in rep.get("features",[]) for q in f.get("clusters",[])]
def gone():
    G=[];tot=collections.Counter()
    for w in("regions","census"):
        for p in sorted(kit.MESH[w].glob("*_*.pkl")):
            k=p.stem
            if k in kit.NINE: continue
            a,b=kit.builder("head",w,k),kit.builder("2H",w,k); B=cl(b); st={base(f["route"]):f["status"] for f in b.get("features",[])}
            for q in cl(a):
                tot["head"]+=1
                same=[x for x in B if base(x["route"])==base(q["route"]) and (x["at"] is None or q["at"] is None or math.dist(x["at"][:2],q["at"][:2])-(x["span"] or 0)/2-(q["span"] or 0)/2<3)]
                near=[x for x in B if x["at"] and q["at"] and math.dist(x["at"][:2],q["at"][:2])<1.5]
                if not same: G.append((w,k,q,[(x["route"],x["status"],list(x["checks"])) for x in near],any(base(x["route"])==base(q["route"]) for x in B),st.get(base(q["route"]))))
    return G,tot
if __name__=="__main__":
    G,t=gone(); print(t,len(G)); print(collections.Counter((q["kind"],"+".join(sorted(q["checks"])),"other way here" if n else "way elsewhere" if e else "QUIET") for w,k,q,n,e,s in G))
    json.dump(G,open(kit.X/"out/gone.json","w"))
    for g in G:
        if not g[3] and not g[4]: print(g[0],g[1],g[2]["kind"],g[2]["route"],g[2]["checks"],g[2]["worst"],g[2]["span"],g[2]["at"],g[5],str(g[2]["detail"])[:90])
