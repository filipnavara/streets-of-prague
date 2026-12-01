"""Build the square-facing south perimeter of Staroměstské náměstí.

IPR CityGML supplies the wall, roof and courtyard geometry. The OSM address
footprints join the surveyed roof outlines in the replacement manifest.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from pyproj import Transformer
from shapely import union_all
from shapely.geometry import Polygon, box

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "assets" / "old-town-square"))
from craft import Atlas, Building, square_crs, survey_buildings

sys.path.insert(0, str(ROOT / "assets" / "prague-castle"))
from ipr_buildings import krovak_to_local
from masonry import Plane

# The numbered south front, house #1 and the continuous south-west sequence
# (#20–29). Address nodes were spatially checked against the current OSM
# footprints; #28 is the small `way/173673212` parcel holding address 461/28.
# The three
# small unnumbered parcels tight against the tower are IPR _80697 and remain in
# old-town-radnice.glb, rather than giving both models a wall at the same place.
PARCELS = {
    "way/27859033": ("minute", "U Minuty"),
    "way/34114708": ("lazar", "Dům U Lazara"),
    "way/34114709": ("table", "U Kamenného stolu"),
    "way/34114710": ("lamb", "U Kamenného beránka"),
    "way/34114711": ("storch", "Štorchův dům"),
    "relation/128154": ("ochre", "U Zlatého jednorožce"),
    "way/27375021": ("sage", "Staroměstské náměstí 21"),
    "relation/5652978": ("cream", "U Čápů"),
    "way/27375019": ("cream", "Staroměstské náměstí 22–23 wing"),
    "way/27375020": ("stone", "Staroměstské náměstí 22–23 wing"),
    "relation/4444475": ("rose", "U Červené lišky"),
    "relation/4444474": ("blue", "U Modré hvězdy"),
    "way/27859067": ("stone", "Na Kamenci"),
    "way/173673048": ("cream", "U Vola"),
    "way/173673212": ("sage", "Staroměstské náměstí 28"),
    "way/173673025": ("ochre", "U Zlatého anděla"),
    "way/27859034": ("ochre", "U Zlatého rohu"),
}

# The local origin sits in the south street frontage.  Keeping local +X east
# makes the source easy to inspect; customLandmark projects both anchors again
# for either the full Prague or centrum map.
ORIGIN = np.array([-3195.0, 3010.0])
ELEVATION = 192.0
SQUARE = np.array([10.0, 80.0])

COLOURS = {
    "minute": (112, 108, 99),
    "lazar": (176, 164, 134),
    "table": (194, 181, 146),
    "lamb": (219, 204, 165),
    "storch": (223, 212, 180),
    "sixt": (199, 186, 158),
    "cream": (218, 207, 178),
    "ochre": (198, 167, 106),
    "rose": (191, 151, 135),
    "blue": (163, 178, 178),
    "sage": (174, 181, 153),
    "stone": (166, 157, 142),
    "trim": (235, 225, 197),
    "plinth": (139, 132, 121),
    "glass": (53, 65, 68),
    "sandstone": (177, 163, 135),
    "shadow": (71, 67, 61),
    "tile": (142, 75, 60),
    "slate": (72, 80, 86),
    "gold": (208, 166, 78),
}


def atlas():
    # Keep the sgraffito and Alš painting as individual subjects. The windows
    # visible in the reference photographs are built separately into the wall.
    def crop(file, bounds, size):
        im = Image.open(HERE / file).convert("RGB")
        return im.crop([round(v * n) for v, n in zip(bounds, [im.width, im.height] * 2)]).resize(
            size, Image.Resampling.LANCZOS
        )

    images = {
        "storch-detail": crop("storch-wenceslas.jpg", (0.146, 0.285, 0.665, 0.857), (290, 475)),
        "minute-detail": crop("minute-sgraffito.jpg", (0.04, 0.152, 0.96, 0.315), (550, 96)),
        "minute-figure": crop("minute-sgraffito.jpg", (0.158, 0.361, 0.244, 0.658), (82, 180)),
    }
    # Match the photographed plaster to the wall so only the painted figure
    # and foliage remain visible at the edges of the crop.
    art = np.asarray(images["storch-detail"], dtype=float)
    h, w = art.shape[:2]
    y, x = np.indices((h, w))
    edge = np.minimum.reduce([x, w - 1 - x, y, h - 1 - y])
    paint = (np.clip((242 - art.mean(axis=2)) / 65, 0, 1) * np.clip(edge / 15, 0, 1))[:, :, None]
    images["storch-detail"] = Image.fromarray(
        np.uint8(art * paint + np.array(COLOURS["storch"]) * (1 - paint))
    )
    rng = np.random.default_rng(1489)
    for name, color in [("sash", (197, 185, 158)), ("dark-sash", (81, 60, 44))]:
        im = Image.new("RGB", (96, 156), color)
        d = ImageDraw.Draw(im)
        for j in range(3):
            for i in range(2):
                v = int(rng.integers(-9, 9)) + 8 * (2 - j)
                d.rectangle((i * 48 + 3, j * 52 + 3, i * 48 + 45, j * 52 + 50), fill=(59 + v, 72 + v, 80 + v))
        images[name] = im
    return Atlas(1024, images, COLOURS)


def read_parcels():
    out = {}
    for stem in ("56_64", "55_64", "56_63", "55_63"):
        for b in json.loads((ROOT / f"public/data/praha_now/tiles/{stem}.json").read_text())["buildings"]:
            if b["id"] in PARCELS:
                out[b["id"]] = b
    missing = set(PARCELS) - set(out)
    if missing:
        raise ValueError(f"parcel(s) absent from current map: {sorted(missing)}")
    return out


SURVEY = {
    "_80997": "ochre",
    "_81515": "blue",
    "_81371": "rose",
    "_81191": "cream",
    "_81322": "cream",
    "_81504": "stone",
    "_81118": "sage",
    "_81166": "minute",
    "_81163": "ochre",
    "_81617": "stone",
    "_80938": "lazar",
    "_80892": "table",
    "_80866": "lamb",
    "_80848": "storch",
    "_81678": "ochre",
    "_81660": "cream",
    "_81702": "sage",
}


def decorate(p, material, kind, face_index):
    """Cut windows only into real outward CityGML wall planes."""
    lo, z0, hi, top = p.shape.bounds
    width, height = hi - lo, top - z0
    centre = (lo + hi) / 2
    point = p.lift([[centre, (z0 + top) / 2]])[0, :2]
    faces_square = np.dot(p.normal[:2], SQUARE - point) > 0
    if width < 1.6 or height < 2.1 or abs(p.normal[2]) > 0.20:
        p.finish(material)
        return
    bays = max(1, min(11, round(width / (3.05 if faces_square else 3.65))))
    floors = max(1, min(5, round(height / 4.15)))
    step = width / bays
    storey = height / floors
    centres = [lo + (i + 0.5) * step for i in range(bays)]
    # On Štorch House leave the space between flanking axes for the mounted
    # Wenceslas. At the Minute the figures run between the real openings.
    horseman = kind == "storch" and face_index == 55
    painted = horseman or (kind == "minute" and faces_square and width > 4 and height > 7)
    art_centre = lo + 0.36 * width if horseman else centre
    for level in range(floors):
        z = z0 + level * storey + (0.15 if level == 0 and faces_square else 0.67)
        for cx in centres:
            if horseman and level and abs(cx - art_centre) < width * 0.30:
                continue
            doorway = faces_square and level == 0
            w = min(step * (0.77 if doorway else 0.57), 3.12 if doorway else 1.70)
            h = min(storey - (0.32 if doorway else 0.95), 3.30 if doorway else 2.45)
            if h < 0.6:
                continue
            cut = p.opening(
                cx,
                z,
                w,
                h,
                style="round" if doorway else "square",
                infill="dark-sash" if doorway or kind == "minute" else "sash",
                trim="trim",
                frame=0.17 if doorway else 0.12,
                depth=0.46 if doorway else 0.24,
            )
            if cut and not doorway and faces_square:
                p.ledge(cx, z - 0.09, w + 0.18, 0.115, 0.20, "trim")
                if kind in ("rose", "storch", "sage", "blue", "table"):
                    p.ledge(cx, z + h + 0.035, w + 0.27, 0.13, 0.23, "trim")
    if faces_square and height > 6:
        for zz in [z0 + storey - 0.14, top - 0.24]:
            p.ledge(centre, zz, width, 0.14, 0.21, "trim")
            p.ledge(centre, zz + 0.14, width + 0.08, 0.09, 0.28, "trim")
    p.finish(material)
    if not painted:
        return
    visible = p.shape.difference(union_all(p.cuts))
    if kind == "storch":
        w = min(3.9, width * 0.59)
        bottom = z0 + storey + 0.50
        h = min(w * 2.45, top - bottom - 0.25)
        if h > 0:
            art = box(art_centre - w / 2, bottom, art_centre + w / 2, bottom + h)
            p.fill(visible.intersection(art), "storch-detail", 0.015, (art.bounds[0], bottom, w, h))
    elif kind == "minute":
        for level in range(1, floors):
            z = z0 + storey * level
            for part in range(max(1, round(width / 7.3))):
                w = width / max(1, round(width / 7.3))
                x = lo + w * part
                art = box(x, z - 0.38, x + w, z + 0.47)
                p.fill(visible.intersection(art), "minute-detail", 0.018, (x, z - 0.38, w, 0.85))
            for cx in centres[:-1]:
                x = cx + step / 2
                w = min(1.0, step * 0.29)
                h = min(2.40, storey - 0.87)
                art = box(x - w / 2, z + 0.57, x + w / 2, z + 0.57 + h)
                p.fill(visible.intersection(art), "minute-figure", 0.017, (x - w / 2, z + 0.57, w, h))


def build():
    parcels = read_parcels()
    crs = square_crs()
    tr, geo = krovak_to_local(crs), Transformer.from_crs(crs, 4326, always_xy=True)
    m, shapes = Building(atlas()), []

    def local3(q):
        xy = np.column_stack(tr.transform(*q[:, :2].T)) - ORIGIN
        return np.column_stack((xy, q[:, 2] - ELEVATION))

    for bid, faces in survey_buildings(SURVEY).items():
        material = SURVEY[bid]
        for face_index, (kind, ring, holes) in enumerate(faces):
            q, hs = local3(ring), [local3(h) for h in holes]
            footprint = Polygon(q[:, :2], [h[:, :2] for h in hs]).buffer(0)
            if footprint.area > 0.01:
                shapes.append(footprint)
            if kind == 2 or np.linalg.norm(np.cross(q, np.roll(q, -1, axis=0)).sum(0)) < 0.001:
                continue
            p = Plane(m, q, hs)
            if p.shape.is_empty:
                continue
            if kind == 1:
                p.finish("slate" if material in ("stone", "blue") else "tile")
            else:
                decorate(p, material, material, face_index)

    # Keep both OSM address rings and the actual CityGML footprint, including
    # yards and roof projections that otherwise leave survey fragments visible.
    outlines = [
        Polygon(np.asarray(b["rings"][0]) - ORIGIN, [np.asarray(r) - ORIGIN for r in b["rings"][1:]])
        for b in parcels.values()
    ]
    union = union_all([*shapes, *outlines]).buffer(0.18, join_style="mitre").simplify(0.06)
    out = ROOT / "public/old-town-square/south-perimeter.glb"
    out.parent.mkdir(parents=True, exist_ok=True)
    m.save(
        out,
        "Old Town Square south perimeter",
        "IPR Praha CityGML CC BY 4.0. Storch detail: Wolfgang Sauber, CC BY-SA 3.0; Minute detail: Øyvind Holmstad, CC BY-SA 3.0. Custom exterior: Streets of Prague.",
        extent=180,
    )
    components = [union] if union.geom_type == "Polygon" else list(union.geoms)
    placement = [
        {
            "name": "south-perimeter",
            "origin": np.round(geo.transform(*ORIGIN), 9).tolist(),
            "axis": np.round(geo.transform(*(ORIGIN + (100, 0))), 9).tolist(),
            "elevation": ELEVATION,
            "polygons": [
                [[[round(x, 2), round(y, 2)] for x, y in r.coords[:-1]] for r in (p.exterior, *p.interiors)]
                for p in components
            ],
        }
    ]
    (HERE / "placement.json").write_text(json.dumps(placement, separators=(",", ":")) + "\n")
    (HERE / "coverage.txt").write_text(
        "\n".join(f"{ident}\t{title}" for ident, (_, title) in sorted(PARCELS.items())) + "\n"
    )

    print(f"{len(PARCELS)} address parcels; placement written to {HERE}")


if __name__ == "__main__":
    build()
