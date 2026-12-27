import json, kit, collections, numpy as np
for w,k in (("regions","59_60"),("census","76_39"),("regions","58_62")):
    try: u,d,out,s=kit.tile(w,k)
    except Exception as e: print(k,e); continue
    c=collections.Counter((str(o).split("/")[0],str(o).split("/")[1][:6] if "walk" in str(o) else "",str(q)) for o,q in zip(s.mesh.owner,s.mesh.kind)); print(k,c.most_common(40))
    for t in("head","2H"):
        b=kit.builder(t,w,k)
        for i in("w1409995295","w170323681","w316093315"):
            f=[(f["route"],f["status"],f.get("why"),len(f.get("clusters",[]))) for f in b["features"] if i in f["route"]]
            if f or i in str(b.get("problems")): print("  ",t,i,f,[p for p in b["problems"] if i in p[0]][:3])
print(collections.Counter(r[2] and bool(r[2]["reached"]) for r in map(json.loads,open(kit.X/"out/cover.jsonl"))))
