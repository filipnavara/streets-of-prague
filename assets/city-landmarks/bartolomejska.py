"""Street elevations of the two Bartolomějská police buildings."""

import numpy as np
from craft import COLORS, Atlas, rod
from masonry import Plane, arch
from materials import SCALE
from PIL import Image, ImageDraw
from shapely.geometry import Polygon

FRONTS = {"bartolomejska": (117, 158), "bartolomejska-7": (71, 35, 87)}
SCALE.update({"ivory-ceramic": (2.56, 2.56), "buff-slabs": (3.6, 3.6)})


def atlas(images, font, colour, name):
    seven = name == "bartolomejska-7"
    blue = (25, 57, 102)
    white = (248, 243, 222)

    def canvas(key, w, h, bg):
        images[key] = Image.new("RGB", (w, h), bg)
        return ImageDraw.Draw(images[key])

    d = canvas("number", 100, 76, blue)
    d.rectangle((3, 3, 96, 72), outline=white, width=3)
    d.text((50, 36), "7" if seven else "14", font=font.font_variant(size=60), anchor="mm", fill=white)
    d = canvas("plate", 200, 90, white)
    d.rectangle((0, 0, 199, 89), outline=blue, width=5)
    d.rectangle((0, 0, 199, 49), fill=blue)
    d.text((100, 25), "POLICIE", font=font.font_variant(size=41), fill=white, anchor="mm")
    d.text((100, 67), "ČESKÉ REPUBLIKY", font=font.font_variant(size=20), fill=blue, anchor="mm")
    d = canvas("crest", 96, 112, white)
    for i, c in enumerate(["#ac2825", "#28538c", "#e5b341", "#ac2825"]):
        x, y = 4 + 44 * (i % 2), 4 + 49 * (i // 2)
        d.rectangle((x, y, x + 43, y + 48), fill=c)
        d.polygon(
            [
                (x + a, y + b)
                for a, b in [
                    (4, 9),
                    (19, 16),
                    (15, 5),
                    (29, 7),
                    (26, 16),
                    (39, 10),
                    (33, 29),
                    (26, 25),
                    (33, 41),
                    (11, 41),
                    (17, 26),
                    (8, 29),
                ]
            ],
            fill="#332f26" if i == 2 else white,
        )
    rng = np.random.default_rng(7)
    d = canvas("ivory-ceramic" if seven else "buff-slabs", 256, 256, (167, 155, 134))
    w, h = (32, 8) if seven else (64, 32)
    for y in range(0, 256, h):
        for x in range(0, 256, w):
            c = np.array(colour if seven else (205, 185, 151)) + rng.integers(-6, 7)
            d.rectangle((x + 1, y + 1, x + w - 1, y + h - 1), fill=tuple(c))
            d.line((x + 1, y + 1, x + w - 1, y + 1), fill=tuple(c + 14))
    wood = (101, 51, 36)
    d = canvas("entry-glass", 100, 240, (63, 64, 57))
    for x in range(5, 96, 4):
        d.line((x, 119, x, 232), fill=(156, 109, 55) if seven else (86, 69, 55), width=2)
    d.rectangle((0, 0, 99, 239), outline=wood, width=9)
    d.rectangle((0, 112, 99, 127), fill=wood)
    d.line((9, 115, 91, 115), fill=(191, 146, 86), width=3)
    d.rectangle((0, 220, 99, 239), fill=(130, 128, 118))
    if seven:
        for i in range(4):
            d = ImageDraw.Draw(images[f"pane{i}"])
            d.rectangle((0, 0, 83, 127), fill=(72 + i * 6, 84 + i * 6, 88 + i * 6), outline=wood, width=6)
            d.rectangle((39, 0, 44, 127), fill=wood)
            d.rectangle((0, 35, 83, 40), fill=wood)
        d = canvas("blind-glass", 200, 200, (125, 130, 128))
        for y in range(0, 200, 5):
            d.line((0, y, 199, y), fill=(181, 181, 170), width=2)
        d.rectangle((0, 0, 199, 199), outline=wood, width=8)
        d.rectangle((96, 0, 104, 199), fill=wood)
        d.rectangle((0, 49, 199, 57), fill=wood)
        d = canvas("vent", 144, 32, wood)
        for x in range(4, 143, 5):
            d.line((x, 3, x, 29), fill=(44, 36, 33), width=3)
    else:
        d = canvas("grille-glass", 144, 240, (62, 76, 79))
        d.rectangle((0, 0, 143, 239), outline=wood, width=9)
        d.rectangle((68, 0, 76, 239), fill=wood)
        d.rectangle((0, 69, 143, 78), fill=wood)
        for x in range(-168, 320, 19):
            for dx in (-160, 160):
                d.line((x, 0, x + dx, 240), fill=(32, 30, 27), width=2)
        d = canvas("blade", 240, 64, (24, 37, 48))
        d.text((120, 31), "POLICIE", font=font.font_variant(size=52), fill=white, anchor="mm")
        images["frieze"] = frieze()
    return Atlas(
        1024,
        images,
        {
            **COLORS,
            "render": colour,
            "red-plaster": (166, 88, 75),
            "pink-stucco": (210, 133, 111),
            "oak-frame": wood,
            "aluminium": (173, 171, 161),
            "brass": (186, 142, 69),
            "mat": (41, 40, 40),
            "navy-metal": blue,
        },
    )


def frieze():
    """Shade a shallow carved panel from its relief, lit from above left."""
    from scipy.ndimage import gaussian_filter

    relief = Image.new("L", (384, 80), 25)
    d = ImageDraw.Draw(relief)
    d.rectangle((3, 4, 380, 75), outline=86, width=5)
    for side in (-1, 1):

        def stroke(points, h, w, side=side):
            d.line([(192 + side * x, y) for x, y in points], fill=h, width=w, joint="curve")

        # A pair of reclining figures, drapery and sprays of leaves.
        for i in range(7):
            stroke([(27, 65 - i * 3), (84, 57 - i * 2), (135, 62 - i * 3), (178, 55 + i)], 68 + i % 2 * 34, 4)
        for i in range(4):
            stroke([(173, 59), (161 - i * 9, 36), (167 - i * 10, 13)], 96, 5)
            stroke([(167 - i * 9, 46), (151 - i * 9, 24)], 129, 6)
        stroke([(150, 57), (130, 52), (96, 36), (82, 50), (56, 46), (69, 29)], 121, 13)
        stroke([(137, 63), (106, 48), (94, 60), (65, 56)], 154, 9)
        stroke([(53, 57), (66, 28), (91, 25), (110, 45)], 144, 8)
        stroke([(78, 27), (57, 33), (28, 19)], 152, 7)
        stroke([(84, 27), (98, 21), (123, 33)], 126, 6)
        x = 192 + side * 72
        d.ellipse((x - 9, 11, x + 8, 28), fill=161)
        for i in range(6):
            stroke([(58 + i * 4, 50), (72 + i * 3, 40), (73 + i * 3, 31)], 170, 2)
    d.ellipse((163, 10, 221, 69), fill=67, outline=149, width=6)
    d.polygon([(174, 22), (210, 22), (206, 47), (192, 59), (178, 47)], fill=161)
    d.line([(192, 23), (192, 55)], fill=83, width=4)
    d.line([(177, 35), (208, 35)], fill=83, width=4)
    height = gaussian_filter(np.asarray(relief, dtype=float), 1.25)
    y, x = np.gradient(height)
    tone = height * 0.26 + 2.7 * y + 1.6 * x
    return Image.fromarray(np.uint8(np.clip(np.array([157, 135, 108]) + tone[:, :, None], 0, 255)))


def panel(f, x, z, w, h, depth, key):
    f.mesh.face(f.lift(arch(x, z, w, h, "square"), depth), key)


def entrance(f, x, seven):
    w, n = (5.28, 6) if seven else (2.76, 2)
    outline = arch(x, 0.09, w, 3.39, "square")
    if not f.shape.covers(Polygon(outline)):
        raise ValueError("Police entrance outside surveyed wall")
    f.cuts.append(Polygon(outline))
    f.strip(outline, outline, 0, -0.38, "carving")
    for j in range(n):
        cx = x + w * ((j + 0.5) / n - 0.5)
        panel(f, cx, 0.09, w / n, 2.49, -0.38, "entry-glass")
        if j % 2 == 0:
            panel(f, cx + w / n / 2, 2.58, 2 * w / n, 0.90, -0.38, "pane1")
            if seven:
                f.ledge(cx + w / n / 2, 0.055, 1.52, 0.04, 0.69, "mat")
        if seven and j % 2 == 0:
            for offset in (-0.033, 0, 0.033):
                f.relief(arch(cx + w / n / 2 + offset, 0.12, 0.016, 2.4, "square"), -0.155, "lead", -0.19)
        if j:
            f.relief(
                arch(cx - w / n / 2, 0.09, 0.08, 3.39, "square"),
                -0.18,
                "aluminium" if seven else "oak-frame",
                -0.38,
            )
        rod(
            f.mesh,
            *f.lift(
                [[cx + (-1) ** j * (w / n / 2 - 0.16), 0.99], [cx + (-1) ** j * (w / n / 2 - 0.16), 1.42]],
                -0.26,
            ),
            0.026,
            "brass",
        )
    f.ledge(x, -0.06, w + 0.25, 0.13, 0.35, "granite")
    pier = x + w / 2 + (0.91 if seven else 0.63)
    for z, b, h, key in [
        (2.67, 0.31, 0.235, "number"),
        (1.98, 0.39, 0.45, "crest"),
        (1.50, 0.62, 0.28, "plate"),
    ]:
        f.ledge(pier, z, b, h, 0.11, "navy-metal")
        panel(f, pier, z, b, h, 0.12, key)
    if seven:
        f.ledge(x, 2.55, w + 0.36, 0.12, 1.06, "aluminium")
        f.ledge(x, 2.67, w + 0.43, 0.045, 1.09, "lead")
        for a in np.linspace(-1, 1, 11):
            rod(f.mesh, *f.lift([[pier, 2.98], [pier + 0.42 * a, 3.45 - 0.18 * a * a]], 0.06), 0.018, "brass")
        return
    for side in (-1, 1):
        cx = x + side * 1.58
        f.ledge(cx, 0.02, 0.4, 3.5, 0.27, "carving")
        f.ledge(cx, 0.03, 0.49, 0.5, 0.34, "sandstone")
        f.ledge(cx, 3.36, 0.55, 0.16, 0.35, "carving")
    f.ledge(x, 3.48, 3.71, 0.78, 0.31, "carving")
    panel(f, x, 3.51, 3.63, 0.72, 0.325, "frieze")
    f.ledge(x, 4.26, 3.91, 0.14, 0.42, "carving")
    bx = x + 2.25
    f.ledge(bx, 3.27, 0.14, 0.39, 1.47, "navy-metal")
    for side in (-1, 1):
        f.mesh.face(
            [
                f.lift([bx + 0.074 * side, z], depth)
                for depth, z in [
                    (0.79 + 0.67 * side, 3.28),
                    (0.79 - 0.67 * side, 3.28),
                    (0.79 - 0.67 * side, 3.65),
                    (0.79 + 0.67 * side, 3.65),
                ]
            ],
            "blade",
        )


def oriel(f, x):
    # Three glazed facets, with continuous projecting courses at each floor.
    def ring(z, extra=0):
        return [
            f.lift([x + u, z], v + extra) for u, v in [(-2.28, 0), (-0.86, 1.08), (0.86, 1.08), (2.28, 0)]
        ]

    for i in range(3):
        a, b = ring(4.39)[i : i + 2]
        c, d = ring(16.55)[i : i + 2]
        wall = Plane(f.mesh, np.array([a, b, d, c]))
        lo, _, hi, _ = wall.shape.bounds
        for j, z in enumerate([5, 9.1, 13.2]):
            wall.opening((lo + hi) / 2, z, 1.31, 2.52, frame=0.07, trim="pink-stucco", infill=f"pane{j}")
        wall.finish("render")
    for z, h in [(4.28, 0.26), (4.85, 0.14), (8.44, 0.24), (9, 0.13), (13.06, 0.14), (16.43, 0.25)]:
        low, high = ring(z, 0.13), ring(z + h, 0.13)
        f.mesh.face(low[::-1], "red-plaster")
        f.mesh.face(high, "pink-stucco")
        for i in range(3):
            f.mesh.face([low[i], low[i + 1], high[i + 1], high[i]], "pink-stucco")


def station(f, x):
    a, low, b, _ = f.shape.bounds
    # Keep one rhythm across the survey seam about 5 m left of the portal.
    for i in range(-18, 10):
        cx = x + 2.56 * (i + 0.5)
        if not a + 0.8 < cx < b - 0.8:
            continue
        if abs(cx - x) > 2.1 and f.opening(cx, 1, 1.53, 2.54, frame=0.065, infill="grille-glass"):
            f.ledge(cx, 0.91, 1.72, 0.1, 0.18, "carving")
        f.opening(cx, 17.42, 1.31, 1.65, frame=0.06, trim="pink-stucco", infill="pane2")
        if abs(abs(cx - x) - 7.68) < 2.5:
            continue
        for j, z in enumerate([5, 9.1, 13.2]):
            if not f.opening(cx, z, 1.47, 2.61, frame=0.09, trim="pink-stucco", infill=f"pane{(i + j) % 4}"):
                continue
            f.ledge(cx, z - 0.13, 1.72, 0.13, 0.25, "pink-stucco")
            f.ledge(cx, z + 2.61, 1.73, 0.14, 0.24, "pink-stucco")
            if j == 1:
                for width, d, key in [(1, 0.21, "pink-stucco"), (0.71, 0.23, "red-plaster")]:
                    f.relief(
                        np.array([[cx - width, 11.85], [cx + width, 11.85], [cx, 11.85 + 0.65 * width]]),
                        d,
                        key,
                    )
            if j == 0:
                f.relief(
                    np.array([[cx - 0.11, 7.53], [cx + 0.11, 7.53], [cx + 0.23, 8.19], [cx - 0.23, 8.19]]),
                    0.28,
                    "pink-stucco",
                )
                if cx + 1.6 < b:
                    f.ledge(cx + 1.28, 5, 0.36, 2.95, 0.09, "red-plaster")
                    f.ledge(cx + 1.28, 5.13, 0.24, 2.7, 0.12, "pink-stucco")
    for mid in (x - 7.68, x + 7.68):
        if a < mid < b:
            oriel(f, mid)
    for z in [4.42, 8.22, 16.58, 19.41]:
        f.ledge((a + b) / 2, z, b - a, 0.21, 0.31, "red-plaster")
        f.ledge((a + b) / 2, z + 0.21, b - a, 0.1, 0.42, "pink-stucco")
    f.bands.extend([(low, 0.7, "granite"), (0.7, 4.42, "buff-slabs")])
    f.finish("render")


def directorate(f, x, index):
    a, low, b, high = f.shape.bounds
    if index == 71:
        for i in range(-9, 9):
            cx = x + i * 3.23
            if abs(i) < 2 or not a + 1.3 < cx < b - 1.3:
                continue
            base = 0.93 + (cx - x) * 0.02
            f.opening(cx, base, 2.52, 2.62, trim="oak-frame", frame=0.055, infill="blind-glass")
            f.ledge(cx, base - 0.09, 2.65, 0.09, 0.19, "carving")
            panel(f, cx, base - 0.61, 2.28, 0.39, 0.04, "vent")
        f.bands.append((low, 0.44, "granite"))
        f.ledge((a + b) / 2, high - 0.16, b - a, 0.16, 0.22, "lead")
        f.ledge((x + b) / 2, high - 0.46, b - x, 0.3, 0.11, "oak-frame")
    else:
        for i in range(23):
            cx = a + (i + 0.5) * (b - a) / 23
            for z in [low + 0.19] if index == 87 else [5.66, 9.44, 13.22, 17]:
                h = 1.41 if index == 87 else 2.26
                if f.opening(cx, z, 1.39, h, frame=0.055, trim="oak-frame", infill=f"pane{i % 4}"):
                    f.ledge(cx, z - 0.07, 1.48, 0.08, 0.14, "carving")
    f.finish("ivory-ceramic")


def front(f, index, x, name):
    if index not in FRONTS[name]:
        return False
    seven = name == "bartolomejska-7"
    if index in (71, 158):
        entrance(f, x, seven)
    if seven:
        directorate(f, x, index)
    else:
        station(f, x)
    return True
