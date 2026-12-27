import json, subprocess, sys
from pathlib import Path
O = Path(__file__).resolve().parents[1]; key = lambda q: (q["tile"], q["route"], round(q["at"][0] / 5), round(q["at"][1] / 5)); done = set()
for A, B in (("G", "W"), ("W", "L"), ("W", "T"), ("G", "T")):
    f = O / "out" / f"trace-{A}-{B}.json"; L = json.loads(f.read_text(encoding="utf-8")); n = 0
    for q in L:
        if "grew by up to" in q["item"]: continue
        near = next((d for d in done if d[0][:2] == (q["tile"], q["route"]) and abs(d[1][0] - q["at"][0]) < 5 and abs(d[1][1] - q["at"][1]) < 5), None) if (A, B) == ("G", "T") else None
        if near: q["picture"] = near[2]; continue
        n += 1; name = f"pics/{A}-{B}/{n:02d}-{q['tile']}-{q['route'].split('/')[1].split('#')[0].split('@')[0]}.png"
        r = subprocess.run([sys.executable, str(O / "tools/pic.py"), str(O / name), A, B, q["set"], q["tile"], q["route"], *map(str, q["at"]), f"{q['class']} {q['state']}: {q['says']}"], capture_output=True, text=True)
        if r.returncode: print("no picture", q["tile"], q["route"], r.stderr[-200:]); continue
        q["picture"] = name; done.add((key(q)[:2], tuple(q["at"]), name))
    f.write_text(json.dumps(L, indent=1, ensure_ascii=False), encoding="utf-8"); print(A, B, n, "new pictures", flush=True)
