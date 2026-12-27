import json, re
from pathlib import Path
O = Path(__file__).resolve().parents[1]; L = lambda f: json.loads((O / "out" / f).read_text(encoding="utf-8"))
C = {"threshold": "threshold", "old fault": "old fault", "land beside": "land read at other nodes", "the route's": "the route's own or a crossing floor moved", "another floor": "cells cut elsewhere, another floor is nearest"}
def table(A, B):
    o = ["| tile | route | place (map m) | state | the gate says | worst within 5 m, before / after (m) | floor moved up to (m) | top floor before / after, photo mesh (m) | cause | noise run has it | picture |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for q in L(f"trace-{A}-{B}.json"):
        small = "grew by up to" in q["item"]; c = next(v for k, v in C.items() if q["cause"].startswith(k)); t = q["top A, B"]
        o.append(f"| {q['set'][:3]} {q['tile']} | {q['route']} | {q['at'][0]}, {q['at'][1]} | {q['state']}{' (under 0.05 m)' if small else ''} | {q['says']} | {q['worst A, B'][0]} / {q['worst A, B'][1]} | {q['moved up to']} | {t[0]} / {t[1]}, {q['photo'] if q['photo'] is not None else 'none here'} | {c} | {'-' if q['in noise run'] is None else 'yes' if q['in noise run'] else 'no'} | {q.get('picture', 'none')} |")
    return "\n".join(o)
lists = (O / "out/lists.txt").read_text(encoding="utf-8"); foot = {}; cur = None
for l in lists.splitlines():
    m = re.match(r"## (\S+):", l); cur = m[1] if m else cur
    if l.startswith("footpath "): foot.setdefault(cur, []).append("- " + l)
names = "\n\n".join(f"### {a} to {b}\n\nTrack and streets:\n\n{table(a, b)}\n\nFootpaths:\n\n" + "\n".join(foot[f"{a}-{b}"]) for a, b in (("G", "W"), ("W", "L"), ("W", "T"), ("G", "T")))
p = O / "REPORT.md"; p.write_text((O / "tools/report-head.md").read_text(encoding="utf-8").replace("@@NAMES@@", names), encoding="utf-8", newline="\n"); print(len(p.read_text(encoding="utf-8")))
