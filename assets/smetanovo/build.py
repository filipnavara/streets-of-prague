"""Rebuild the square's two road arches and the shop passage along Smetanovo nábřeží."""

import json
import math
import sys
from pathlib import Path

import numpy as np
from pyproj import Transformer
from shapely import union_all
from shapely.geometry import Polygon

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for directory in ("pipeline", "assets/old-town-square", "assets/prague-castle"):
    sys.path.insert(0, str(ROOT / directory))
from craft import Atlas, Building
from ipr_buildings import buildings, CACHE, krovak_to_local
from landmark_colours import pack_glb, parse_glb
from masonry import Plane, polygons
from materials import SCALE
import passages
import fronts

# Street-aligned frame, retaining the survey's actual nonparallel party walls.
ORIGIN = np.array([-3680, 2910])
ANGLE = math.radians(-18.4)
ROT = np.array([[math.cos(ANGLE), -math.sin(ANGLE)], [math.sin(ANGLE), math.cos(ANGLE)]])
HOSTS = {81593, 81673, 81721, 81984, 82202}
COLOURS = {
    "cream": (226, 217, 192),
    "sandstone": (166, 154, 132),
    "ashlar": (207, 200, 183),
    "lemon": (211, 196, 135),
    "sage": (194, 199, 164),
    "plaster": (213, 204, 182),
    "buff": (200, 185, 158),
    "slate": (109, 115, 117),
    "terracotta": (157, 93, 69),
    "flashing": (117, 125, 124),
    "recess": (74, 76, 73),
}
FACADES = {81593: "plaster", 81673: "cream", 81721: "ashlar", 81984: "buff", 82202: "plaster"}


def records(crs):
    tr = krovak_to_local(crs)

    def local(r):
        xy = np.column_stack(tr.transform(*r[:, :2].T))
        return np.column_stack(((xy - ORIGIN) @ ROT, r[:, 2] - 191.0))

    found = {}
    for bid, fs in buildings(CACHE / "BD3_Prah_7-1.gml"):
        ident = int(bid.removeprefix("_"))
        if ident not in HOSTS:
            continue
        # The adjoining Colloredo-Mansfeld palace shares one survey record
        # with the northbound arch. Only its Karlova wing carries this portal.
        found[ident] = [
            (i, k, local(r), [local(h) for h in hs])
            for i, (k, r, hs) in enumerate(fs)
            if ident != 81673 or 38 <= i <= 66
        ]
        if len(found) == len(HOSTS):
            break
    if found.keys() != HOSTS:
        raise ValueError(f"Missing survey buildings {HOSTS - found.keys()}")
    return found


def textures():
    from PIL import Image, ImageDraw

    images = {**passages.surfaces(), **fronts.images()}
    rng = np.random.default_rng(81593)
    for k, color in [("red-roof", (160, 91, 67)), ("gray-roof", (117, 120, 119))]:
        a = np.zeros((128, 128, 3)) + color + rng.normal(0, 3, (128, 128, 1))
        for y in range(128):
            a[y] += 5 * math.cos(y * math.pi / 8)
            a[y, (np.arange(128) + (y // 16 % 2) * 8) % 16 == 0] -= 13
            if y % 16 == 0:
                a[y] -= 18
        images[k] = Image.fromarray(np.uint8(a.clip(0, 255)))
        SCALE[k] = (2.3, 1.52)
    for k, c in [
        ("cream-wall", (222, 214, 195)),
        ("green-wall", (198, 202, 166)),
        ("gray-wall", (202, 197, 182)),
        ("ochre-wall", (205, 194, 163)),
    ]:
        a = np.zeros((96, 160, 3)) + c + rng.normal(0, 2, (96, 160, 1))
        for j in range(0, 96, 24):
            a[j : j + 1] -= 22
            a[j + 1 : j + 2] += 5
            a[j : j + 24, ((j // 24) % 2) * 40 :: 80] -= 17
        images[k] = Image.fromarray(np.uint8(a.clip(0, 255)))
        SCALE[k] = (2.45, 1.37)
    for i in range(4):
        y, x = np.mgrid[:120, :88]
        cloth = (197, 192, 171) + (9 * np.cos(x * 0.47) + 3 * np.sin(y * 0.19))[:, :, None]
        pane = (84, 104, 111) + (11 * (1 - y / 120) + 5 * np.sin(x * 0.068))[:, :, None]
        a = np.where((x < 12 + i * 11)[:, :, None], cloth, pane)
        if i == 3:
            fold = (143, 52, 48) + (11 * np.cos(x * 0.43) - 6 * np.sin(y * 0.19))[:, :, None]
            a = np.where(((y > 58 + x * 0.07) & (x > 3) & (x < 84))[:, :, None], fold, a)
        im = Image.fromarray(np.uint8(a))
        d = ImageDraw.Draw(im)
        for u in (1, 43, 86):
            d.line((u, 0, u, 120), fill=(191, 187, 172), width=3)
        for v in (1, 36, 117):
            d.line((0, v, 87, v), fill=(200, 195, 179), width=3)
        images[f"sash-{i}"] = im
    return Atlas(1024, images, {**COLOURS, **passages.COLORS})


def add_windows(f, ident, idx):
    a, b, c, d = f.shape.bounds
    w = c - a
    if w < 2.1 or d - b < 3.0:
        return
    front = ident in (81593, 81673) and idx in (10, 54)
    shophouses = ident in (81721, 81984, 82202)
    street = shophouses and f.normal[0] > 0.82
    river = shophouses and f.normal[0] < -0.82
    if front or street or river or w > 5:
        if front:
            count = 4 if ident == 81593 else 9
        elif street:
            count = {81721: 5, 81984: 5, 82202: 8}[ident]
        else:
            count = max(1, round(w / 3.35))
        step = w / count
        floors = (
            [(7.05, 2.4), (11.3, 2.65), (15.68, 2.48)]
            if ident == 81593
            else [(6.33, 2.1), (10.18, 2.52), (14.32, 2.35)]
        )
        if front and ident == 81673:
            floors = [(6.6, 2.05), (10.4, 2.52), (14.7, 2.45)]
        for row, (z, h) in enumerate(floors):
            if z + h > d - 0.32:
                continue
            for i in range(count):
                x = a + (i + 0.5) * step
                ww = min(1.48, step * 0.57)
                panel = (
                    3 if ident == 81593 and front and (i, row) in ((0, 1), (1, 1), (2, 2)) else (i + row) % 3
                )
                if f.opening(x, z, ww, h, infill=f"sash-{panel}", trim="cream", frame=0.10, depth=0.24):
                    f.ledge(x, z - 0.12, ww + 0.26, 0.12, 0.19, "sandstone")
                    for sign in (-1, 1):
                        f.ledge(x + sign * (ww / 2 + 0.055), z, 0.105, h + 0.04, 0.07, "cream")
                    if row == 1 and ident in (81673, 81984, 82202):
                        f.relief(
                            [(x - ww * 0.67, z + h + 0.22), (x + ww * 0.67, z + h + 0.22), (x, z + h + 0.65)],
                            0.22,
                            "cream",
                        )
                    if ident == 81593 and front and row == 0:
                        f.ledge(x, z - 0.34, ww + 0.38, 0.15, 0.13, "ashlar")
                    if row == 1 or (front and row == 0):
                        f.ledge(x, z + h + 0.11, ww + 0.32, 0.16, 0.22, "cream")
        if front:
            for z in [6.85, 10.4 if ident == 81593 else 9.9, d - 0.44]:
                f.ledge((a + c) / 2, z, w, 0.18, 0.23, "cream")
            for i in range(count):
                x = a + (i + 0.5) * step
                f.ledge(x, d - 0.62, 0.35, 0.20, 0.25, "cream")
            if ident == 81593:
                f.bands.extend([(0, 6.2, "ochre-wall"), (6.2, 10.5, "gray-wall")])
                for i in range(5):
                    x = a + 0.24 if i == 0 else c - 0.24 if i == 4 else a + i * step
                    f.ledge(x, 10.55, 0.33, 7.85, 0.095, "cream")
        else:
            for z in [6.32 if ident in (81593, 81673) else 5.1, d - 0.45]:
                if z > b + 0.15 and w > 6:
                    f.ledge((a + c) / 2, z, w, 0.17, 0.19, "cream")
        # Some quayside street bays have blind shop panels, separated from
        # the interior passage by the outer wall.
        if (not front or ident == 81673) and b < 2 and w > 5:
            for i in range(count):
                x = a + (i + 0.5) * step
                ww = min(2.6, 0.70 * step)
                f.opening(
                    x,
                    -0.25 if river else 0.35,
                    ww,
                    3.7,
                    style="round" if street and ident == 81984 else "square",
                    infill="street-glass-1" if street or river else "sash-1",
                    trim="stone",
                    frame=0.13,
                    depth=0.30,
                )


def decorate(mesh, fs):
    for ident, faces in fs.items():
        for idx, k, r, holes in faces:
            if k == 2:
                continue
            s = r - r[0]
            if np.linalg.norm(np.cross(s, np.roll(s, -1, axis=0)).sum(0)) < 0.0001:
                continue
            f = Plane(mesh, r, holes)
            if f.shape.is_empty:
                continue
            if k == 1 or abs(f.normal[2]) > 0.25:
                f.textured(f.shape, "red-roof" if ident in (81984, 81721) else "gray-roof")
                continue
            for kind in ("west", "east", "foot"):
                passages.aperture(f, kind)
            add_windows(f, ident, idx)
            surface = FACADES[ident]
            if ident == 81593 and idx == 10:
                surface = "green-wall"
            elif ident == 81673 and idx == 54:
                surface = "cream-wall"
            elif f.normal[0] > 0.82 and ident in (81721, 81984, 82202):
                surface = "gray-wall" if ident == 81721 else "ochre-wall"
            f.finish(surface)
    # Four dark dormers punctuate the eaves above the pale green square front.
    for x in (-6.62, -3.35, -0.1, 3.1):
        y = 26.0 + 0.05 * x
        mesh.box(x - 0.65, y - 0.90, x + 0.65, y + 0.32, 19.1, 20.06, "recess")
        mesh.box(x - 0.81, y - 1.10, x + 0.81, y + 0.47, 20.05, 20.23, "slate")


def rings(shape):
    return [
        [np.round(r.coords[:-1], 3).tolist() for r in (poly.exterior, *poly.interiors)]
        for poly in polygons(shape)
    ]


if __name__ == "__main__":
    idx = json.loads((ROOT / "public/data/praha_now/index.json").read_text(encoding="utf-8"))
    w, s, e, n = idx["bbox_wgs84"]
    crs = f"+proj=tmerc +lat_0={(s + n) / 2} +lon_0={(w + e) / 2} +ellps=WGS84 +units=m"
    fs = records(crs)
    mesh = Building(textures())
    decorate(mesh, fs)
    passages.build(mesh)
    fronts.build(mesh)
    path = ROOT / "public/smetanovo.glb"
    mesh.save(
        path,
        "Smetanovo_passages",
        "City survey © IPR Praha, CC BY 4.0. Custom architecture: Streets of Prague.",
        extent=64,
    )
    doc, blob = parse_glb(path.read_bytes())
    pavement, walls = passages.floor_plan()
    doc["nodes"][0]["extras"] = {
        "walkingFloor": {"pavement": rings(pavement.difference(walls)), "walls": rings(walls)}
    }
    path.write_bytes(pack_glb(doc, blob))
    mask = union_all(
        [
            Polygon(r[:, :2], [h[:, :2] for h in hs]).buffer(0)
            for faces in fs.values()
            for _, k, r, hs in faces
            if k in (1, 2)
        ]
    )
    geo = Transformer.from_crs(crs, 4326, always_xy=True)
    # Follow the west edge of the interior pavement for a smooth walking surface
    # baked at the same grade on both maps.
    grade = passages.GRADE
    site = dict(
        name="smetanovo",
        origin=geo.transform(*ORIGIN),
        axis=geo.transform(*(ORIGIN + 100 * ROT[:, 0])),
        elevation=191.0,
        polygons=rings(mask.buffer(0.34, join_style="mitre").simplify(0.08)),
        walkway={
            "edge": [[-6.72, grade[0][0]], [-6.72, grade[-1][0]]],
            "grade": [[v - grade[0][0], 191 + z] for v, z in grade],
        },
    )
    (HERE / "placement.json").write_text(json.dumps(site, separators=(",", ":")) + "\n", encoding="utf-8")
