import json; from pathlib import Path
O = Path(__file__).resolve().parents[1] / "out"; L = json.loads((O / "trace-W-T.json").read_text(encoding="utf-8"))
for small in (0, 1):
    d = {}
    for q in L:
        if ("grew by up to" in q["item"]) == bool(small): d.setdefault(q["tile"], []).append(q["route"].split("/")[1] + ("*" if q["state"] == "new" else ""))
    print(small, sum(map(len, d.values())), "; ".join(f"{t}: {', '.join(v)}" for t, v in d.items()))
