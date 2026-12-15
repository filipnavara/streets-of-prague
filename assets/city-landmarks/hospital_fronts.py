"""Entrance details in wall coordinates. The Krč gate spans the public drive."""

import math

import numpy as np
from craft import rect, rod
from masonry import Plane, arch
from PIL import Image, ImageDraw
from shapely.geometry import Polygon

# Sign background and lettering, width of the recess, number of glazed leaves.
FRONTS = {
    "vfn": ((219, 218, 206), (51, 56, 60), 2.62, 2),
    "na-frantisku": ((82, 76, 69), (251, 209, 102), 3.5, 2),
    "motol": ((31, 79, 148), (255, 255, 255), 10.8, 8),
    "vinohrady-hospital": ((47, 56, 51), (255, 246, 211), 5.45, 5),
    "bulovka": ((19, 82, 147), (253, 252, 239), 3.6, 4),
    "thomayerova": ((241, 238, 222), (42, 71, 107), 0, 0),
    "na-homolce": ((49, 53, 56), (231, 231, 222), 9.35, 8),
    "uvn": ((244, 245, 236), (45, 83, 115), 5.5, 4),
}


def details(name, images, font):
    if name == "na-frantisku":
        door = Image.new("RGB", (144, 256), (85, 48, 30))
        d = ImageDraw.Draw(door)
        for y, h in [(12, 134), (155, 86)]:
            for i, c in [(0, "#492a1c"), (4, "#bf8754"), (8, "#613827")]:
                d.rectangle((12 + i, y + i, 132 - i, y + h - i), outline=c, width=3)
        for r, c in [(48, "#462b1f"), (44, "#bf925d"), (39, "#30464e")]:
            d.regular_polygon((72, 78, r), 6, fill=c)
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
    trim = "oak-frame" if wood else "cream" if lodge else "aluminium"
    top = 2.84 if not lodge else 2.56
    cut = arch(x, 0.12, w, top - 0.12, "square")
    if not f.shape.covers(Polygon(cut)):
        raise ValueError(f"{name}: opening outside survey wall")
    f.cuts.append(Polygon(cut))
    depth = -0.22 if lodge else -0.72 if wood else -0.49
    f.strip(cut, cut, 0, depth, "sandstone" if wood else "fascia")
    for j in range(n):
        dx = (j + 0.5 - n / 2) * w / n
        sill = 0.94 if lodge else 0.12
        if sill > 0.12:
            beam(dx, 0.12, w / n, 0.82, 0.04, "render", depth)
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
            pole((dx, 0.47, 0.68), (dx, 3.55, 0.68), 0.34, "sandstone")
            for z, width in [(0.47, 0.84), (3.27, 0.82), (3.42, 1.02)]:
                beam(dx, z, width, 0.15, 1.16, "carving")
        beam(0, 2.84, 3.5, 0.75, 0.03, "sandstone")
        sign(3.57, 6.12, 0.64, 1.34)
        beam(0, 4.21, 6.44, 0.21, 1.53, "carving")
        beam(0, 4.42, 6.53, 0.08, 1.58, "lead")
    elif name == "vfn":
        # The taller gate to the right of the pedestrian door has an iron grille.
        f.opening(x + 4.32, 0.08, 3.54, 4.52, frame=0.15, trim="cream", depth=0.46, infill="recess")
        for u in np.linspace(2.77, 5.87, 18):
            pole((u, 0.15, -0.15), (u, 4.34, -0.15), 0.027, "iron")
        for z in (0.36, 1.9, 3.86):
            beam(4.32, z, 3.32, 0.07, -0.09, "iron", -0.19)
        sign(2.94, 3.85, 0.61, 0.09)
        beam(-2.31, 2.95, 0.22, 0.85, 0.16, "pharmacy")
        beam(-2.31, 3.26, 0.84, 0.22, 0.17, "pharmacy")
        beam(-1.78, 2.44, 0.45, 0.27, 0.09, "tile")
    elif lodge:
        beam(0, 2.65, 7.36, 0.18, 0.88, "cream")
        beam(0, 3.92, 7.48, 0.26, 0.56, "lead")
        panel(-2.23, 3.04, 1.66, 0.53, 0.04, "wayfinding")

        # Curved iron sign above the roof, with individually supported letters on the arc.
        def height(u):
            return 4.52 + 1.1 * (1 - (u / 4.2) ** 2)

        for i in range(32):
            a, b = [(k / 32 - 0.5) * 8.4 for k in (i, i + 1)]
            for dz in (0, 0.81):
                pole((a, height(a) + dz, 0.16), (b, height(b) + dz, 0.16), 0.046, "iron")
            f.mesh.face(
                f.lift(
                    [
                        [a + x, height(a)],
                        [b + x, height(b)],
                        [b + x, height(b) + 0.81],
                        [a + x, height(a) + 0.81],
                    ],
                    0.16,
                ),
                "entrance-sign",
                [(i / 32, 1), ((i + 1) / 32, 1), ((i + 1) / 32, 0), (i / 32, 0)],
            )
        for dx in np.arange(-3.6, 3.61, 0.6):
            pole((dx, 4.16, 0.16), (dx, height(dx), 0.16), 0.039, "iron")
    elif name == "motol":
        beam(0, 3.06, 15, 0.36, 3.25, "cream")
        sign(3.42, 14.95, 1.09, 3.25)
        for dx in (-6.83, -3.18, 3.18, 6.83):
            for i in range(12):
                beam(dx, i * 0.255, 0.53, 0.25, 2.88, "aluminium" if i % 4 else "accent", 2.32)
        for dx in range(-6, 7, 2):
            beam(dx, 3.01, 1.24, 0.05, 2.27, "cream", 1.82)
        panel(0, 2.37, 2.1, 0.65, 0.06, "wayfinding")
    elif name == "na-homolce":
        beam(0, 2.86, 10.76, 0.91, 2.37, "accent")
        sign(2.94, 8.2, 0.73, 2.39)
        for side in (-1, 1):
            pole((side * 4.86, 0, 1.91), (side * 4.86, 2.86, 1.91), 0.19, "aluminium")
            beam(side * 3.31, 0.04, 2, 0.48, 1.72, "granite", 0.84)
            for i in range(6):
                dx = side * (2.54 + 0.31 * i)
                pole((dx, 0.51, 1.24), (dx, 0.76 + 0.12 * math.sin(i * 4), 1.24), 0.24, "foliage")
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
        sign(2.86, 5.7, 0.54, 0.24)
        panel(3.59, 1.45, 1.55, 0.76, 0.16, "wayfinding")
    elif name == "bulovka":
        for z in (3.18, 7.33, 11.48, 15.63):
            beam(0, z, 7.42, 0.24, 1.32, "carving")
            beam(0, z + 0.24, 7.42, 0.58, 1.32, "render", 1.14)
            beam(0, z + 0.82, 7.48, 0.06, 1.37, "lead", 1.12)
            for dx in (-3.62, 3.62):
                beam(dx, z + 0.24, 0.17, 0.58, 1.23, "render")
        panel(2.21, 1.8, 0.56, 0.45, 0.04, "wayfinding")


def wicket(f):
    """Šrobárova pedestrian gate immediately west of the lodge."""
    a, low, b, high = f.shape.bounds
    f.finish("recess")
    for x in np.linspace(a + 0.06, b - 0.06, 14):
        rod(f.mesh, *f.lift([[x, low], [x, high - 0.12]], 0.08), 0.024, "iron")
    for z in (0.21, 1.22, 2.41):
        f.ledge((a + b) / 2, z, b - a, 0.08, 0.105, "iron")
    f.ledge(b, 0.01, 0.34, 3.44, 0.29, "cream")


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
            m.box(x - 0.47, y - 0.47, x + 0.47, y + 0.47, -0.24, 6.62, "brick")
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
    return {
        "walkingFloor": {
            "pavement": [[rect(mid, (front + back) / 2, 16, back - front + 0.6).tolist()]],
            "walls": walls,
        }
    }
