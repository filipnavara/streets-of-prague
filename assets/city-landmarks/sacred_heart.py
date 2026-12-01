"""Plečnik's Church of the Most Sacred Heart in the IPR survey frame."""

import math

import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import Point, Polygon

from craft import Atlas, lathe, rod
from masonry import arch
from materials import SCALE
from statuary import figure


SITE = ("sacred-heart", "Church of the Most Sacred Heart", "6-2", [101498], (-1067.75, 2043.12), 4.62, 262.51)


def textures():
    rng = np.random.default_rng(1932)
    brick = Image.new("RGB", (192, 192), (93, 85, 82))
    draw = ImageDraw.Draw(brick)
    for j in range(24):
        for i in range(-1, 8):
            x = i * 24 + j % 2 * 12
            shade = rng.normal(0, 5)
            tone = rng.choice([(68, 61, 58), (82, 65, 60), (73, 70, 70)])
            color = tuple(int(c + shade) for c in tone)
            draw.rectangle((x, j * 8 + 1, x + 22, j * 8 + 7), fill=color)
    # Standing seams, doubled board-and-batten doors, and the tower window's fine glazing grid.
    roof = Image.new("RGB", (96, 96), (82, 81, 75))
    d = ImageDraw.Draw(roof)
    for x in range(0, 96, 24):
        d.line((x, 0, x, 96), fill=(57, 55, 53), width=2)
        d.line((x + 2, 0, x + 2, 96), fill=(103, 101, 93))
    glazing = Image.new("RGB", (128, 128), (65, 70, 72))
    d = ImageDraw.Draw(glazing)
    for i in range(8):
        for j in range(8):
            x, y = i * 16, j * 16
            value = int(5 * math.sin(i + j * 0.6))
            d.rectangle((x + 1, y + 1, x + 15, y + 15), fill=(79 + value, 84 + value, 84 + value))
            d.line((x, y, x + 16, y), fill=(175, 168, 146), width=1)
            d.line((x, y, x, y + 16), fill=(175, 168, 146), width=1)
    door = Image.new("RGB", (96, 128), (58, 46, 41))
    d = ImageDraw.Draw(door)
    for x in (4, 49):
        for y in (5, 65):
            d.rectangle((x, y, x + 40, y + 55), outline=(95, 78, 66), width=2)
        d.rectangle((x + (36 if x < 10 else 4), 71, x + (37 if x < 10 else 5), 79), fill=(155, 140, 101))
    SCALE.update({"heart-clinker": (2.1, 1.65), "heart-roof": (2.35, 3.8)})
    return Atlas(
        512,
        {"heart-clinker": brick, "heart-roof": roof, "heart-glass": glazing, "heart-door": door},
        {
            "stucco": (223, 218, 204),
            "travertine": (198, 187, 165),
            "sandstone": (145, 137, 122),
            "stepped-granite": (162, 155, 140),
            "iron": (71, 66, 59),
            "clock-mark": (234, 224, 193),
            "verdigris": (101, 136, 112),
            "shadow": (50, 49, 45),
        },
    )


def circle(cx, z, radius):
    angle = np.arange(64) * math.tau / 64
    return np.column_stack((cx + radius * np.cos(angle), z + radius * np.sin(angle)))


def clock(face, cx, z):
    # The visible glass is 7.6 m across. Successive projecting rings form the bronze bezel.
    inner, edge, rim = (circle(cx, z, r) for r in (3.80, 4.05, 4.43))
    face.cuts.append(Polygon(rim))
    face.strip(rim, rim, 0, 0.23, "iron")
    face.strip(rim, edge, 0.23, 0.42, "iron")
    face.strip(edge, inner, 0.42, 0.26, "travertine")
    face.strip(inner, inner, 0.26, -0.22, "sandstone")
    face.fill(Polygon(inner), "heart-glass", -0.22, (cx - 3.8, z - 3.8, 7.6, 7.6))
    for angle in np.arange(12) * math.tau / 12:
        axis = np.array([math.sin(angle), math.cos(angle)])
        width = np.array([axis[1], -axis[0]]) * 0.065
        centre = np.array([cx, z])
        p, q = centre + 2.98 * axis, centre + 3.69 * axis
        face.fill(Polygon([p - width, q - width, q + width, p + width]), "clock-mark", 0.01)
    face.fill(Polygon(circle(cx, z, 2.97)).difference(Polygon(circle(cx, z, 2.92))), "clock-mark", 0.02)
    # Tapered, counterweighted hands, set clear of the glass.
    for angle, length, breadth in [(-0.91, 2.36, 0.13), (0.95, 3.20, 0.095)]:
        axis = np.array([math.sin(angle), math.cos(angle)])
        perp = np.array([axis[1], -axis[0]])
        pts = [
            (cx, z) + axis * t + perp * w
            for t, w in [(-0.55, -0.06), (0.26, -breadth), (length, 0), (0.26, breadth), (-0.55, 0.06)]
        ]
        face.relief(pts, 0.17, "clock-mark", 0.06)
    face.relief(circle(cx, z, 0.16), 0.22, "iron", 0.17)


def stone_inlays(face, low, high, exclude=()):
    # Short projecting granite bars punctuate alternating courses of glazed clinker.
    a, _, b, _ = face.shape.bounds
    for j, z in enumerate(np.arange(low, high - 0.35, 1.24)):
        for x in np.arange(a + 0.56 + (j % 2) * 0.76, b - 0.17, 1.52):
            if any(shape.contains(Point(x, z + 0.2)) for shape in exclude):
                continue
            if face.shape.covers(Point(x, z + 0.40)):
                face.ledge(x, z, 0.15, 0.40, 0.13, "travertine")


def clerestory(face, low, high, count):
    a, _, b, _ = face.shape.bounds
    step = (b - a) / (count + 1)
    for x in np.linspace(a + step, b - step, count):
        face.opening(x, low, step * 0.51, high - low, trim="stucco", infill="heart-glass", depth=0.25)
        # A shallow plaster swag above each window, cast in the white attic.
        swag = [(x + k * step * 0.39, high + 0.63 + 0.31 * k * k) for k in np.linspace(-1, 1, 9)]
        face.relief(swag + [(sx, sz + 0.075) for sx, sz in reversed(swag)], 0.09, "travertine")


def portal(face, x, middle):
    base = 2.60
    w, h = (4.65, 9.10) if middle else (3.55, 6.95)
    cornice = [
        (x - 0.40 * w, base),
        (x + 0.40 * w, base),
        (x + 0.40 * w, base + 0.72 * h),
        (x + 0.58 * w, base + h),
        (x - 0.58 * w, base + h),
        (x - 0.40 * w, base + 0.72 * h),
    ]
    surround = Polygon(cornice)
    door = arch(x, base + 0.03, w * 0.48, h * 0.51, "square")
    face.cuts.append(surround)
    face.strip(np.array(cornice), np.array(cornice), 0, 0.35, "travertine")
    face.fill(surround.difference(Polygon(door)), "stucco", 0.35)
    face.strip(door, door, 0.35, -0.32, "sandstone")
    face.fill(Polygon(door), "heart-door", -0.32, (door[0][0], base, w * 0.48, h * 0.51))
    shelf = base + h * 0.58
    face.ledge(x, shelf, w * 0.25, 0.18, 0.81, "travertine")
    figure(face.mesh, face.lift([x, shelf + 0.18], 0.59), 0.92 if middle else 0.74, int(middle), "travertine")
    return surround.buffer(0.20)


def decorate(face, index, kind, ring, ident):
    # Survey 16–21 is the solid bounding box for the entrance platform. Build the actual steps below.
    # Survey 161–215 approximates the copper orb as a cone.
    if 16 <= index <= 21 or 161 <= index <= 215:
        return
    if index >= 216:
        face.fill(face.shape, "verdigris")
        return
    if kind == 1:
        face.textured(face.shape, "heart-roof")
        return
    a, _, b, _ = face.shape.bounds
    x = (a + b) / 2
    if index in (53, 66):
        face.bands.extend([(0, 20.25, "stucco"), (36.0, 45, "stucco")])
        clock(face, x, 28.1)
        stone_inlays(face, 20.55, 36, [Polygon(circle(x, 28.1, 4.65))])
        clerestory(face, 36.1, 39.05, 6)
        face.ledge(x, 35.83, b - a, 0.22, 0.22, "travertine")
    elif index in (2, 3, 4):
        face.bands.extend([(0, 1.05, "stepped-granite"), (11.7, 21, "stucco")])
        clerestory(face, 11.83, 14.45, 8 if index == 3 else 12)
        excluded = []
        if index == 3:
            excluded = [portal(face, x + offset, offset == 0) for offset in (-8.30, 0, 8.30)]
        stone_inlays(face, 2.9 if index == 3 else 1.4, 11.68, excluded)
        face.ledge(x, 11.63, b - a, 0.19, 0.22, "travertine")
    elif index in (12, 13, 14):
        face.bands.extend([(0, 2.0, "stepped-granite"), (11.5, 18, "stucco")])
        count = 6 if index == 13 else 2
        for offset in np.linspace(a + 1.9, b - 1.9, count):
            face.opening(offset, 3.0, 1.50, 2.65, infill="heart-glass", trim="travertine")
            face.opening(offset, 7.6, 1.50, 2.2, infill="heart-glass", trim="travertine")
    else:
        face.bands.extend([(0, 1.05, "stepped-granite"), (17.1, 21.3, "stucco"), (36, 46, "stucco")])
    face.finish("heart-clinker")


def finish(mesh):
    # The entrance terrace, stone balustrades, and rounded flight on the square.
    mesh.box(-30.70, -14.2, -24.91, 14.6, 0.02, 2.59, "stepped-granite")
    for start, end in ((-14.2, -3.1), (3.1, 14.6)):
        mesh.box(-30.66, start, -30.29, end, 3.45, 3.65, "travertine")
        for y in np.linspace(start + 0.16, end - 0.16, 5):
            mesh.box(-30.64, y - 0.15, -30.31, y + 0.15, 2.59, 3.52, "travertine")
        for z in (2.95, 3.16, 3.35):
            rod(mesh, (-30.48, start, z), (-30.48, end, z), 0.025, "iron")
    for step in range(14):
        z = (step + 1) * 2.59 / 14
        r = 6.5 - step * 0.245
        arc = np.linspace(math.pi / 2, 3 * math.pi / 2, 33)
        edge = np.column_stack([-30.69 + 0.77 * r * np.cos(arc), 0.20 + r * np.sin(arc)])
        mesh.face([(x, y, z) for x, y in edge], "stepped-granite")
        for p, q in zip(edge, edge[1:]):
            mesh.face([(*p, z - 2.59 / 14), (*q, z - 2.59 / 14), (*q, z), (*p, z)], "travertine")
    # Verdigris orb on a square stool and the long, slender copper cross.
    x, y = 18.18, 0.18
    mesh.box(x - 1.85, y - 1.7, x + 1.85, y + 1.7, 43.30, 43.94, "iron")
    lathe(
        mesh,
        x,
        y,
        [
            (43.92, 0.70),
            (44.14, 1.14),
            (44.6, 1.50),
            (45.22, 1.63),
            (45.81, 1.49),
            (46.29, 1.10),
            (46.62, 0.50),
            (46.68, 0.18),
        ],
        "verdigris",
        32,
    )
    rod(mesh, (x, y, 46.60), (x, y, 50.55), 0.105, "verdigris", 8)
    rod(mesh, (x, y - 1.22, 49.05), (x, y + 1.22, 49.05), 0.11, "verdigris", 8)
