"""Hotel International, Koulova. Model axes follow the two long bedroom wings."""

import math

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import union_all
from shapely.geometry import box

from craft import Atlas, lathe, rod
from masonry import plane_at
from materials import SCALE

SITE = ("hotel-international", "Hotel International", "7-0", [39718], (-5162.330, 5532.425), 78.0, 197.031)


def textures():
    colors = {
        "hotel-plaster": (190, 166, 136),
        "hotel-trim": (206, 184, 155),
        "hotel-cream": (225, 209, 179),
        "hotel-roof": (135, 136, 130),
        "hotel-copper": (87, 100, 91),
        "hotel-gold": (225, 183, 79),
        "sandstone": (133, 119, 105),
        "hotel-door": (66, 75, 73),
        "hotel-stone": (163, 145, 132),
        "hotel-iron": (101, 94, 82),
    }
    images = {}
    # Etched floral roundel and paired branches in the red sgraffito frieze.
    im = Image.new("RGB", (128, 96), (154, 104, 81))
    d = ImageDraw.Draw(im)
    chalk = (217, 184, 148)
    for r in (16, 20):
        d.ellipse((64 - r, 48 - r, 64 + r, 48 + r), outline=chalk, width=2)
    for i in range(8):
        t = i * math.pi / 4
        x, y = 64 + 9 * math.cos(t), 48 + 9 * math.sin(t)
        d.ellipse((x - 3, y - 3, x + 3, y + 3), fill=chalk)
    for side in (-1, 1):
        for h in range(6):
            x, y = 64 + side * (19 + h * 5), 71 - h * 8
            d.line([(x - side * 4, y + 6), (x, y), (x + side * 2, y - 8)], fill=chalk, width=2)
            d.polygon([(x, y), (x + side * 8, y - 6), (x + side * 6, y + 1)], fill=chalk)
    for y in (4, 90):
        d.line((0, y, 128, y), fill=chalk, width=2)
    images["hotel-sgraffito"] = im
    SCALE["hotel-sgraffito"] = (2.55, 2.45)
    for i, curtain in enumerate((0.18, 0.60, 0.87)):
        y, x = np.mgrid[:80, :64]
        light = 13 * (1 - y / 80) + 4 * np.sin(x / 17 + y / 24)
        glass = (83, 99, 108) + light[:, :, None]
        cloth = (159, 155, 140) + (6 * np.sin(x * 0.9) + 4 * np.cos(y / 19))[:, :, None]
        pixels = np.where((x < 64 * curtain)[:, :, None], cloth, glass)
        pane = Image.fromarray(pixels.astype("uint8"))
        draw = ImageDraw.Draw(pane)
        draw.rectangle((0, 0, 63, 79), outline=(169, 166, 151), width=3)
        draw.line((32, 0, 32, 79), fill=(123, 123, 116), width=2)
        images[f"hotel-pane-{i}"] = pane
    return Atlas(512, images, colors)


def cornice(face, x, top, width):
    for drop, height, depth in ((0.95, 0.15, 0.22), (0.62, 0.34, 0.36), (0.22, 0.22, 0.56)):
        face.ledge(x, top - drop, width, height, depth, "hotel-trim")


def decorate(face, index, kind, ring, ident):
    if kind == 1 or abs(face.normal[2]) > 0.15:
        face.fill(face.shape, "hotel-roof")
        return
    a, b, c, d = face.shape.bounds
    width, mid = c - a, (a + c) / 2
    if width < 1.8 or d - b < 2.4:
        face.finish("hotel-plaster")
        return
    wing = 59 <= index <= 81
    crown = 83 <= index <= 87
    main = index in (109, 110, 111, 112, 113)
    # The six tower windows are grouped in pairs behind three shallow vertical bays.
    if main and width > 17:
        centers = [mid + p * width for p in (-0.38, -0.26, -0.06, 0.06, 0.26, 0.38)]
        divisions = (-0.465, -0.16, 0.16, 0.465)
        for f in divisions:
            face.ledge(mid + width * f, 6.05, 0.55, d - 10.0, 0.26, "hotel-trim")
    else:
        n = max(1, round(width / (3.42 if wing else 3.18)))
        centers = [a + (i + 0.5) * width / n for i in range(n)]
    if crown:
        centers = [a + (i + 0.5) * width / 5 for i in range(5)]
        levels = [53.2]
    elif d < 21 and b > 10:
        levels = []  # mechanical rooms on the rear convention hall
    else:
        levels = np.arange(3.45, d - 1.6, 3.53)
        if b > 29 and d < 38:
            levels = [32.1]
    if wing or crown or 31.7 < d < 37:
        low = 53.1 if crown else d - 3.85
        face.bands.append((low, d - 0.98, "hotel-sgraffito"))
    for j, x in enumerate(centers):
        for floor, z in enumerate(levels):
            if z < b + 0.1 or z + 1.55 > d - 0.7:
                continue
            if index == 110 and z < 7:
                continue  # three doors connect to the terrace on the Koulova front
            arch = crown or (31.7 < d < 37 and z > 31.6)
            face.opening(
                x,
                z,
                min(width / len(centers) * 0.77, 2.55 if arch else 1.73),
                3.42 if crown else 2.0,
                style="round" if arch else "square",
                frame=0.16 if arch else 0.10,
                trim="hotel-trim",
                infill=f"hotel-pane-{(floor + 2 * j + index) % 3}",
                depth=0.26,
            )
    if main or wing or crown or d >= 30:
        cornice(face, mid, d, width)
    if wing and width > 15:
        for i in range(1, len(centers)):
            face.ledge((centers[i - 1] + centers[i]) / 2, 4.82, 0.36, 15.55, 0.19, "hotel-trim")
        face.ledge(mid, 4.34, width, 0.35, 0.27, "hotel-trim")
        face.ledge(mid, d - 4.04, width, 0.31, 0.24, "hotel-trim")
    face.bands.append((0, 4.4, "hotel-stone"))
    face.finish("hotel-plaster")


def sign(mesh):
    # Cut the letter outlines so the plaster and air behind them remain visible.
    label = "HOTEL INTERNATIONAL"
    font = ImageFont.load_default(size=38)
    mask = Image.new("1", (460, 48))
    ImageDraw.Draw(mask).text((0, 0), label, font=font, fill=1, anchor="lt")
    mask = mask.crop(mask.getbbox())
    w, h = mask.size
    rows = np.pad(np.asarray(mask, dtype=int), ((0, 0), (1, 1)))
    strips = []
    for y, row in enumerate(rows):
        ends = np.flatnonzero(np.diff(row))
        for x0, x1 in ends.reshape(-1, 2):
            strips.append(
                box(x0 * 19 / w, (h - y - 1) * 1.12 / h + 12.72, x1 * 19 / w, (h - y) * 1.12 / h + 12.72)
            )
    f = plane_at(mesh, (0, -10.65), (1, 0), 19, 12.72, 13.84)
    f.fill(union_all(strips).simplify(0.033, preserve_topology=True), "hotel-cream")


def portico(mesh):
    # Koulova's apron rises from 199.0 m at the kerb to 200.2 m at the doors.
    # The survey frame starts at 197.03 m. Extend the first riser into the
    # sloping pavement so the low end meets the ground across the whole flight.
    landing = 3.48
    for i in range(7):
        mesh.box(-11.1, -22.6 + i * 0.36, 11.1, -10.0, 1.65, landing - (6 - i) * 0.20, "hotel-stone")
    for x in (-9.8, -3.3, 3.3, 9.8):
        mesh.box(x - 0.85, -18.9, x + 0.85, -17.45, landing, landing + 5.23, "hotel-trim")
        mesh.box(x - 1.03, -19.08, x + 1.03, -17.29, landing, landing + 0.43, "hotel-stone")
        mesh.box(x - 1.0, -19.02, x + 1.0, -17.31, landing + 4.82, landing + 5.27, "hotel-cream")
    mesh.box(-10.95, -19.35, 10.95, -9.6, landing + 5.22, landing + 5.87, "hotel-trim")
    mesh.box(-11.16, -19.57, 11.16, -9.5, landing + 5.79, landing + 6.07, "hotel-cream")
    for x in (-9.9, -4.95, 0, 4.95, 9.9):
        mesh.box(x - 0.67, -19.25, x + 0.67, -18.68, landing + 6.06, landing + 7.43, "hotel-trim")
    for z in (6.34, 7.13):
        mesh.box(-10.1, -19.08, 10.1, -18.94, landing + z, landing + z + 0.10, "hotel-iron")
    for x in np.arange(-9.85, 10, 0.55):
        mesh.box(x - 0.045, -19.08, x + 0.045, -18.94, landing + 6.15, landing + 7.16, "hotel-iron")
    # Three deeply shaded glazed entrance doors sit behind the column line.
    f = plane_at(mesh, (0, -10.36), (1, 0), 20.6, landing, landing + 5.29)
    for x in (4.1, 10.3, 16.5):
        f.opening(
            x, landing + 0.03, 3.45, 4.60, trim="hotel-trim", infill="hotel-door", frame=0.29, depth=0.25
        )
    f.finish("hotel-stone")
    sign(mesh)


def finish(mesh):
    portico(mesh)
    # The survey stops at the arched gallery roof. The square lantern and its
    # copper chalice carry the tapering needle and faceted five-point star.
    for i in range(4):
        t = i * math.pi / 2
        n = np.array([math.sin(t), -math.cos(t)])
        right = (math.cos(t), math.sin(t))
        f = plane_at(mesh, n * 3.86, right, 7.72, 58.8, 67.18)
        for x in (2.38, 3.86, 5.34):
            f.opening(x, 59.43, 0.60, 6.78, trim="hotel-trim", infill="hotel-door", frame=0.12, depth=0.36)
        cornice(f, 3.86, 67.18, 7.72)
        f.finish("hotel-trim")
    mesh.box(-4.06, -4.06, 4.06, 4.06, 67.16, 67.42, "hotel-trim")
    lathe(
        mesh,
        0,
        0,
        [
            (67.42, 1.83),
            (68.0, 2.1),
            (69.0, 1.46),
            (70.1, 1.58),
            (71.5, 2.28),
            (73.05, 2.42),
            (74.12, 2.14),
            (75.25, 1.44),
            (76.2, 0.89),
        ],
        "hotel-copper",
    )
    for i in range(10):
        t = i * math.tau / 10
        x, y = math.cos(t), math.sin(t)
        rod(mesh, (2.25 * x, 2.25 * y, 72.6), (2.21 * x, 2.21 * y, 74.9), 0.18, "hotel-copper")
    lathe(mesh, 0, 0, [(76, 0.91), (77.6, 0.69), (84.6, 0.21), (86.75, 0.095)], "hotel-copper", 12)
    star = []
    for i in range(10):
        t = i * math.pi / 5
        r = 0.87 if i % 2 == 0 else 0.36
        star.append((r * math.sin(t), 0, 87.13 + r * math.cos(t)))
    for i, p in enumerate(star):
        q = star[(i + 1) % 10]
        mesh.face([p, (0, -0.23, 87.13), q], "hotel-gold")
        mesh.face([q, (0, 0.23, 87.13), p], "hotel-gold")
