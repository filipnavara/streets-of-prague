"""Two sets of reports compared, square by square or tile by tile (terrain3_compare/area.py
--json, terrain3/spikes/census.py run --out):

    python -m terrain3_compare.diff BASE RUN [--json OUT] [--near 2]

BASE and RUN are folders with reports/<unit>.json. Told: the status of each unit that changed;
clusters per km by kind, over all and by stratum; per unit and kind, the clusters that are new,
gone, or moved (the same route and check within --near metres of where it was), and whether
their worst value got worse; blind corridors; the survey verdict's changes (lines set aside
or no longer, by reason, and the metres by state). Writes it all to --json (default RUN/diff.json).
Exits 1 if a unit crashes in RUN that didn't in BASE, or a blind corridor is new.
"""
import argparse
import collections
import json
import sys
from pathlib import Path

import numpy as np

KINDS = ("track", "street", "footpath", "platform edge")


def read(folder):
    return {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in sorted((Path(folder) / "reports").glob("*.json"))}


def clusters(rep):
    """[(route, kind, checks, x, y, worst)] of a report."""
    out = []
    for f in rep.get("features", []):
        for c in f.get("clusters", []):
            xy = c["at"][:2] if len(c["at"]) >= 2 else [np.nan, np.nan]
            out.append((f["route"], f["kind"], tuple(sorted(c["checks"])), *xy, c["worst"], c["n"]))
    return out


def match(a, b, near):
    """Pairs clusters of one route and checks by place, nearest first: (moved [(a, b)], gone, new)."""
    moved, used, gone = [], set(), []
    by = collections.defaultdict(list)
    for j, c in enumerate(b):
        by[c[:3]].append(j)
    for c in a:
        best = None
        for j in by[c[:3]]:
            if j in used:
                continue
            d = 0.0 if np.isnan(c[3]) and np.isnan(b[j][3]) else float(np.hypot(c[3] - b[j][3], c[4] - b[j][4]))
            if d <= near and (best is None or d < best[0]):
                best = (d, j)
        if best is None:
            gone.append(c)
        else:
            used.add(best[1])
            moved.append((c, b[best[1]]))
    return moved, gone, [c for j, c in enumerate(b) if j not in used]


def worse(a, b):
    """Whether cluster b's worst value is worse than a's (less headroom; otherwise larger)."""
    if a[5] is None or b[5] is None:
        return False
    if a[2] == ("clearance",):
        return b[5] < a[5] - 0.005
    return abs(b[5]) > abs(a[5]) + 0.005


def per_km(reps):
    n, km = collections.Counter(), collections.Counter()
    for r in reps:
        if r.get("status") in ("clean", "faults"):
            n.update(r.get("clusters", {}))
            km.update(r.get("km", {}))
    return {k: {"clusters": n[k], "km": round(km[k], 3), "per km": round(n[k] / km[k], 2) if km[k] else None} for k in KINDS if n[k] or km[k]}


def aside(rep):
    """{(line, reason, vertex): metres inside} of a report's survey set aside (terrain3/verdict.py)."""
    return {(e["line"], e["reason"], e.get("vertex")): e.get("m inside", 0.0) for e in rep.get("survey set aside", [])}


def verdict_m(reps):
    """The survey verdict's metres by state over reports that have it."""
    m = collections.Counter()
    n = 0
    for r in reps:
        t = r.get("survey verdict m")
        if t:
            n += 1
            m["in"] += t["in"]
            m["covered"] += t["covered"]
            for k, v in t["aside"].items():
                m[f"aside: {k}"] += v
    return {"units": n, **{k: round(v, 1) for k, v in sorted(m.items())}}


def blind(rep):
    return {(f["route"], f["mode"]) for f in rep.get("features", []) if f.get("status") == "blind" and f.get("inside", 0) > 0}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("base")
    ap.add_argument("run")
    ap.add_argument("--json")
    ap.add_argument("--near", type=float, default=2.0, help="m: a cluster this near its old place has moved")
    a = ap.parse_args()
    base, run = read(a.base), read(a.run)
    units = sorted(set(base) | set(run))
    status, rows, crashes, new_blind = {}, {}, [], []
    for u in units:
        b, r = base.get(u, {"status": "absent"}), run.get(u, {"status": "absent"})
        if b["status"] != r["status"]:
            status[u] = [b["status"], r["status"]]
            if r["status"] == "crashed":
                crashes.append(u)
        row = {}
        cb, cr = clusters(b), clusters(r)
        for k in KINDS:
            moved, gone, new = match([c for c in cb if c[1] == k], [c for c in cr if c[1] == k], a.near)
            if gone or new or any(worse(x, y) for x, y in moved):
                row[k] = {"base": len(moved) + len(gone), "run": len(moved) + len(new),
                          "new": [[c[0], list(c[2]), c[3], c[4], c[5]] for c in new],
                          "gone": [[c[0], list(c[2]), c[3], c[4], c[5]] for c in gone],
                          "worse": [[y[0], list(y[2]), y[3], y[4], x[5], y[5]] for x, y in moved if worse(x, y)]}
        ab, ar = aside(b), aside(r)
        if ab != ar:
            row["verdict"] = {"new": sorted([list(k) + [ar[k]] for k in ar.keys() - ab.keys()], key=str), "gone": sorted([list(k) + [ab[k]] for k in ab.keys() - ar.keys()], key=str),
                              "metres changed": sorted([list(k) + [ab[k], ar[k]] for k in ab.keys() & ar.keys() if abs(ab[k] - ar[k]) > 0.05], key=str)}
        nb = blind(r) - blind(b)
        if nb or blind(b) - blind(r):
            row["blind"] = {"new": sorted(map(list, nb)), "gone": sorted(map(list, blind(b) - blind(r)))}
            new_blind += [[u, *x] for x in nb]
        if row:
            rows[u] = row
    strata = sorted({x.get("stratum") for x in [*base.values(), *run.values()]} - {None})
    out = {"base": a.base, "run": a.run, "units": len(units), "status changes": status,
           "per km": {"base": per_km(base.values()), "run": per_km(run.values())},
           "by stratum": {s: {"base": per_km([x for x in base.values() if x.get("stratum") == s]), "run": per_km([x for x in run.values() if x.get("stratum") == s])} for s in strata},
           "blind": {"base": sum(len(blind(x)) for x in base.values()), "run": sum(len(blind(x)) for x in run.values()), "new": new_blind},
           "survey verdict": {"base": verdict_m(base.values()), "run": verdict_m(run.values()),
                              "units with set-aside changes": sum("verdict" in v for v in rows.values()),
                              "entries new": sum(len(v["verdict"]["new"]) for v in rows.values() if "verdict" in v),
                              "entries gone": sum(len(v["verdict"]["gone"]) for v in rows.values() if "verdict" in v)},
           "units changed": rows}
    print(f"{len(units)} units, {len(status)} changed status, {sum(any(k in v for k in KINDS) or 'blind' in v for v in rows.values())} with clusters changed")
    print(f"{'kind':14} {'base':>16} {'run':>16} {'new':>5} {'gone':>5} {'worse':>5}")
    for k in KINDS:
        pb, pr = out["per km"]["base"].get(k), out["per km"]["run"].get(k)
        if not pb and not pr:
            continue
        cell = lambda p: f"{p['clusters']} ({p['per km'] if p['per km'] is not None else '-'}/km)" if p else "-"
        n = [sum(len(v[k][w]) for v in rows.values() if k in v and w in v[k]) for w in ("new", "gone", "worse")]
        print(f"{k:14} {cell(pb):>16} {cell(pr):>16} {n[0]:>5} {n[1]:>5} {n[2]:>5}")
    for s in strata if len(strata) > 1 else ():
        b, r = out["by stratum"][s]["base"], out["by stratum"][s]["run"]
        print(f"  {s:24}", "  ".join(f"{k} {b.get(k, {}).get('per km', '-')}->{r.get(k, {}).get('per km', '-')}" for k in ("track", "street", "footpath")))
    for u, (x, y) in sorted(status.items()):
        print(" ", u, x, "->", y)
    print("blind corridors:", out["blind"]["base"], "->", out["blind"]["run"], f"({len(new_blind)} new)")
    sv = out["survey verdict"]
    print("survey verdict:", sv["base"], "->", sv["run"], f"({sv['units with set-aside changes']} units with set-aside changes: {sv['entries new']} new, {sv['entries gone']} gone)")
    path = Path(a.json) if a.json else Path(a.run) / "diff.json"
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print("->", path)
    sys.exit(1 if crashes or new_blind else 0)


if __name__ == "__main__":
    main()
