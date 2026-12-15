"""Entrance details in wall coordinates. The Krč gate spans the public drive."""

import math

import numpy as np
from craft import rect, rod
from masonry import Plane, arch
from PIL import Image, ImageDraw
from shapely.geometry import Polygon

# Sign background and lettering, width of the recess, number of glazed leaves.
FRONTS = {
    "vfn": ((219, 218, 206), (51, 56, 60), 3.12, 2),
    "na-frantisku": ((82, 76, 69), (251, 209, 102), 3.5, 2),
    "motol": ((31, 79, 148), (255, 255, 255), 10.8, 8),
    "vinohrady-hospital": ((47, 56, 51), (255, 246, 211), 5.45, 5),
    "bulovka": ((19, 82, 147), (253, 252, 239), 3.6, 4),
    "thomayerova": ((227, 217, 193), (42, 71, 107), 0, 0),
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
        im = Image.new("RGB", (256, 256), (234, 230, 212))
        d = ImageDraw.Draw(im)
        for j in range(60):
            t = j * math.tau / 60
            d.line(
                [(128 + r * math.sin(t), 128 - r * math.cos(t)) for r in (90 if j % 5 == 0 else 109, 117)],
                fill="#20282b",
                width=7 if j % 5 == 0 else 2,
            )
        images["dial"] = im
    for site, word in [
        ("uvn", "CH2"),
        ("motol", "DOSPĚLÍ"),
        ("vinohrady-hospital", "ŠROBÁROVA"),
        ("bulovka", "BULOVKA"),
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
        sill = 0.94 if lodge and j != 2 else 0.12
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
        for side in (-1, 1):
            for i in range(7):
                beam(side * 1.82, 0.05 + i * 0.4, 0.47, 0.38, 0.19, "carving")
            beam(side * 3.54, 2.91, 0.27, 0.87, 0.19, "pharmacy")
            beam(side * 3.54, 3.21, 0.87, 0.27, 0.2, "pharmacy")
        beam(0, 2.81, 4.48, 0.17, 0.37, "cream")
        sign(3.03, 5.9, 0.68, 0.11)
        beam(-2.51, 2.09, 0.52, 0.33, 0.09, "tile")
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
        beam(0, 3.09, 6.29, 0.34, 2.19, "cream")
        sign(3.43, 6.23, 0.7, 2.19)
        for side in (-1, 1):
            beam(side * 2.56, 0.02, 0.57, 3.07, 0.6, "sandstone")
            pole((side * 2.56, 2.22, 0.55), (side * 2.56, 3.1, 2.06), 0.068, "accent")
        panel(0, 2.32, 1.52, 0.47, 0.06, "wayfinding")


def gate(m, front):
    # The survey closes the central block between the two lodges. Cut the
    # same three openings at both ends, with continuous vaults between them.
    back = front + 11.25
    walls = []
    for dx, w in [(-7.52, 0.96), (-2.51, 0.94), (2.51, 0.94), (7.52, 0.96)]:
        walls.append([rect(dx, (front + back) / 2, w, back - front).tolist()])
        for y in (front, back):
            m.box(dx - w * 0.54, y - 0.3, dx + w * 0.54, y + 0.3, -0.25, 0.68, "granite")
            m.box(dx - w * 0.54, y - 0.23, dx + w * 0.54, y + 0.23, 3.54, 3.78, "cream")
    for direction, y in [(1, front), (-1, back)]:
        f = Plane(
            m,
            np.array(
                [
                    [-8 * direction, y, -0.4],
                    [8 * direction, y, -0.4],
                    [8 * direction, y, 8.42],
                    [-8 * direction, y, 8.42],
                ]
            ),
        )
        mid = f.flat(np.array([[0, y, 0]]))[0, 0]
        for dx in (-5.01, 0, 5.01):
            opening = arch(mid + dx, -0.5, 4.08, 6.27, "round")
            f.cuts.append(Polygon(opening))
            if direction == 1:
                f.strip(opening, opening, 0, front - back, "carving")
            crown = arch(mid + dx, -0.5, 4.74, 6.6, "round")
            f.strip(crown, opening, 0.13, 0.13, "sandstone")
            f.strip(crown, crown, 0, 0.13, "sandstone")
            f.strip(opening, opening, 0.13, 0, "sandstone")
            for j in range(2, len(crown) - 1):
                f.mesh.face(
                    f.lift([opening[j], crown[j], crown[j] + [0.026, 0], opening[j] + [0.026, 0]], 0.14),
                    "cream",
                )
        f.finish("brick")
        f.ledge(mid, 6.34, 16.3, 1.51, 0.19, "accent")
        f.mesh.face(f.lift(arch(mid, 6.52, 13.43, 1.19, "square"), 0.21), "entrance-sign")
        f.ledge(mid, 7.88, 16.45, 0.32, 0.38, "cream")
        f.ledge(mid, 8.2, 16.53, 0.22, 0.46, "lead")
    m.box(-8, front, 8, back, 6.22, 8.42, "lead")
    # Clock over the centre opening. Store the pivots for the live game clock.
    y = front + 1.6
    m.box(-2.08, y, 2.08, y + 4.16, 8.42, 14.62, "brick")
    for dx in (-1.89, 1.89):
        m.box(dx - 0.2, y - 0.13, dx + 0.2, y + 4.3, 8.42, 14.62, "cream")
    for z, w in [(8.42, 4.6), (14.45, 4.73), (14.81, 4.96)]:
        m.box(
            -w / 2, y + 2.08 - w / 2, w / 2, y + 2.08 + w / 2, z, z + 0.32, "carving" if z < 14.8 else "lead"
        )
    hands = []
    for side, face in [(1, y), (-1, y + 4.16)]:
        for i in range(-3, 4):
            m.box(i * 0.39 - 0.105, face - 0.04, i * 0.39 + 0.105, face + 0.04, 9.12, 10.76, "recess")
        dial = np.array([[math.cos(a), math.sin(a)] for a in np.arange(48) * math.tau / 48])
        for r, d, key in [(1.52, 0.1, "iron"), (1.39, 0.14, "dial")]:
            m.face(
                [(side * u * r, face - side * d, 12.58 + v * r) for u, v in dial],
                key,
                0.5 + dial * (0.5, -0.5),
            )
        for period, length, w, d in [(720, 0.78, 0.08, 0.17), (60, 1.19, 0.05, 0.2)]:
            first = len(m.vertices)
            p = face - side * d
            m.face(
                [(side * u, p, 12.58 + v) for u, v in [(-w, -0.15), (w, -0.15), (w, length), (-w, length)]],
                "iron",
            )
            hands.append(
                {"first": first, "count": 4, "period": period, "pivot": [0, 12.58, -p], "right": [side, 0]}
            )
    return {
        "clockHands": hands,
        "walkingFloor": {
            "pavement": [[rect(0, (front + back) / 2, 16, back - front + 0.6).tolist()]],
            "walls": walls,
        },
    }
