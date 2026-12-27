"""every mix, for a tree: rows of state"""
import sys, json, itertools, tempfile, types, copy
from pathlib import Path
tree = sys.argv[1]
sys.path.insert(0, f"$S/codex/check-pipe/{tree}/pipeline")
from terrain3_compare import gate as G
def rep(p95, bar, tiles=64): return {"tiles": tiles, "classes": {c: {"p95 |d|": p95 if c == "open streets" else .2, "over 0.5 m": .02, "meets the open-floor bar": None if c == "decks" else bar} for c in ("decks", "open streets")}}
def run(tmp, name, r):
    if r is not None: (tmp / name).mkdir(); (tmp / name / "photo-v4-R1.json").write_text(json.dumps(r))
    x = types.SimpleNamespace(name=name, photo=tmp / name if r is not None else None, strata=lambda n: {"R1": ["1_1"]}); return x
opts = {"missing": None, "same,met": (.2, True), "worse,met": (.3, True), "better,met": (.1, True), "same,MISS": (.2, False), "worse,MISS": (.3, False), "better,MISS": (.1, False)}
out = {}
for (a, av), (f1, v1) in itertools.product({"base": (.2, True), "base-missing": None}.items(), opts.items()):
    for rule in ("same", "floors", "grid"):
        for f2, v2 in (opts.items() if rule == "grid" else [("-", None)]):
            with tempfile.TemporaryDirectory() as t:
                t = Path(t); v = G.Verdict("a", "b", rule, (), {"regions": {}}) if True else None
                A, B, C2 = run(t, "A", av and rep(*av)), run(t, "F1", v1 and rep(*v1)), run(t, "F2", v2 and rep(*v2))
                G.judge_photo(v, A, B, *([C2] if rule == "grid" else []), **({"told": True} if rule == "floors" else {}))
                out[f"{a} | {rule} | F1 {f1} | F2 {f2}"] = [i.get("state", i) if isinstance(i, dict) else i for i in v.items]
print(json.dumps(out))
