"""tab.py WHICH V1,V2..: clusters by kind for each variant."""
import json,sys,kit,collections
w=sys.argv[1]
for v in sys.argv[2].split(","):
    c=collections.Counter(); st=collections.Counter(); n=0
    for p in sorted((kit.X/f"runs/{v}/{w}/reports").glob("*.json")):
        d=json.loads(p.read_text(encoding="utf-8")); st[d["status"]]+=1
        for f in d.get("features",[]):
            for q in f.get("clusters",[]): c[f["kind"]]+=1; c["all"]+=1; c["absent"]+=f["status"]=="absent"
    print(f"{v:6}",dict(sorted(c.items())),dict(st))
