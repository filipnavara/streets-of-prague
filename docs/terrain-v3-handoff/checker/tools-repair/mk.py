from pathlib import Path
V=Path(__file__).resolve().parents[1]/"variants"; s=(V/"expect_2H.py").read_text(encoding="utf-8").replace("\r\n","\n"); ar=(V/"area_2H.py").read_bytes()
def sub(s,a,b,n=1):
    assert s.count(a)==n,(s.count(a),a[:80]); return s.replace(a,b)
def put(n,t): (V/f"expect_{n}.py").write_text(t,encoding="utf-8",newline="\n"); (V/f"area_{n}.py").write_bytes(ar)
# Z1: no deep walk is ridden at all
i,j=s.index("def reached(data):"),s.index("def counted(w):"); z=s[:i]+s[j:]
z=sub(z,"it is not ridden on\n    whatever floor is over it, blames nothing that crosses it, and lends no other way its height. (But\n    `reached`.)","it is not ridden on\n    whatever floor is there, blames nothing that crosses it, and lends no other way its height.")
z=sub(z,"    level_ = reached(data)\n","")
z=sub(z,'(w["id"] in level_ or not absent(w["tags"]))','not absent(w["tags"])',2)
i,j=z.index("    # A walk mapped far down that opens onto the ground"),z.index("    problems += joints(ridden, {w"); z=z[:i]+z[j:]
z=sub(z,' and absent(w["tags"]) and w["id"] not in lying:',' and absent(w["tags"]):')
z=sub(z,'f"not drawn: {-min(k for _, k in v):g} storeys down" + (f"; what is there is not its floor: {off[i][0]}" if off.get(i) else ""))','f"not drawn: {-min(k for _, k in v):g} storeys down")')
put("Z1",z)
# Z2: reached ones still lend heights, but are told as absent
put("Z2",sub(s,"    lying -= off.keys()\n","    lying = set()\n"))
# F: the check's mend
a="    lying -= off.keys()\n"
put("F",sub(s,a,a+'''    for rid, (pts, _, _) in ridden.items():
        i = rid.split("#")[0]
        if i in lying & tunnels and sum(bool(f) and not any(h < f[0][0] - ROOFED for h, _ in f) for f in collision.heights_many(pts[:, :2])) * STEP > MEETS:
            off[i].append("it lies on the ground, in the open")
    lying -= off.keys()
'''))
