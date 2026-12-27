import sys,os,shutil,subprocess,time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
X=Path(__file__).resolve().parents[1]; N=X/"A0/pipeline"; PY=sys.executable
E,A,G,P="terrain3/expect.py","terrain3_compare/area.py","terrain3_compare/gate.py","terrain3_compare/parity.py"
M=[
("M1 hidden slack always 1.2",E,"np.minimum(doubt[ids], HIDDEN) if rid in buried else HIDDEN","HIDDEN"),
("M2 joints told only of steps over 2x",E,"if abs(off) > JUMP and z_at(np.asarray(xy))[1]:","if abs(off) > 2 * JUMP and z_at(np.asarray(xy))[1]:"),
("M3 whole floor needs all flights",E,"side.sum() > len(q) / 2","side.sum() == len(q)"),
("A1 absent from three storeys",E,'t.get("bridge", "no") == "no" and storey(t) <= -2','t.get("bridge", "no") == "no" and storey(t) <= -3'),
("A2 one the ground fits is not told",E,'if len(w["pts"]) > 1 and w["id"] in deep:','if len(w["pts"]) > 1 and w["id"] in deep and fits.get(w["id"]) != []:'),
("A4 a floor that moves is not told anew",E,'"on the ground" if all(bad == [] for *_, bad in parts) else "absent"','"absent"'),
("A7 not drawn blames what crosses",E,'    routes = [q for q in routes if q[0].split("#")[0] not in deep]\n',''),
("A5 a reached walk lends no height",E,"    level_ = reached(data)\n","    level_ = set()\n"),
("A6 any deep walk lends its height",E,'and (w["id"] in level_ or not absent(w["tags"]))]',']'),
("B3 roof of any height over 1.0",E,"ROOFED = 1.8 ","ROOFED = 1.05 "),
("G3 hash leaves out sources",A,'HERE / "sources.py", ',''),
("A3 absent not a cluster",A,'        count[k] += 1\n        routed["absent"]["routes"] += 1','        routed["absent"]["routes"] += 1'),
("B1 bare never told",E,"            bad += bare(collision, pts)","            pass"),
("B2 roofed floor at .8",E,"ROOFED = 1.8 ","ROOFED = 0.3 "),
("F1 flights read LiDAR",E," or id(tags) in landings or below(tags) is not None"," or below(tags) is not None"),
("ST1 any count believed",E,"TREADS = (0.24, 0.6)","TREADS = (0.0, 9.0)"),
("L1 floor edges of any level",E,'if l["level"] == floors(tags)[0] and l["kind"] == "transport edge"','if l["kind"] == "transport edge"'),
("X1 blame moved also when upper is off",E,"if low and off(low, np.asarray(p.at[:2])) and not off(p.route, np.asarray(p.at[:2])):","if low and off(low, np.asarray(p.at[:2])):"),
("U1 label dropped for any walk",A,"return any(way == q.id for p in","return bool(getattr(r, 'walks', ())) or any(way == q.id for p in"),
("H1 tram room for any shut street",E,"if g.intersection(tracks).length > 0.9 * g.length:","if True:"),
("H2 bus lanes too",E,'and not any(t.get(k, "no") not in SHUT for k in ("bus", "psv", "goods", "hgv", "delivery", "emergency"))',''),
("G1 a report without a name passes",G,"or any(None in c for c in by.values()):","and False:"),
("G2 hash leaves out verdict and oracle",A,'CHECKER = (HERE / "expect.py", HERE / "oracle.py", HERE / "verdict.py", HERE / "sources.py", Path(__file__).resolve())','CHECKER = (HERE / "expect.py", Path(__file__).resolve())'),
("P1 torn line exact",P,'and not any(r["walls"]["both verdicts m"]) and','and'),
]
T=["test_terrain3_checker","test_terrain3_gate","test_terrain3_gate_floors","test_terrain3_gate_labels","test_terrain3_parity","test_terrain3_build"]
def go(j):
    n,(name,f,a,b)=j; d=X/f"mut/{n}"; shutil.rmtree(d,ignore_errors=True); d.mkdir(parents=True)
    for q in ("terrain3","terrain3_compare","fixtures"): shutil.copytree(N/q,d/"pipeline"/q,ignore=shutil.ignore_patterns("__pycache__"))
    for q in N.glob("*.py"): shutil.copy(q,d/"pipeline")
    shutil.copytree(X/"A0/docs",d/"docs"); (d/"pipeline/.cache/terrain3").mkdir(parents=True)
    for q in (N/".cache/terrain3").iterdir():
        if q.is_file(): shutil.copy(q,d/"pipeline/.cache/terrain3")
    s=(d/"pipeline"/f).read_bytes().decode().replace("\r\n","\n"); assert name=="none" or s.count(a)==1,(name,s.count(a)); (d/"pipeline"/f).write_bytes(s.replace(a,b).encode() if name!="none" else s.encode())
    out=[]
    for t in T:
        r=subprocess.run([PY,"-m","unittest",t],cwd=d/"pipeline",env={**os.environ,"PYTHONPATH":"."},capture_output=True,text=True)
        bad=[l.split()[1] for l in r.stderr.splitlines() if l.startswith(("FAIL:","ERROR:"))]
        if r.returncode: out.append((t[15:],len(bad),bad[:2]))
        if out and name!="none": break
    shutil.rmtree(d); return name,("KILLED" if out else "SURVIVES"),out
if __name__=="__main__":
    if len(sys.argv)>1: M=[m for m in M if m[0].split()[0] in sys.argv[1].split(",")]
    J=list(enumerate([("none",E,"","")]+M))
    with ThreadPoolExecutor(int(sys.argv[2]) if len(sys.argv)>2 else 9) as ex:
        for r in ex.map(go,J): print(*r,flush=True)
