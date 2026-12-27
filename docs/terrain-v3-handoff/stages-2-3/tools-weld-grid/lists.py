import json, collections
from pathlib import Path
O = Path(__file__).resolve().parents[1] / "out"; L = lambda f: json.loads((O / f).read_text(encoding="utf-8"))
for A, B in (("G", "W"), ("W", "L"), ("W", "T"), ("G", "T")):
    tr = L(f"trace-{A}-{B}.json"); big = [q for q in tr if "grew by up to" not in q["item"]]; print(f"## {A}-{B}: strict {len(big)} over 0.5 m (or fallback), {len(tr) - len(big)} grown by under 0.05 m; in the noise run {sum(bool(q['in noise run']) for q in big)}; tiles", collections.Counter(q["tile"] for q in big).most_common(6)); print(collections.Counter(q["cause"].split(":")[0].split(",")[0] for q in big))
    f = [q for q in L(f"names-{A}-{B}.json") if q["class"] == "footpath"]
    for w in ("new", "grown"):
        g = [q for q in f if q["state"] == w]; print(f"footpath {w} {len(g)}, in noise run {sum(bool(q.get('noise run')) for q in g)}:", "; ".join(f"{q['tile']} {q['route'].split('/')[1]} {q['at'][0]:.0f},{q['at'][1]:.0f} {q['says'].split(', ')[1]}" for q in g))
a, b = ({(q["tile"], q["route"], round(q["at"][0]), round(q["at"][1])) for q in L(f) if "grew by up to" not in q["item"]} for f in ("trace-W-T.json", "trace-G-T.json")); print("strict only in G-T", sorted(b - a), "only in S-T", sorted(a - b))
for p in ("W-T", "G-T"):
    for i in L(f"gate-{p}.json")["items"]:
        if "places of decks" in i["item"] and i.get("names"): print(p, i["item"][:60], len(i["names"]), collections.Counter(n.split("/")[1].split(" ")[0] for n in i["names"]).most_common(8), i["names"][:3])
print("bars", [(p, i["item"], i["state"]) for p in ("G-W", "W-L", "W-T", "G-T") for i in L(f"gate-{p}.json")["items"] if "bar" in i["item"]])
