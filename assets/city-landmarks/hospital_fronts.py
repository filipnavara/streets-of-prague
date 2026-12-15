"""Entrance details in wall coordinates. The Krč gate spans the public drive."""

import math
from pathlib import Path

import numpy as np
from craft import rect, rod
from masonry import Plane, arch
from PIL import Image, ImageDraw, ImageFont
from shapely import union_all
from shapely.geometry import Polygon, box

# Sign background and lettering, width of the recess, number of glazed leaves.
FRONTS = {
    "vfn": ((219, 218, 206), (51, 56, 60), 2.62, 2),
    "na-frantisku": ((82, 76, 69), (251, 209, 102), 3.5, 4),
    "motol": ((31, 79, 148), (255, 255, 255), 10.8, 8),
    "vinohrady-hospital": ((47, 56, 51), (255, 246, 211), 1.75, 1),
    "bulovka": ((19, 82, 147), (253, 252, 239), 3.6, 4),
    "thomayerova": ((241, 238, 222), (42, 71, 107), 0, 0),
    "na-homolce": ((49, 53, 56), (231, 231, 222), 9.35, 8),
    "uvn": ((244, 245, 236), (45, 83, 115), 5.5, 4),
}


def details(name, images, font):
    if name == "na-frantisku":
        door = Image.new("RGB", (144, 256), (85, 48, 30))
        d = ImageDraw.Draw(door)
        for y in (10, 92, 174):
            for i, c in [(0, "#40231a"), (4, "#9f6b49"), (9, "#542d1f")]:
                d.rectangle((10 + i, y + i, 134 - i, y + 73 - i), outline=c, width=3)
            for r, c in [(29, "#40251d"), (24, "#a07149"), (21, "#283339")]:
                d.regular_polygon((72, y + 36, r), 8, fill=c)
        images["oak"] = door
    if name == "thomayerova":
        im = Image.new("RGB", (128, 128), "#ebe8d8")
        d = ImageDraw.Draw(im)
        d.ellipse((6, 6, 122, 122), outline="#344679", width=3)
        d.text((64, 62), "H", anchor="mm", fill="#344679", font=font.font_variant(size=86))
        images["emblem"] = im
    for site, word in [
        ("uvn", "CH2"),
        ("motol", "DOSPĚLÍ"),
        ("vinohrady-hospital", "ŠROBÁROVA"),
        ("bulovka", "3"),
    ]:
        if site == name:
            im = Image.new("RGB", (256, 88), (156, 41, 38) if site == "vinohrady-hospital" else (33, 79, 137))
            d = ImageDraw.Draw(im)
            d.rectangle((3, 3, 252, 84), outline="white", width=2)
            d.text(
                (128, 44),
                word,
                anchor="mm",
                font=font.font_variant(size=min(56, int(230 / font.getlength(word) * font.size))),
                fill="white",
            )
            images["wayfinding"] = im


def iron_letters(f, x):
    # Cut the letter outlines out of the sky like the open iron arch at Šrobárova.
    font = ImageFont.truetype(
        str(Path(__file__).resolve().parents[2] / "trailer/media/DMSans-Medium.ttf"), 36
    )
    for title, width, base, rise in [
        ("FAKULTNÍ NEMOCNICE", 6.53, 4.76, 1.53),
        ("KRÁLOVSKÉ VINOHRADY", 4.54, 4.42, 0),
    ]:
        l, t, r, b = font.getbbox(title)
        im = Image.new("1", (r - l, b - t))
        ImageDraw.Draw(im).text((-l, -t), title, font=font, fill=1)
        runs = []
        for j, row in enumerate(np.array(im, dtype=int)):
            for a, c in np.flatnonzero(np.diff(np.pad(row, 1))).reshape(-1, 2):
                runs.append(box(a, im.height - j - 1, c, im.height - j))
        shapes = union_all(runs).buffer(0.55).buffer(-0.55).simplify(0.72)

        def curve(ring, width=width, base=base, rise=rise, pixels=im.width):
            u, v = np.asarray(ring.coords).T
            u = (u / pixels - 0.5) * width
            return np.column_stack((x + u, base + rise * (1 - (2 * u / width) ** 2) + v * width / pixels))

        for letter in shapes.geoms:
            outline = Polygon(curve(letter.exterior), [curve(h) for h in letter.interiors])
            f.fill(outline, "iron", 0.22)
            for ring in [outline.exterior, *outline.interiors]:
                pts = np.array(ring.coords[:-1])
                f.strip(pts, pts, 0.22, 0.186, "iron")


def entrance(f, x, name):
    _, _, w, n = FRONTS[name]

    def panel(dx, z, width, h, depth, key):
        f.mesh.face(f.lift(arch(x + dx, z, width, h, "square"), depth), key)

    def beam(dx, z, width, h, depth, key, back=0):
        f.relief(arch(x + dx, z, width, h, "square"), depth, key, back)

    def pole(a, b, r, key):
        rod(f.mesh, f.lift([x + a[0], a[1]], a[2]), f.lift([x + b[0], b[1]], b[2]), r, key, 10)

    def sign(z, width, h, depth):
        beam(0, z, width, h, depth, "accent", depth - 0.14)
        panel(0, z, width - 0.03, h - 0.02, depth + 0.012, "entrance-sign")

    lodge = name == "vinohrady-hospital"
    wood = name in ("vfn", "na-frantisku")
    trim = (
        "oak-frame" if wood else "cream" if lodge else "umber-metal" if name == "na-homolce" else "aluminium"
    )
    if lodge:
        f.opening(x - 1.42, 0.97, 1.65, 2.32, trim="ivory-render", infill="pane1")
        f.opening(x + 1.44, 0.97, 1.58, 2.32, trim="ivory-render", infill="dedication")
        for dx in (-3.12, 0, 3.12):
            beam(dx, 0.19, 0.52, 3.55, 0.18, "ivory-render")
            beam(dx, 3.46, 0.75, 0.19, 0.25, "cream")
        beam(0, -0.08, 6.98, 0.45, 0.21, "carving")
        beam(0, 3.64, 7.23, 0.31, 0.31, "cream")
        beam(0, 3.95, 7.39, 0.14, 0.4, "carving")
        beam(0, 4.09, 7.45, 0.09, 0.43, "lead")
        for side in (-1, 1):
            beam(3.12 * side, 4.18, 0.52, 0.24, 0.31, "carving")
            pole((3.12 * side, 4.43, 0.17), (3.12 * side, 4.55, 0.17), 0.16, "iron")
        for a, b in zip(np.linspace(-3.48, 3.48, 33)[:-1], np.linspace(-3.48, 3.48, 33)[1:]):
            for offset in (-0.03, 0.54):
                pole(
                    (a, 6.29 + offset - 1.53 * (a / 3.265) ** 2, 0.16),
                    (b, 6.29 + offset - 1.53 * (b / 3.265) ** 2, 0.16),
                    0.037,
                    "iron",
                )
        for dx in (-2.45, 2.45):
            pole((dx, 4.16, 0.16), (dx, 5.40, 0.16), 0.04, "iron")
        for z in (4.39, 4.77):
            pole((-2.5, z, 0.16), (2.5, z, 0.16), 0.026, "iron")
        iron_letters(f, x)
        f.finish("butter-render")
        return
    top = 2.75 if name == "na-homolce" else 2.84
    cut = arch(x, 0.12, w, top - 0.12, "square")
    if not f.shape.covers(Polygon(cut)):
        raise ValueError(f"{name}: opening outside survey wall")
    f.cuts.append(Polygon(cut))
    depth = -0.72 if wood else -0.49
    f.strip(cut, cut, 0, depth, "sandstone" if wood else "fascia")
    for j in range(n):
        dx = (j + 0.5 - n / 2) * w / n
        sill = 0.12
        panel(dx, sill, w / n, top - sill, depth, "oak" if name == "na-frantisku" else "entry-glass")
        beam(dx - w / n / 2, sill, 0.077, top - sill, depth + 0.09, trim, depth)
    beam(w / 2, 0.12, 0.08, top - 0.12, depth + 0.09, trim, depth)
    beam(0, 0.01, w + 0.22, 0.11, 0.31, "granite", depth)
    if name != "na-frantisku":
        beam(0, 2.25, w, 0.10, depth + 0.1, trim, depth)
    if wood:
        for side in (-1, 1):
            pole((side * 0.17, 0.91, depth + 0.14), (side * 0.17, 1.52, depth + 0.14), 0.036, "gold")
    if name == "na-frantisku":
        for side in (-1, 1):
            dx = side * 2.35
            beam(dx, 0.01, 0.95, 0.46, 1.09, "granite")
            beam(dx, 0.46, 0.66, 3.11, 2.88, "pink-stone", 2.22)
            beam(dx, 0.02, 0.94, 0.46, 3.05, "carving", 2.08)
            beam(dx, 0.45, 0.76, 2.95, 0.28, "pink-stone")
            for z, width in [(0.47, 0.84), (3.27, 0.82), (3.42, 1.02)]:
                beam(dx, z, width, 0.15, 2.55 + width / 2, "pink-stone", 2.55 - width / 2)
        beam(0, 2.84, 3.5, 0.75, 0.03, "sandstone")
        beam(0, 3.49, 6.06, 0.71, 3.05, "pink-stone")
        sign(3.54, 5.55, 0.6, 3.075)
        for dx in np.arange(-2.87, 3.01, 0.36):
            beam(dx, 4.15, 0.17, 0.19, 3.21, "carving", 2.94)
        beam(0, 4.33, 6.44, 0.21, 3.26, "carving")
        beam(0, 4.54, 6.53, 0.08, 3.31, "lead")
    elif name == "vfn":
        # The taller gate to the right of the pedestrian door has an iron grille.
        f.opening(x + 4.32, 0.08, 3.54, 4.52, frame=0.15, trim="cream", depth=0.46, infill="recess")
        for u in np.linspace(2.77, 5.87, 18):
            pole((u, 0.15, -0.15), (u, 4.34, -0.15), 0.027, "iron")
        for z in (0.36, 1.9, 3.86):
            beam(4.32, z, 3.32, 0.07, -0.09, "iron", -0.19)
        sign(2.91, 2.35, 1.48, 0.105)
        beam(-1.85, 3.02, 0.92, 1.36, 0.1, "cream")
        beam(-1.85, 3.21, 0.22, 0.82, 0.16, "pharmacy")
        beam(-1.85, 3.51, 0.76, 0.22, 0.17, "pharmacy")
        panel(-1.8, 2.53, 0.39, 0.29, 0.12, "address")
        panel(-7.12, 4.19, 7.65, 0.79, 0.06, "tablet")
        for u in np.arange(2.94, 5.9, 0.37):
            for z in (1.12, 3.14):
                f.relief(
                    np.array([[x + u - 0.16, z], [x + u, z + 0.33], [x + u + 0.16, z], [x + u, z - 0.33]]),
                    -0.065,
                    "iron",
                    -0.14,
                )
    elif name == "motol":
        beam(0, 3.04, 13.63, 0.19, 3.06, "blue-metal")
        sign(3.23, 13.67, 0.88, 3.09)
        for dx in (-6.55, -3.18, 3.18, 6.55):
            pole((dx, 0, 2.74), (dx, 3.08, 2.74), 0.112, "accent")
            pole((dx, 2.09, 2.74), (dx, 3.11, 0.34), 0.067, "blue-metal")
        for dx in np.arange(-6.3, 6.4, 1.39):
            beam(dx, 2.94, 0.085, 0.12, 3.08, "accent")
        for dx in (-4.2, 0, 4.2):
            beam(dx, 2.91, 1.21, 0.10, 1.98, "cream", 1.58)
        panel(0, 2.37, 2.1, 0.65, 0.06, "wayfinding")
        for side in (-1, 1):
            beam(5.96 * side, 0.06, 1.05, 2.98, 0.29, "blue-metal")
            for z in np.arange(0.15, 3, 0.26):
                beam(5.96 * side, z, 1.08, 0.031, 0.31, "accent")
    elif name == "na-homolce":
        beam(0, 2.79, 10.87, 1.05, 0.12, "umber-metal")
        for dx in np.arange(-5.3, 5.4, 0.15):
            beam(dx, 2.81, 0.044, 1.02, 0.16, "fascia")
        panel(-1.94, 2.91, 0.79, 0.79, 0.18, "monogram")
        panel(0.34, 2.87, 3.55, 0.9, 0.18, "entrance-sign")
        for side in (-1, 1):
            beam(side * 2.39, 0.01, 0.51, 2.77, 0.165, "white-metal")
            beam(side * 4.86, 0.01, 0.21, 2.77, 0.16, "umber-metal")
            beam(side * 3.48, 0.04, 2.43, 0.43, 1.82, "granite", 0.94)
            beam(side * 3.48, 0.47, 2.31, 0.07, 1.76, "recess", 0.99)
            for i in range(7):
                dx = side * (2.55 + 0.31 * i)
                pole((dx, 0.5, 1.35), (dx, 0.65 + 0.07 * np.cos(i * 4), 1.35), 0.22, "foliage")
    elif name == "uvn":
        for side in (-1, 1):
            pole((side * 3.29, 0, 1.82), (side * 3.29, 3.05, 1.82), 0.14, "cream")
        for i in range(20):
            a, b = [(k / 20 - 0.5) * 7.4 for k in (i, i + 1)]
            za, zb = [3.78 - 0.07 * u * u for u in (a, b)]
            for d in (0.14, 2.34):
                pole((a, za, d), (b, zb, d), 0.09, "cream")
            f.mesh.face(
                [
                    f.lift([x + u, z], d)
                    for u, z, d in [(a, za, 2.34), (b, zb, 2.34), (b, zb, 0.14), (a, za, 0.14)]
                ],
                "aluminium",
            )
            if i % 4 == 0:
                pole((a, za, 0.13), (a, za, 2.34), 0.055, "white-metal")
        sign(2.85, 5.2, 0.47, 0.23)
        panel(-3.75, 1.61, 0.91, 0.91, 0.11, "number")
        panel(3.96, 2.25, 1.87, 0.4, 0.11, "urgent")
        for i, key in enumerate(["CH2", "CH1"]):
            panel(3.48 + i * 0.96, 1.54, 0.9, 0.6, 0.11, key)
        for side in (-1, 1):
            for i in range(12):
                dx = side * (4.4 + i * 0.44)
                beam(dx, 0.05, 0.47, 0.67 + 0.07 * np.sin(i * 2), 1.27, "foliage", 0.49)
    elif name == "bulovka":
        for z in (3.18, 10.2, 13.71, 17.22):
            beam(0, z, 7.42, 0.24, 1.32, "carving")
            beam(0, z + 0.24, 7.42, 0.48, 1.32, "ochre-render", 1.14)
            beam(0, z + 0.72, 7.48, 0.06, 1.37, "lead", 1.12)
            for dx in (-3.62, 3.62):
                beam(dx, z + 0.24, 0.17, 0.58, 1.23, "render")
        for side in (-1, 1):
            beam(1.98 * side, 0.01, 0.38, 3.16, 0.29, "ochre-render")
            for z in (3.04, 10.06, 13.57, 17.08):
                beam(2.6 * side, z, 0.69, 0.1, 1.18, "cream", 0.92)
        panel(2.53, 1.8, 0.46, 0.46, 0.04, "wayfinding")


def wicket(f):
    """Šrobárova pedestrian gate immediately west of the lodge."""
    a, low, b, high = f.shape.bounds
    f.finish("recess")
    f.ledge(b - 0.18, 0.01, 0.47, 3.09, 0.38, "cream")
    f.mesh.face(f.lift(arch(b - 0.18, 2.27, 0.33, 0.23, "square"), 0.4), "address")
    for dx in np.arange(a + 0.19, b - 0.55, 0.29):
        for z in (0.64, 1.84):
            for side in (-1, 1):
                rod(
                    f.mesh,
                    *f.lift([[dx - 0.135, z - side * 0.22], [dx + 0.135, z + side * 0.22]], 0.135),
                    0.021,
                    "iron",
                )
    for x in np.linspace(a + 0.06, b - 0.06, 14):
        rod(f.mesh, *f.lift([[x, low], [x, high - 0.12]], 0.08), 0.024, "iron")
    for z in (0.21, 1.22, 2.41):
        f.ledge((a + b) / 2, z, b - a, 0.08, 0.105, "iron")


def terrace(m, front):
    # The adult entrance opens onto the roof of the low wing (IPR face 152).
    # At the outer edge the mapped footbridge continues over the car park.
    edge = front - 11.05
    pavement = rect(0, (front + edge) / 2, 11, front - edge).tolist()
    walls = []
    for side in (-1, 1):
        x = side * 5.45
        walls.append([rect(x, (front + edge) / 2, 0.23, front - edge).tolist()])
        walls.append([rect(side * 3.64, edge + 0.19, 3.64, 0.24).tolist()])
        for start, end in [((x, front), (x, edge + 0.19)), ((x, edge + 0.19), (side * 1.82, edge + 0.19))]:
            for z in (0.19, 0.88, 1.12):
                rod(m, (*start, z), (*end, z), 0.045, "accent")
            for u, v in np.linspace(start, end, round(math.dist(start, end) / 0.25) + 1):
                rod(m, (u, v, 0), (u, v, 1.12), 0.026, "accent")
    return {"walkingFloor": {"pavement": [[pavement]], "walls": walls}, "landmarkTreads": [[0, pavement]]}


def gate(m, front):
    # The player exits through the right-hand pedestrian lane, 4.66 m
    # south of the centre of the survey block. The other lanes take cars.
    mid = -4.66
    back = front + 11.25
    walls = []
    for dx in (-7.52, -2.51, 2.51, 7.52):
        x = mid + dx
        for y in (front + 0.47, (front + back) / 2, back - 0.47):
            walls.append([rect(x, y, 0.94, 0.94).tolist()])
            m.box(x - 0.47, y - 0.47, x + 0.47, y + 0.47, -0.24, 6.62, "straw-brick")
            m.box(x - 0.49, y - 0.49, x + 0.49, y + 0.49, -0.12, 0.32, "granite")
    m.box(mid - 8, front, mid + 8, back, 6.62, 8.42, "roof-green")
    # box() caps only the top. The soffit is visible from all three lanes.
    m.face([(x, y, 6.62) for x, y in rect(mid, (front + back) / 2, 16, back - front)[::-1]], "carving")
    for direction, y in ((1, front), (-1, back)):
        f = Plane(
            m,
            np.array(
                [
                    [mid - 8 * direction, y, 0],
                    [mid + 8 * direction, y, 0],
                    [mid + 8 * direction, y, 8.42],
                    [mid - 8 * direction, y, 8.42],
                ]
            ),
        )
        cx = f.flat(np.array([[mid, y, 0]]))[0, 0]
        f.ledge(cx, 6.62, 16.2, 1.62, 0.18, "accent")
        f.mesh.face(f.lift(arch(cx, 6.86, 15.36, 1.07, "square"), 0.20), "entrance-sign")
        f.ledge(cx, 8.24, 16.4, 0.18, 0.32, "carving")
        f.ledge(cx, 8.38, 1.65, 1.62, 0.19, "lead")
        f.mesh.face(f.lift(arch(cx, 8.41, 1.57, 1.56, "square"), 0.21), "emblem")
    for side in (-1, 1):
        x = mid + side * 9.82
        rod(m, (x, 3, 3.38), (x, 1.64, 12.16), 0.055, "aluminium")
        pts = [
            (x, 1.83, 10.91),
            (x + side * 1.65, 1.48, 10.48),
            (x + side * 1.65, 1.34, 11.49),
            (x, 1.66, 11.95),
        ]
        m.face(pts, "hospital-flag")
        m.face(pts[::-1], "hospital-flag")
    return {
        "walkingFloor": {
            "pavement": [[rect(mid, (front + back) / 2, 16, back - front + 0.6).tolist()]],
            "walls": walls,
        }
    }
