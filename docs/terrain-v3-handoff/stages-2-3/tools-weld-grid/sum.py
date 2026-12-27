"""sum.py A-B...: the gate's items side by side"""
import json, sys; from pathlib import Path
O = Path(__file__).resolve().parents[1] / "out"
for p in sys.argv[1:]:
    print("=====", p)
    for i in json.loads((O / f"gate-{p}.json").read_text(encoding="utf-8"))["items"]:
        n = i.get("names") or []
        if any(k in i["item"] for k in ("over 0.5 m", "0.05 m", "fallback", "new footpath", "grew past", "nearer the", "over 1 m off", "open land", "bar", "platform")) or i["state"] in ("fail",): print(f"[{i['state']}] {i['item'][:95]} | {str(i.get('text') or i.get('says') or '')[:170]} | names {len(n)} | m2 {i.get('m2')}")
