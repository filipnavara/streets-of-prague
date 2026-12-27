"""diffc.py WHICH A B [new|gone|sum]: clusters of B with none of A's about them, and the other way. A cluster answers another when it is of the same way
and their spans come within 3 m (one with no place answers any of its way), or of another way at the same place (1.5 m)."""
import json,sys,kit,collections,math
def cl(v,w):
    o={}
    for p in sorted((kit.X/f"runs/{v}/{w}/reports").glob("*.json")):
        d=json.loads(p.read_text(encoding="utf-8")); o[p.stem]=[dict(q,route=f["route"],kind=f["kind"],status=f["status"],fwhy=f.get("why")) for f in d.get("features",[]) for q in f.get("clusters",[])]
    return o
def meets(a,b):
    same=a["route"].split("#")[0].split("~")[0].split("@")[0]==b["route"].split("#")[0].split("~")[0].split("@")[0]
    if a["at"] is None or b["at"] is None: return same
    d=math.dist(a["at"][:2],b["at"][:2])-(a.get("span") or 0)/2-(b.get("span") or 0)/2
    return same and d<3 or d<1.5-0 and math.dist(a["at"][:2],b["at"][:2])<1.5
def diff(w,a,b):
    A,B=cl(a,w),cl(b,w); new=[];gone=[]
    for k in A:
        new+=[(k,q) for q in B.get(k,[]) if not any(meets(q,p) for p in A[k])]; gone+=[(k,p) for p in A[k] if not any(meets(p,q) for q in B.get(k,[]))]
    return new,gone
if __name__=="__main__":
    w,a,b=sys.argv[1:4]; how=sys.argv[4] if len(sys.argv)>4 else "sum"
    new,gone=diff(w,a,b)
    print("new",collections.Counter(q["kind"] for _,q in new),"gone",collections.Counter(q["kind"] for _,q in gone))
    if how!="sum":
        for k,q in (new if how=="new" else gone): print(k,q["kind"],q["status"],q["route"],"|",q["checks"],"n",q["n"],"worst",q["worst"],"span",q.get("span"),q["at"],"|",str(q["detail"])[:150])
