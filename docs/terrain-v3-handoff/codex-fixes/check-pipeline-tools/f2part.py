import runpy,sys,json,tempfile
from pathlib import Path
sys.argv=["x","new"]; g=runpy.run_path("gatemix.py"); G,run,rep=g["G"],g["run"],g["rep"]
for what,a,b,c in (("F2's report is of 3 tiles of 64",rep(.2,True),rep(.3,True),rep(.1,True,3)),("F1 of 60 tiles, F2 missing",rep(.2,True),rep(.2,True,60),None),("before missing, F1 misses",None,rep(.3,False),rep(.3,False))):
    t=Path(tempfile.mkdtemp(dir="out")); v=G.Verdict("a","b","grid",(),{}); G.judge_photo(v,run(t,"A",a),run(t,"F1",b),run(t,"F2",c)); print(what,[(i["state"],i.get("names")) for i in v.items])
