"""Rebuild the four surveyed Mikulášská houses facing the garden behind the Orloj."""

import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from pyproj import Transformer
from shapely import union_all
from shapely.geometry import Polygon

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
for folder in ("pipeline", "assets/old-town-square", "assets/prague-castle"):
    sys.path.insert(0, str(ROOT / folder))
from craft import COLORS, Atlas, Building, square_crs, survey_buildings
from ipr_buildings import krovak_to_local
from masonry import Plane, arch, polygons
from materials import SCALE

# House number, survey ID, number of bays on the park side, coloured render and timber frame.
HOUSES = {
    "_79775": (2, 5, "butter", "cream"),
    "_79951": (4, 3, "ochre", "cream"),
    "_80060": (6, 4, "salmon", "oak"),
    "_80182": (8, 4, "mushroom", "oak"),
}
CENTRE = np.array([-3282.0, 3095.0])
BASE = 191.0
NAME = "west-mikulasska"


def atlas():
    rng = np.random.default_rng(1902)
    images = {}
    palette = dict(COLORS, oak=(72, 61, 51), foliage=(72, 94, 58))
    for key, color in [
        ("butter", (230, 211, 154)),
        ("ochre", (198, 178, 132)),
        ("salmon", (196, 159, 142)),
        ("mushroom", (192, 187, 155)),
    ]:
        images[key] = Image.fromarray(np.uint8(np.clip(color + rng.normal(0, 3.8, (128, 128, 1)), 0, 255)))
        SCALE[key] = (3.8, 3.8)
    for key, ink in [("pale-sash", (203, 199, 176)), ("brown-sash", (75, 65, 58))]:
        im = Image.new("RGB", (96, 156), ink)
        d = ImageDraw.Draw(im)
        for i in range(2):
            for j in range(3):
                c = int(rng.integers(-9, 9)) + (2 - j) * 6
                d.rectangle(
                    (3 + i * 47, 3 + j * 52, 46 + i * 47, 50 + j * 52), fill=(79 + c, 95 + c, 106 + c)
                )
        images[key] = im
    tile = np.indices((192, 192))
    y, x = tile
    u = (x + (y // 16 % 2) * 6) % 12
    light = 8 * np.cos(u * math.tau / 12) - (y % 16 < 1) * 27 + rng.normal(0, 3, x.shape)
    images["roof-clay"] = Image.fromarray(np.uint8(np.clip([157, 82, 60] + light[:, :, None], 0, 255)))
    SCALE["roof-clay"] = (2.65, 2.50)
    for key, caption, base in [
        ("lippert", "CAFÉ   LIPPERT   RESTAURANT", (224, 200, 137)),
        ("pizzeria", "P I Z Z E R I A", (186, 166, 148)),
    ]:
        im = Image.new("RGB", (256, 32), base)
        ImageDraw.Draw(im).text((128, 16), caption, font_size=15, anchor="mm", fill=(65, 54, 46))
        images[key] = im
    return Atlas(1024, images, palette)


def facade(p, building):
    no, bays, render, frame = HOUSES[building]
    lo, z0, hi, top = p.shape.bounds
    width, height = hi - lo, top - z0
    if width < 1.6 or height < 2.8:
        p.finish(render)
        return
    main = p.normal[0] > 0.84 and height > 8
    side = p.normal[1] > 0.62 or p.normal[1] < -0.62
    count = bays if main and width > 6 else max(1, round(width / 3.05))
    step = width / count
    # Pavement is close to the 192 m datum. Gable and dormer windows begin
    # at their surveyed sill heights when a wall doesn't extend to the ground.
    start = max(1.0, z0 + 0.12)
    floors = 3 if main and height > 9 else min(3, int(height / 3.3))
    if z0 > 7:
        floors = 1 if height > 1.8 else 0
    h = (top - start - 0.35) / max(floors + 1, 1)
    centres = lo + (np.arange(count) + 0.5) * step
    glass = "pale-sash" if frame == "cream" else "brown-sash"
    for j, cx in enumerate(centres):
        if z0 < 3:
            is_door = main and (no in (4, 6) or j in (0, count - 1))
            p.opening(
                cx,
                start,
                min(step * 0.75, 2.2),
                min(h * 0.89, 3.35),
                style="round" if is_door and no in (4, 8) else "square",
                infill="brown-sash" if is_door else glass,
                trim="sandstone",
                frame=0.13,
                depth=0.34,
            )
        for level in range(floors):
            z = start + (level + 1) * h + 0.27
            w = min(1.48, step * 0.56)
            oh = min(h * 0.68, 2.35)
            if not p.opening(cx, z, w, oh, infill=glass, trim="cream", frame=0.105, depth=0.21):
                continue
            p.ledge(cx, z - 0.09, w + 0.17, 0.115, 0.16)
            if main and no in (6, 8) and level in (0, 1):
                p.ledge(cx, z + oh + 0.08, w + 0.25, 0.13, 0.22)
            if main and no == 2 and level < 2:
                p.ledge(cx, z - 0.20, w * 0.8, 0.15, 0.25, "foliage")
    if main or (side and height > 9):
        mid = (lo + hi) / 2
        for z in (start + h, top - 0.38):
            p.ledge(mid, z, width, 0.12, 0.17)
            p.ledge(mid, z + 0.12, width + 0.1, 0.12, 0.23)
        if main and no in (2, 6):
            name = "lippert" if no == 2 else "pizzeria"
            length = min(width * 0.87, 8.0)
            z = start + h - 0.52
            p.fill(
                Polygon(arch(mid, z, length, 0.43, "square")),
                name,
                0.028,
                (mid - length / 2, z, length, 0.43),
            )
        if main and no in (4, 8):
            # Scored render joints at the ground storey.
            for z in np.arange(start + 0.42, start + h - 0.18, 0.48):
                p.bands.append((z, z + 0.024, "sandstone"))
    p.finish(render)


def build():
    crs = square_crs()
    tr = krovak_to_local(crs)
    geo = Transformer.from_crs(crs, 4326, always_xy=True)
    mesh = Building(atlas())
    shapes = []

    def local(q):
        return np.column_stack((np.column_stack(tr.transform(*q[:, :2].T)) - CENTRE, q[:, 2] - BASE))

    for bid, faces in survey_buildings(HOUSES).items():
        for kind, ring, holes in faces:
            q = local(ring)
            holes = [local(h) for h in holes]
            footprint = Polygon(q[:, :2], [h[:, :2] for h in holes]).buffer(0)
            if footprint.area > 0.01:
                shapes.append(footprint)
            if kind == 2 or np.linalg.norm(np.cross(q, np.roll(q, -1, axis=0)).sum(0)) < 0.001:
                continue
            p = Plane(mesh, q, holes)
            if p.shape.is_empty:
                continue
            if kind == 1:
                p.finish("roof-clay")
            else:
                facade(p, bid)

    out = ROOT / "public/old-town-square"
    out.mkdir(exist_ok=True)
    mesh.save(
        out / f"{NAME}.glb",
        "Mikulášská houses",
        "CityGML survey: IPR Praha, CC BY 4.0. Building details: Streets of Prague.",
    )
    union = union_all(shapes).buffer(0.40, join_style="mitre").simplify(0.08)
    record = {
        "name": NAME,
        "origin": geo.transform(*CENTRE),
        "axis": geo.transform(*(CENTRE + [100, 0])),
        "elevation": BASE,
        "polygons": [
            [
                np.round(r.coords[:-1], 2).tolist()
                for r in (poly.exterior, *poly.interiors)
                if Polygon(r).area > 0.35
            ]
            for poly in polygons(union)
        ],
    }
    (HERE / "placement.json").write_text(json.dumps([record], separators=(",", ":")) + "\n")


if __name__ == "__main__":
    build()
