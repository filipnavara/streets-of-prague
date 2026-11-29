"""Build the Prague Castle landmarks. Needs IPR sheet BD3_Prah_7-1 and the Prague tiles."""

import argparse
from functools import lru_cache
import gzip
import json
import math
from pathlib import Path
import sys

import numpy as np
from pyproj import Transformer
import shapely
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "assets/old-town-square")]
from craft import Building, finial, unit
from ipr_buildings import buildings, krovak_to_local
from masonry import Plane, arch, polygons
from materials import surfaces
import cathedral
import precinct

# CityGML building IDs. IPR models the Old and New Royal Palaces as one continuous
# building, including the connecting wings around the Second and Third Courtyards.
SITES = {
    "vit": ("St Vitus Cathedral", [70215]),
    "royal-palace": ("Old and New Royal Palaces", [70087]),
    "st-george": ("St George Basilica", [70151]),
    "convent": ("St George Convent", [69398]),
    "all-saints": ("All Saints Church", [71094]),
    "rosenberg": ("Rosenberg Palace", [69894]),
    "lobkowicz": ("Lobkowicz Palace", [69662, 70061]),
    "mihulka": ("Mihulka Powder Tower", [69603]),
    "black-tower": ("Black Tower", [69235]),
    "white-tower": ("White Tower", [69038]),
    "daliborka": ("Daliborka", [68414]),
    "golden-lane": (
        "Golden Lane",
        [
            68812,
            68846,
            68859,
            68864,
            68881,
            68886,
            68893,
            68895,
            68916,
            68923,
            68944,
            68962,
            68970,
            68981,
            69000,
            69006,
            69015,
            69019,
            69036,
            69041,
            69059,
            69077,
            69078,
            69090,
            69092,
            69102,
            69105,
            69123,
            69142,
            69143,
            69163,
            69181,
            69192,
        ],
    ),
}

ANGLE = math.radians(19.2)
ROT = np.array([[math.cos(ANGLE), -math.sin(ANGLE)], [math.sin(ANGLE), math.cos(ANGLE)]])
CATHEDRAL = (14.40055, 50.09085)
MAP = ROOT / "public/data/praha_now"


class Streets:
    def __init__(self):
        index = json.loads((MAP / "index.json").read_text(encoding="utf-8"))
        self.tile = index["tile"]
        self.offset = np.array(index["origin"])
        self.terrain = index["terrain"]
        w, s, e, n = index["bbox_wgs84"]
        self.crs = f"+proj=tmerc +lat_0={(s + n) / 2} +lon_0={(w + e) / 2} +ellps=WGS84 +units=m"
        self.geo = Transformer.from_crs(self.crs, 4326, always_xy=True)
        self.centre = np.array(self.geo.transform(*CATHEDRAL, direction="INVERSE"))
        self.paths = []
        i, j = np.floor((self.offset + self.centre) / self.tile).astype(int)
        seen = set()
        for a in range(i - 2, i + 3):
            for b in range(j - 1, j + 2):
                path = MAP / f"tiles/{a}_{b}.json"
                for p in json.loads(path.read_text(encoding="utf-8")).get("passages", []):
                    pts = np.array(p["pts"])
                    key = pts.tobytes()
                    if key in seen:
                        continue
                    seen.add(key)
                    # Mapped paths often end just inside the front wall.
                    pts[0] -= unit(pts[1] - pts[0]) * 4
                    pts[-1] += unit(pts[-1] - pts[-2]) * 4
                    self.paths.append(LineString(pts).buffer(max(1.35, p["w"] / 2), cap_style="flat"))
        self.path_tree = shapely.STRtree(self.paths)

    @lru_cache(maxsize=16)
    def heights(self, i, j):
        n = self.terrain["n"]
        with gzip.open(MAP / f"tiles/{i}_{j}.height.bin.gz", "rb") as stream:
            return np.frombuffer(stream.read(n * n * 2), dtype="<u2").reshape(n, n)

    def ground(self, point):
        q = (point + self.offset) / self.tile
        i, j = np.floor(q).astype(int)
        x, y = np.rint((q - [i, j]) * (self.terrain["n"] - 1)).astype(int)
        return 100 + self.heights(i, j)[y, x] * self.terrain.get("unit", 0.1)

    def open_passages(self, f, origin, elevation):
        x0, z0, x1, z1 = f.shape.bounds
        line = f.lift([[x0, 0], [x1, 0]])[:, :2] @ ROT.T + origin
        wall = LineString(line)
        for n in self.path_tree.query(wall, predicate="intersects"):
            hit = wall.intersection(self.paths[n])
            if hit.geom_type != "LineString" or hit.length < 0.25:
                continue
            centre = np.array(hit.centroid.coords[0])
            base = self.ground(centre) - elevation
            if not z0 < base + 4.4 < z1 + 2:
                continue
            # Open all the way below the ground at this crossing. The existing
            # map supplies the walkable route through the wing.
            cx = x0 + wall.project(hit.centroid)
            width = hit.length + 0.16
            f.cuts.append(
                Polygon(
                    arch(
                        cx, min(z0 - 0.1, base - 0.3), width, base + 4.65 - min(z0 - 0.1, base - 0.3), "round"
                    )
                )
            )


def survey(sheet, streets):
    ids = {f"_{i}" for _, group in SITES.values() for i in group}
    tr = krovak_to_local(streets.crs)

    def loc(p):
        return np.column_stack((*tr.transform(p[:, 0], p[:, 1]), p[:, 2]))

    result = {}
    for bid, faces in buildings(sheet):
        if bid in ids:
            result[int(bid[1:])] = [(k, loc(p), [loc(h) for h in holes]) for k, p, holes in faces]
    if len(result) != len(ids):
        raise ValueError(f"Missing CityGML records: {ids - {f'_{i}' for i in result}}")
    return result


def build(name, records, streets, atlas, out):
    label, ids = SITES[name]
    feet = unary_union(
        [
            Polygon(r[:, :2], [h[:, :2] for h in holes]).buffer(0)
            for bid in ids
            for k, r, holes in records[bid]
            if k == 2
        ]
    )
    origin = streets.centre if name == "vit" else np.array(feet.centroid.coords[0])
    elevation = 256.4 if name == "vit" else 250
    m = Building(atlas)

    def local(p):
        return np.column_stack(((p[:, :2] - origin) @ ROT, p[:, 2] - elevation))

    for bid in ids:
        for index, (kind, r, holes) in enumerate(records[bid]):
            if kind == 2:
                continue
            ring = local(r)
            if name == "vit" and cathedral.omit(ring):
                continue
            shift = ring - ring[0]
            if np.linalg.norm(np.cross(shift, np.roll(shift, -1, axis=0)).sum(0)) < 0.001:
                continue
            if kind == 1 and np.cross(shift, np.roll(shift, -1, axis=0)).sum(0)[2] < 0:
                ring = ring[::-1]
            f = Plane(m, ring, [local(h) for h in holes])
            if f.shape.is_empty:
                continue
            vertical = abs(f.normal[2]) < 0.012
            if kind == 1 or not vertical:
                mat = "slates" if name == "vit" else "pantiles"
                if name == "st-george" and ring[:, 2].min() > 32:
                    mat = "slate"
                if name == "vit" and kind == 1:
                    mat = (
                        "lozenge"
                        if ring[:, 2].max() > 49 and ring[:, 2].min() > 36
                        else "verdigris"
                        if ring[:, 2].max() < 28
                        else "slates"
                    )
                if kind == 0:
                    mat = "ashlar" if name == "vit" else "plaster"
                if name in ("royal-palace", "rosenberg", "lobkowicz", "convent") and kind == 1:
                    precinct.roof_fittings(m, f)
            elif name == "vit":
                mat = "ashlar"
                cathedral.facade(m, f, index)
            elif name == "st-george":
                mat = precinct.basilica_wall(m, f, index)
            else:
                mat = "ivory" if name in ("all-saints", "convent") else "plaster"
                if "tower" in name or name in ("daliborka", "mihulka"):
                    mat = "blocks"
                if name == "golden-lane":
                    mat = ("ochrewash", "pinkwash", "bluewash", "sagewash", "vermilion", "ivory")[bid % 6]
                    if bid in (69102, 69036):
                        mat = "bluewash"
                centre = r[:, :2].mean(0)
                streets.open_passages(f, origin, elevation)
                precinct.palace_wall(f, name, index, bid, streets.ground(centre) - elevation)
            f.finish(mat)
    if name == "vit":
        cathedral.furnishings(m)
    if name == "st-george":
        precinct.front_of_basilica(m)
        for x, y in ((12.1, -7.7), (11.2, 11.8)):
            finial(m, x, y, 43.25, 1.9, True)
    credit = "IPR Praha, CC BY 4.0. Custom architecture: Streets of Prague."
    if name == "vit":
        credit += " Adapted photos: Yair Haklai, Myrabella. Cathedral model and atlas CC BY-SA 4.0. See assets/SOURCES.md."
    m.save(out / f"{name}.glb", label, credit, extent=300 if name == "royal-palace" else 110)
    # A small eave allowance suppresses the survey triangles with centroids on
    # the outer edge; courtyard holes remain open and hold unrelated buildings.
    mask = feet.buffer(0.46, join_style="mitre").simplify(0.12, preserve_topology=True)

    def coords(r):
        return np.round((np.array(r.coords[:-1]) - origin) @ ROT, 2).tolist()

    return dict(
        name=name,
        elevation=elevation,
        origin=np.round(streets.geo.transform(*origin), 9).tolist(),
        axis=np.round(streets.geo.transform(*(origin + 100 * ROT[:, 0])), 9).tolist(),
        polygons=[
            [coords(r) for r in (g.exterior, *g.interiors) if Polygon(r).area > 0.5] for g in polygons(mask)
        ],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sheet", type=Path, default=ROOT / "pipeline/.cache/ipr/BD3_Prah_7-1.gml")
    args = parser.parse_args()
    streets = Streets()
    records = survey(args.sheet, streets)
    atlases = (surfaces(), surfaces(True))
    out = ROOT / "public/prague-castle"
    out.mkdir(exist_ok=True)
    entries = [build(name, records, streets, atlases[name == "vit"], out) for name in SITES]
    (HERE / "placement.json").write_text(json.dumps(entries, separators=(",", ":")) + "\n", encoding="utf-8")
