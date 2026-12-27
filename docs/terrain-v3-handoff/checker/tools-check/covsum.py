import json, collections, sys
R=[json.loads(l) for l in open(sys.argv[1],encoding="utf-8")]; R=[r for r in R if r[2]]
print(len(R),"tiles; m by mode",{m:round(sum(r[2]["m"][m] for r in R)/1000,1) for m in("walk","road","rail","tram")})
c=collections.defaultdict(lambda:[0,0.0]);T=collections.defaultdict(list)
for w,k,r in R:
    for q in r["rows"]:
        key=(q[2],q[1],q[8]=="steps");c[key][0]+=1;c[key][1]+=q[3];T[q[2]].append((k,q))
for k,v in sorted(c.items()):print(k,v)
print("reached",sum(r[2]["reached"] for r in R),"lying",sum(len(r[2]["lying"]) for r in R),[(k,i) for w,k,r in R for i in r["lying"]][:40])
for n in("unknown","gone"):
    print("==",n)
    for k,q in sorted(T[n],key=lambda z:-z[1][3])[:14]:print(k,q)
for n in("looser",):
    print("== looser not steps, or road");
    for k,q in sorted([z for z in T[n] if z[1][1]!="walk"],key=lambda z:-z[1][3])[:14]:print(k,q)
    print("== walk")
    for k,q in sorted([z for z in T[n] if z[1][1]=="walk" and z[1][4]>.6],key=lambda z:-z[1][3])[:16]:print(k,q)
