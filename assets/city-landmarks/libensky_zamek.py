"""Libeňský zámek, from IPR sheet BD3_Prah_5-0 and exterior photographs.

The X axis runs north along the park front. Y runs back towards the courtyard.
Run this file with the pipeline Python to rebuild only the château.
"""

import math
from pathlib import Path

if __name__ == "__main__":
    import json
    from build import build
    from craft import square_crs

import numpy as np
from craft import Atlas, at, lathe, rod
from masonry import Plane, arch, plane_at
from materials import SCALE
from PIL import Image, ImageDraw
from shapely import constrained_delaunay_triangles
from shapely.geometry import Point, Polygon
from shapely.geometry.polygon import orient

SITE = ("libensky-zamek", "Libeňský zámek", "5-0", [49013], (421.17, 5338.96), 107.75, 192.0)
COPYRIGHT = "CityGML © IPR Praha, CC BY 4.0. Coat of arms detail © ŠJů, Wikimedia Commons, CC BY-SA 3.0. Exterior: Streets of Prague."
GATE = 0.63
FRONT = -0.24
THRESHOLD = 2.56


def textures():
    images = {"arms": Image.open(Path(__file__).with_name("libensky-crest.webp")).convert("RGB")}
    rng = np.random.default_rng(49013)
    y, x = np.indices((192, 192))
    row = y // 12
    u = (x + 6 * (row % 2)) % 12
    joint = y % 12 >= 11 - ((u - 5.5) / 4.6) ** 2
    tile = rng.normal(0, 5, (16, 16))[row, ((x + 6 * (row % 2)) // 12) % 16]
    light = tile - 26 * joint - 17 * (u == 0) + 7 * (u == 2) + rng.normal(0, 2.3, x.shape)
    images["liben-tile"] = Image.fromarray(np.uint8(np.clip((163, 83, 59) + light[:, :, None], 0, 255)))
    SCALE["liben-tile"] = (3.12, 2.8)
    for key in ("sash", "chapel-glass", "oak", "court-gate"):
        w, h = 88, 132
        y, x = np.indices((h, w))
        if key == "oak":
            v = np.sin(x * 2.8 + np.sin(y / 27)) * 3 + np.cos(x / 4) * 6 + rng.normal(0, 3, y.shape)
            col = (153, 94, 54)
        else:
            v = 24 * (1 - y / h) + 7 * np.sin(y / 24 + x / 21) + 5 * (x > 44)
            col = (55, 62, 66) if key == "sash" else (59, 52, 48)
        im = Image.fromarray(np.uint8(col + v[:, :, None]))
        d = ImageDraw.Draw(im)
        if key == "oak":
            for i in range(2):
                for top, bottom in [(16, 39), (46, 83), (91, 124)]:
                    r = (i * 44 + 5, top, i * 44 + 39, bottom)
                    d.rounded_rectangle(r, radius=4, outline=(96, 59, 36), width=3)
                    d.rounded_rectangle(
                        (r[0] + 3, top + 3, r[2] - 3, bottom - 3), radius=3, outline=(183, 118, 70), width=2
                    )
            d.line((44, 0, 44, h), fill=(80, 51, 35), width=2)
            d.ellipse((38, 73, 41, 76), fill=(208, 175, 102))
        else:
            paint = (225, 219, 199) if key == "sash" else (83, 56, 49)
            for u in [0, 0.5, 1] if key != "court-gate" else [0, 0.22, 0.5, 0.78, 1]:
                d.line((u * (w - 1), 0, u * (w - 1), h), fill=paint, width=4)
            for v in [0, 0.33, 0.68, 1] if key != "court-gate" else [0, 0.23, 0.6, 0.84, 1]:
                d.line((0, v * (h - 1), w, v * (h - 1)), fill=paint, width=5 if v == 0.33 else 3)
            if key == "court-gate":
                d.rectangle((0, h * 0.83, w, h), fill=paint)
        images[key] = im
    door = Image.new("RGB", (56, 88), (124, 54, 51))
    detail = ImageDraw.Draw(door)
    for offset in range(-90, 90, 12):
        for sign in (-1, 1):
            detail.line((offset, 0, offset + sign * 88, 88), fill=(81, 58, 52))
    for x in range(4, 56, 8):
        for y in range(4, 88, 8):
            detail.point((x, y), fill=(210, 178, 121))
    for y in (16, 68):
        detail.line((2, y, 52, y), fill=(58, 54, 49), width=3)
    detail.line((28, 0, 28, 88), fill=(53, 48, 45), width=2)
    images["chapel-door"] = door
    # Roman dial, black hands and minute ring on the white enamel face.
    size = 160
    im = Image.new("RGB", (size, size), (244, 241, 228))
    d = ImageDraw.Draw(im)
    ink = (41, 44, 49)
    d.ellipse((1, 1, 158, 158), outline=ink, width=4)
    for n in range(60):
        a = n * math.tau / 60
        r = np.array([math.sin(a), -math.cos(a)])
        d.line([tuple(79.5 + r * 71), tuple(79.5 + r * (68 if n % 5 else 66))], fill=ink, width=1)
    strokes = {
        "I": [[(0, -8), (0, 8)]],
        "V": [[(-3, 8), (0, -8), (3, 8)]],
        "X": [[(-3, -8), (3, 8)], [(-3, 8), (3, -8)]],
    }
    for n, label in enumerate(("XII", "I", "II", "III", "IIII", "V", "VI", "VII", "VIII", "IX", "X", "XI")):
        a = n * math.tau / 12
        radial = np.array([math.sin(a), -math.cos(a)])
        tangent = np.array([math.cos(a), math.sin(a)])
        for j, char in enumerate(label):
            p = 79.5 + radial * 58 + tangent * 6.8 * (j - (len(label) - 1) / 2)
            for stroke in strokes[char]:
                d.line([tuple(p + tangent * u + radial * v) for u, v in stroke], fill=ink, width=2)
    d.line([(39, 63), (80, 80), (109, 36)], fill=ink, width=4)
    d.ellipse((76, 76, 84, 84), fill=ink)
    images["clock"] = im
    return Atlas(
        512,
        images,
        {
            "lime": (237, 215, 171),
            "ochre": (210, 174, 123),
            "stone": (226, 203, 162),
            "sandstone": (174, 150, 117),
            "course": (212, 188, 148),
            "plinth": (163, 149, 130),
            "shadow": (121, 105, 84),
            "ridge": (145, 78, 57),
            "copper": (97, 132, 117),
            "seam": (63, 85, 78),
            "dark": (68, 62, 56),
            "bronze": (113, 90, 61),
            "gilt": (211, 170, 82),
            "iron": (69, 70, 65),
            "red": (116, 55, 48),
        },
    )


def curved_moulding(f, points, width, depth, material, back=0):
    """Follow a shaped cornice with one continuous, projecting ribbon."""
    path = np.array(points)
    f.relief(np.vstack((path, (path - [0, width])[::-1])), depth, material, back)


def window(f, x, z, width, height, style="square", hood=False, glazing="sash"):
    if not f.opening(x, z, width, height, style=style, trim="ochre", depth=0.22, frame=0.13, infill=glazing):
        return
    f.ledge(x, z - 0.085, width + 0.24, 0.12, 0.17, "course")
    if hood:
        u = np.linspace(-1, 1, 19)
        pts = [(x + t * width * 0.7, z + height + 0.18 + 0.23 * math.cos(t * math.pi / 1.7) ** 2) for t in u]
        curved_moulding(f, pts, 0.10, 0.22, "ochre")
        for sign in (-1, 1):
            f.ledge(x + sign * width * 0.56, z + height - 0.06, 0.16, 0.29, 0.12, "course")


def pilaster(f, x, z, top, width, fluted=False):
    f.ledge(x, z, width, top - z, 0.085, "ochre")
    if fluted:
        f.ledge(x, z + 0.34, width * 0.60, top - z - 0.68, 0.105, "stone")
    for level, w, h, d in [
        (z, width + 0.16, 0.17, 0.17),
        (z + 0.18, width + 0.08, 0.09, 0.13),
        (top - 0.36, width + 0.08, 0.12, 0.17),
        (top - 0.23, width + 0.22, 0.15, 0.23),
        (top - 0.08, width + 0.32, 0.1, 0.25),
    ]:
        f.ledge(x, level, w, h, d, "course")


def wall_courses(f, eave, waist=None):
    a, _, b, _ = f.shape.bounds
    levels = [(eave - 0.33, 0.09, 0.11), (eave - 0.24, 0.13, 0.20), (eave - 0.11, 0.12, 0.30)]
    if waist is not None:
        levels.extend([(waist, 0.11, 0.14), (waist + 0.11, 0.12, 0.20)])
    for z, h, d in levels:
        f.ledge((a + b) / 2, z, b - a + 0.02, h, d, "course")


def dial(f, x, z, radius):
    theta = np.linspace(0, math.tau, 49)[:-1]
    circle = np.column_stack((np.cos(theta), np.sin(theta)))
    outer = circle * (radius + 0.09) + (x, z)
    inner = circle * radius + (x, z)
    f.strip(outer, outer, 0.24, 0.35, "ochre")
    f.strip(outer, inner, 0.35, 0.37, "dark")
    f.fill(Polygon(inner), "clock", 0.365, (x - radius, z - radius, 2 * radius, 2 * radius))


def clock_case(f, x, bottom, width, height, radius):
    # Concave cheeks, reversed shoulders and a shallow rounded head over the dial.
    u = np.linspace(-1, 1, 29)
    top = [
        (x + t * width * 0.41, bottom + height - 0.36 + 0.36 * (0.5 + 0.5 * math.cos(math.pi * t)) ** 2)
        for t in u
    ]
    left = [
        (x - width * 0.56, bottom),
        (x - width * 0.50, bottom + 0.14),
        (x - width * 0.40, bottom + 0.39),
        (x - width * 0.34, bottom + height * 0.56),
        (x - width * 0.36, bottom + height * 0.76),
        top[0],
    ]
    profile = left + top[1:-1] + [(2 * x - xx, zz) for xx, zz in reversed(left)]
    f.relief(profile, 0.25, "lime", -0.38)
    curved_moulding(f, top, 0.16, 0.34, "ochre")
    curved_moulding(f, [(xx, zz + 0.05) for xx, zz in top], 0.07, 0.38, "ridge")
    dial(f, x, bottom + height * 0.48, radius)


def crest(f, x, top):
    # Follow the crown, supporters and lower scroll, so only the relief stands proud of the gable.
    outline = [
        (12, 65),
        (20, 38),
        (46, 24),
        (60, 30),
        (72, 9),
        (93, 13),
        (109, 2),
        (135, 7),
        (152, 1),
        (169, 14),
        (177, 6),
        (188, 29),
        (207, 25),
        (219, 38),
        (223, 50),
        (246, 72),
        (256, 102),
        (248, 118),
        (231, 111),
        (240, 132),
        (222, 149),
        (188, 150),
        (172, 157),
        (149, 153),
        (133, 171),
        (115, 157),
        (91, 151),
        (69, 155),
        (52, 143),
        (29, 145),
        (20, 134),
        (31, 119),
        (12, 106),
    ]
    w, h = 3.35, 2.14
    pts = [(x + (u / 270 - 0.5) * w, top - v / 174 * h) for u, v in outline]
    f.relief(pts, 0.44, "bronze", 0.20)
    f.fill(Polygon(pts), "arms", 0.455, (x - w / 2, top - h, w, h))


def balcony(mesh):
    # Bowed stone front on four Tuscan columns, with open lozenges between the rails.
    for sign in (-1, 1):
        for dx, y in [(2.22, -1.23), (2.73, -0.84)]:
            x = GATE + sign * dx
            mesh.box(x - 0.28, y - 0.29, x + 0.28, y + 0.29, 2.31, 3.04, "plinth")
            lathe(
                mesh,
                x,
                y,
                [
                    (3.04, 0.31),
                    (3.13, 0.32),
                    (3.19, 0.25),
                    (3.28, 0.22),
                    (6.33, 0.183),
                    (6.41, 0.22),
                    (6.47, 0.26),
                    (6.60, 0.31),
                ],
                "stone",
                12,
            )
            mesh.box(x - 0.34, y - 0.34, x + 0.34, y + 0.34, 6.6, 6.80, "course")
    xs = np.linspace(-3.23, 3.23, 19)
    ys = -1.15 - 0.69 * (1 - (xs / 3.23) ** 2)
    outline = np.array([[GATE + xs[0], FRONT + 0.03], *zip(GATE + xs, ys), [GATE + xs[-1], FRONT + 0.03]])
    for a, b in zip(outline, np.roll(outline, -1, axis=0)):
        mesh.wall(a, b, 6.77, 7.00, "sandstone")
    mesh.face([at(p, 7.00) for p in outline], "stone")
    mesh.face([at(p, 6.77) for p in outline[::-1]], "stone")
    # Each short face follows the bow and has a pierced panel with a moulded return.
    for a, b in zip(outline, np.roll(outline, -1, axis=0)):
        if a[1] > FRONT and b[1] > FRONT:
            continue
        span = np.linalg.norm(b - a)
        f = plane_at(mesh, (a + b) / 2, (b - a) / span, span, 7.0, 7.79)
        l, _, r, _ = f.shape.bounds
        mid = (l + r) / 2
        count = max(1, round(span / 0.4))
        for i in range(count):
            c = l + (i + 0.5) * span / count
            w = span / count * 0.33
            opening = np.array([(c, 7.12), (c + w, 7.38), (c, 7.66), (c - w, 7.38)])
            f.cuts.append(Polygon(opening))
            f.strip(opening, opening, 0, -0.12, "sandstone")
        f.finish("stone")
        back = f.shape
        for cut in f.cuts:
            back = back.difference(cut)
        # Back of the parapet faces the balcony.
        for tri in constrained_delaunay_triangles(back).geoms:
            mesh.face(f.lift(np.array(orient(tri, -1).exterior.coords)[:3], -0.12), "stone")
        f.ledge(mid, 7.00, span + 0.025, 0.12, 0.065, "course")
        f.ledge(mid, 7.68, span + 0.025, 0.13, 0.082, "course")
    mesh.box(GATE - 1.95, -0.96, GATE + 1.95, FRONT + 0.08, 2.35, THRESHOLD + 0.04, "plinth")


def park_front(mesh):
    left, right = -15.7, 16.45
    eave = 12.65
    f = plane_at(mesh, ((left + right) / 2, FRONT), (1, 0), right - left, -0.18, eave)
    a, _, b, _ = f.shape.bounds
    x = a + GATE - left
    f.opening(x, THRESHOLD, 3.60, 4.0, style="round", trim="ochre", frame=0.19, depth=0.34, infill="oak")
    for i in range(-4, 5):
        xx = x + i * 3.59
        if i:
            window(f, xx, 3.45, 1.43, 2.38)
        window(f, xx, 7.60, 1.56, 3.10, hood=abs(i) in (3, 4))
        if abs(i) < 2:
            # The rectangular French windows sit in taller blind round arches.
            crown = arch(xx, 8.48, 1.72, 2.89, "round")[2:]
            curved_moulding(f, crown, 0.12, 0.20, "ochre")
    for u in (-15.35, -8.70, -7.95, -5.27, -4.73, 4.82, 5.34, 8.03, 8.74, 15.31):
        pilaster(f, x + u, 7.18, 12.27, 0.33, True)
    f.bands = [(-1, 3.03, "plinth"), (3.03, 7.12, "lime")]
    wall_courses(f, eave, 7.03)
    f.finish("lime")
    # The lower pitch turns up behind three pierced attic screens.
    for x0, x1, holes in [(-15.53, -7.8, True), (-5.3, 6.46, False), (9.05, 16.35, True)]:
        wall = plane_at(mesh, ((x0 + x1) / 2, 0.06), (1, 0), x1 - x0, eave, 14.31)
        lo, _, hi, _ = wall.shape.bounds
        if holes:
            for centre in np.linspace(lo + 0.6, hi - 0.6, 10):
                aperture = arch(centre, 13.07, 0.23, 0.82, "round")
                wall.cuts.append(Polygon(aperture))
                wall.strip(aperture, aperture, 0, -0.18, "ochre")
        else:
            for u in (lo + 1.65, hi - 1.65):
                wall.ledge(u, 13.12, 2.63, 0.93, 0.025, "ochre")
        wall_courses(wall, 14.31)
        wall.finish("lime")
        for end in (x0 + 0.2, x1 - 0.2):
            mesh.box(end - 0.20, -0.16, end + 0.20, 0.34, 12.65, 14.41, "stone")
            lathe(
                mesh,
                end,
                0.08,
                [
                    (14.41, 0.25),
                    (14.52, 0.17),
                    (14.66, 0.15),
                    (14.76, 0.23),
                    (14.91, 0.20),
                    (15.04, 0.08),
                    (15.11, 0),
                ],
                "shadow",
                8,
            )
    clock_case(f, x, 13.17, 2.92, 2.96, 1.02)
    for sign in (-1, 1):
        pts = [
            (x + sign * u, z)
            for u, z in [
                (0.96, 13.50),
                (1.18, 13.78),
                (1.51, 13.82),
                (1.83, 13.68),
                (2.09, 13.35),
                (2.35, 12.97),
                (2.56, 12.76),
                (2.87, 12.66),
                (3.2, 12.65),
            ]
        ]
        f.relief([*pts, (x + sign * 3.2, 12.31), (x + sign * 0.94, 12.31)], 0.19, "lime")
        curved_moulding(f, pts, 0.13, 0.30, "ochre")
        scroll = [
            (
                x + sign * (1.46 + 0.22 * (1 - t) * math.cos(t * math.tau)),
                13.50 + 0.22 * (1 - t) * math.sin(t * math.tau),
            )
            for t in np.linspace(0, 0.84, 18)
        ]
        curled = f.lift(scroll, 0.32)
        for a, b in zip(curled, curled[1:]):
            rod(mesh, a, b, 0.052, "course")
    crest(f, x, 13.77)
    balcony(mesh)


def roof_panel(mesh, points):
    p = np.array(points)
    if np.cross(p[1] - p[0], p[2] - p[0])[2] < 0:
        p = p[::-1]
    Plane(mesh, p).finish("liben-tile")


def east_wing(mesh):
    park_front(mesh)
    # The survey represents the two clock dormers as full-height projections.
    # Carry the mansard through those volumes and stand the curved cases on it.
    back_left = (-15.51, 1.28, 15.36)
    back_right = (15.41, 1.05, 15.36)
    low_left = (-15.70, FRONT, 12.65)
    low_right = (16.45, FRONT, 12.65)
    roof_panel(mesh, [low_left, low_right, back_right, back_left])
    roof_panel(mesh, [low_right, (16.57, 9.40, 13.82), (15.46, 9.29, 15.36), back_right])
    for a, b, hi in [(low_left, back_left, 15.36), (low_right, (16.57, 9.4, 13.82), 13.82)]:
        # Slope the return at the hip to the park cornice, with its bottom sunk into the terrain.
        pts = [(*a[:2], -0.2), (*b[:2], -0.2), (*b[:2], hi), a]
        if a == low_left:
            pts.reverse()
        face = Plane(mesh, np.array(pts))
        l, _, r, _ = face.shape.bounds
        if r - l > 2:
            for k in range(3):
                xx = l + (k + 0.5) * (r - l) / 3
                window(face, xx, 3.8, 1.25, 2.1)
                window(face, xx, 7.77, 1.49, 2.92, hood=True)
        face.finish("lime")
    # East wall of the courtyard, looking outwards into the court at +Y.
    # The glazed carriage entrance and the chapel door are closed in the photographs.
    f = plane_at(mesh, (0.27, 12.70), (-1, 0), 13.12, -0.2, 12.16)
    l, _, r, _ = f.shape.bounds
    x = l + (6.83 - GATE)
    for u in (-4.65, -2.36, 0, 2.36, 4.65):
        window(f, x + u, 8.52, 1.21, 1.89)
        if abs(u) > 4:
            window(f, x + u, 4.09, 1.15, 1.76)
    # The carriage gate is wider than its arch is high.
    outline = arch(x, 2.69, 5.2, 4.12, "round")
    inner = arch(x, 2.69, 4.86, 3.92, "round")
    for ring in (outline, inner):
        ring[2:, 1] = ring[2:, 1] * 0.54 + ring[2:, 1].max() * 0.46
    f.cuts.append(Polygon(outline))
    f.strip(outline, inner, 0.02, 0.12, "ochre")
    f.strip(inner, inner, 0.12, -0.29, "sandstone")
    f.fill(Polygon(inner), "court-gate", -0.29, (x - 2.6, 2.69, 5.2, 4.12))
    mesh.box(GATE - 2.60, 12.39, GATE + 2.60, 12.95, 2.14, 2.71, "plinth")
    wall_courses(f, 12.16)
    f.finish("lime")
    clock_case(f, x, 12.16, 3.0, 2.73, 0.95)
    roof_panel(mesh, [(-6.29, 11.36, 15.20), (6.84, 11.23, 15.20), (6.82, 12.70, 12.16), (-6.35, 12.70, 12.16)])


def chapel_front(f):
    a, _, b, top = f.shape.bounds
    x = (23.2 - f.origin[1]) / f.right[1]
    for dx in (-4.64, 4.66):
        window(f, x + dx, 8.71, 1.33, 2.20)
        window(f, x + dx, 4.06, 1.18, 1.79, glazing="chapel-glass")
    for dx in (-2.47, -1.85, 1.85, 2.47):
        pilaster(f, x + dx, 3.40, 12.66, 0.47)
    f.opening(x, 3.29, 1.71, 3.26, trim="stone", frame=0.17, infill="chapel-door", depth=0.27)
    for y, h, width, depth in [(3.12, 0.17, 2.19, 0.40), (2.96, 0.16, 2.43, 0.67)]:
        f.ledge(x, y, width, h, depth, "plinth")
    window(f, x, 8.04, 1.89, 3.68, "round", True, "chapel-glass")
    pediment = [(x + t * 1.03, 6.72 + 0.95 * max(0, 1 - t * t) ** 2) for t in np.linspace(-1, 1, 25)]
    f.relief([*pediment, (x + 1.03, 6.53), (x - 1.03, 6.53)], 0.09, "ochre")
    curved_moulding(f, pediment, 0.14, 0.21, "stone")
    for dx in (-4.67, 4.68):
        f.ledge(x + dx, 3.36, 1.66, 0.13, 0.29, "plinth")
    wall_courses(f, top)
    f.finish("lime")


def decorate(f, index, kind, ring, ident):
    m = f.mesh
    if not hasattr(m, "liben_roofs"):
        m.liben_roofs = []
    # Both survey lanterns are cylindrical placeholders. Their roof intersections
    # remain in the pitches below the replacement copperwork.
    if 223 <= index <= 246 or 251 <= index <= 277:
        return
    if index in {
        *range(50, 57),
        *range(62, 66),
        77,
        90,
        *range(99, 104),
        *range(112, 121),
        194,
        195,
        196,
        198,
        199,
        200,
    }:
        return
    if kind == 1:
        f.finish("liben-tile")
        if f.normal[2] > 0.1:
            m.liben_roofs.append((Polygon(ring[:, :2]), ring[0], f.normal))
        return
    a, low, b, top = f.shape.bounds
    width = b - a
    if index == 178:
        chapel_front(f)
        return
    # Exposed survey elevations only. Short faces above joining wings are roof cheeks.
    if top - low > 5 and width > 1.0:
        if index in (181, 184, 189):
            window(f, (a + b) / 2, 7.55, min(2.05, width - 0.23), 3.49, "round", False, "chapel-glass")
        elif index not in range(182, 189):
            count = max(1, round(width / 3.15))
            for i in range(count):
                x = a + (i + 0.5) * width / count
                window(f, x, 8.15, min(1.48, width / count * 0.58), 2.29)
                window(f, x, 4.02, min(1.30, width / count * 0.55), 1.96)
                if index in (39, 40, 44, 46, 48, 107, 109, 111):
                    window(f, x, 1.14, 1.0, 1.15)
        f.bands = [(-1, 3.36, "plinth")]
    if top - low > 4 and width > 0.4:
        wall_courses(f, top, 7.38 if index in (39, 40, 42, 44, 46, 48, 107, 109, 111, 125, 203) else None)
    f.finish("lime")


def lantern(mesh, x, y, z, chapel=False):
    # Open bell chamber and a second tier of folded copper above the park clock.
    # The chapel turret has an onion crown and a cross on the taller stem.
    s = 0.90 if chapel else 1.0

    def turn(profile, material):
        lathe(mesh, x, y, [(z + h * s, r * s) for h, r in profile], material, 8, math.pi / 8)

    turn([(-1.2, 1.78), (0.25, 1.59), (0.34, 1.64), (0.48, 1.49), (1.0, 1.42)], "copper")
    turn([(0.54, 1.51), (0.61, 1.54), (0.66, 1.46)], "seam")
    points = [
        np.array([x, y]) + 1.41 * s * np.array([math.cos(a), math.sin(a)])
        for a in math.pi / 8 + np.arange(8) * math.pi / 4
    ]
    for a, b in zip(points, np.roll(points, -1, axis=0)):
        w = np.linalg.norm(b - a)
        f = plane_at(mesh, (a + b) / 2, (b - a) / w, w, z + 0.93 * s, z + 2.80 * s)
        xx = np.mean(f.shape.bounds[::2])
        opening = arch(xx, z + 0.90 * s, w * 0.68, 1.69 * s, "round")
        f.cuts.append(Polygon(opening))
        f.strip(opening, opening, 0, -0.17 * s, "seam")
        f.finish("copper")
    turn([(1.1, 0.10), (1.19, 0.47), (1.32, 0.42), (1.65, 0.23), (1.71, 0.12)], "bronze")
    if chapel:
        profile = [
            (2.70, 1.43),
            (2.83, 1.60),
            (2.98, 1.53),
            (3.16, 1.19),
            (3.39, 0.76),
            (3.58, 0.69),
            (3.84, 0.93),
            (4.13, 1.13),
            (4.39, 1.11),
            (4.71, 0.90),
            (5.05, 0.54),
            (5.43, 0.23),
            (5.66, 0.10),
        ]
    else:
        profile = [
            (2.72, 1.43),
            (2.86, 1.64),
            (2.98, 1.70),
            (3.09, 1.57),
            (3.23, 1.29),
            (3.48, 1.13),
            (3.61, 1.06),
            (3.81, 1.07),
            (3.89, 1.17),
            (4.19, 1.17),
            (4.37, 1.02),
            (4.72, 0.63),
            (4.78, 0.44),
            (4.96, 0.32),
            (5.12, 0.19),
        ]
    turn(profile, "copper")
    for h, r in [profile[2], profile[7]]:
        turn([(h - 0.02, r + 0.028), (h + 0.045, r + 0.028)], "seam")
    peak = z + profile[-1][0] * s
    lathe(
        mesh,
        x,
        y,
        [
            (peak, 0.11),
            (peak + 0.26, 0.12),
            (peak + 0.34, 0.23),
            (peak + 0.50, 0.21),
            (peak + 0.58, 0.08),
            (peak + 0.67, 0.05),
        ],
        "gilt",
        10,
    )
    rod(mesh, [x, y, peak + 0.65], [x, y, peak + 1.49], 0.032, "iron")
    if chapel:
        rod(mesh, [x - 0.26, y, peak + 1.23], [x + 0.26, y, peak + 1.23], 0.038, "gilt")


def roof_fittings(mesh):
    def height(u, v):
        xy = np.array([u, v])
        candidates = [
            p[2] - np.dot(xy - p[:2], n[:2]) / n[2] for poly, p, n in mesh.liben_roofs if poly.covers(Point(xy))
        ]
        return max(candidates)

    for x, y, w in [
        (7.6, 6.65, 0.72),
        (-10.2, 7.13, 0.77),
        (-8.1, 22.43, 0.62),
        (-7.3, 30.96, 0.60),
        (-6.22, 38.2, 0.69),
        (5.0, 39.12, 0.71),
        (10.1, 23.72, 0.57),
    ]:
        z = height(x, y)
        d = 0.57
        mesh.box(x - w * 0.60, y - d * 0.63, x + w * 0.60, y + d * 0.63, z - 0.54, z + 0.25, "shadow")
        mesh.box(x - w * 0.5, y - d * 0.5, x + w * 0.5, y + d * 0.5, z - 0.15, z + 1.11, "ochre")
        mesh.box(x - w * 0.59, y - d * 0.65, x + w * 0.59, y + d * 0.65, z + 1.11, z + 1.24, "stone")
        for dx in (-0.17, 0.17):
            mesh.box(x + dx - 0.09, y - 0.12, x + dx + 0.09, y + 0.12, z + 1.24, z + 1.27, "dark")
    for x, y, out in [
        (-6.3, 3.2, (0, -1)),
        (7.5, 3.1, (0, -1)),
        (5.1, 9.0, (0, 1)),
        (-4.3, 9.17, (0, 1)),
        (-8.8, 27.8, (-1, 0)),
        (-7.4, 35.6, (-1, 0)),
        (10.0, 28.2, (-1, 0)),
        (2.25, 41.73, (0, 1)),
    ]:
        xy = np.array([x, y])
        out = np.array(out)
        right = np.array([-out[1], out[0]])
        w = 1.18
        z = height(x, y)
        f = plane_at(mesh, xy, right, w, z - 0.32, z + 0.60)
        lo, _, hi, _ = f.shape.bounds
        f.opening(
            (lo + hi) / 2, z + 0.02, 0.86, 0.48, frame=0.055, trim="dark", infill="chapel-glass", depth=0.10
        )
        f.finish("ridge")
        back = xy - out * 1.32
        for side in (-1, 1):
            a = xy + right * w * 0.5 * side
            b = back + right * w * 0.5 * side
            pts = [at(a, z - 0.38), at(b, z - 0.15), at(b, z + 0.71), at(a, z + 0.6)]
            mesh.face(pts if side > 0 else pts[::-1], "ridge")
        roof_panel(
            mesh,
            [
                at(xy - right * 0.68 + out * 0.10, z + 0.60),
                at(xy + right * 0.68 + out * 0.10, z + 0.60),
                at(back + right * 0.68, z + 0.80),
                at(back - right * 0.68, z + 0.80),
            ],
        )


def finish(mesh):
    east_wing(mesh)
    lantern(mesh, 0.70, 6.20, 18.05)
    lantern(mesh, 17.67, 22.89, 16.18, True)
    roof_fittings(mesh)


if __name__ == "__main__":
    print(json.dumps(build(SITE, textures(), square_crs()), separators=(",", ":")))
