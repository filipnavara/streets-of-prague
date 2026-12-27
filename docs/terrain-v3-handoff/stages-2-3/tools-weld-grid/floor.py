"""floor.py freeze: the noise floor of the area over 1 m off, from the gate's figures of T against T2: for each set and class min(4 m2, |T2 - T|), written once to out/noise-floor.json with its sha256 beside it.
floor.py apply A B: the gate's area items of A -> B against it (the gate itself is not changed and still says FAIL to any growth)"""
import hashlib, json, sys
from pathlib import Path
O = Path(__file__).resolve().parents[1] / "out"; f = O / "noise-floor.json"
def areas(a, b): return {i["item"]: i["m2"] for i in json.loads((O / f"gate-{a}-{b}.json").read_text(encoding="utf-8"))["items"] if "over 1 m off" in i["item"] and "m2" in i}
if sys.argv[1] == "freeze":
    assert not f.exists(), "frozen already"
    v = {k: {"T": x, "T2": y, "moves by": round(abs(y - x), 4), "floor": round(min(4.0, abs(y - x)), 4)} for k, (x, y) in areas("T", "T2").items()}
    f.write_text(json.dumps({"what": "growth allowed in the area over 1 m off, m2: what the second grid phase (T2 against T) moves, at most 4 (PLAN.md D2 c)", "tiles": "tuning tiles of S/next/tiles.json", "cap": 4.0, "items": v}, indent=1), encoding="utf-8")
    h = hashlib.sha256(f.read_bytes()).hexdigest(); (O / "noise-floor.sha256").write_text(f"{h}  noise-floor.json\n"); print(h); print(json.dumps(v, indent=1))
else:
    assert hashlib.sha256(f.read_bytes()).hexdigest() == (O / "noise-floor.sha256").read_text().split()[0], "changed since it was frozen"
    fl = json.loads(f.read_text(encoding="utf-8"))["items"]; sets = {}
    for k, (x, y) in areas(*sys.argv[2:4]).items():
        g = y - x; sets.setdefault(k.split(":")[0], []).append(max(g, 0)); print("PASS" if g <= fl[k]["floor"] + 1e-6 else "FAIL", f"{k}: {x:.1f} -> {y:.1f}, {g:+.1f} m2, floor {fl[k]['floor']:.1f}")
    for s, v in sets.items(): print("PASS" if sum(v) <= 4 + 1e-6 else "FAIL", f"{s}: growth of all classes together {sum(v):.1f} m2, at most 4")
