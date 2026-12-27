import json,kit,shapely
from concurrent.futures import ProcessPoolExecutor
def f(j):
    u,d,out,r=kit.tile(*j)
    if d is None: return []
    E=kit.variant("N")[0]; box=shapely.union_all([shapely.box(*b) for b in out]); S=E.trams_only(d)
    return [(j[1],w["id"],{a:v for a,v in w["tags"].items() if a in("highway","vehicle","motor_vehicle","access","bus","psv","tunnel","covered","service","layer","emergency","taxi")}) for w in d["ways"] if w["id"] in S and shapely.LineString(w["pts"][:,:2]).intersects(box)]
if __name__=="__main__":
    L=[json.loads(l)[:2] for l in open(kit.X/"out/cover.jsonl",encoding="utf-8")]; s=set()
    with ProcessPoolExecutor(9) as ex:
        for v in ex.map(f,L):
            for q in v:
                if q[1] not in s: s.add(q[1]); print(*q)
    print(len(s))
