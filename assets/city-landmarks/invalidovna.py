"""Invalidovna, Karlín. Rebuild only this site with the pipeline Python.

CityGML _71975 supplies the four wings and their intersecting roofs. Coordinates
are metres along the north façade, towards the park, and above the 184 m datum.
"""

import math

if __name__ == "__main__":
    import json

    from build import build
    from craft import square_crs

import numpy as np
from craft import Atlas, lathe, rect, rod
from masonry import Plane, arch
from materials import SCALE
from PIL import Image, ImageDraw
from shapely.geometry import Point, Polygon, box

SITE = ("invalidovna", "Invalidovna", "5-1", [71975], (-285.0, 3923.0), 18.0, 184.0)
COPYRIGHT = "CityGML © IPR Praha, CC BY 4.0. Passage © OpenStreetMap contributors. Exterior and materials: Streets of Prague."
GATE_X = 8.45
HALF_GATE = 1.77
FOUNTAIN = (8.3, 1.65)


def textures():
    rng = np.random.default_rng(71975)
    y, x = np.indices((192, 192))
    # Staggered courses of plain clay tiles with rounded tails.
    row = y // 12
    u = (x + 6 * (row % 2)) % 12
    tail = 11 - ((u - 5.5) / 4.6) ** 2
    variation = rng.normal(0, 5, (16, 16))[row, ((x + 6 * (row % 2)) // 12) % 16]
    light = variation + rng.normal(0, 3, x.shape) - 25 * (y % 12 > tail) - 17 * (u == 0) + 7 * (u == 2)
    clay = Image.fromarray(np.uint8(np.clip((171, 90, 66) + light[:, :, None], 0, 255)))
    SCALE["invalidovna-tile"] = (3.15, 2.85)

    images = {"invalidovna-tile": clay}
    for name, rows, cols in [("sash", 4, 2), ("grille", 8, 4)]:
        w, h = 88, 132
        v, u = np.indices((h, w))
        light = (1 - v / h) * 21 + 9 * np.sin(2 * u / w + v / h) + 4 * (u > w / 2)
        im = Image.fromarray(np.uint8((61, 71, 72) + light[:, :, None]))
        d = ImageDraw.Draw(im)
        for i in range(cols + 1):
            xx = round((w - 1) * i / cols)
            d.line((xx, 0, xx, h), fill=(142, 128, 99), width=4 if i * 2 == cols else 2)
        for j in range(rows + 1):
            yy = round((h - 1) * j / rows)
            d.line((0, yy, w, yy), fill=(160, 144, 116), width=4 if j * 2 == rows else 2)
        d.rectangle((0, 0, w - 1, h - 1), outline=(104, 87, 67), width=3)
        images[name] = im
    # The black dial has a gilt minute track, Roman hour marks and two hands.
    im = Image.new("RGB", (192, 192), (40, 40, 40))
    d = ImageDraw.Draw(im)
    d.ellipse((4, 4, 187, 187), outline=(218, 183, 108), width=4)
    strokes = {
        "I": [((0, -8), (0, 8))],
        "V": [((-3, 8), (0, -8)), ((0, -8), (3, 8))],
        "X": [((-3, 8), (3, -8)), ((3, 8), (-3, -8))],
    }
    for i, roman in enumerate(("XII", "I", "II", "III", "IIII", "V", "VI", "VII", "VIII", "IX", "X", "XI")):
        angle = math.tau * i / 12
        radial = np.array([math.sin(angle), -math.cos(angle)])
        tangent = np.array([math.cos(angle), math.sin(angle)])
        for j, char in enumerate(roman):
            base = 95.5 + radial * 70 + tangent * (j - (len(roman) - 1) / 2) * 7

            for stroke in strokes[char]:
                endpoints = [tuple(base + tangent * u + radial * v) for u, v in stroke]
                d.line(endpoints, fill=(229, 198, 129), width=3)
    d.line([(66, 75), (96, 96), (118, 47)], fill=(232, 196, 115), width=4)
    images["dial"] = im
    return Atlas(
        512,
        images,
        {
            "salmon": (201, 140, 123),
            "rose": (190, 133, 119),
            "court": (210, 156, 142),
            "lime": (235, 222, 194),
            "cream": (219, 205, 178),
            "sandstone": (174, 159, 134),
            "trophy": (189, 182, 161),
            "lead": (101, 105, 99),
            "ridge": (149, 83, 62),
            "shade": (152, 134, 117),
            "basin": (158, 156, 140),
            "iron": (75, 79, 73),
        },
    )


def coordinate(face, x=None, y=None):
    """Horizontal plane coordinate where the elevation crosses a model grid line."""
    axis, value = (0, x) if x is not None else (1, y)
    return (value - face.origin[axis]) / face.right[axis]


def window(f, x, z, w, h, style="square", grille=False, hood=False, trim="cream"):
    if not f.opening(
        x, z, w, h, style=style, trim=trim, frame=0.115, depth=0.22, infill="grille" if grille else "sash"
    ):
        return
    f.ledge(x, z - 0.085, w + 0.16, 0.12, 0.17, trim)
    if hood:
        top = z + h
        f.relief(
            [
                (x - w * 0.64, top + 0.23),
                (x - w * 0.62, top + 0.39),
                (x, top + 0.61),
                (x + w * 0.62, top + 0.39),
                (x + w * 0.64, top + 0.23),
            ],
            0.19,
            trim,
        )


def passage_profile(x, half=HALF_GATE):
    return arch(x, 0.8, half * 2, 6.25, "round")


def gate(f):
    x = coordinate(f, x=GATE_X)
    inside = passage_profile(x)
    f.cuts.append(Polygon(inside))
    outer = passage_profile(x, HALF_GATE + 0.25)
    outer[2:, 1] += 0.24
    f.strip(outer, inside, 0.17, 0.17, "cream")
    f.strip(outer, outer, 0, 0.17, "lime")
    f.strip(inside, inside, 0.17, -0.02, "sandstone")
    f.relief([(x - 0.22, 6.91), (x + 0.22, 6.91), (x + 0.33, 7.44), (x - 0.33, 7.44)], 0.25, "lime")


def pediment(f, x, base, half, rise, clock=False):
    for depth, bottom, top, width, material in [
        (0.21, base, base + rise, half, "cream"),
        (0.25, base + 0.16, base + rise - 0.30, half - 0.92, "salmon"),
    ]:
        f.relief([(x - width, bottom), (x + width, bottom), (x, top)], depth, material)
    for sign in (-1, 1):
        a, b = x + sign * half, x
        f.relief([(a, base), (b, base + rise), (b, base + rise + 0.23), (a, base + 0.23)], 0.42, "lime")
    f.ledge(x, base - 0.17, half * 2 + 0.24, 0.22, 0.38, "lime")
    if clock:
        centre = np.array([x, base + rise * 0.44])
        circle = np.array([(math.cos(a), math.sin(a)) for a in np.linspace(0, math.tau, 41)[:-1]])
        f.relief(centre + circle * 0.99, 0.37, "cream")
        f.fill(Polygon(centre + circle * 0.85), "dial", 0.39, (*list(centre - 0.85), 1.70, 1.70))


def trophy(mesh, x, y, z, scale):
    # Carved military trophies on the attic. The poles and folded standards
    # lean out from a cuirass, leaving sky between their silhouettes.
    def p(a, b, h):
        return np.array([x + a * scale, y + b * scale, z + h * scale])

    mesh.box(*p(-0.34, -0.24, 0)[:2], *p(0.34, 0.24, 0)[:2], z, z + 0.25 * scale, "sandstone")
    lathe(
        mesh,
        x,
        y,
        [
            (z + h * scale, r * scale)
            for h, r in [
                (0.20, 0.24),
                (0.48, 0.16),
                (0.60, 0.24),
                (0.91, 0.34),
                (1.04, 0.22),
                (1.19, 0.12),
                (1.37, 0.19),
                (1.46, 0.06),
            ]
        ],
        "trophy",
        8,
    )
    for sign in (-1, 1):
        root, tip = p(sign * 0.12, 0, 0.49), p(sign * 0.49, -0.05, 1.92)
        rod(mesh, root, tip, 0.037 * scale, "trophy", 5)
        flag = [
            p(sign * 0.43, -0.05, 1.70),
            p(sign * 0.80, 0.01, 1.44),
            p(sign * 0.58, 0.07, 1.09),
            p(sign * 0.70, 0.01, 0.95),
            p(sign * 0.31, -0.03, 1.22),
        ]
        for a, b in zip(flag, flag[1:] + flag[:1]):
            crest = p(sign * 0.54, -0.14, 1.39)
            mesh.face([a, b, crest], "trophy")
            mesh.face([crest, b, a], "trophy")


def north(f):
    a, _, b, _ = f.shape.bounds
    gate(f)
    # The raised attic over each of the two five-bay projections stands behind
    # the triangular frontispiece. The eastern one carries the clock and arch.
    for centre in (GATE_X, -32):
        x = coordinate(f, x=centre)
        attic = arch(x, 17.13, 23.1, 3.54, "square")
        f.relief(attic, 0.08, "cream", back=-0.38)
        f.mesh.face(f.lift(attic[::-1], -0.38), "cream")
        f.ledge(x, 20.56, 23.54, 0.27, 0.25, "lime")
        pediment(f, x, 17.27, 8.0, 2.95, clock=centre == GATE_X)
        for offset in (-11.4, -7.0, -2.35, 2.35, 7.0, 11.4):
            f.ledge(x + offset, 17.45, 0.64, 3.20, 0.17, "lime")
            foot = f.lift([(x + offset, 20.84)], -0.04)[0]
            trophy(f.mesh, *foot, 1.02)
    # Set the middle bay exactly on the mapped passage. The second projection
    # has its own bay centre on the western pediment.
    groups = [(-67.2, -44.0, 5), (-43.85, -20.15, 5), (-20.0, -3.3, 4), (-3.2, 20.1, 5), (20.2, 61.65, 10)]
    for left, right, count in groups:
        for i in range(count):
            u = left + (i + 0.5) * (right - left) / count
            x = coordinate(f, x=u)
            if abs(u - GATE_X) > 2.0:
                window(f, x, 2.18, 1.55, 3.05, grille=True)
                f.ledge(x, 5.77, 2.25, 0.18, 0.23, "lime")
                for sign in (-1, 1):
                    f.relief(
                        [(x + sign * 0.44, 5.30), (x + sign * 0.70, 5.73), (x + sign * 0.38, 5.73)], 0.16, "cream"
                    )
            window(f, x, 8.03, 1.62, 2.92, hood=True, trim="lime")
            window(f, x, 12.42, 1.59, 2.32, trim="lime")
            f.ledge(x, 14.78, 1.85, 0.13, 0.14, "lime")
            if i < count - 1 or right < 60:
                pil = coordinate(f, x=u + (right - left) / count * 0.5)
                f.ledge(pil, 7.42, 0.84, 9.42, 0.12, "lime")
                f.ledge(pil, 16.56, 1.08, 0.32, 0.20, "cream")
    for z in np.arange(2.7, 7.04, 0.50):
        # Rustication courses stop at the embrasures; a full-width stripe
        # across the cut would otherwise hang in front of the portal.
        zone = box(a, z, b, z + 0.027).difference(
            Polygon(passage_profile(coordinate(f, x=GATE_X), HALF_GATE + 0.27))
        )
        for cut in f.cuts:
            if cut.bounds[1] < z + 0.03 and cut.bounds[3] > z:
                zone = zone.difference(cut.buffer(0.12))
        f.fill(zone, "sandstone", 0.006)
    f.bands = [(-1, 2.04, "sandstone"), (2.04, 7.55, "cream")]
    for z, h, d in [(7.30, 0.26, 0.23), (7.56, 0.11, 0.32), (16.81, 0.16, 0.22), (17.01, 0.31, 0.32)]:
        f.ledge((a + b) / 2, z, b - a, h, d, "lime")
    f.finish("salmon")


def arcade_bay(f, x, span, upper, tall):
    # Blocked-in Baroque arcades have windows in the recessed backing wall.
    # The piers, imposts and keystones still project from it.
    w = span * 0.80
    crown = 7.20 if not upper else 14.58
    base = 1.48 if not upper else 8.07
    outline = arch(x, base, w, crown - base, "round")
    shape = Polygon(outline)
    if not f.shape.covers(shape) or any(c.intersects(shape) for c in f.cuts):
        return
    f.cuts.append(shape)
    f.strip(outline, outline, 0, -0.28, "sandstone")
    back = Plane(f.mesh, f.lift(outline, -0.28))
    # Plane picks its first corner as horizontal origin.
    cx = back.flat(f.lift([(x, base)], -0.28))[0, 0]
    if tall:
        window(back, cx, base + 0.64, 1.75, crown - base - 1.10, "round", grille=not upper)
    else:
        window(back, cx, base + 0.67, 1.42, 1.92)
        window(back, cx, crown - 1.52, 1.43, 1.15)
    back.finish("court")
    spring = crown - w * 0.5
    for side in (-1, 1):
        f.ledge(x + side * (w + span) * 0.25, spring - 0.13, (span - w) * 0.50 + 0.06, 0.18, 0.13, "cream")
    f.relief(
        [(x - 0.18, crown - 0.14), (x + 0.18, crown - 0.14), (x + 0.29, crown + 0.29), (x - 0.29, crown + 0.29)],
        0.11,
        "cream",
    )


def elevation(f, index):
    a, low, b, top = f.shape.bounds
    width = b - a
    if top - low < 5 or low > 3.0 or width < 2.8:
        f.finish("court")
        return
    street_wing = index in (78, 79, 88, 90)
    court = index in (39, 40, 41, 82, 83, 84, 85, 98, 101, 103)
    if index == 83:
        gate(f)
    count = max(1, round(width / (4.7 if street_wing else 4.0)))
    span = width / count
    for i in range(count):
        x = a + (i + 0.5) * span
        if index == 83 and abs(x - coordinate(f, x=GATE_X)) < 3:
            continue
        # The exposed gable ends are almost blind.
        if index in (27, 31, 90) and i not in (0, count - 1):
            continue
        if street_wing:
            window(f, x, 2.35, 1.40, 2.95, grille=True)
            window(f, x, 8.0, 1.48, 2.66, hood=True)
            window(f, x, 12.7, 1.46, 2.13)
        else:
            tall = i % 4 == 1
            arcade_bay(f, x, span, False, tall)
            if index in (26, 32, 39, 41):
                arcade_bay(f, x, span, True, tall)
            else:
                window(f, x, 8.6, 1.35, 1.99)
                window(f, x, 12.10, 1.31, 1.71)
    eave = 17.31 if street_wing or index in (82, 83, 84, 85, 98, 101, 103) else 15.10
    for z, h, d, mat in [
        (7.49, 0.18, 0.14, "cream"),
        (eave - 0.33, 0.14, 0.18, "cream"),
        (eave - 0.17, 0.17, 0.24, "sandstone"),
    ]:
        f.ledge((a + b) / 2, z, width + 0.005, h, d, mat)
    f.bands = [(-1, 2.02, "sandstone"), (2.02, 7.42, "rose" if not street_wing else "cream")]
    f.finish("court" if court else "salmon")


def decorate(f, index, kind, ring, ident):
    if kind == 1:
        if not hasattr(f.mesh, "invalidovna_roofs"):
            f.mesh.invalidovna_roofs = []
        f.mesh.invalidovna_roofs.append((Polygon(ring[:, :2]), ring[0], f.normal))
        f.finish("lead" if 106 <= index <= 109 or 125 <= index <= 129 else "invalidovna-tile")
    elif index == 89:
        north(f)
    elif index == 4:
        # The west façade has a sculpted central trophy on its pediment.
        x = coordinate(f, y=1.49)
        f.finish("rose")
        pediment(f, x, 15.10, 7.72, 3.60)
        trophy(f.mesh, *f.lift([(x, 18.86)], 0.15)[0], 1.50)
    elif index == 26:
        elevation(f, index)
        for y in (-6.15, -3.31, 6.40, 9.10):
            x = coordinate(f, y=y)
            f.ledge(x, 2.0, 0.73, 12.6, 0.24, "rose")
            f.ledge(x, 14.26, 1.04, 0.42, 0.33, "cream")
    else:
        elevation(f, index)


def finish(mesh):
    # The arch profiles at both façades bound one unobstructed vaulted passage.
    # At the south end it runs beside the surveyed projection into the courtyard.
    profile = passage_profile(GATE_X)

    def vault_end(p, front):
        x, z = p
        y = 59.43 + 0.00485 * x if front else 38.94 - 0.01648 * x
        return [x, y, z]

    for i in range(1, len(profile)):
        a, b = profile[i], profile[(i + 1) % len(profile)]
        mesh.face([vault_end(a, False), vault_end(b, False), vault_end(b, True), vault_end(a, True)], "cream")
    # Stacks sit just below the main ridges, grouped in pairs around former
    # flues. Use the surveyed pitch, rather than a single common base height.
    stacks = [(x, 47.48) for x in (-62, -46, -26, -8, 8, 27, 42, 58)]
    stacks += [(x, -44.0) for x in (-29, -13, 4, 22, 43)]
    stacks += [(x, y) for x in (-32.4, 49.5) for y in (-38, -18, 1, 18, 31)]
    for i, (x, y) in enumerate(stacks):
        for dx in (0, 1.46) if i % 3 == 1 else (0,):
            cx = x + dx
            centre = np.array([cx, y])
            z = max(
                origin[2] - np.dot(centre - origin[:2], normal[:2]) / normal[2]
                for outline, origin, normal in mesh.invalidovna_roofs
                if outline.covers(Point(cx, y))
            )
            mesh.box(cx - 0.47, y - 0.35, cx + 0.47, y + 0.35, z - 1.55, z + 1.50, "cream")
            mesh.box(cx - 0.56, y - 0.44, cx + 0.56, y + 0.44, z + 1.49, z + 1.62, "sandstone")
            mesh.box(cx - 0.33, y - 0.22, cx + 0.33, y + 0.22, z + 1.62, z + 1.64, "shade")
    # Square stone basin and cast bowl at the crossing of the courtyard paths.
    x, y = FOUNTAIN
    curb = rect(x, y, 3.7, 3.7)
    for a, b in zip(curb, np.roll(curb, -1, axis=0)):
        mid = (a + b) * 0.5
        w, d = (3.76, 0.18) if abs(a[1] - b[1]) < 0.01 else (0.18, 3.76)
        mesh.box(mid[0] - w / 2, mid[1] - d / 2, mid[0] + w / 2, mid[1] + d / 2, 1.8, 2.49, "basin")
    mesh.box(x - 0.4, y - 0.4, x + 0.4, y + 0.4, 1.92, 2.88, "basin")
    lathe(
        mesh,
        x,
        y,
        [
            (2.88, 0.32),
            (3.00, 0.31),
            (3.22, 0.14),
            (3.53, 0.21),
            (3.72, 0.42),
            (3.86, 0.94),
            (4.00, 1.10),
            (4.055, 1.07),
            (3.96, 0.79),
            (3.85, 0.22),
            (3.84, 0.045),
        ],
        "iron",
        28,
    )
    lathe(mesh, x, y, [(3.84, 0.08), (4.13, 0.055), (4.24, 0.09)], "basin", 10)
    path = rect(GATE_X, 49.05, HALF_GATE * 2, 24.6)
    walls = [[rect(GATE_X + sign * (HALF_GATE + 0.78), 49.13, 1.56, 20.45).tolist()] for sign in (-1, 1)]
    return {"walkingFloor": {"pavement": [[path.tolist()]], "walls": [*walls, [curb.tolist()]]}}


if __name__ == "__main__":
    print(json.dumps(build(SITE, textures(), square_crs()), separators=(",", ":")))
