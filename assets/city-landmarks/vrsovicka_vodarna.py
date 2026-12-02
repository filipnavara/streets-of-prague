"""Rebuild Kotěra’s water tower in Michle and print its city-landmarks placement."""

import json
import math
import sys
from itertools import pairwise
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from pyproj import Transformer
from shapely.geometry import Point, Polygon, box
from shapely.geometry.polygon import orient

ROOT = Path(__file__).resolve().parents[2]
for folder in ("prague-castle", "old-town-square"):
    sys.path.insert(0, str(ROOT / "assets" / folder))
from craft import Atlas, Building, at, edges, lathe, rod, square_crs
from masonry import Plane, arch, plane_at
from materials import SCALE

NAME = "vrsovicka-vodarna"
# IPR BD3_Prah_6-3, solid _150034. The axis follows the mapped southeast steps.
CENTRE = np.array([-1458.8527, -1105.4117])
ANGLE = math.radians(-42.9)
BASE = 266.65
# OSM way 126907728 in this frame, including the straight edge at the stair landing.
FOOT = [
    (6.16, -1.58),
    (5.22, -3.76),
    (4.08, -5.09),
    (2.63, -6.09),
    (0.97, -6.67),
    (-0.78, -6.81),
    (-2.51, -6.48),
    (-4.09, -5.72),
    (-5.41, -4.57),
    (-6.39, -3.12),
    (-6.96, -1.47),
    (-7.08, 0.29),
    (-6.75, 2.02),
    (-5.96, 3.60),
    (-4.81, 4.91),
    (-3.34, 5.89),
    (-1.69, 6.46),
    (0.07, 6.57),
    (1.79, 6.22),
    (3.37, 5.44),
    (4.67, 4.28),
    (5.79, 2.62),
    (6.31, -0.19),
]


def textures():
    rng = np.random.default_rng(1907)

    def blocks(size, length, height, colour, mortar, grain):
        w, h = size
        im = Image.new("RGB", size, mortar)
        d = ImageDraw.Draw(im)
        for row, y in enumerate(range(0, h, height)):
            for x in range(-length + row % 2 * length // 2, w, length):
                shade = rng.normal(0, 7)
                fill = tuple(int(c + shade + rng.normal(0, 2)) for c in colour)
                d.rectangle((x + 1, y + 1, x + length - 1, y + height - 2), fill=fill)
                d.line((x + 1, y + 1, x + length - 1, y + 1), fill=tuple(c + 8 for c in fill))
        noise = rng.normal(0, grain, (h, w, 1))
        return Image.fromarray(np.uint8(np.clip(np.asarray(im) + noise, 0, 255)))

    plate = Image.new("RGB", (192, 64), (91, 87, 87))
    d = ImageDraw.Draw(plate)
    d.rectangle((0, 0, 191, 3), fill=(129, 124, 115))
    d.line((0, 5, 191, 5), fill=(64, 62, 61), width=2)
    for x in (4, 187):
        d.line((x, 0, x, 63), fill=(110, 106, 98))
        for y in range(9, 64, 11):
            d.ellipse((x - 2, y - 2, x + 2, y + 2), fill=(65, 64, 62))
            d.ellipse((x - 1, y - 2, x + 1, y), fill=(169, 162, 146))
    pane = Image.new("RGB", (40, 128), (74, 83, 77))
    d = ImageDraw.Draw(pane)
    for y in range(0, 128, 12):
        d.rectangle((2, y + 2, 37, y + 10), fill=(83 + y // 12, 89 + y // 12, 86 + y // 12))
        d.line((2, y, 38, y), fill=(48, 54, 49), width=2)
    d.line((19, 0, 19, 128), fill=(47, 54, 49), width=2)
    colours = {
        "sandstone": (151, 123, 101),
        "brick-edge": (138, 75, 60),
        "fired": (119, 66, 55),
        "glaze": (47, 98, 81),
        "block-edge": (146, 143, 130),
        "portal-stone": (195, 180, 153),
        "door": (62, 60, 48),
        "frame": (61, 74, 62),
        "glass": (68, 79, 78),
        "jacket": (99, 95, 89),
        "flange": (142, 137, 123),
        "soffit": (166, 158, 138),
        "roof": (92, 88, 84),
        "fold": (117, 111, 102),
        "lantern": (78, 73, 71),
        "brass": (166, 145, 92),
        "blue": (60, 77, 105),
        "red": (148, 78, 62),
    }
    SCALE.update({"kotera-brick": (2.4, 1.2), "kotera-granite": (3.0, 1.25)})
    return Atlas(
        512,
        {
            "kotera-brick": blocks((192, 192), 24, 12, (152, 82, 66), (106, 80, 74), 3),
            "kotera-granite": blocks((192, 120), 64, 30, (144, 139, 130), (86, 83, 78), 8),
            "riveted-plate": plate,
            "wired-glass": pane,
        },
        colours,
    )


def point(angle, radius, z):
    return np.array([radius * math.cos(angle), radius * math.sin(angle), z])


def skin(mesh, profile, mat, sides=64):
    # Open annuli also form the visible undersides of the overhanging tank and eave.
    angles = np.linspace(0, math.tau, sides + 1)
    for (z, r), (h, s) in pairwise(profile):
        for a, b in pairwise(angles):
            mesh.face([point(a, r, z), point(b, r, z), point(b, s, h), point(a, s, h)], mat)


def foundation(mesh):
    # Leave an opening in the rusticated stone courses at the door.
    footprint = Polygon(FOOT)
    for low, high, inset in [(-1.0, 1.73, 0), (1.73, 1.81, 0.09), (1.81, 1.96, 0.10)]:
        shape = orient(footprint.buffer(inset, join_style="mitre").difference(box(4.0, -1.48, 8, 1.18)), 1)
        ring = np.array(shape.exterior.coords[:-1])
        for a, b in edges(ring):
            face = Plane(mesh, np.array([at(a, low), at(b, low), at(b, high), at(a, high)]))
            face.finish("kotera-granite" if low < 0 else "block-edge")
        lid = Plane(mesh, np.array([at(p, high) for p in ring]))
        lid.fill(lid.shape, "block-edge")


def shaft_radius(z):
    return 5.38 - 0.036 * z


def buttress(mesh, angle):
    # The long battered piers finish in stepped corbels which spread under the tank.
    normal = point(angle, 1, 0)[:2]
    tangent = np.array([-normal[1], normal[0]])
    profile = [
        (0.8, 6.14, 0.64),
        (2.02, 6.11, 0.62),
        (6.38, 5.95, 0.57),
        (6.48, 5.98, 0.57),
        (6.61, 5.93, 0.56),
        (22.58, 5.39, 0.47),
        (22.68, 5.47, 0.49),
        (22.87, 5.47, 0.49),
        (22.98, 5.40, 0.47),
        (23.45, 5.39, 0.47),
        (23.56, 5.50, 0.52),
        (23.84, 5.51, 0.52),
        (23.99, 5.65, 0.55),
        (24.53, 5.72, 0.55),
    ]

    def section(z, r, half):
        return [
            at(normal * rad + tangent * u, z)
            for rad, u in (
                (shaft_radius(z) - 0.25, -half),
                (r, -half),
                (r, half),
                (shaft_radius(z) - 0.25, half),
            )
        ]

    for lo, hi in pairwise(profile):
        lower, upper = section(*lo), section(*hi)
        for i in range(3):
            face = Plane(mesh, np.array([lower[i], lower[i + 1], upper[i + 1], upper[i]]))
            face.finish("kotera-brick" if hi[0] - lo[0] > 0.3 else "brick-edge")
    skin_rib = [(24.46, 5.03, 0.48), (24.50, 6.33, 0.64), (24.66, 6.64, 0.70), (25.08, 6.57, 0.69)]
    for lo, hi in pairwise(skin_rib):
        lower, upper = section(*lo), section(*hi)
        for i in range(3):
            mesh.face([lower[i], lower[i + 1], upper[i + 1], upper[i]], "soffit")


def shaft(mesh):
    # Five facets per bay preserve the curved brickwork and give each upper light
    # a real reveal along the curve. Widths decrease as the masonry tapers.
    for bay in range(8):
        mid = bay * math.tau / 8
        buttress(mesh, mid + math.pi / 8)
        offsets = np.radians([-22.5, -11.25, -3.75, 3.75, 11.25, 22.5])
        for i, (a, b) in enumerate(pairwise(mid + offsets)):
            ring = np.array(
                [
                    point(a, shaft_radius(0), 0),
                    point(b, shaft_radius(0), 0),
                    point(b, shaft_radius(25), 25),
                    point(a, shaft_radius(25), 25),
                ]
            )
            wall = Plane(mesh, ring)

            def window_at(z, width, height):
                x, v = wall.flat(point((a + b) / 2, shaft_radius(z) * math.cos((b - a) / 2), z))
                wall.opening(x, v, width, height, frame=0.075, depth=0.23, trim="fired", infill="wired-glass")
                wall.ledge(x, v - 0.09, width + 0.07, 0.095, 0.105, "glaze")

            if i in (1, 2, 3):
                window_at(17.75, 0.55, 3.52 + (0.13 if i == 2 else 0))
                if bay != 0:
                    window_at(6.32, 0.45, 1.56)
                for z, h, mat, depth in [
                    (17.40, 0.11, "fired", 0.08),
                    (17.58, 0.12, "glaze", 0.15),
                    (21.61, 0.12, "brick-edge", 0.10),
                    (21.83, 0.095, "fired", 0.10),
                ]:
                    x, v = wall.flat(point((a + b) / 2, shaft_radius(z) * math.cos((b - a) / 2), z))
                    width = 2 * shaft_radius(z) * math.sin((b - a) / 2)
                    wall.ledge(x, v, width, h, depth, mat)
                    if z == 21.83:
                        for offset in (-0.33, 0, 0.33):
                            wall.ledge(x + offset * width, v - 0.13, width / 6, 0.13, 0.12, "brick-edge")
            wall.finish("kotera-brick")
        # A stepped green glazed frieze above the upper windows.
        for j in range(-3, 4):
            a = mid + j * 0.058
            z = 22.82 + 0.12 * (3 - abs(j))
            mesh.face(
                [
                    point(a - 0.029, shaft_radius(z) + 0.055, z),
                    point(a + 0.029, shaft_radius(z) + 0.055, z),
                    point(a + 0.029, shaft_radius(z) + 0.055, z + 0.13),
                    point(a - 0.029, shaft_radius(z) + 0.055, z + 0.13),
                ],
                "glaze",
            )


def portal(mesh):
    cy = -0.15
    # A crow-stepped brick face above the round arch. The ordinary map supplies
    # the treads along x=6.31..10.97. Their upper landing is at 267.65 m.
    threshold = 1.0
    steps = [
        (-1.98, 5.15),
        (-1.73, 5.48),
        (-1.48, 5.81),
        (-1.23, 6.14),
        (-0.98, 6.47),
        (-0.73, 6.80),
        (-0.48, 7.13),
        (-0.23, 7.46),
    ]
    left = [(u, z) for (x, z), (next_x, _) in pairwise(steps) for u in (x, next_x)]
    skyline = [
        *left,
        (steps[-1][0], steps[-1][1]),
        (-steps[-1][0], steps[-1][1]),
        *[(-x, z) for x, z in reversed(left)],
    ]
    face = plane_at(mesh, (6.18, cy), (0, 1), 3.96, -0.2, 7.46)
    cx = face.flat(np.array([6.18, cy, 0]))[0]
    face.shape = Polygon([(cx - 1.98, -0.2), (cx + 1.98, -0.2), *[(cx + x, z) for x, z in reversed(skyline)]])
    for (x, z), (xx, zz) in pairwise(skyline):
        # The edge on each setback and its return into the curved shaft.
        end = 5.02 if max(z, zz) > 5.5 else 4.65
        mesh.face([(6.18, cy + x, z), (6.18, cy + xx, zz), (end, cy + xx, zz), (end, cy + x, z)], "glaze")
        if z == zz:
            face.ledge(cx + (x + xx) / 2, z - 0.065, xx - x, 0.065, 0.045, "glaze")
    for s in (-1, 1):
        a, b = (6.18, cy + s * 1.98), (4.64, cy + s * 1.98)
        if s == -1:
            a, b = b, a
        side = Plane(mesh, np.array([at(a, -0.2), at(b, -0.2), at(b, 5.15), at(a, 5.15)]))
        side.finish("kotera-brick")
    spring, radius = threshold + 1.78, 1.50
    outer = arch(cx, threshold, 2 * radius, spring - threshold + radius, "round")
    face.cuts.append(Polygon(outer))
    opening = arch(cx, threshold, 1.58, spring - threshold + 0.79, "round")
    face.strip(opening, opening, 0.065, -0.32, "glaze")
    face.fill(Polygon(opening), "door", -0.32)
    fanlight = Polygon(opening).intersection(box(cx - 0.8, spring - 0.03, cx + 0.8, spring + 0.8))
    face.fill(fanlight, "glass", -0.31)
    for angle in (45, 90, 135):
        ray = math.radians(angle)
        rod(
            mesh,
            (5.90, cy, spring),
            (5.90, cy + 0.76 * math.cos(ray), spring + 0.76 * math.sin(ray)),
            0.025,
            "frame",
        )
    face.relief(arch(cx, spring - 0.06, 1.57, 0.08, "square"), -0.24, "frame", -0.31)
    face.ledge(cx, threshold + 0.02, 0.045, 2.53, -0.24, "frame")
    for sign in (-1, 1):
        for k in range(3):
            face.ledge(cx + sign * (0.14 + k * 0.22), threshold + 0.13, 0.038, 1.63, -0.26, "frame")
        face.ledge(cx + sign * 0.21, threshold + 1.01, 0.04, 0.18, -0.21, "brass")
        face.ledge(cx + sign * 1.15, threshold, 0.70, spring - threshold, 0.04, "portal-stone")
        for u in (0.94, 1.30):
            lathe(
                mesh,
                6.28,
                cy + sign * u,
                [
                    (threshold, 0.20),
                    (threshold + 0.25, 0.20),
                    (threshold + 0.29, 0.158),
                    (spring - 0.12, 0.158),
                    (spring - 0.08, 0.21),
                    (spring, 0.21),
                ],
                "portal-stone",
                12,
            )
    for j in range(15):
        a, b = j * math.pi / 15, (j + 1) * math.pi / 15

        def xyz(t, r):
            return (cx + r * math.cos(t), spring + r * math.sin(t))

        face.relief([xyz(a, radius), xyz(b, radius), xyz(b, 0.97), xyz(a, 0.97)], 0.14, "portal-stone", -0.04)
        face.relief([xyz(a, 0.965), xyz(b, 0.965), xyz(b, 0.79), xyz(a, 0.79)], 0.065, "glaze", -0.04)
    # Quartered ceramic shield over the keystone.
    crest = [(cx - 0.25, 4.66), (cx, 4.55), (cx + 0.25, 4.66), (cx + 0.25, 5.14), (cx - 0.25, 5.14)]
    face.relief(crest, 0.075, "portal-stone")
    for dx, dz, mat in [
        (-0.115, 4.92, "red"),
        (0.115, 4.92, "brass"),
        (-0.115, 4.69, "blue"),
        (0.115, 4.69, "fired"),
    ]:
        face.ledge(cx + dx, dz, 0.21, 0.205, 0.085, mat)
    face.finish("kotera-brick")
    # Brick cheeks and hollow pointed stone finials flank the existing steps.
    for s in (-1, 1):
        y = cy + s * 1.78
        wall = plane_at(mesh, (8.18, y + s * 0.17), (-s, 0), 4.0, -0.8, 1.25)
        wall.finish("kotera-brick")
        wall = plane_at(mesh, (8.18, y - s * 0.17), (s, 0), 4.0, -0.8, 1.25)
        wall.finish("kotera-brick")
        mesh.box(6.18, y - 0.22, 10.18, y + 0.22, 1.25, 1.38, "block-edge")
        for a, b in edges(
            np.array([(9.89, y - 0.32), (10.53, y - 0.32), (10.53, y + 0.32), (9.89, y + 0.32)])
        ):
            f = Plane(mesh, np.array([at(a, -1), at(b, -1), at(b, 1.65), at(a, 1.65)]))
            f.finish("kotera-brick")
        mesh.box(9.84, y - 0.37, 10.58, y + 0.37, 1.64, 1.78, "block-edge")
        contour = [(-0.24, 1.78), (0.24, 1.78), (0.24, 2.33), (0, 2.56), (-0.24, 2.33)]
        hole = [(-0.10, 1.78), (0.10, 1.78), (0.10, 2.25), (0, 2.35), (-0.10, 2.25)]
        for x, dx in [(10.42, 1), (10.00, -1)]:
            f = plane_at(mesh, (x, y), (0, dx), 0.6, 1.7, 2.6)
            c = f.shape.centroid.x
            f.fill(
                Polygon([(c + u, z) for u, z in contour]).difference(Polygon([(c + u, z) for u, z in hole])),
                "block-edge",
            )
        for ring in (contour, hole[::-1]):
            for (u, z), (v, h) in edges(np.array(ring)):
                mesh.face(
                    [(10.42, y + v, h), (10.42, y + u, z), (10.00, y + u, z), (10.00, y + v, h)], "block-edge"
                )


def porthole(face, x, z, radius):
    angle = np.linspace(0, math.tau, 17)[:-1]
    loop = np.column_stack((np.cos(angle), np.sin(angle)))
    rim = (x, z) + radius * loop
    inner = (x, z) + radius * 0.79 * loop
    face.cuts.append(Polygon(rim))
    face.strip(rim, inner, 0.01, 0.055, "flange")
    face.strip(inner, inner, 0.055, -0.10, "lantern")
    face.fill(Polygon(inner), "glass", -0.10)


def tank(mesh):
    # IPR’s rim at 299.91 m is wider than the insulated cladding below it.
    skin(
        mesh,
        [(24.42, 4.47), (24.72, 5.96), (24.86, 6.42), (25.06, 6.62), (25.30, 6.68), (25.44, 6.62)],
        "soffit",
    )
    n = 48
    for j in range(n):
        a, b = (j - 0.5) * math.tau / n, (j + 0.5) * math.tau / n
        for row in range(9):
            z, h = 25.44 + row * 0.72, 25.44 + (row + 1) * 0.72
            ring = np.array([point(a, 6.62, z), point(b, 6.62, z), point(b, 6.62, h), point(a, 6.62, h)])
            if row in (5, 6) and j % 12 in (0, 1, 11):
                face = Plane(mesh, ring)
                lo, low, hi, top = face.shape.bounds
                porthole(face, (lo + hi) / 2, (low + top) / 2, 0.23)
                face.fill(
                    face.shape.difference(face.cuts[0]), "riveted-plate", uvbox=(lo, low, hi - lo, top - low)
                )
            else:
                # The vertical riveted join repeats once per broad plate.
                u = (j % 3) / 3
                mesh.face(ring, "riveted-plate", [(u, 1), (u + 1 / 3, 1), (u + 1 / 3, 0), (u, 0)])
    skin(
        mesh,
        [
            (31.92, 6.62),
            (32.18, 6.68),
            (32.51, 7.02),
            (32.93, 7.77),
            (33.19, 8.48),
            (33.29, 8.53),
        ],
        "soffit",
    )
    # The light concrete soffit turns under the dark sheet-metal drip edge.
    # The roof sheets continue across the shallow skirt and up the helmet.
    dome = [
        (33.29, 8.53),
        (33.38, 8.50),
        (33.45, 7.74),
        (33.62, 6.65),
        (33.90, 6.39),
        (34.72, 5.78),
        (35.75, 4.73),
        (36.60, 3.51),
        (37.17, 2.37),
        (37.52, 1.47),
    ]
    skin(mesh, dome, "roof")
    for j in range(40):
        a = j * math.tau / 40
        for (z, r), (h, s) in pairwise(dome):
            mesh.face(
                [
                    point(a - 0.003, r + 0.022, z + 0.016),
                    point(a + 0.003, r + 0.022, z + 0.016),
                    point(a + 0.003, s + 0.022, h + 0.016),
                    point(a - 0.003, s + 0.022, h + 0.016),
                ],
                "fold",
            )
    # Each face of the octagonal lantern has a recessed oculus and a projecting stile.
    for j in range(8):
        a, b = (j - 0.5) * math.tau / 8, (j + 0.5) * math.tau / 8
        face = Plane(
            mesh,
            np.array(
                [point(a, 1.53, 37.46), point(b, 1.53, 37.46), point(b, 1.53, 39.86), point(a, 1.53, 39.86)]
            ),
        )
        x = face.shape.centroid.x
        porthole(face, x, 38.94, 0.37)
        face.ledge(x, 39.50, 1.1, 0.10, 0.08, "fold")
        face.finish("lantern")
        rod(mesh, point(a, 1.52, 37.46), point(a, 1.52, 39.98), 0.085, "fold")
    lathe(
        mesh,
        0,
        0,
        [
            (39.84, 1.54),
            (40.02, 1.24),
            (40.34, 0.40),
            (40.44, 0.27),
            (40.57, 0.28),
            (40.70, 0.17),
            (41.38, 0.075),
            (41.47, 0.05),
            (41.94, 0),
        ],
        "fold",
        16,
    )


def build(crs):
    mesh = Building(textures())
    foundation(mesh)
    shaft(mesh)
    portal(mesh)
    tank(mesh)
    mesh.save(
        ROOT / f"public/city-landmarks/{NAME}.glb",
        "Vršovická vodárna",
        "IPR Praha survey, CC BY 4.0. Footprint © OpenStreetMap contributors. "
        "Exterior and procedural materials: Streets of Prague.",
        extent=45,
    )
    geo = Transformer.from_crs(crs, 4326, always_xy=True)
    along = point(ANGLE, 100, 0)[:2]
    # The visual replacement also covers the overhanging CityGML roof triangles.
    outline = Point(0, 0).buffer(8.65, quad_segs=16)
    return dict(
        name=NAME,
        origin=np.round(geo.transform(*CENTRE), 9).tolist(),
        axis=np.round(geo.transform(*(CENTRE + along)), 9).tolist(),
        elevation=BASE,
        polygons=[[np.round(outline.exterior.coords[:-1], 2).tolist()]],
    )


if __name__ == "__main__":
    print(json.dumps(build(square_crs()), separators=(",", ":")))
