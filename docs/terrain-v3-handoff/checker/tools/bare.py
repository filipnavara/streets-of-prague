import json,kit,sys
for w in sys.argv[1:]:
    for p in sorted((kit.X/f"runs/H/{w}/reports").glob("*.json")):
        for f in json.loads(p.read_text(encoding="utf-8")).get("features",[]):
            for q in f.get("clusters",[]):
                if "no floor of its own" in str(q["detail"]): print(w,p.stem,f["route"],q["checks"],q["at"],"span",q["span"],q["detail"][:80])
