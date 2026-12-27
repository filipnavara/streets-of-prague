"""The gate's checker rule on real reports: the 300 census reports of three variants, stamped as area.report stamps them."""
import json,kit,copy,types
from terrain3_compare import gate
def run(v,name):
    r=types.SimpleNamespace(name=v,sets={"census":1}); d={}
    for p in (kit.X/f"runs/{v}/census/reports").glob("*.json"):
        j=json.loads(p.read_text(encoding="utf-8"))
        if name: j["checker"]=name
        else: j.pop("checker",None)
        d[p.stem]=j
    r.reports=lambda s:d; return r
new,old,none=run("2H","new"),run("head","old"),run("head",None)
gate.same_checker(new,new); print("same checker: passes")
for o in (old,none):
    try: gate.same_checker(o,new); print("NOT REFUSED")
    except SystemExit as e: print("refused:",str(e)[:330])
