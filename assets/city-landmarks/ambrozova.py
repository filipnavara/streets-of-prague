"""Ambrožova 1565/8. Local +X runs right along the photographed street front."""

import math

import numpy as np
from PIL import Image, ImageDraw
from scipy.spatial import cKDTree

from craft import Atlas, rod
from masonry import arch, plane_at
from materials import SCALE

SITE = ("ambrozova", "Ambrožova 1565/8", "5-1", [85652], (500.55, 3253.7), -74.0, 258.0)


def textures():
    rng = np.random.default_rng(1565)
    y, x = np.mgrid[:96, :96]
    images = {}
    row = y // 12
    across = (x + 6 * (row % 2)) % 12
    clay = 8 * np.cos(across * math.tau / 12) - 25 * (y % 12 == 0) - 9 * (across == 0)
    clay += rng.normal(0, 2.4, x.shape)
    images["clay"] = Image.fromarray(np.uint8((163, 84, 61) + clay[:, :, None]))
    SCALE["clay"] = (2.05, 2.55)

    # Split, irregular fieldstone below the timber fence. Wrap both axes so
    # cut stones and mortar joints continue across successive repeats.
    centers = rng.uniform(0, 96, (38, 2))
    distances, neighbors = cKDTree(centers, boxsize=96).query(np.dstack((x, y)), k=2)
    palette = np.array([(172, 151, 129), (179, 159, 134), (149, 139, 128), (185, 164, 143)])
    stones = palette[neighbors[:, :, 0] % len(palette)].astype(float)
    joint = distances[:, :, 1] - distances[:, :, 0]
    stones += (rng.normal(0, 5, x.shape) - 25 * (joint < 1.4) + 10 * ((joint >= 1.4) & (joint < 2)))[:, :, None]
    images["fieldstone"] = Image.fromarray(np.uint8(stones))
    SCALE["fieldstone"] = (1.72, 1.24)

    for i, curtain in enumerate((0.07, 0.27, 0.81)):
        sky = 12 * np.cos(x / 37 + y / 28) + 10 * (1 - y / 96)
        glass = (63, 81, 91) + sky[:, :, None]
        linen = (164, 164, 153) + (8 * np.cos(x * 0.8) - y / 14)[:, :, None]
        images[f"glass{i}"] = Image.fromarray(np.uint8(np.where((x < curtain * 96)[:, :, None], linen, glass)))
    im = Image.new("RGB", (72, 112), (93, 61, 43))
    draw = ImageDraw.Draw(im)
    for left in (5, 38):
        for bottom, top in ((6, 43), (48, 101)):
            draw.rectangle((left, bottom, left + 27, top), fill=(113, 77, 52), outline=(60, 42, 34), width=2)
            draw.rectangle((left + 3, bottom + 3, left + 24, top - 3), outline=(142, 104, 72))
    images["oak"] = im
    colors = {"stucco": (229, 203, 191), "moulding": (235, 211, 196), "rose-trim": (196, 159, 146),
              "sandstone": (174, 151, 132), "cut-stone": (184, 164, 141), "sash-white": (226, 225, 214),
              "flashing": (105, 92, 82), "iron": (62, 65, 60), "picket": (86, 74, 62),
              "granite": (150, 145, 131), "roof-glass": (94, 122, 129)}
    return Atlas(512, images, colors)


def window(face, x, z, width, height, pane, hood=False):
    if not face.opening(x, z, width, height, frame=0.075, depth=0.19,
                        trim="sash-white", infill=f"glass{pane % 3}"):
        return
    # Three tall casements below a two-light transom, with the bars in the reveal.
    bars = 3 if width > 1.24 else 2
    clear = width - 0.15
    transom = z + height * 0.72
    for i in range(1, bars):
        face.relief(arch(x + clear * (i / bars - 0.5), z + 0.075, 0.055, transom - z, "square"),
                    -0.115, "sash-white", -0.19)
    face.relief(arch(x, transom, clear, 0.075, "square"), -0.10, "sash-white", -0.19)
    face.relief(arch(x, transom, 0.055, height * 0.28 - 0.06, "square"), -0.115, "sash-white", -0.19)
    face.ledge(x, z - 0.085, width + 0.24, 0.095, 0.14, "rose-trim")
    if hood:
        face.ledge(x, z + height + 0.05, width + 0.30, 0.105, 0.13, "moulding")
        face.ledge(x, z + height + 0.15, width + 0.47, 0.07, 0.20, "rose-trim")


def archivolt(face, x, z, radius, profile, mat):
    angles = np.linspace(0, math.pi, 25)
    unit = np.column_stack((np.cos(angles), np.sin(angles)))
    for (r, d), (s, e) in zip(profile, profile[1:]):
        outer = face.lift((x, z) + unit * (radius + r), d)
        inner = face.lift((x, z) + unit * (radius + s), e)
        for a, b, c, f in zip(outer, outer[1:], inner[1:], inner):
            face.mesh.face([a, b, c, f], mat)


def doorway(face, x):
    face.opening(x, 0.24, 1.53, 2.62, style="round", frame=0.12, depth=0.24,
                 trim="cut-stone", infill="oak")
    for dx in (-0.85, 0.85):
        face.ledge(x + dx, 0.12, 0.24, 2.56, 0.21, "sandstone")
        face.ledge(x + dx, 2.52, 0.36, 0.16, 0.30, "cut-stone")
    # The stone lunette sits above the door under concentric projecting courses.
    spring = 2.83
    face.ledge(x, spring - 0.19, 2.11, 0.19, 0.29, "cut-stone")
    angles = np.linspace(0, math.pi, 25)
    fan = np.column_stack((x + 0.92 * np.cos(angles), spring + 0.92 * np.sin(angles)))
    face.relief(fan, 0.14, "cut-stone")
    archivolt(face, x, spring, 0.91, [(0.23, 0), (0.23, 0.29), (0.17, 0.32), (0.15, 0.21),
                                      (0.11, 0.20), (0.08, 0.26), (0.04, 0.24), (0, 0.14)], "sandstone")
    for a in np.linspace(0.13, math.pi - 0.13, 11):
        joint = face.lift([(x + r * math.cos(a), spring + r * math.sin(a)) for r in (1.085, 1.133)], 0.313)
        rod(face.mesh, *joint, 0.008, "flashing", 4)


def decorate(face, index, kind, ring, ident):
    if kind == 1:
        face.finish("clay" if index != 35 else "flashing")
        if index == 7:  # twin roof lights over the larger, right-hand front bay
            for x in (2.85, 3.87):
                xy = np.array([x, 2.65])
                z = face.origin[2] - np.dot(face.normal[:2], xy - face.origin[:2]) / face.normal[2]
                u, v = face.flat(np.array([[*xy, z]]))[0]
                face.ledge(u, v - 0.46, 0.84, 0.92, 0.09, "flashing")
                face.ledge(u, v - 0.40, 0.72, 0.79, 0.105, "roof-glass")
        return
    left, low, right, high = face.shape.bounds
    width, mid = right - left, (right + left) / 2
    if index == 4:  # raised stair bay
        doorway(face, mid)
        for i, z in enumerate((4.08, 7.72, 11.14)):
            window(face, mid, z, 1.74, 1.86, i, hood=i == 1)
    elif index == 18:  # the middle of this plane stands behind the stair bay
        for i, x in enumerate((left + 1.29, right - 2.94)):
            w = 1.12 if i == 0 else 1.70
            for j, z in enumerate((1.68, 5.38, 8.91)):
                window(face, x, z, w, 1.78, i + j, hood=j > 0)
            if i == 1:
                archivolt(face, x, 7.44, 0.86, [(0.12, 0), (0.09, 0.07), (0.04, 0.07), (0, 0)], "moulding")
    elif index in (11, 17, 19, 29, 32, 33, 37):
        # The polygonal bay faces Jeseniova. The east wall adjoins the next house.
        count = 3 if index == 19 else 1
        for n in range(count):
            x = left + width * (n + 0.5) / count
            for j, z in enumerate((1.68, 5.38, 8.91, 12.06) if index != 37 else (15.08,)):
                if z + 1.68 < high - 0.22:
                    window(face, x, z, min(1.52, width / count * 0.65), 1.68, n + j, hood=j == 1)
    if index in (3, 4, 5, 11, 17, 18, 19, 29, 32, 33):
        # Follow the horizontal eaves, including the taller stair and oriel roofs.
        for drop, height, depth, material in ((0.30, 0.12, 0.09, "rose-trim"), (0.18, 0.12, 0.19, "moulding"),
                                             (0.06, 0.08, 0.24, "flashing")):
            face.ledge(mid, high - drop, width + 0.06, height, depth, material)
    face.bands.append((-0.15, 0.58, "granite"))
    face.finish("stucco")


def finish(mesh):
    # The pavement gate aligns with the stair door, across the short front garden.
    y = -3.72
    for left, right in ((-7.9, -1.02), (1.02, 12.55)):
        mesh.box(left, y - 0.13, right, y + 0.13, -0.24, 0.59, "sandstone")
        wall = plane_at(mesh, ((left + right) / 2, y - 0.135), (1, 0), right - left, -0.24, 0.59)
        wall.finish("fieldstone")
        mesh.box(left, y - 0.16, right, y + 0.16, 0.57, 0.65, "granite")
        for z in (0.78, 1.7):
            mesh.box(left, y, right, y + 0.07, z, z + 0.06, "iron")
        for x in np.arange(left + 0.08, right - 0.05, 0.17):
            mesh.box(x - 0.062, y - 0.07, x + 0.062, y, 0.65, 1.85, "picket")
    for x in (-0.87, 0.87):
        mesh.box(x - 0.17, y - 0.19, x + 0.17, y + 0.19, -0.24, 1.99, "granite")
        for z in np.arange(0.20, 1.99, 0.15):
            mesh.box(x - 0.173, y - 0.193, x + 0.173, y + 0.193, z, z + 0.012, "cut-stone")
        mesh.box(x - 0.20, y - 0.22, x + 0.20, y + 0.22, 1.99, 2.06, "cut-stone")
    for left, right in ((-0.69, -0.014), (0.014, 0.69)):
        mesh.box(left, y - 0.03, right, y + 0.03, 0.05, 0.71, "iron")
        for x in np.linspace(left + 0.02, right - 0.02, 5):
            mesh.box(x - 0.016, y - 0.022, x + 0.016, y + 0.022, 0.69, 1.79, "iron")
        for z in (0.76, 1.52, 1.77):
            mesh.box(left, y - 0.035, right, y + 0.035, z, z + 0.037, "iron")
