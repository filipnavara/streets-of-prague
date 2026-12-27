"""tiles.json from the kept lists, by the rules of PLAN.md section 5, with its checks."""
import json,pickle,re,hashlib
from pathlib import Path
Q=Path("$S/seams"); P=Q/"next/probe"; O=Q/"next/tiles-work"
key=lambda t:tuple(map(int,t.split("_"))); srt=lambda s:sorted(s,key=key)
fx=json.loads(Path("B:/streets-of-prague/.claude/worktrees/terrain-v3-street-faults-a1af8c/pipeline/fixtures/terrain3_spikes.json").read_text(encoding="utf-8"))
census={k for v in fx["census"]["tiles"].values() for k in v}; blocks={}
for r,i0,i1,j0,j1 in(("R1",58,65,59,66),("R2",52,55,54,61)):
    for i in range(i0,i1,2):
        for j in range(j0,j1,2): blocks[f"{r}-{i}_{j}"]=[f"{a}_{b}" for a in(i,i+1) for b in(j,j+1)]
of={t:b for b,v in blocks.items() for t in v}; region=set(of); all396=census|region
E60=json.load(open(Q/"build/ev-faces/tiles.json"))["census"]; e40=[f.stem for f in (Q/"build/ev-check/in190").glob("*.pkl")]; t16=[t for t,_ in pickle.load(open(P/"out/truth.pkl","rb"))]; near={f.name.split(".")[0] for f in (P/"in").glob("*.pkl")}
st={f"{i}_{j}" for i in(59,60,61) for j in(61,62,63)}; probe=set(E60)|set(e40)|set(t16)|near|{"59_62","59_63","60_61","60_62","60_63","61_61","61_62"}
stb={of[t] for t in st}; forced={of[t] for t in probe&region}; tb=stb|forced; un=set(blocks)-tb
tune_region={t for b in tb for t in blocks[b]}; tune_census={t for t in census if t in probe or t in tune_region}; tuning=tune_region|tune_census
rest_b={t for b in un for t in blocks[b]}; rest_c=(census-tune_census)-rest_b; rest=rest_b|rest_c
photo23=re.search(r"photo ruler, 23 tiles (\[.*?\])",(P/"out/ruler.txt").read_text()); photo23=set(json.loads(photo23[1].replace("'",'"')))
cover=json.load(open(Q/"build/fx-truth/out/cover.json")); mesh=region|{t for t,v in cover.items() if v["share"]>=.5}
fr=json.load(open(O/"fresh.json")); fresh=set(fr["tiles"])
wit=[("59_62","60_62","1.19 m step","A and B"),("60_62","61_62","subway, 0.068 m","A and B"),("59_63","60_63","blind ground","B"),("61_62","62_62","0.34 m step and 0.14 m crack","A only")]
def edges(s): return [[t,n] for t in srt(s) for n in(f"{key(t)[0]+1}_{key(t)[1]}",f"{key(t)[0]}_{key(t)[1]+1}") if n in s]
# checks
assert len(census)==300 and len(region)==96 and len(all396)==392 and set(E60)<=census
assert len(st)==9 and len(edges(st))==12 and len(stb)==4 and all(t in tuning for t in st)
assert all(set(blocks[of[t]])<=tuning for t in probe&region) and not probe&rest
assert not tuning&rest and tuning|rest==all396 and not tune_region&rest_b
assert len(fresh)==24 and not fresh&all396 and not fresh&probe and all(v["ok"] for v in fr["inputs"].values())
assert photo23<=tuning and all(t in tuning for a,b,*_ in wit for t in(a,b)) and {"61_64","60_61","60_62"}<=tuning
adj=lambda t,s:srt(x for x in s if x!=t and max(abs(key(t)[0]-key(x)[0]),abs(key(t)[1]-key(x)[1]))==1)
J={"about":"Tile sets of S/next/PLAN.md section 5, made by S/next/tiles-work/make.py; rules and counts in S/next/TILES.md. Tiles are i_j. The 396 are 300 census + 96 region entries, 392 different tiles.",
 "station":srt(st),"station inner edges":edges(st),
 "tuning":srt(tuning),"tuning blocks":{b:srt(blocks[b]) for b in blocks if b in tb},"tuning blocks, why":{b:{"station":srt(set(blocks[b])&st),"probe":srt(set(blocks[b])&probe)} for b in blocks if b in tb},
 "tuning census":srt(tune_census),"tuning census, in a tuning block":srt(tune_census&region),"tuning edges":edges(tuning),
 "probe tiles outside the 396":srt(probe-all396),
 "not used for thresholds":srt(rest),"not used for thresholds, blocks":{b:srt(blocks[b]) for b in blocks if b in un},"not used for thresholds, census":srt(rest_c),"not used for thresholds, census tiles inside those blocks":srt(rest_b&census),
 "fresh draw":srt(fresh),"fresh draw, strata":fr["strata"],"fresh draw, seed":fr["seed"],"fresh draw, inputs":fr["inputs"],"fresh draw, next to a tile of the 396":{t:adj(t,all396) for t in srt(fresh) if adj(t,all396)},
 "witnesses":[{"edge":[a,b],"what":w,"part":p} for a,b,w,p in wit],
 "photo-judged tiles inside tuning":srt(photo23),"tuning tiles with photo mesh":srt(tuning&mesh),"tuning tiles with photo mesh, partly covered":srt(t for t in tuning if 0<cover.get(t,{"share":0})["share"]<.5)}
f=Q/"next/tiles.json"; f.write_text(json.dumps(J,indent=1),encoding="utf-8"); print("sha256",hashlib.sha256(f.read_bytes()).hexdigest())
for k,v in J.items():
    if isinstance(v,(list,dict)): print(k,len(v))
for r in("R1","R2"): print(r,"tuning",sum(b[:2]==r for b in tb),"unused",srt_b:=[b for b in blocks if b in un and b[:2]==r])
print("forced beyond station",{r:sum(b[:2]==r for b in tb-stb) for r in("R1","R2")}); print("census in tuning beyond 60 and 40",srt(tune_census-set(E60)-set(e40))); print(J["fresh draw, next to a tile of the 396"],J["probe tiles outside the 396"],J["not used for thresholds, census tiles inside those blocks"],J["tuning tiles with photo mesh, partly covered"],{t:v["share"] for t,v in cover.items() if v["share"]>0 and t not in region})
print("fresh next to probe-only",{t:adj(t,probe-all396) for t in fresh if adj(t,probe-all396)},"unused photo tiles",len(rest&mesh))
