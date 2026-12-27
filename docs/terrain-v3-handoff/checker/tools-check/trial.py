import kit,json
s=(kit.X/"N/pipeline/terrain3/expect.py").read_bytes().decode().replace("\r\n","\n"); a="    lying -= off.keys()\n"; assert s.count(a)==1
b=a+'''    open_ = set()
    for rid, (pts, _, _) in ridden.items():
        i = rid.split("#")[0]
        if i in lying & tunnels:
            top = [bool(f) and abs(f[0][0] - q[2]) < 0.01 for q, f in zip(pts, collision.heights_many(pts[:, :2]))]
            if sum(top) * STEP > MEETS:
                open_.add(i)
                off[i].append("it lies on the ground, in the open")
    lying -= open_
'''
(kit.X/"F/pipeline/terrain3/expect.py").write_text(s.replace(a,b),encoding="utf-8",newline="\n"); (kit.X/"F/pipeline/terrain3_compare/area.py").write_bytes((kit.X/"N/pipeline/terrain3_compare/area.py").read_bytes())
for w,k in (("regions","59_60"),("regions","61_65"),("census","76_39"),("nine","59_61"),("nine","60_62"),("regions","55_59")):
    u,d,out,r=kit.tile(w,k); x={t:kit.judge(t,u,d,out,r) for t in("N","F")}; f=lambda q:{(z["route"],z["status"]) for z in q["features"] if z.get("clusters")}
    print(k,x["N"]["clusters"],x["F"]["clusters"],"new",sorted(f(x["F"])-f(x["N"])),"gone",sorted(f(x["N"])-f(x["F"])))
