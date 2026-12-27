"""orders.py: every vanished "order" cluster: what the new checker says of the way it was told against, near the place."""
import re,json,collections,numpy as np,kit,diffc
c=collections.Counter(); seen=set()
for w in ("nine","regions","census"):
    H=diffc.cl("H",w)
    for k,q in diffc.diff(w,"head","H")[1]:
        if set(q["checks"])!={"order"}: continue
        o=re.search(r"from (\S+?),? which",q["detail"]); o=o.group(1).split("#")[0] if o else "?"
        key=(k,q["route"],str(q["at"]))
        if key in seen: continue
        seen.add(key); base=lambda s:s.split("#")[0].split("~")[0]
        near=[p for p in H.get(k,[]) if base(o) in [base(z) for z in p["route"].split("+")]]
        st=sorted({p["status"]+("" if np.hypot(p["at"][0]-q["at"][0],p["at"][1]-q["at"][1])<15 else " (elsewhere on it)") for p in near})
        t="absent" if "absent" in str(st) else "told on the lower way" if any(s=="faults" for s in st) else "told elsewhere on the lower way" if st else "NOT TOLD"
        c[t]+=1
        if t in("NOT TOLD","told elsewhere on the lower way"): print(w,k,q["kind"],q["route"],q["at"],q["detail"][:75],st)
print(c)
