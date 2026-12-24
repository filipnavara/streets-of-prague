"""A report on the survey verdict against LiDAR, for people: nothing reads what it writes, and
no rule of the verdict, the checker or the solver may (Terrain V3, Phase 0 step 5).

    python -m terrain3_compare.verdict_audit census RUN [--set census|g1] [--jobs 24]
    python -m terrain3_compare.verdict_audit site station RUN [--jobs 16]

RUN is a run's folder name (.cache/terrain3/census/RUN, or for a site the --json folder).
Per unit, inside its own box: the metres of each state and reason, and of them those within
0.3 m of LiDAR (the nearest 1 m cell) and those more than 1 m off it; per line, its offsets
(offsets.csv); and where the verdict's covered mask (`verdict.mask`) and the solver's LiDAR
hide mask (`corridors.unread`) differ along the judged lines. Writes RUN/verdict_audit.json
and RUN/offsets.csv.
"""
import argparse
import collections
import csv
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import shapely

from terrain3 import verdict as V
from terrain3.sources import OUT

ON, OFF = 0.3, 1.0  # m


def lidar_at(lidar, xy):
    i = np.round(xy[:, 1] - lidar["y0"]).astype(int)
    j = np.round(xy[:, 0] - lidar["x0"]).astype(int)
    z = lidar["z"]
    ok = (i >= 0) & (i < z.shape[0]) & (j >= 0) & (j < z.shape[1])
    out = np.full(len(xy), np.nan)
    out[ok] = z[i[ok], j[ok]]
    return out


def audit(data, box, unit, stratum):
    """{unit, stratum, m: {state or reason: [m, m within ON, m more than OFF off]}, mask: {...}, rows: [...]}"""
    from terrain3.corridors import unread
    core = shapely.box(*box)
    shapely.prepare(core)
    v = data["verdict"]
    geo = {l["id"]: l for l in data["lines"]}
    m = collections.defaultdict(lambda: [0.0, 0.0, 0.0, 0.0])  # metres, within ON, beyond OFF, no LiDAR
    rows = []
    for lid, e in sorted(v["lines"].items()):
        l = geo[lid]
        p = l["pts"]
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))]
        f = np.isfinite(p[:, 2])
        if f.sum() < 2:
            continue
        for s0, s1, c in e["st"]:
            if s1 - s0 < 0.5:
                continue
            at = np.arange(s0 + 0.5, s1, 1.0)
            xy = np.column_stack([np.interp(at, s, p[:, 0]), np.interp(at, s, p[:, 1])])
            inside = shapely.contains_xy(core, *xy.T)
            if not inside.any():
                continue
            z = np.interp(at[inside], s[f], p[f, 2])
            off = z - lidar_at(data["lidar"], xy[inside])
            key = V.state_of(c) if c <= V.COVERED else V.REASON[c]
            ok = np.isfinite(off)
            m[key][0] += inside.sum()
            m[key][1] += (np.abs(off[ok]) <= ON).sum()
            m[key][2] += (np.abs(off[ok]) > OFF).sum()
            m[key][3] += (~ok).sum()
            if ok.any():
                rows.append([unit, stratum, lid, e["sort"], key, int(inside.sum()), round(float(np.median(off[ok])), 2), round(float(np.percentile(off[ok], 10)), 2),
                             round(float(np.percentile(off[ok], 90)), 2), round(float((np.abs(off[ok]) <= ON).mean()), 2), *np.round(xy[inside][len(z) // 2], 1).tolist()])
    # Where the two masks differ, along the judged lines (1 m points inside).
    hide = unread(data)
    mine = V.mask(data)
    diff = collections.Counter()
    for lid in v["lines"]:
        g = shapely.LineString(geo[lid]["pts"][:, :2])
        at = np.arange(0.5, g.length, 1.0)
        if not len(at):
            continue
        xy = shapely.get_coordinates(shapely.line_interpolate_point(g, at))
        inside = shapely.contains_xy(core, *xy.T)
        if not inside.any():
            continue
        a, b = shapely.contains_xy(mine, *xy[inside].T), shapely.contains_xy(hide, *xy[inside].T)
        diff["both"] += int((a & b).sum())
        diff["verdict covered, solver reads LiDAR"] += int((a & ~b).sum())
        diff["solver hides LiDAR, verdict open"] += int((~a & b).sum())
        diff["neither"] += int((~a & ~b).sum())
    return {"unit": unit, "stratum": stratum, "m": {k: [round(x, 1) for x in v_] for k, v_ in m.items()}, "mask": dict(diff), "rows": rows,
            "missing": len(v.get("missing", []))}


def census_one(job):
    key, stratum, margin, folder = job
    from terrain3.build import restrict
    from terrain3.spikes import records as R
    index = json.loads((R.MAP / "index.json").read_text(encoding="utf-8"))
    i, j = map(int, key.split("_"))
    tile = R.tile_box(i, j, index)
    box = [int(np.floor(tile[0] - margin)), int(np.floor(tile[1] - margin)), int(np.ceil(tile[2] + margin)), int(np.ceil(tile[3] + margin))]
    data = V.attach(restrict(R.read_box(box), box), folder, box)
    return audit(data, tile, key, stratum)


def site_one(job):
    site, box, folder = job
    from terrain3.build import restrict
    from terrain3_compare.area import AROUND, records
    around = [box[0] - AROUND, box[1] - AROUND, box[2] + AROUND, box[3] + AROUND]
    data = V.attach(restrict(records(site), around), folder, around)
    return audit(data, box, f"{box[0]:g}_{box[1]:g}", site)


def write(run, results):
    run = Path(run)
    by = collections.defaultdict(lambda: collections.defaultdict(lambda: [0.0, 0.0, 0.0, 0.0]))
    masks = collections.defaultdict(collections.Counter)
    rows = []
    for r in results:
        for k, x in r["m"].items():
            for s in (r["stratum"], "all"):
                by[s][k] = [a + b for a, b in zip(by[s][k], x)]
        masks[r["stratum"]].update(r["mask"]), masks["all"].update(r["mask"])
        rows += r["rows"]
    out = {"units": len(results), "missing lines": sum(r["missing"] for r in results),
           "about": f"metres inside the units' boxes: [all, within {ON} m of LiDAR, more than {OFF} m off it, no LiDAR]; report only, read by nothing",
           "by stratum": {s: {"m": {k: [round(a, 1) for a in x] for k, x in sorted(d.items())},
                              "share within 0.3 m of LiDAR": {k: round(x[1] / x[0], 3) for k, x in sorted(d.items()) if x[0]},
                              "share more than 1 m off LiDAR": {k: round(x[2] / x[0], 3) for k, x in sorted(d.items()) if x[0]},
                              "masks along judged lines (m)": dict(masks[s])} for s, d in sorted(by.items())}}
    contra = [k for k in out["by stratum"].get("all", {}).get("m", {}) if k.startswith("contradicts") or k.startswith("more than") or k.startswith("its carriageway")]
    out["contradiction m within 0.3 m of LiDAR"] = {k: out["by stratum"]["all"]["m"][k][1] for k in contra}
    out["in-scope m more than 1 m off LiDAR"] = out["by stratum"].get("all", {}).get("m", {}).get("in", [0, 0, 0])[2]
    (run / "verdict_audit.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    with open(run / "offsets.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["unit", "stratum", "line", "sort", "state or reason", "m inside", "median off LiDAR", "p10", "p90", "share within 0.3 m", "x", "y"])
        w.writerows(rows)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("what", choices=["census", "site"])
    ap.add_argument("name")
    ap.add_argument("run", nargs="?")
    ap.add_argument("--set", default="census")
    ap.add_argument("--jobs", type=int, default=24)
    ap.add_argument("--product", help="a product folder (default: the current one, computed if missing)")
    a = ap.parse_args()
    if a.what == "census":
        from terrain3.spikes.census import tiles
        folder = a.product or str(V.ensure_store(a.jobs))
        run = OUT / "census" / a.name
        done = {f.stem for f in (run / "reports").glob("*.json")}
        jobs = [(k, s, m, folder) for k, s, m in tiles(a.set) if k in done]
        with ProcessPoolExecutor(a.jobs) as ex:
            results = list(ex.map(census_one, jobs, chunksize=1))
    else:
        from terrain3.sources import SITES
        folder = a.product or str(V.ensure_site(a.name, a.jobs))
        run = Path(a.run)
        x0, y0, x1, y1, size = json.loads(SITES.read_text(encoding="utf-8"))[a.name]["area"]
        jobs = [(a.name, (x, y, x + size, y + size), folder) for y in np.arange(y0, y1, size).tolist() for x in np.arange(x0, x1, size).tolist()]
        with ProcessPoolExecutor(a.jobs) as ex:
            results = list(ex.map(site_one, jobs, chunksize=1))
    out = write(run, results)
    print(json.dumps({k: out[k] for k in ("units", "missing lines", "contradiction m within 0.3 m of LiDAR", "in-scope m more than 1 m off LiDAR")}, ensure_ascii=False))
    print(json.dumps(out["by stratum"]["all"], ensure_ascii=False))


if __name__ == "__main__":
    main()
