import json,kit,diffc,collections
c=collections.Counter(); seen=set()
for w in ("nine","regions","census"):
    H=diffc.cl("H",w)
    for k,q in diffc.diff(w,"head","H")[1]:
        if set(q["checks"])=={"order"}: continue
        key=(k,q["route"],str(q["at"]))
        if key in seen: continue
        seen.add(key); b=lambda s:s.split("#")[0].split("~")[0]; ids={b(z) for z in q["route"].split("+")}
        st={p["status"] for p in H.get(k,[]) if ids&{b(z) for z in p["route"].split("+")}}
        t="absent" if "absent" in st else "way still told elsewhere" if st else "way now quiet"; c[t,"+".join(sorted(q["checks"]))]+=1
        if t!="absent": print(w,k,q["kind"],q["route"],q["checks"],"worst",q["worst"],"span",q["span"],q["at"],str(q["detail"])[:60],"|",t)
for z in sorted(c.items()): print(z)
