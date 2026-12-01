"""Obecní dům, in metres east/north of (-2708, 3070), 194.6 m above sea level.

IPR CityGML building 80330 includes the gate, its raised gallery and the complete
complex around Smetana Hall. Preserve its roof slopes, courtyards and party walls.
Each street bay, decorated portal, projecting balcony and the vaulted gallery
are separate architectural geometry.
"""

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from shapely import union_all
from shapely.geometry import LineString, Point, Polygon, box

from craft import lathe, rod
from ipr_buildings import CACHE, buildings, krovak_to_local
from masonry import Plane, arch, plane_at
from materials import SCALE
from osm_area import AREAS
from statuary import figure

COLORS = {
    "mh-plaster": (220, 202, 169),
    "mh-buff": (197, 177, 147),
    "mh-carving": (226, 209, 179),
    "mh-plinth": (155, 143, 125),
    "mh-patina": (112, 145, 130),
    "mh-rib": (145, 163, 138),
    "mh-slate": (128, 132, 130),
    "mh-deck": (107, 111, 103),
    "mh-gilt": (197, 162, 85),
    "mh-iron": (75, 96, 89),
    "mh-bronze": (83, 91, 77),
    "mh-lamp": (191, 197, 167),
    "mh-bridge": (162, 143, 119),
    "mh-bridge-shade": (118, 111, 99),
    "sandstone": (158, 146, 127),
}
CENTER = np.array([35.46, 38.91])
RIGHT = np.array([5.70, 11.36]) / math.hypot(5.70, 11.36)
OUT = np.array([RIGHT[1], -RIGHT[0]])
BRIDGE = np.array([(1.20, 6.97), (7.40, 5.08), (10.12, 12.72), (4.05, 14.59)])
COLUMNS = (-5.18, 5.18)
GROUND = -0.32


def point(x, depth, z):
    return np.array([*(CENTER + x * RIGHT + depth * OUT), z])


def images():
    tex = {}
    for key, base, curtain in [
        ("mh-salon", (122, 128, 119), True),
        ("mh-cafe", (81, 87, 80), False),
        ("mh-service", (104, 119, 122), False),
        ("mh-dome-pane", (92, 102, 102), False),
    ]:
        y, x = np.mgrid[:144, :96]
        if curtain:
            shade = 27 * np.cos(0.57 * x + 0.006 * y) + 8 * np.sin(x * 0.14) - 0.13 * y
        else:
            shade = 12 * np.cos(x / 27 + y / 65) + np.where(y > 44 + 11 * np.sin(x / 17), -9, 6)
        im = Image.fromarray(np.uint8(np.clip(base + shade[:, :, None], 0, 255)))
        d = ImageDraw.Draw(im)
        timber = (86, 69, 55) if key != "mh-dome-pane" else (60, 68, 70)
        for u in (0, 32, 63, 94) if key == "mh-cafe" else (1, 47, 94):
            d.rectangle((u, 0, u + 2, 144), fill=timber)
        for v in (36, 66, 100) if key == "mh-dome-pane" else (40, 90) if key == "mh-cafe" else (87,):
            d.rectangle((0, v, 96, v + 3), fill=timber)
        tex[key] = im
    im = Image.new("RGB", (96, 72), (159, 183, 163))
    d = ImageDraw.Draw(im)
    for j in range(-1, 5):
        for i in range(-1, 9):
            x, y = i * 14 + (j % 2) * 7, j * 20
            d.line(
                [(x - 7, y), (x - 7, y + 6), (x, y + 12), (x + 7, y + 6), (x + 7, y)],
                fill=(109, 143, 128),
                width=2,
            )
    tex["mh-scales"] = im
    for key, base in (
        ("mh-copper-roof", (116, 144, 131)),
        ("mh-slate-roof", (136, 140, 139)),
        ("mh-clay-roof", (154, 114, 97)),
    ):
        y, x = np.mgrid[:96, :96]
        grain = np.random.default_rng(128).normal(0, 2.1, (96, 96))
        if key == "mh-clay-roof":
            grain += 5.2 * np.sin(x * math.tau / 12) - 13 * (y % 14 < 1)
        else:
            grain += np.where(x % 24 == 0, -16, np.where(x % 24 == 1, 9, 0))
            grain -= 9 * ((y + (x // 24 % 2) * 48) % 96 < 1)
        tex[key] = Image.fromarray(np.uint8(np.clip(base + grain[:, :, None], 0, 255)))
        SCALE[key] = (3.4, 4.6)
    # Exporter isolates these panes as two-sided transmitting glass.
    tex["canopy-glass"] = Image.new("RGB", (20, 20), (165, 192, 176))
    with Image.open(Path(__file__).with_name("entrance-mosaic.webp")) as im:
        tex["mh-mosaic"] = im.convert("RGB")
    return tex


def rail(mesh, a, b, r=0.045, mat="mh-iron"):
    rod(mesh, a, b, r, mat, 6)


def winding(mesh, pts, mat):
    # The undersides of thin ornaments are visible from the pavement.
    mesh.face(pts, mat)
    mesh.face(pts[::-1], mat)


def tier(face, mid, width, base, depth=0.35):
    for dz, h, reach, mat in (
        (0.0, 0.12, depth * 0.50, "mh-buff"),
        (0.14, 0.18, depth * 0.78, "mh-carving"),
        (0.32, 0.24, depth, "mh-carving"),
    ):
        face.ledge(mid, base + dz, width, h, reach, mat)


def wreath(face, cx, z, radius):
    # Laurel leaves flank the carved mask above the round head of each bay.
    for sign in (-1, 1):
        for i in range(5):
            t = (i + 0.22) * math.pi / 9
            x = cx + sign * radius * math.cos(t)
            y = z + radius * math.sin(t)
            leaf = [
                (x, y - 0.09),
                (x + sign * 0.17, y + 0.09),
                (x + sign * 0.12, y + 0.28),
                (x - sign * 0.04, y + 0.1),
            ]
            face.relief(leaf, 0.22, "mh-carving")
    face.relief(
        [
            (cx - 0.19, z + 0.19),
            (cx - 0.15, z - 0.11),
            (cx, z - 0.33),
            (cx + 0.15, z - 0.11),
            (cx + 0.19, z + 0.19),
        ],
        0.26,
        "mh-buff",
    )


def street_bays(face, count):
    a, b, c, d = face.shape.bounds
    width, mid = c - a, (a + c) / 2
    step = width / count
    # The glazed café occupies the full height below the balcony. Above it,
    # full-height salon windows carry a projecting keystone and wreath.
    for i in range(count):
        x = a + (i + 0.5) * step
        face.opening(x, 0.32, step * 0.77, 6.60, trim="mh-buff", infill="mh-cafe", frame=0.21, depth=0.49)
        face.opening(
            x,
            8.48,
            step * 0.81,
            7.33,
            style="round",
            trim="mh-carving",
            infill="mh-salon",
            frame=0.23,
            depth=0.48,
        )
        ring = Point(x, 16.14).buffer(0.44, quad_segs=8).difference(Point(x, 16.14).buffer(0.27, quad_segs=8))
        face.fill(ring, "mh-carving", 0.26)
        wreath(face, x, 16.03, 0.47)
        for sign in (-1, 1):
            face.ledge(x + sign * (step * 0.44), 8.09, 0.24, 7.47, 0.18, "mh-carving")
    for z in np.arange(0.9, 7.2, 0.77):
        face.bands.append((z, z + 0.045, "mh-plinth"))
    face.bands.append((b, 7.45, "mh-buff"))
    tier(face, mid, width, 7.48, 0.62)
    tier(face, mid, width, 17.30, 0.63)
    # Continuous handrail and posts along the salon windows.
    for z in (8.14, 8.82):
        rail(face.mesh, *face.lift([(a, z), (c, z)], 0.57), 0.065)
    for x in np.linspace(a + 0.22, c - 0.22, round(width / 0.55)):
        rail(face.mesh, *face.lift([(x, 8.05), (x, 8.83)], 0.57), 0.034)

    # The rounded green eaves are a row of copper scales between stone ribs.
    def eave_at(x):
        line = LineString(
            [(np.clip(x, a + 0.001, c - 0.001), b - 0.1), (np.clip(x, a + 0.001, c - 0.001), d + 0.1)]
        )
        return face.shape.intersection(line).bounds[3]

    for i in range(count):
        left, right = a + i * step, a + (i + 1) * step
        h0, h1 = eave_at(left), eave_at(right)
        sections = [(0.20, -1.62), (0.46, -1.22), (0.40, -0.56), (0.12, 0.10)]
        for (off, dz), (next_off, dh) in zip(sections, sections[1:]):
            pts = [
                *face.lift([(left, h0 + dz), (right, h1 + dz)], off),
                *face.lift([(right, h1 + dh), (left, h0 + dh)], next_off),
            ]
            face.mesh.face(pts, "mh-scales", [(0, 1), (1, 1), (1, 0), (0, 0)])
            rail(
                face.mesh,
                face.lift([(left, h0 + dz)], off + 0.03)[0],
                face.lift([(left, h0 + dh)], next_off + 0.03)[0],
                0.096,
                "mh-carving",
            )
        for drop, r in ((-1.67, 0.15), (0.10, 0.13)):
            rail(face.mesh, *face.lift([(left, h0 + drop), (right, h1 + drop)], 0.24), r, "mh-carving")
        for x in (left + step * 0.2, left + step * 0.5, left + step * 0.8):
            z = h0 + (h1 - h0) * (x - left) / step - 1.98
            face.relief(
                [
                    (x - 0.19, z + 0.13),
                    (x + 0.19, z + 0.13),
                    (x + 0.11, z - 0.18),
                    (x, z - 0.28),
                    (x - 0.11, z - 0.18),
                ],
                0.18,
                "mh-carving",
            )
    face.finish("mh-plaster")


def secondary(face):
    a, b, c, d = face.shape.bounds
    width, height = c - a, d - b
    if width > 2.65 and height > 3.7:
        n = max(1, round(width / 3.45))
        for i in range(n):
            x = a + (i + 0.5) * width / n
            for z in (1.0, 5.55, 9.85, 14.15, 18.42, 22.58, 26.8):
                if z < b + 0.15 or z + 2.35 > d - 0.32:
                    continue
                face.opening(
                    x,
                    z,
                    min(1.82, width / n * 0.68),
                    2.52,
                    trim="mh-buff",
                    infill="mh-service",
                    frame=0.105,
                    depth=0.22,
                )
        if height > 7 and width > 6:
            # Follow the wall outline at each level, including the sides of
            # light courts and the small roofs that interrupt their upper walls.
            for z in (4.38, 17.64, d - 0.40):
                strip = face.shape.intersection(box(a, z, c, z + 0.18))
                face.fill(strip, "mh-carving", 0.13)
    face.finish("mh-plaster")


def portal(mesh):
    # Replace the survey's flat triangular gable with the circular exedra.
    outline = [(-6.40, -0.65), (6.40, -0.65), (6.40, 19.65)]
    outline += [(6.40 * math.cos(t), 19.65 + 6.40 * math.sin(t)) for t in np.linspace(0, math.pi, 35)[1:]]
    face = Plane(mesh, np.array([point(x, 0, z) for x, z in outline]))
    offset = face.flat([point(0, 0, 0)])[0, 0]

    def p(x, z):
        return (offset + x, z)

    entry = box(offset - 4.9, -1.0, offset + 4.9, 7.88)
    face.cuts.append(entry)
    # Full depth under the canopy, including the entrance recess and jambs.
    for x in (-4.9, 4.9):
        winding(
            mesh,
            [point(x, -1.15, -0.52), point(x, 0, -0.52), point(x, 0, 7.88), point(x, -1.15, 7.88)],
            "mh-buff",
        )
    winding(
        mesh,
        [point(-4.9, -1.15, 7.88), point(-4.9, 0, 7.88), point(4.9, 0, 7.88), point(4.9, -1.15, 7.88)],
        "mh-buff",
    )
    back = plane_at(mesh, point(0, -1.15, 0)[:2], RIGHT, 9.8, -0.55, 7.88)
    for x in (1.75, 4.90, 8.05):
        back.opening(
            x, -0.40, 2.77, 5.55, style="round", trim="mh-buff", infill="mh-cafe", frame=0.16, depth=0.19
        )
    back.finish("mh-plinth")
    for x, z, w, h, style in [
        (-3.85, 8.46, 2.0, 6.44, "square"),
        (0, 8.46, 3.8, 7.44, "round"),
        (3.85, 8.46, 2.0, 6.44, "square"),
    ]:
        face.opening(
            offset + x, z, w, h, style=style, trim="mh-carving", infill="mh-salon", frame=0.20, depth=0.42
        )
    # The 11 by 7 m Špillar mosaic springs 1.5 m above its bottom edge.
    low = 18.12
    mosaic = [(5.5, low), (5.5, low + 1.5)]
    mosaic += [(5.5 * math.cos(t), low + 1.5 + 5.5 * math.sin(t)) for t in np.linspace(0, math.pi, 57)[1:]]
    mosaic += [(-5.5, low), (-3.025, low), (-3.025, low + 0.602), (3.08, low + 0.602), (3.08, low)]
    art = Polygon([p(x, z) for x, z in mosaic])
    face.cuts.append(art)
    pts = np.array(art.exterior.coords[:-1])
    face.strip(pts, pts, 0, -0.12, "mh-buff")
    face.fill(art, "mh-mosaic", -0.12, (offset - 5.5, low, 11, 7))
    for r, reach, material in (
        (5.70, 0.13, "mh-carving"),
        (5.90, 0.24, "mh-buff"),
        (6.11, 0.28, "mh-carving"),
    ):
        path = [
            point(r * math.cos(t), reach, low + 1.5 + r * math.sin(t)) for t in np.linspace(0, math.pi, 43)
        ]
        for a, bp in zip(path, path[1:]):
            rail(mesh, a, bp, 0.095, material)
    for x in (-5.85, 5.85):
        face.ledge(offset + x, 7.86, 0.55, 9.75, 0.20, "mh-carving")
        face.ledge(offset + x, 17.5, 1.04, 0.43, 0.35, "mh-carving")
        face.ledge(offset + x, 19.65, 0.98, 2.50, 0.29, "mh-carving")
        figure(mesh, point(x, -0.20, 22.04), 1.22, 1 + (x > 0), "mh-bronze")
        # A second figure reclines against each allegorical group.
        figure(mesh, point(x + math.copysign(0.52, x), -0.28, 21.14), 0.94, 1 + (x < 0), "mh-bronze")
    # Central cartouche below the mosaic and a stone finial at the crown.
    face.ledge(offset, 16.64, 5.42, 1.42, 0.20, "mh-buff")
    face.ledge(offset, 18.0, 5.76, 0.23, 0.30, "mh-carving")
    for x in (-5.35, -4.23, -3.11, -2.02, 2.02, 3.11, 4.23, 5.35):
        shape = [(x - 0.21, 16.2), (x + 0.21, 16.2), (x + 0.19, 15.87), (x, 15.67), (x - 0.19, 15.87)]
        face.relief([p(u, v) for u, v in shape], 0.19, "mh-gilt")
    for x in (-3.82, 0, 3.82):
        wreath(face, offset + x, 15.67, 0.42)
    face.bands.append((-1.0, 7.95, "mh-buff"))
    face.finish("mh-plaster")
    for x, z, r in [(0, 26.20, 0.63), (-0.45, 26.10, 0.19), (0.45, 26.10, 0.19)]:
        pos = point(x, -0.13, z)
        lathe(
            mesh,
            *pos[:2],
            [(z - 0.30, r * 0.76), (z, r), (z + 0.32, r * 0.80), (z + 0.68, r * 0.19)],
            "mh-carving",
            12,
        )


def balcony(mesh):
    # The upper deck is a segmental balcony carried on the two lamp columns.
    # Its iron outer girder and gilt railing follow the same curve.
    def arc(x):
        return 0.32 + 3.64 * math.sqrt(max(0, 1 - (x / 6.05) ** 2))

    stations = np.linspace(-6.05, 6.05, 37)
    for i, (a, b) in enumerate(zip(stations, stations[1:])):
        da, db = arc(a), arc(b)
        mesh.face([point(a, 0.0, 8.48), point(a, da, 8.48), point(b, db, 8.48), point(b, 0, 8.48)], "mh-deck")
        mesh.face([point(b, 0, 8.15), point(b, db, 8.15), point(a, da, 8.15), point(a, 0, 8.15)], "mh-buff")
        winding(
            mesh, [point(a, da, 8.14), point(b, db, 8.14), point(b, db, 8.48), point(a, da, 8.48)], "mh-iron"
        )
        for z, r, mat in [
            (7.58, 0.09, "mh-iron"),
            (8.15, 0.07, "mh-iron"),
            (8.50, 0.06, "mh-gilt"),
            (8.76, 0.045, "mh-iron"),
            (9.14, 0.045, "mh-iron"),
            (9.46, 0.06, "mh-gilt"),
        ]:
            rail(mesh, point(a, da, z), point(b, db, z), r, mat)
        rail(mesh, point(a, da, 7.58), point(b, db, 8.13), 0.07)
        if i % 2 == 0:
            rail(mesh, point(a, da, 8.13), point(b, db, 7.58), 0.068)
        rail(mesh, point(a, da, 8.48), point(a, da, 9.45), 0.036)
    for sign in (-1, 1):
        for z in (8.75, 9.46):
            rail(mesh, point(sign * 6.05, 0, z), point(sign * 6.05, arc(6.05), z))
    for sign in (-1, 1):
        x = sign * 5.18
        xy = point(x, 3.10, 0)[:2]
        lathe(
            mesh,
            *xy,
            [
                (-0.49, 0.72),
                (0.06, 0.70),
                (0.37, 0.64),
                (0.48, 0.56),
                (7.55, 0.48),
                (8.05, 0.56),
                (8.38, 0.58),
            ],
            "mh-plinth",
            24,
        )
        for z, r in ((0.15, 0.67), (7.63, 0.52), (8.25, 0.60)):
            lathe(mesh, *xy, [(z, r), (z + 0.12, r)], "mh-bronze", 20)
        figure(mesh, point(x, 3.10, 8.05), 1.38, 1 + (sign > 0), "mh-bronze")
        # A many-faceted bronze cage encloses the torchbearer's luminous globe.
        lathe(mesh, *xy, [(10.50, 0.31), (10.75, 0.42), (10.94, 0.31)], "mh-bronze", 12)
        lathe(
            mesh,
            *xy,
            [(10.89, 0.28), (11.09, 0.58), (11.52, 0.72), (11.92, 0.60), (12.14, 0.27)],
            "mh-lamp",
            10,
        )
        for angle in np.linspace(0, math.tau, 9)[:-1]:
            uv = np.array([math.cos(angle), math.sin(angle)])
            path = [
                (*(xy + r * uv), z)
                for r, z in ((0.31, 10.88), (0.63, 11.12), (0.72, 11.54), (0.63, 11.91), (0.26, 12.16))
            ]
            for p, q in zip(path, path[1:]):
                rail(mesh, p, q, 0.042, "mh-bronze")
        lathe(mesh, *xy, [(12.14, 0.26), (12.32, 0.12), (12.52, 0)], "mh-bronze", 10)


def canopy(mesh):
    # A separate, lower stained-glass fan projects beyond the balcony. Its
    # centre is open below the arc so the square remains visible from the doors.
    width = 4.68
    xs = np.linspace(-width, width, 25)

    def depth(x):
        return 3.30 + 1.22 * (1 - (x / width) ** 2)

    def foot(x):
        return 3.22 + 2.25 * math.sqrt(max(0, 1 - (x / 3.05) ** 2)) if abs(x) < 3.05 else 3.22

    for i, (x, y) in enumerate(zip(xs, xs[1:])):
        dx, dy = depth(x), depth(y)
        da, db = foot(x), foot(y)
        # Sloped roof and deep vertical grille below its leading edge.
        mesh.face(
            [point(x, 0.20, 7.58), point(x, dx, 7.06), point(y, dy, 7.06), point(y, 0.20, 7.58)],
            "canopy-glass",
            [(0, 1), (0, 0), (1, 0), (1, 1)],
        )
        mesh.face(
            [point(x, dx, da + 0.12), point(y, dy, db + 0.12), point(y, dy, 6.98), point(x, dx, 6.98)],
            "canopy-glass",
            [(0, 1), (1, 1), (1, 0), (0, 0)],
        )
        for z, z1, r, m in [
            (da, db, 0.10, "mh-iron"),
            (da + 0.10, db + 0.10, 0.034, "mh-gilt"),
            (5.55, 5.55, 0.095, "mh-iron"),
            (6.89, 6.89, 0.075, "mh-iron"),
            (7.06, 7.06, 0.07, "mh-gilt"),
        ]:
            rail(mesh, point(x, dx, z), point(y, dy, z1), r, m)
        rail(mesh, point(x, dx, da), point(x, dx, 6.99), 0.040)
        if i % 2 == 0:
            rail(mesh, point(x, 0.20, 7.60), point(x, dx, 7.08), 0.054)
        # Framed glass medallions set along the lower frieze.
        if i % 2 == 0:
            for j in range(8):
                t, u = j * math.pi / 4, (j + 1) * math.pi / 4
                rail(
                    mesh,
                    point(x + 0.12 * math.cos(t), dx + 0.04, 5.65 + 0.19 * math.sin(t)),
                    point(x + 0.12 * math.cos(u), dx + 0.04, 5.65 + 0.19 * math.sin(u)),
                    0.026,
                    "mh-gilt",
                )
    for x in (-width, width):
        for z in (3.22, 5.55, 6.98):
            rail(mesh, point(x, 0.65, z), point(x, depth(x), z), 0.065)
        rail(mesh, point(x, depth(x), 3.22), point(x, depth(x), 7.06), 0.090)


def dome(mesh):
    # Lobed glass panels and paired verdigris ribs follow the measured dome:
    # springing ring at 27.83, lantern at 34.55, finial at 39.1 m.
    cx, cy = 29.00, 43.10

    def pos(t, z, r):
        return np.array([cx + math.cos(t) * r, cy + math.sin(t) * r, z])

    levels = [(27.76, 5.13), (29.20, 5.12), (31.10, 4.75), (32.75, 3.98), (33.75, 3.23), (34.52, 1.98)]
    gap = math.pi / 10
    for i in range(10):
        center = i * math.tau / 10 + 0.08
        for (z, r), (h, s) in zip(levels, levels[1:]):
            for j in range(3):
                a = center - gap + j * gap * 2 / 3
                b = a + gap * 2 / 3
                mesh.face(
                    [pos(a, z, r), pos(b, z, r), pos(b, h, s), pos(a, h, s)],
                    "mh-dome-pane",
                    [(j / 3, 1), ((j + 1) / 3, 1), ((j + 1) / 3, 0), (j / 3, 0)],
                )
                rail(mesh, pos(a, h, s + 0.035), pos(b, h, s + 0.035), 0.036, "mh-iron")
            for off, thickness in ((-0.032, 0.085), (0, 0.18), (0.032, 0.085)):
                rail(
                    mesh,
                    pos(center - gap + off, z, r + 0.06),
                    pos(center - gap + off, h, s + 0.06),
                    thickness,
                    "mh-rib",
                )
        pt = pos(center - gap, 33.18, 3.94)
        lathe(mesh, *pt[:2], [(33.12, 0.13), (33.31, 0.25), (33.55, 0.12)], "mh-gilt", 8)
    for z, r, material in ((26.68, 5.16, "mh-patina"), (27.27, 5.22, "mh-iron"), (27.66, 5.33, "mh-rib")):
        lathe(mesh, cx, cy, [(z, r), (z + 0.18, r)], material, 36)
    lathe(mesh, cx, cy, [(34.46, 2.1), (34.72, 2.02), (34.98, 1.58), (35.21, 1.45)], "mh-patina", 20)
    for t in np.arange(8) * math.pi / 4:
        p = pos(t, 35.18, 1.18)
        lathe(mesh, *p[:2], [(35.18, 0.15), (36.08, 0.15), (36.24, 0.20)], "mh-patina", 8)
    lathe(
        mesh,
        cx,
        cy,
        [
            (36.14, 1.65),
            (36.48, 1.37),
            (36.71, 0.93),
            (37.14, 0.76),
            (37.51, 0.69),
            (37.78, 0.44),
            (38.16, 0.34),
            (38.50, 0.10),
            (39.1, 0),
        ],
        "mh-patina",
        20,
    )


def gallery(mesh):
    sides = ((BRIDGE[1], BRIDGE[2]), (BRIDGE[3], BRIDGE[0]))
    soffits = []
    for a, b in sides:
        axis = b - a
        length = np.linalg.norm(axis)
        face = plane_at(mesh, (a + b) / 2, axis / length, length, -0.36, 12.73)
        x0, _, x1, _ = face.shape.bounds
        cx = (x0 + x1) / 2
        half = length / 2 - 0.36
        ts = np.linspace(0, math.pi, 28)
        top = [(cx + half * math.cos(t), 3.26 + 4.23 * math.sin(t)) for t in ts]
        hole = Polygon([(cx - half, -1), (cx + half, -1), *top])
        face.cuts.append(hole)
        soffits.append(face.lift(top))
        for x in np.linspace(x0 + 1.52, x1 - 1.52, 3):
            face.opening(
                x,
                8.42,
                1.85,
                3.04,
                style="round",
                trim="mh-bridge",
                infill="mh-salon",
                frame=0.16,
                depth=0.32,
            )
        for i in range(19):
            u, v = math.pi * i / 19, math.pi * (i + 1) / 19
            jamb = [
                (cx + radius * math.cos(t), 3.26 + rise * math.sin(t))
                for radius, rise, t in (
                    (half, 4.23, u),
                    (half + 0.34, 4.60, u),
                    (half + 0.34, 4.60, v),
                    (half, 4.23, v),
                )
            ]
            face.relief(jamb, 0.16, "mh-bridge" if i % 3 else "mh-buff")
        face.ledge(cx, 8.07, length, 0.24, 0.21, "mh-bridge")
        face.ledge(cx, 11.74, length, 0.22, 0.22, "mh-bridge")
        face.ledge(cx, 12.70, length, 0.15, 0.19, "mh-bridge")
        for x in np.linspace(x0 + 0.37, x1 - 0.37, 9):
            face.opening(
                x, 12.02, 0.44, 0.57, trim="mh-bridge", infill="mh-bridge-shade", frame=0.07, depth=0.18
            )
        face.finish("mh-bridge")
    other = soffits[1][::-1]
    for i in range(len(other) - 1):
        winding(mesh, [soffits[0][i], soffits[0][i + 1], other[i + 1], other[i]], "mh-bridge-shade")
    winding(mesh, [(*p, 12.75) for p in BRIDGE], "mh-deck")


def walking_floor():
    # Physical gallery piers are only the short returns at its two ends. The
    # former survey wall across this public route is absent under the arch.
    end0, end1 = BRIDGE[0:2], BRIDGE[3:1:-1]
    along = end1 - end0
    p0 = end0 + 0.37 * along / np.linalg.norm(along, axis=1)[:, None]
    p1 = end1 - 0.37 * along / np.linalg.norm(along, axis=1)[:, None]
    walk_bridge = Polygon([p0[0], p0[1], p1[1], p1[0]])
    piers = [Polygon([*end0, p0[1], p0[0]]), Polygon([*end1, p1[1], p1[0]])]
    walk_portal = Polygon(
        [
            point(x, d, 0)[:2]
            for x, d in (
                (-4.85, -1.13),
                (4.85, -1.13),
                (4.85, 0),
                (5.90, 0),
                (5.90, 3.64),
                (3.8, 4.55),
                (-3.8, 4.55),
                (-5.90, 3.64),
                (-5.90, 0),
                (-4.85, 0),
            )
        ]
    )
    piers += [Point(point(x, 3.1, 0)[:2]).buffer(0.58, quad_segs=12) for x in COLUMNS]
    walls = union_all(piers)
    return union_all([walk_bridge, walk_portal]).difference(walls), walls


def roof_colours():
    # The survey bake records which roofs are green metal, slate or warmer
    # tiles. Sample it only to select roofing materials; the new glazing,
    # sculpture, windows and mouldings carry their own geometry and textures.
    from scipy.spatial import cKDTree
    from craft import survey

    triangles, texture = survey("obecni", (-2708, 3070, 14.6, 0))
    points = triangles[:, :, :3]
    normals = np.cross(points[:, 1] - points[:, 0], points[:, 2] - points[:, 0])
    roofs = normals[:, 2] > 0.18 * np.linalg.norm(normals, axis=1)
    tris = triangles[roofs]
    pixels = np.asarray(texture)
    uv = tris[:, :, 3:].mean(1)
    samples = pixels[
        np.clip((uv[:, 1] * texture.height).astype(int), 0, texture.height - 1),
        np.clip((uv[:, 0] * texture.width).astype(int), 0, texture.width - 1),
    ]
    tree = cKDTree(tris[:, :, :3].mean(1))

    def choose(center):
        _, ix = tree.query(center, k=3)
        r, g, b = np.median(samples[ix], axis=0)
        if g > r * 1.045 and g > b * 0.99:
            return "mh-copper-roof"
        if r > g * 1.19 and r > b * 1.33:
            return "mh-clay-roof"
        return "mh-slate-roof"

    return choose


def build(mesh):
    w, s, e, n = AREAS["praha"]
    crs = f"+proj=tmerc +lat_0={(s + n) / 2} +lon_0={(w + e) / 2} +ellps=WGS84 +units=m"
    tr = krovak_to_local(crs)
    choose_roof = roof_colours()

    def local(r):
        xy = np.column_stack(tr.transform(*r[:, :2].T))
        return np.column_stack((xy - (-2708, 3070), r[:, 2] - 194.6))

    record = next(faces for bid, faces in buildings(CACHE / "BD3_Prah_6-1.gml") if bid == "_80330")
    for index, (kind, ring, holes) in enumerate(record):
        ring = local(ring)
        if kind == 2 or ring[:, 1].max() < 10.0 or index in (75, 602, 603, 604, 605, 606):
            continue  # the separate gate, entrance portal and connector
        if 480 <= index <= 553:
            continue  # the ten curved glass sectors replace the survey dome
        area = np.cross(ring - ring[0], np.roll(ring - ring[0], -1, axis=0)).sum(0)
        if np.linalg.norm(area) < 0.0001:
            continue
        face = Plane(mesh, ring, [local(h) for h in holes])
        if face.shape.is_empty:
            continue
        if kind == 1 or abs(face.normal[2]) > 0.3:
            face.textured(face.shape, choose_roof(ring.mean(0)))
        elif 554 <= index <= 571:
            face.fill(face.shape, "mh-patina")
        elif index in (73, 77):
            street_bays(face, 6 if index == 73 else 8)
        elif index in (74, 76):
            face.finish("mh-carving")
        else:
            secondary(face)
    portal(mesh)
    balcony(mesh)
    canopy(mesh)
    dome(mesh)
    gallery(mesh)
