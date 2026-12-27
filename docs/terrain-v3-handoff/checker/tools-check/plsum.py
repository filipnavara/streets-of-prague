import json,sys,collections
R=[json.loads(l) for l in open(sys.argv[1],encoding="utf-8")]
t=collections.defaultdict(collections.Counter);n=0
for x in R:
    for p in x[2]:
        c=t[p["kind"]];c["planted"]+=1;c["H"]+=p["H"]>0;c["N"]+=p["N"]>0;c["Hnear"]+=p["nearH"];c["Nnear"]+=p["nearN"];c["LOST"]+=p["H"]>0 and p["N"]==0;c["lostNear"]+=p["nearH"] and not p["nearN"];c["gained"]+=p["N"]>0 and p["H"]==0;c["routesH"]+=p["H"];c["routesN"]+=p["N"];c["routesLost"]+=len(p["lost"]);c["routesLostQuiet"]+=sum(not any(s!="clean" for s in p["stood"][i]) for i in p["lost"])
print(len(R),"tiles",sum(len(x[2])>0 for x in R),"with plants")
for k,c in sorted(t.items()):print(k,dict(c))
for x in R:
    for p in x[2]:
        if p["lost"]:
            q={i:(v,p["stood"][i]) for i,v in p["lost"].items() if not any(s!="clean" for s in p["stood"][i])}
            if q or not p["N"] or not p["nearN"] and p["nearH"]:print(x[1],p["kind"],p["owner"],p["dz"],p["at"],"H",p["H"],"N",p["N"],"QUIET",json.dumps(q)[:420])
