import json,kit,collections
G=json.load(open(kit.X/"out/gone.json")); base=lambda r:r.split("#")[0].split("~")[0].split("@")[0]; c=collections.Counter(); seen=set()
for w,k,q,n,e,s in G:
    if "order" in q["checks"] and "evidence" not in q["checks"]:
        if (k,q["route"],str(q["at"])) in seen: continue
        seen.add((k,q["route"],str(q["at"])))
        b=kit.builder("2H",w,k); low=q["detail"].split(" from ")[1].split(",")[0]; st=[(f["status"],len(f.get("clusters",[]))) for f in b["features"] if base(f["route"])==base(low)]
        near=[p for p in b["problems"] if base(p[0])==base(low) and p[3] and abs(p[3]-q["at"][0])+abs(p[4]-q["at"][1])<4]
        t=("absent" if any(a=="absent" for a,_ in st) else "low way told here" if near else "low way told elsewhere" if any(a!="clean" for a,_ in st) else "LOW WAY CLEAN "+str(st)); c[t]+=1
        if t[0]=="L" or "elsewhere" in t: print(w,k,q["kind"],q["route"],q["at"],q["detail"],"|",t,st)
print(c)
