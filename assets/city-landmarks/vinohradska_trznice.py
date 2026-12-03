"""Vinohradská tržnice, Vinohradská 50. Local +Y points to the tram street.

Rebuild just this GLB and print its placement with
    uv run --project pipeline python assets/city-landmarks/vinohradska_trznice.py
IPR _102548 sets the outline, porch projections, eaves, ridge and turret tips.
Its steep infill between the roofs is replaced by the two glazed clerestories.
"""

if __name__ == "__main__":
    import json
    from build import build
    from craft import square_crs

import math

import numpy as np
from PIL import Image, ImageDraw
from shapely import union_all
from shapely.geometry import Polygon, box
from craft import Atlas, lathe, rect, rod
from masonry import Plane
from statuary import figure

SITE = ("vinohradska-trznice", "Vinohradská tržnice", "6-2", [102548], (-1665.7, 1886.4), 0.30, 246.0)
HALF_LENGTH = 31.2
HALF_WIDTH = 15.15
NAVE = 8.45
EAVES = 20.25
RIDGE = 22.85


def textures():
    colors = {
        "lime": (230, 199, 154),
        "cream": (241, 216, 173),
        "rose": (190, 110, 93),
        "brick": (164, 87, 73),
        "joint": (128, 77, 65),
        "sandstone": (158, 143, 119),
        "carved": (128, 125, 109),
        "red-iron": (112, 65, 59),
        "slate": (73, 78, 76),
        "copper": (112, 151, 135),
        "roof": (120, 132, 124),
        "ridge": (105, 117, 110),
        "sash": (121, 71, 65),
        "sign": (144, 191, 170),
        "dark": (55, 55, 51),
    }
    # One glazing unit, repeated in each sash. The arch and its principal bars are geometry.
    y, x = np.indices((128, 96))
    reflection = 27 * (1 - y / 128) + 7 * np.sin(y / 27 + x / 43) + 2.5 * (x // 24)
    images = {}
    for key, base, cols, rows in [
        ("window", (62, 70, 72), 4, 4),
        ("fanlight", (68, 84, 95), 12, 8),
        ("clerestory", (72, 81, 85), 5, 3),
        ("door", (51, 56, 55), 2, 3),
    ]:
        pane = Image.fromarray(np.uint8(np.array(base) + reflection[:, :, None]))
        d = ImageDraw.Draw(pane)
        for i in range(cols + 1):
            at = round(i * 95 / cols)
            d.line((at, 0, at, 127), fill=(113, 70, 61), width=2)
        for j in range(rows + 1):
            at = round(j * 127 / rows)
            d.line((0, at, 95, at), fill=(101, 68, 61), width=2)
        images[key] = pane
    y, x = np.indices((96, 128))
    seam = -15 * (y % 12 == 0) + 10 * (y % 12 == 1)
    grain = np.random.default_rng(102548).normal(0, 1.8, x.shape)
    images["rolled-metal"] = Image.fromarray(np.uint8((119, 131, 123) + (seam + grain)[:, :, None]))
    return Atlas(512, images, colors)


def elevation(mesh, centre, right, outline):
    """A vertical masonry plane with (0, 0) on its centreline at survey datum."""
    origin = np.array([*centre, 0.0])
    u = np.array([*right, 0.0])
    ring = np.array([origin + a * u + [0, 0, z] for a, z in outline])
    f = Plane(mesh, ring)
    f.origin = origin
    f.shape = Polygon(outline)
    return f


def wall(mesh, centre, right, width, bottom, top):
    w = width / 2
    return elevation(mesh, centre, right, [(-w, bottom), (w, bottom), (w, top), (-w, top)])


def arc(x, z, w, rise, count=20):
    t = np.linspace(0, math.pi, count + 1)
    return np.column_stack((x + w / 2 * np.cos(t), z + rise * np.sin(t)))


def arch_window(f, x, bottom, width, spring, rise, *, frame=0.16, infill="window", depth=0.28):
    # Elliptical segment at the head. Front moulding, jamb, return and glass have distinct depths.
    outer = np.vstack(([(x - width / 2, bottom), (x + width / 2, bottom)], arc(x, spring, width, rise)))
    inner = np.vstack(
        (
            [(x - width / 2 + frame, bottom + frame), (x + width / 2 - frame, bottom + frame)],
            arc(x, spring, width - 2 * frame, rise - frame),
        )
    )
    f.cuts.append(Polygon(outer))
    f.strip(outer, outer, 0, 0.11, "brick")
    f.strip(outer, inner, 0.11, 0.13, "rose")
    f.strip(inner, inner, 0.13, -depth, "sandstone")
    glass = Polygon(inner)
    f.fill(glass, infill, -depth, (x - width / 2, bottom, width, spring + rise - bottom))
    f.ledge(x, bottom - 0.10, width + 0.24, 0.12, 0.23, "sandstone")
    return glass


def pilaster(f, x, width, lo, hi, spacing=0.61):
    f.ledge(x, lo, width, hi - lo, 0.17, "rose")
    for z in np.arange(lo + spacing, hi - 0.12, spacing):
        f.ledge(x, z, width + 0.01, 0.045, 0.18, "joint")
    f.ledge(x, hi - 0.26, width + 0.18, 0.24, 0.28, "brick")
    f.ledge(x, hi - 0.10, width + 0.31, 0.12, 0.35, "lime")


def entablature(f, x, width, z):
    for off, h, depth, mat in [
        (0, 0.17, 0.22, "brick"),
        (0.17, 0.34, 0.18, "lime"),
        (0.51, 0.13, 0.32, "rose"),
        (0.64, 0.15, 0.46, "brick"),
        (0.79, 0.07, 0.49, "slate"),
    ]:
        f.ledge(x, z + off, width, h, depth, mat)


def sill_panel(f, x, z, width):
    f.ledge(x, z, width, 0.86, 0.06, "lime")
    f.ledge(x, z + 0.13, width - 0.37, 0.56, 0.11, "cream")
    for s in (-1, 1):
        f.ledge(x + s * (width / 2 - 0.23), z + 0.54, 0.15, 0.41, 0.15, "rose")


def column(f, x, depth, z, top, radius):
    c = f.lift([(x, z)], depth)[0]
    h = top - z
    lathe(
        f.mesh,
        *c[:2],
        [
            (z, radius * 1.46),
            (z + 0.18, radius * 1.46),
            (z + 0.29, radius * 1.13),
            (z + 0.37, radius),
            (z + h * 0.83, radius * 0.80),
            (top - 0.39, radius * 0.86),
            (top - 0.30, radius * 1.26),
            (top - 0.17, radius * 1.34),
            (top, radius * 1.48),
        ],
        "sandstone",
        12,
    )


def emblem(f, x, z, scale, depth):
    # Framed shield and mural crown. Small heraldic relief is simplified at street scale.
    outline = [
        (-0.62, 0.65),
        (0.62, 0.65),
        (0.55, -0.23),
        (0.27, -0.54),
        (0, -0.67),
        (-0.27, -0.55),
        (-0.55, -0.21),
    ]

    def shape(poly, mat, y, size=1):
        f.relief([(x + u * scale * size, z + v * scale * size) for u, v in poly], y, mat, depth - 0.05)

    shape(outline, "carved", depth + 0.15)
    shape(outline, "sandstone", depth + 0.19, 0.78)
    f.ledge(x, z + 0.61 * scale, 1.30 * scale, 0.19 * scale, depth + 0.21, "carved")
    for dx in (-0.48, -0.16, 0.16, 0.48):
        f.ledge(x + dx * scale, z + 0.77 * scale, 0.2 * scale, 0.18 * scale, depth + 0.2, "carved")


def pavilon_sign(f):
    # Individual cut-out strokes let the fanlight show through the sign.
    strokes = {
        "P": [[(0, 0), (0, 1), (0.48, 1), (0.63, 0.87), (0.63, 0.63), (0.47, 0.51), (0, 0.51)]],
        "A": [[(0, 0), (0.32, 1), (0.66, 0)], [(0.14, 0.42), (0.52, 0.42)]],
        "V": [[(0, 1), (0.31, 0), (0.64, 1)]],
        "I": [[(0.26, 0), (0.26, 1)]],
        "L": [[(0, 1), (0, 0), (0.63, 0)]],
        "O": [
            [
                (0.16, 0),
                (0, 0.18),
                (0, 0.82),
                (0.16, 1),
                (0.48, 1),
                (0.64, 0.82),
                (0.64, 0.18),
                (0.48, 0),
                (0.16, 0),
            ]
        ],
        "N": [[(0, 0), (0, 1), (0.62, 0), (0.62, 1)]],
    }
    for i, char in enumerate("PAVILON"):
        for path in strokes[char]:
            points = f.lift([((i - 3) * 0.74 + (u - 0.32) * 0.85, 17.61 + v * 0.80) for u, v in path], -0.10)
            for a, b in zip(points, points[1:]):
                rod(f.mesh, a, b, 0.039, "sign", 6)


def fanlight(f):
    base, spring, width, rise = 12.22, 12.62, 15.08, 6.26
    glass = arch_window(f, 0, base, width, spring, rise, frame=0.30, infill="fanlight", depth=0.53)
    for x in np.linspace(-width / 2, width / 2, 13)[1:-1]:
        f.fill(glass.intersection(box(x - 0.038, base, x + 0.038, 20)), "red-iron", -0.44)
    for z in np.arange(13.45, 19.1, 1.16):
        f.fill(glass.intersection(box(-8, z - 0.042, 8, z + 0.042)), "red-iron", -0.43)
    outside = arc(0, spring, width + 1.24, rise + 0.68, 18)
    inside = arc(0, spring, width, rise, 18)
    for i in range(18):
        f.relief(
            [outside[i], outside[i + 1], inside[i + 1], inside[i]],
            0.20 if i % 3 else 0.29,
            "rose" if i % 3 else "brick",
        )
    for x in (-3.03, 3.03):
        column(f, x, 0.09, 12.12, 18.19, 0.25)
    pavilon_sign(f)


def doorway(f, x, base, width, height):
    f.opening(x, base, width, height, frame=0.15, depth=0.68, trim="sandstone", infill="door")
    f.ledge(x, base + 0.14, 0.12, height - 0.28, -0.48, "red-iron")
    f.ledge(x, base + height * 0.73, width - 0.30, 0.12, -0.50, "red-iron")
    for s in (-1, 1):
        f.ledge(x + s * width * 0.24, base + 0.16, width * 0.43, 0.46, -0.46, "brick")
        f.ledge(x + s * 0.18, base + 1.02, 0.04, 0.47, -0.43, "copper")
    f.ledge(x, base - 0.12, width + 0.22, 0.15, 0.22, "sandstone")


def basement_joints(f):
    masonry = f.shape.difference(union_all(f.cuts))
    left, _, right, _ = f.shape.bounds
    for z in (2.79, 3.40, 4.01, 4.62):
        f.fill(masonry.intersection(box(left, z, right, z + 0.046)), "joint", 0.025)


def end_front(mesh, north):
    y = north * HALF_LENGTH
    right = (-north, 0)
    profile = [
        (-HALF_WIDTH, -0.5),
        (HALF_WIDTH, -0.5),
        (HALF_WIDTH, 13.43),
        (10.58, 13.43),
        (10.58, 19.91),
        (8.85, 20.05),
        (0, 23.12),
        (-8.85, 20.05),
        (-10.58, 19.91),
        (-10.58, 13.43),
        (-HALF_WIDTH, 13.43),
    ]
    f = elevation(mesh, (0, y), right, profile)
    # Pavements at the two doors are about 248.2 m and 251.4 m above sea level.
    ground = 2.12 if north == 1 else 5.34
    for s in (-1, 1):
        outer, inner = s * 12.23, s * 5.19
        for x, w in [(outer, 2.95), (inner, 3.08)]:
            arch_window(f, x, 6.20, w, 9.16, 0.72)
            sill_panel(f, x, 5.06, w + 0.47)
            f.relief([(x - 0.12, 9.78), (x + 0.12, 9.78), (x + 0.18, 10.06), (x - 0.18, 10.06)], 0.17, "rose")
            if north == 1:
                f.opening(x, 2.83, 1.92, 1.33, frame=0.11, depth=0.29, trim="rose", infill="window")
        for x, w in [(s * 14.79, 0.65), (s * 8.98, 2.73)]:
            pilaster(f, x, w, 3.68, 11.44)
        # A pale framed tablet and a shell hood occupy each broad pier at gallery level.
        x = s * 8.98
        f.ledge(x, 6.53, 1.52, 2.52, 0.23, "sandstone")
        f.ledge(x, 6.70, 1.23, 2.13, 0.27, "cream")
        cap = arc(x, 9.10, 1.81, 0.49)
        f.relief(cap, 0.25, "sandstone")
        f.ledge(x, 8.98, 1.86, 0.14, 0.33, "cream")
        # Narrow arched openings in the high piers beneath the copper turrets.
        arch_window(f, s * 9.02, 14.04, 1.26, 16.12, 0.62, frame=0.14)
        pier = box(s * 9.02 - 1.48, 11.86, s * 9.02 + 1.48, 19.92)
        f.fill(pier.difference(f.cuts[-1]), "rose", 0.035)
        f.ledge(s * 9.02, 13.90, 1.60, 0.14, 0.22, "rose")
        for z in (14.28, 15.25, 16.28, 17.35, 18.44, 19.17):
            for dx in (-0.97, 0.97):
                f.ledge(s * 9.02 + dx, z, 0.92, 0.05, 0.07, "joint")
        f.ledge(s * 12.64, 12.40, 4.50, 0.88, 0.13, "rose")
        f.ledge(s * 12.64, 12.54, 3.90, 0.57, 0.17, "lime")
        f.ledge(s * 12.64, 12.60, 3.65, 0.43, 0.20, "rose")
    # On the uphill side the doors open at main-hall level. Vinohradská enters below the balcony.
    if north == 1:
        arch_window(f, 0, 5.97, 3.97, 9.10, 0.82)
        doorway(f, 0, ground, 3.46, 2.67)
        f.ledge(0, 4.76, 6.35, 0.20, 0.89, "sandstone")
        for x in np.linspace(-2.87, 2.87, 19):
            c = f.lift([(x, 0)], 0.79)[0]
            lathe(
                mesh,
                *c[:2],
                [(4.94, 0.11), (5.07, 0.13), (5.24, 0.095), (5.46, 0.06), (5.64, 0.12)],
                "sandstone",
                6,
            )
        f.ledge(0, 5.64, 6.35, 0.16, 0.89, "sandstone")
    else:
        arch_window(f, 0, ground, 4.04, 8.66, 0.74)
        # Double-leaf entrance under the segmental transom of the same deep opening.
        f.fill(
            box(-1.73, ground + 0.12, 1.73, 7.89),
            "door",
            -0.24,
            (-1.73, ground + 0.12, 3.46, 7.89 - ground - 0.12),
        )
        f.ledge(0, ground + 0.12, 0.105, 2.86, -0.14, "red-iron")
        f.ledge(0, 7.87, 3.52, 0.11, -0.13, "red-iron")
    for x in (-3.06, 3.06):
        f.ledge(x, 3.6, 0.94, 0.9, 0.73, "sandstone")
        column(f, x, 0.61, 4.45, 11.38, 0.29)
        f.ledge(x, 11.33, 1.05, 0.48, 0.94, "brick")
        f.ledge(x, 11.79, 1.16, 0.22, 1.02, "sandstone")
        base = f.lift([(x, 12.01)], 0.68)[0]
        figure(mesh, base, 1.01, 0 if x < 0 else 1, "carved")
    entablature(f, 0, 30.50, 10.96)
    f.ledge(0, 11.67, 6.94, 0.37, 0.86, "sandstone")
    fanlight(f)
    # Moulded pediment, aedicule over the entrance and the crest on the ridge.
    for s in (-1, 1):
        for z, h, d, mat in [
            (19.04, 0.17, 0.19, "brick"),
            (19.21, 0.51, 0.22, "cream"),
            (19.76, 0.18, 0.38, "rose"),
            (19.94, 0.11, 0.44, "slate"),
        ]:
            f.relief([(s * 9.0, z), (0, z + 3.09), (0, z + h + 3.09), (s * 9.0, z + h)], d, mat)
        for k in range(14):
            x = (k + 0.5) * 9 / 14
            f.ledge(s * x, 19.77 + 3.09 * (1 - x / 9) - 0.13, 0.14, 0.16, 0.29, "brick")
    f.ledge(0, 12.0, 2.35, 2.52, 0.54, "lime")
    for x in (-1.04, 1.04):
        f.ledge(x, 12.0, 0.22, 2.55, 0.65, "rose")
    f.relief([(-1.33, 14.43), (1.33, 14.43), (0, 15.34)], 0.66, "brick")
    for rad, depth, mat in [(0.89, 0.68, "rose"), (0.70, 0.71, "cream")]:
        f.relief(
            [
                (rad * math.cos(t), 13.17 + rad * math.sin(t))
                for t in np.linspace(0, math.tau, 28, endpoint=False)
            ],
            depth,
            mat,
        )
    emblem(f, 0, 23.87, 0.98, 0.44)
    basement_joints(f)
    f.bands.extend([(-1, 2.91, "sandstone"), (2.91, 4.62, "rose"), (4.62, 4.91, "brick")])
    f.finish("lime")
    # Short parapet returns give the gable and the acroterion a silhouette from the rear.
    back = elevation(mesh, (0, y - north * 0.43), (north, 0), profile)
    for a, b in zip(profile[2:-1], profile[3:]):
        p = f.lift([a, b])
        mesh.face([p[1], p[0], p[0] - f.normal * 0.43, p[1] - f.normal * 0.43], "slate")
    # Keep the inner skin clear behind the set-back glass and the entrance doors.
    for opening in f.cuts:
        back.cuts.append(Polygon([(-u, z) for u, z in opening.exterior.coords]))
    back.finish("rose")
    emblem(back, 0, 23.87, 0.98, 0.03)


def side_wings(mesh, side):
    right = (0, side)
    outer = 17.55 if side < 0 else 16.50
    half_bay = 6.7 if side < 0 else 5.85
    for end in (-1, 1):
        width = HALF_LENGTH - half_bay
        centre = end * (HALF_LENGTH + half_bay) / 2
        f = wall(mesh, (side * HALF_WIDTH, centre), right, width, -0.5, 12.12)
        pitch = width / 5
        for i in range(5):
            x = (i - 2) * pitch
            arch_window(f, x, 5.63, 2.77, 8.76, 0.70)
            sill_panel(f, x, 4.52, 3.10)
            f.opening(x, 1.30, 1.69, 1.73, frame=0.11, depth=0.34, infill="window", trim="brick")
        for i in range(6):
            pilaster(f, (i - 2.5) * pitch, 0.64, 3.70, 11.02)
        entablature(f, 0, width + 0.04, 10.96)
        basement_joints(f)
        f.bands.extend([(-1, 1.38, "sandstone"), (1.38, 3.76, "rose"), (3.76, 4.34, "brick")])
        f.finish("lime")
        # Short balustraded attics above the bays nearest each street corner.
        sx = side * end * (width / 2 - 2.60)
        f.ledge(sx, 11.80, 5.21, 1.45, 0.17, "rose")
        f.ledge(sx, 12.12, 4.77, 0.89, 0.23, "lime")
        f.ledge(sx, 12.21, 4.54, 0.70, 0.25, "rose")
        emblem(f, sx, 12.92, 0.76, 0.32)
    profile = [(-half_bay, -0.5), (half_bay, -0.5), (half_bay, 12.03), (0, 15.46), (-half_bay, 12.03)]
    f = elevation(mesh, (side * outer, 0), right, profile)
    for i in (-1, 0, 1):
        x = i * half_bay * 0.64
        arch_window(f, x, 5.63, 2.63, 8.76, 0.68)
        sill_panel(f, x, 4.47, 2.86)
    # The projecting bay has its own street-level access on the Budečská side.
    if side < 0:
        doorway(f, 0, 2.65, 2.63, 2.72)
        for x in (-4.2, 4.2):
            f.opening(x, 2.51, 1.62, 1.20, infill="window", trim="rose")
    for i in range(4):
        pilaster(f, (i - 1.5) * half_bay * 0.60, 0.76, 3.70, 11.0)
    entablature(f, 0, 2 * half_bay + 0.14, 11.02)
    f.ledge(0, 11.91, 2 * half_bay, 1.22, 0.13, "rose")
    for x in (-half_bay * 0.61, half_bay * 0.61):
        f.ledge(x, 12.11, half_bay * 0.67, 0.70, 0.22, "lime")
    emblem(f, 0, 13.50, 1.41, 0.29)
    f.bands.extend([(-1, 1.38, "sandstone"), (1.38, 3.76, "rose"), (3.76, 4.34, "brick")])
    f.finish("lime")
    for s in (-1, 1):
        ret = wall(
            mesh, (side * (HALF_WIDTH + outer) / 2, s * half_bay), (-s, 0), outer - HALF_WIDTH, -0.5, 12.12
        )
        ret.bands.extend([(-1, 1.38, "sandstone"), (1.38, 3.76, "rose")])
        ret.finish("lime")
        entablature(ret, 0, outer - HALF_WIDTH, 11.02)
    # Seven structural fields of the upper nave; four narrow steel sashes in each.
    f = wall(mesh, (side * NAVE, 0), right, 2 * HALF_LENGTH, 14.74, EAVES)
    pitch = (2 * HALF_LENGTH - 4.9) / 7
    for i in range(7):
        x = (i - 3) * pitch
        f.opening(x, 15.46, pitch - 0.22, 4.29, frame=0.12, depth=0.22, infill="clerestory", trim="ridge")
        for k in (-1, 0, 1):
            f.ledge(x + k * pitch / 4, 15.56, 0.075, 4.04, -0.11, "slate")
        f.ledge(x, 17.92, pitch - 0.41, 0.12, -0.10, "ridge")
    f.ledge(0, 19.82, 2 * HALF_LENGTH, 0.26, 0.23, "slate")
    f.finish("ridge")


def roof(mesh):
    # Standing seams run down each pitch. A ridge cap covers the meeting of the sheets.
    for side in (-1, 1):
        for inner, outer, high, low in [
            (0, NAVE + 0.19, RIDGE, EAVES),
            (NAVE, HALF_WIDTH + 0.12, 15.43, 12.03),
        ]:
            x0, x1 = side * inner, side * outer
            for a, b in zip(np.linspace(-30.8, 30.8, 13)[:-1], np.linspace(-30.8, 30.8, 13)[1:]):
                points = [(x0, a, high), (x1, a, low), (x1, b, low), (x0, b, high)]
                if side < 0:
                    points.reverse()
                mesh.face(points, "rolled-metal")
        # A transverse gable over each projecting bay joins the aisle slope in two valleys.
        tip = 17.64 if side < 0 else 16.59
        half = 6.7 if side < 0 else 5.85
        for end in (-1, 1):
            pts = [
                (side * tip, 0, 15.56),
                (side * tip, end * half, 12.08),
                (side * HALF_WIDTH, end * half, 12.08),
                (side * NAVE, 0, 15.56),
            ]
            if np.cross(np.subtract(pts[1], pts[0]), np.subtract(pts[2], pts[0]))[2] < 0:
                pts.reverse()
            mesh.face(pts, "roof")
        for y in (-25.5, 25.9):
            x = side * 3.27
            z = RIDGE - (RIDGE - EAVES) * 3.27 / (NAVE + 0.19)
            verts = [
                (x + u, y + v, z + 0.065 - side * u * (RIDGE - EAVES) / (NAVE + 0.19))
                for u, v in rect(0, 0, 1.76, 1.22)
            ]
            mesh.face(verts, "clerestory")
    rod(mesh, (0, -30.8, RIDGE), (0, 30.8, RIDGE), 0.095, "ridge", 8)
    for x in (-11.6, 11.5):
        lathe(mesh, x, -22.3, [(13.74, 0.22), (14.77, 0.17), (14.85, 0.30), (14.98, 0.20)], "slate", 8)


def turret(mesh, x, y):
    # Square vent lantern with round louvres; the copper cap has curved hips and a ball finial.
    for n, r in [((0, -1), (1, 0)), ((1, 0), (0, 1)), ((0, 1), (-1, 0)), ((-1, 0), (0, -1))]:
        # At the gable, the masonry plate already contains the recessed narrow sash.
        bottom = 17.68 if n[1] * y > 0 else 14.15
        f = wall(mesh, (x + 1.32 * n[0], y + 1.32 * n[1]), r, 2.64, bottom, 22.72)
        for dx in (-0.99, 0.99):
            f.ledge(dx, 20.22, 0.21, 2.19, 0.10, "rose")
        circle = arc(0, 21.37, 1.37, 0.685)
        circle = np.vstack((circle, 2 * np.array([0, 21.37]) - circle[1:-1]))
        inside = (circle - [0, 21.37]) * 0.78 + [0, 21.37]
        f.cuts.append(Polygon(circle))
        f.strip(circle, inside, 0.14, 0.12, "lime")
        f.strip(inside, inside, 0.12, -0.19, "brick")
        f.fill(Polygon(inside), "dark", -0.19)
        for z in np.arange(20.96, 21.85, 0.14):
            f.fill(Polygon(inside).intersection(box(-1, z, 1, z + 0.056)), "red-iron", -0.06)
        for z, h, d, mat in [
            (19.80, 0.14, 0.22, "brick"),
            (19.94, 0.18, 0.27, "slate"),
            (22.49, 0.18, 0.19, "cream"),
            (22.67, 0.17, 0.27, "slate"),
        ]:
            f.ledge(0, z, 2.70, h, d, mat)
        f.finish("rose")
    # Rounded square copper cap, flared lower edge and an elongated ornamental pear at its apex.
    profile = [
        (22.84, 1.48),
        (23.05, 1.29),
        (23.31, 1.12),
        (23.80, 0.98),
        (24.14, 0.86),
        (24.37, 0.63),
        (24.48, 0.29),
    ]
    for (z, w), (h, v) in zip(profile, profile[1:]):
        lo, hi = rect(x, y, 2 * w, 2 * w), rect(x, y, 2 * v, 2 * v)
        for i in range(4):
            j = (i + 1) % 4
            mesh.face([(*lo[i], z), (*lo[j], z), (*hi[j], h), (*hi[i], h)], "copper")
            rod(mesh, (*lo[i], z), (*hi[i], h), 0.038, "ridge", 5)
    lathe(
        mesh,
        x,
        y,
        [
            (24.46, 0.32),
            (24.59, 0.23),
            (24.74, 0.12),
            (24.88, 0.21),
            (25.15, 0.24),
            (25.38, 0.13),
            (25.49, 0.065),
            (25.62, 0.13),
            (25.72, 0.055),
            (26.40, 0),
        ],
        "copper",
        12,
    )


def decorate(f, index, kind, ring, ident):
    # The shallow covered service entrance on U Tržnice is a separate survey solid.
    if index == 15:
        f.finish("roof")
    elif 16 <= index <= 23:
        left, bottom, right, top = f.shape.bounds
        if index == 22:
            for x in np.linspace(left + 1.86, right - 1.86, 3):
                f.opening(x, 3.14, 2.61, 2.64, frame=0.12, depth=0.27, infill="door", trim="sandstone")
        f.bands.append((5.98, 6.70, "sandstone"))
        f.finish("rose")


def finish(mesh):
    for side in (-1, 1):
        end_front(mesh, side)
        side_wings(mesh, side)
        for x in (-8.95, 8.95):
            turret(mesh, x, side * 29.84)
    roof(mesh)


if __name__ == "__main__":
    print(json.dumps(build(SITE, textures(), square_crs()), separators=(",", ":")))
