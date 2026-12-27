import json,sys
from pathlib import Path
s,t,rid,x,y=sys.argv[1:6]
for d in sys.argv[6:]:
    print(d); [print("  ",p[1:]) for p in json.loads((Path(d)/s/"reports"/f"{t}.json").read_text(encoding="utf-8"))["problems"] if p[0]==rid and abs(p[3]-float(x))<6 and abs(p[4]-float(y))<6 and p[2]!="clearance"]
