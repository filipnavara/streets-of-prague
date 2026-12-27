from common import *
import collections, math
res = pickle.loads((C/"twoway.pkl").read_bytes())
for k, info, old, new, st in res:
    f = lambda ps: collections.Counter((p[0], p[1], p[3][:2], p[4]) for p in ps if p[2] == "collision" and p[1] != "clearance")
    a, b = f(old), f(new)
    for x in (b - a): print(k, "new only", x)
    for x in (a - b): print(k, "old only", x)
    print(k, "owner of old-only support floors", [p for p in old if p[2]=="collision" and p[1]=="support" and (p[0],p[1],p[3][:2],p[4]) in (a-b)][:3])
