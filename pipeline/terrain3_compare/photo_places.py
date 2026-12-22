"""Short sections through a few places, with the photo mesh beside the evidence:

    python -m terrain3_compare.photo_places --floors DIR [--records station-1130] [--json OUT]

At each station: the V1 floor (photo_drawn's grids), the mesh's top and every other surface
the mesh has over that point (a deck seen from the side, an underpass mouth), the LiDAR,
the survey lines within a metre (their kind, level and height there) and the survey areas
the point is in. The mesh is the top of everything, so it settles what is visible from the
sky: whether a point is on a structure, which level is open. It never says what height an
in-scope survey line should have.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import shapely

from terrain3.sources import OUT, load
from terrain3.spikes.records import MAP

from .photo import CELL, mesh

# (name, sections): a section is ("line", survey or OSM id, step) or ("cross", x, y, bearing
# in degrees from east, half length, step).
PLACES = {
    "Italská/Kunětická": [("line", "ZPS/100021868579/0", 5.0), ("cross", -1913.6, 2389.4, None, 20.0, 1.0),
                          ("cross", -1866.7, 2477.6, None, 20.0, 1.0)],
    "A_60_62": [("cross", -2275.3, 2651.2, 0.0, 25.0, 1.0), ("cross", -2275.3, 2651.2, 90.0, 25.0, 1.0)],
    "Wilsonova ramps": [("line", "OSM/w1393474697+OSM/w1393474699", 2.0), ("cross", -2191.5, 2712.0, 90.0, 20.0, 1.0)],
}
LAYER = 0.5  # m: mesh surfaces closer than this over one point are one


class Floors:
    """photo_drawn's grids, read where asked."""

    def __init__(self, folder):
        self.folder, self.index, self.grids = Path(folder), json.loads((MAP / "index.json").read_text(encoding="utf-8")), {}

    def __call__(self, x, y):
        t, (ox, oy) = self.index["tile"], self.index["origin"]
        i, j = int((x + ox) // t), int((y + oy) // t)
        k = f"{i}_{j}"
        if k not in self.grids:
            f = self.folder / f"{k}.npy"
            self.grids[k] = np.load(f) if f.exists() else None
        g = self.grids[k]
        if g is None:
            return np.nan
        return float(g[int((y - (j * t - oy)) / CELL), int((x - (i * t - ox)) / CELL)])


def layers(tris, x, y):
    """Every mesh surface over a point, highest first."""
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    d = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
    ok = np.abs(d) > 1e-12
    p = np.where(ok, ((x - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (y - a[:, 1])) / np.where(ok, d, 1), -1)
    q = np.where(ok, ((b[:, 0] - a[:, 0]) * (y - a[:, 1]) - (x - a[:, 0]) * (b[:, 1] - a[:, 1])) / np.where(ok, d, 1), -1)
    hit = ok & (p >= 0) & (q >= 0) & (p + q <= 1)
    z = np.sort(a[hit, 2] + p[hit] * (b[hit, 2] - a[hit, 2]) + q[hit] * (c[hit, 2] - a[hit, 2]))[::-1]
    out = []
    for v in z:
        if not out or out[-1] - v > LAYER:
            out.append(float(v))
    return out


def stations(section, d):
    if section[0] == "line":
        _, ids, step = section
        pts = []
        for i in ids.split("+"):
            p = next(np.asarray(r["pts"], float)[:, :2] for r in d["lines"] + d["ways"] if r["id"] == i)
            pts += list(p if not pts or np.allclose(pts[-1], p[0]) else p[::-1])
        g = shapely.LineString(pts)
        return [(s, *g.interpolate(s).coords[0]) for s in np.arange(0, g.length + 1e-9, step)]
    _, x, y, bearing, half, step = section
    if bearing is None:  # across the nearest survey line
        g = min((shapely.LineString(np.asarray(r["pts"], float)[:, :2]) for r in d["lines"] if r["kind"] == "transport edge"), key=lambda g: g.distance(shapely.Point(x, y)))
        s = g.project(shapely.Point(x, y))
        (ax, ay), (bx, by) = g.interpolate(max(0, s - 1)).coords[0], g.interpolate(s + 1).coords[0]
        bearing = np.degrees(np.arctan2(by - ay, bx - ax)) + 90
    u = np.array([np.cos(np.radians(bearing)), np.sin(np.radians(bearing))])
    return [(s, x + s * u[0], y + s * u[1]) for s in np.arange(-half, half + 1e-9, step)]


def survey_at(d, x, y, reach=1.0):
    out, p = [], shapely.Point(x, y)
    for r in d["lines"]:
        g = shapely.LineString(np.asarray(r["pts"], float)[:, :2])
        if g.distance(p) <= reach:
            s, pts = g.project(p), np.asarray(r["pts"], float)
            cum = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(pts[:, :2], axis=0).T))])
            out.append(f"{r['kind']}@{r['level']} {r['id']} {np.interp(s, cum, pts[:, 2]):.2f}")
    return out


def areas_at(d, x, y):
    p = shapely.Point(x, y)
    return sorted({f"{a['kind']}@{a['level']}" for a in d["areas"] if shapely.Polygon(a["rings"][0], a["rings"][1:]).contains(p)})


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--floors", required=True)
    ap.add_argument("--records", default="station-1130")
    ap.add_argument("--json")
    a = ap.parse_args()
    d = load(OUT / f"{a.records}.json.gz")
    lid = d["lidar"]
    lz = np.asarray(lid["z"], float)
    lidar = lambda x, y: float(lz[int(round(y - lid["y0"])), int(round(x - lid["x0"]))])
    floors, report = Floors(a.floors), {}
    for name, sections in PLACES.items():
        report[name] = []
        for sec in sections:
            st = stations(sec, d)
            xs, ys = np.array([s[1] for s in st]), np.array([s[2] for s in st])
            tris, missing = mesh((xs.min() - 5, ys.min() - 5, xs.max() + 5, ys.max() + 5), d["manifest"]["crs"])
            print(f"\n{name}: {sec} ({missing} nodes not cached)")
            print(f"  {'s':>6} {'x':>8} {'y':>7} {'V1':>7} {'mesh':>7} {'LiDAR':>7}  mesh below the top | survey within 1 m | areas")
            rows = []
            for s, x, y in st:
                m = layers(tris, x, y)
                row = {"s": round(float(s), 1), "x": round(x, 2), "y": round(y, 2), "V1": round(floors(x, y), 2), "mesh": [round(v, 2) for v in m],
                       "lidar": round(lidar(x, y), 2), "survey": survey_at(d, x, y), "areas": areas_at(d, x, y)}
                rows.append(row)
                print(f"  {row['s']:6.1f} {x:8.1f} {y:7.1f} {row['V1']:7.2f} {(m[0] if m else np.nan):7.2f} {row['lidar']:7.2f}  {row['mesh'][1:]} | {'; '.join(row['survey'])} | {' '.join(row['areas'])}")
            report[name].append({"section": [str(v) for v in sec], "rows": rows})
    if a.json:
        Path(a.json).write_text(json.dumps(report, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
