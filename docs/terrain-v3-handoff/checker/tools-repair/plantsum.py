"""plantsum.py V1,V2..: what HEAD tells of each plant and each variant does not. A plant is told by a checker where its judgement after the plant has a point it did not have
before, or one at the same place that is over 0.2 m more off, in the stretch or within 6 m of it. `lost`: told by HEAD, not by the variant, and nothing on the route stood there already."""
import json, sys, collections, kit, plants
def new(e, k):
    old = collections.defaultdict(float)
    for r, c, x, y, s in e["was"][k]: old[r, c, x, y] = max(old[r, c, x, y], 99 if s is None else s, 1e-9)
    return [q for q in e["now"][k] if (99 if q[4] is None else q[4]) > old.get((q[0], q[1], q[2], q[3]), -1) + (.2 if (q[0], q[1], q[2], q[3]) in old else 0)]
load = lambda v: [dict(x, tile=t) for t in plants.TILES for f in [kit.X / f"runs/plants/{v}-{t}.json"] if f.exists() for x in json.loads(f.read_text(encoding="utf-8"))]
if __name__ == "__main__":
    H = load("head"); print("plants", len(H), "in", len({e["tile"] for e in H}), "tiles", "| stretches", len({(e["tile"], e["n"]) for e in H}))
    for v in sys.argv[1].split(","):
        N = {(e["tile"], e["n"], str(e["dz"])): e for e in load(v)}; tab = collections.defaultdict(collections.Counter); lost = []
        for h in H:
            e = N.get((h["tile"], h["n"], str(h["dz"])))
            if e is None: continue
            assert e["route"] == h["route"]
            for q in (h["kind"], "all"):
                c = tab[q]; c["planted"] += 1; c["head"] += bool(new(h, "any")); c["head, own route"] += bool(new(h, "same")); c["new"] += bool(new(e, "any")); c["new, own route"] += bool(new(e, "same"))
                if new(h, "any") and not new(e, "any"): c["LOST"] += 1
                if new(h, "same") and not new(e, "same"): c["lost on own route"] += 1
                if not new(h, "any") and new(e, "any"): c["gained"] += 1
            if new(h, "any") and not new(e, "any") or new(h, "same") and not new(e, "same"): lost.append((h, e))
        print("==", v)
        for q, c in sorted(tab.items()): print(f"{q:18}", dict(c))
        for h, e in lost:
            print("  ", "LOST" if not new(e, "any") else "own ", h["tile"], h["n"], h["kind"], h["route"], h["dz"], h["at"], "head:", len(new(h, "any")), new(h, "same")[:1] or new(h, "any")[:1], "| stood already", len(e["was"]["same"]), "now", len(e["now"]["same"]), "elsewhere", new(e, "any")[:1])
