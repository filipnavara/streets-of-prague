"""Rangherka above Vršovické náměstí. X follows the south façade toward the east."""

import math

if __name__ == "__main__":
    import json
    from build import build
    from craft import square_crs

import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import Polygon

from craft import Atlas, lathe, rod
from masonry import Plane
from materials import SCALE
from palaces import cornice

SITE = ("rangherka", "Rangherka", "6-2", [118463], (-942.39, 1125.755), 1.189, 225.90)
EAVES = 12.93


def textures():
    """Staggered stucco rustication, clay tiles and individual white-painted casements."""
    y, x = np.indices((192, 192))
    rng = np.random.default_rng(118463)
    noise = rng.normal(0, 2.3, x.shape)
    images = {}
    for key, base, cols, rows, size in [
        ("rangherka-tiles", (163, 85, 58), 12, 12, (2.76, 2.46)),
        ("rangherka-ashlar", (212, 169, 114), 3, 6, (3.15, 2.88)),
        ("rangherka-setts", (148, 143, 136), 12, 12, (1.55, 1.60)),
    ]:
        w, h = 192 // cols, 192 // rows
        row = y // h
        offset = x + w // 2 * (row % 2)
        u, v = offset % w, y % h
        variation = rng.normal(0, 5 if cols == 12 else 1.4, (rows, cols))[row, (offset // w) % cols]
        relief = -24 * ((v < 1) | (u < 1)) + 8 * ((v == 1) | (u == 1))
        if key == "rangherka-tiles":
            variation += 10 * np.cos(u * math.tau / w)
        if key == "rangherka-ashlar":
            relief = -27 * ((v < 2) | (u < 2)) + 10 * ((v == 2) | (u == 2))
        images[key] = Image.fromarray(
            np.uint8(np.clip(base + (noise + relief + variation)[:, :, None], 0, 255))
        )
        SCALE[key] = size

    for key, base, frame in [
        ("sash", (66, 85, 99), (219, 218, 202)),
        ("lantern-glass", (49, 63, 67), (60, 54, 46)),
    ]:
        y, x = np.indices((128, 80))
        light = 18 * (1 - y / 128) + 7 * np.sin(y / 24 + x / 43)
        im = Image.fromarray(np.uint8(base + light[:, :, None]))
        d = ImageDraw.Draw(im)
        for xx in (0, 39, 78):
            d.rectangle((xx, 0, xx + 2, 127), fill=frame)
        for yy in (0, 34, 125):
            d.rectangle((0, yy, 79, yy + 3), fill=frame)
        images[key] = im
    im = Image.new("RGB", (96, 144), (88, 59, 39))
    d = ImageDraw.Draw(im)
    for x in [0, 48]:
        for y, h in [(3, 25), (33, 56), (95, 44)]:
            d.rectangle((x + 5, y, x + 43, y + h), fill=(99, 69, 46), outline=(146, 104, 65), width=3)
            d.rectangle((x + 9, y + 4, x + 39, y + h - 4), outline=(56, 42, 33), width=2)
    d.rectangle((53, 78, 56, 88), fill=(179, 150, 88))
    images["door"] = im
    return Atlas(
        512,
        images,
        {
            "stucco": (219, 180, 130),
            "moulding": (235, 203, 158),
            "relief": (198, 156, 108),
            "sandstone": (174, 148, 118),
            "granite": (162, 158, 150),
            "rail": (202, 196, 179),
            "iron": (58, 60, 55),
            "bronze": (83, 75, 62),
            "copper": (109, 150, 132),
            "lamp-glass": (200, 201, 173),
            "flashing": (114, 110, 97),
        },
    )


def front_plane(mesh, x, y, outline):
    """Outline measured across the face and up from the building datum."""
    f = Plane(mesh, np.array([(x + u, y, z) for u, z in outline]))
    f.origin = np.array([x, y, 0.0])
    f.shape = Polygon(outline)
    return f


def front_rect(mesh, x, y, w, low, high):
    return front_plane(mesh, x, y, [(-w / 2, low), (w / 2, low), (w / 2, high), (-w / 2, high)])


def sash(f, x, z, w, h, style="square", hood=False, door=False):
    if not f.opening(
        x, z, w, h, style=style, trim="moulding", frame=0.105, depth=0.24, infill="door" if door else "sash"
    ):
        return
    if not door:
        f.ledge(x, z - 0.09, w + 0.20, 0.13, 0.17, "sandstone")
    if hood:
        for sign in (-1, 1):
            f.ledge(x + sign * w * 0.49, z + h - 0.06, 0.13, 0.26, 0.14, "relief")
        f.ledge(x, z + h + 0.11, w + 0.35, 0.12, 0.24, "moulding")
        f.ledge(x, z + h + 0.23, w + 0.46, 0.095, 0.29, "moulding")


def balcony(f):
    m = f.mesh
    # The stone slab and paired consoles project well beyond the shallow centre bay.
    for sign in (-1, 1):
        for z, width, reach in [(3.49, 0.37, 0.39), (3.64, 0.46, 0.61), (3.80, 0.52, 0.92)]:
            f.ledge(sign * 1.12, z, width, 0.18, reach, "sandstone")
    f.ledge(0, 3.96, 3.55, 0.22, 1.14, "moulding")
    for start, end in [
        ((-1.65, 0.03), (-1.65, 1.03)),
        ((-1.65, 1.03), (1.65, 1.03)),
        ((1.65, 1.03), (1.65, 0.03)),
    ]:

        def p(x, d, z):
            return f.lift([[x, z]], d)[0]

        rod(m, p(*start, 5.0), p(*end, 5.0), 0.045, "bronze")
        for t in np.linspace(0, 1, 1 + round(math.dist(start, end) / 0.28)):
            x, d = (1 - t) * np.array(start) + t * np.array(end)
            lathe(
                m,
                *p(x, d, 0)[:2],
                [(4.18, 0.075), (4.39, 0.055), (4.51, 0.085), (4.66, 0.045), (4.97, 0.053)],
                "bronze",
                6,
            )


def facade(m):
    # Three projecting three-bay pavilions separated by six-bay ranges.
    cuts = [-32.0, -22.48, -4.74, 4.74, 22.48, 32.0]
    for i, (left, right) in enumerate(zip(cuts, cuts[1:])):
        cx, w = (left + right) / 2, right - left
        pavilion = i % 2 == 0
        y = -0.46 if pavilion else 0
        f = front_rect(m, cx, y, w, -1.32, EAVES)
        bays = 3 if pavilion else 6
        for j in range(bays):
            x = w * ((j + 0.5) / bays - 0.5)
            central = i == 2 and j == 1
            side_door = not pavilion and j in ((2, 5) if i == 1 else (0, 3))
            if central or side_door:
                sash(f, x, 0.46, 1.79 if central else 1.42, 2.92, "square" if central else "round", door=True)
                if side_door:
                    for side in (-1, 1):
                        f.ledge(x + side * 0.89, 0.46, 0.22, 2.90, 0.19, "relief")
                    f.ledge(x, 3.39, 2.18, 0.15, 0.27, "moulding")
            else:
                sash(f, x, 0.92, 1.39, 2.34, "round")
            sash(f, x, 4.22 if central else 4.78, 1.62, 3.31 if central else 2.75, hood=True)
            sash(f, x, 9.02, 1.53, 2.31)
        f.bands.extend([(-1.32, 0.36, "sandstone"), (0.36, 3.83, "rangherka-ashlar")])
        for z, height, depth in [
            (0.32, 0.11, 0.11),
            (3.69, 0.16, 0.23),
            (4.11, 0.105, 0.17),
            (12.03, 0.105, 0.14),
            (12.47, 0.12, 0.23),
            (12.71, 0.22, 0.43),
        ]:
            f.ledge(0, z, w + 0.04, height, depth, "moulding")
        if pavilion:
            m.face(
                [(left, y, EAVES), (right, y, EAVES), (right, 0.012, EAVES), (left, 0.012, EAVES)], "flashing"
            )
            # A row of small relief diamonds picks out the attic frieze.
            for u in np.linspace(-w / 2 + 0.38, w / 2 - 0.38, 21):
                f.relief([(u - 0.085, 12.25), (u, 12.36), (u + 0.085, 12.25), (u, 12.14)], 0.06, "relief")
            for side in (-1, 1):
                for k in range(13):
                    width = 0.34 if k % 2 else 0.51
                    f.ledge(side * (w - width) / 2, 4.24 + k * 0.605, width, 0.55, 0.09, "moulding")
                m.wall(
                    (cx + side * w / 2, 0.008) if side < 0 else (cx + side * w / 2, y),
                    (cx + side * w / 2, y) if side < 0 else (cx + side * w / 2, 0.008),
                    -1.32,
                    EAVES,
                    "stucco",
                )
        if i == 2:
            balcony(f)
        f.finish("stucco")


def attic(m, x, big, centre=False):
    """Shaped parapet with swept shoulders, paired lights and a moulded peak."""
    y = -0.50 if big else 1.18
    w = (4.13 if centre else 3.03) if big else 1.05
    base = EAVES if big else 13.54
    height = (5.00 if centre else 4.02) if big else 2.06
    shoulder = [
        (0, 1),
        (0.12, 0.985),
        (0.21, 0.91),
        (0.32, 0.88),
        (0.52, 0.87),
        (0.52, 0.45),
        (0.59, 0.40),
        (0.62, 0.32),
        (0.65, 0.25),
        (0.74, 0.19),
        (0.86, 0.16),
        (0.99, 0.15),
        (1, 0.10),
        (1, 0),
    ]
    profile = [(-u * w, base + h * height) for u, h in reversed(shoulder)]
    profile.extend((u * w, base + h * height) for u, h in shoulder[1:])
    f = front_plane(m, x, y, [*reversed(profile)])
    for a, b in zip(profile, profile[1:]):
        p, q = (x + a[0], y, a[1]), (x + b[0], y, b[1])
        m.face([p, q, (q[0], y + 0.33, q[2]), (p[0], y + 0.33, p[2])], "sandstone")
    front_plane(m, x, y + 0.33, profile).finish("stucco")
    n = 2 if big else 1
    for j in range(n):
        xx = (j - (n - 1) / 2) * w * 0.43
        sash(f, xx, base + 0.17 * height, w * (0.39 if big else 0.77), height * 0.42)
    f.ledge(0, base + height * 0.65, w * 1.12, 0.11, 0.20, "moulding")
    f.ledge(0, base + height * 0.83, w * 1.18, 0.13, 0.22, "moulding")
    if big:
        for a in np.linspace(-0.77, 0.77, 7):
            xx = a * w
            # A shallow hanging garland below each attic window.
            f.relief(
                [
                    (xx - 0.30, base + 0.46),
                    (xx, base + 0.31),
                    (xx + 0.30, base + 0.46),
                    (xx + 0.21, base + 0.27),
                    (xx, base + 0.17),
                    (xx - 0.21, base + 0.27),
                ],
                0.075,
                "relief",
            )
    f.finish("stucco")
    # Cross roofs meet the surveyed slopes behind the masonry screens.
    half = w * 0.53
    low, high = base + 0.16, base + height * 0.79
    depth = 6.7 if big else 3.9
    for sign in [-1, 1]:
        pts = [
            (x, y + 0.32, high),
            (x + sign * half, y + 0.32, low),
            (x + sign * half, y + depth, low),
            (x, y + depth, high),
        ]
        if sign < 0:
            pts.reverse()
        Plane(m, np.array(pts)).finish("rangherka-tiles")
        xx = x + sign * half
        ends = [(xx, y + 0.32), (xx, y + depth)]
        if sign < 0:
            ends.reverse()
        m.wall(*ends, EAVES - 0.02, low, "stucco")


def lantern(m):
    # The survey gives the ridge, octagonal plan and finial tip. The cap itself
    # bulges outward under the narrow neck, unlike the survey's straight cone.
    x, y, r = 0.01, 7.04, 1.88
    phase = math.pi / 8
    lathe(
        m,
        x,
        y,
        [(15.55, r * 0.87), (17.92, r * 0.92), (18.25, r), (18.5, r * 1.10), (18.77, r)],
        "bronze",
        8,
        phase,
    )
    ring = [
        (x + r * math.cos(phase + i * math.tau / 8), y + r * math.sin(phase + i * math.tau / 8))
        for i in range(8)
    ]
    for p, q in zip(ring, ring[1:] + ring[:1]):
        f = Plane(m, np.array([(*p, 18.75), (*q, 18.75), (*q, 22.62), (*p, 22.62)]))
        lo, _, hi, _ = f.shape.bounds
        f.opening(
            (lo + hi) / 2,
            19.05,
            (hi - lo) * 0.88,
            3.21,
            style="round",
            frame=0.075,
            depth=0.19,
            infill="lantern-glass",
            trim="bronze",
        )
        f.finish("bronze")
    lathe(m, x, y, [(22.59, r), (22.68, 2.06), (22.94, 2.12), (23.10, 1.91)], "bronze", 8, phase)
    dome = [
        (23.08, 1.9),
        (23.30, 1.89),
        (23.85, 1.78),
        (24.32, 1.52),
        (24.74, 1.12),
        (25.01, 0.71),
        (25.23, 0.43),
        (25.47, 0.31),
        (25.64, 0.33),
    ]
    lathe(m, x, y, dome, "copper", 16, phase)
    for a in np.arange(8) * math.tau / 8 + phase:
        seam = [(x + r * math.cos(a), y + r * math.sin(a), z) for z, r in dome]
        for p, q in zip(seam, seam[1:]):
            rod(m, p, q, 0.024, "copper", 4)
    lathe(
        m,
        x,
        y,
        [
            (25.62, 0.35),
            (25.79, 0.27),
            (25.95, 0.16),
            (26.12, 0.13),
            (26.32, 0.27),
            (26.56, 0.23),
            (26.68, 0.085),
            (27.30, 0),
        ],
        "bronze",
        10,
    )
    m.face([(x, y, 26.80), (x + 0.76, y, 26.98), (x, y, 27.10)], "bronze")
    m.face([(x, y, 27.10), (x + 0.76, y, 26.98), (x, y, 26.80)], "bronze")


def decorate(f, index, kind, ring, ident):
    # Front and lantern are authored below. Keep the two courtyard wings,
    # their hipped roof intersections and the smaller side and rear dormers.
    if index in range(14, 18) or index in range(31, 36) or index >= 126 or index == 123:
        return
    if kind == 1:
        f.finish("rangherka-tiles" if index not in (0, 18) else "flashing")
        return
    lo, z0, hi, z1 = f.shape.bounds
    if 118 <= index <= 125:
        count = {118: 5, 119: 12, 120: 5, 121: 3, 122: 8, 124: 8, 125: 4}[index]
        for i in range(count):
            x = lo + (i + 0.5) * (hi - lo) / count
            sash(f, x, 1.03, 1.32, 2.26, "round")
            sash(f, x, 4.76, 1.43, 2.67)
            sash(f, x, 8.98, 1.40, 2.32)
        f.bands.extend([(z0, 0.39, "sandstone"), (0.39, 3.72, "rangherka-ashlar")])
        cornice(f, 12.53, lo, hi, 0.30, "moulding")
    elif abs(f.normal[2]) < 0.1 and z1 - z0 > 1.45 and hi - lo > 1.35:
        sash(f, (lo + hi) / 2, z0 + 0.20, min(1.34, (hi - lo) * 0.49), min(1.49, (z1 - z0) * 0.62))
    f.finish("stucco")


def lamp(m, x, y, z):
    lathe(
        m,
        x,
        y,
        [
            (z, 0.21),
            (z + 0.18, 0.22),
            (z + 0.27, 0.14),
            (z + 0.72, 0.13),
            (z + 0.84, 0.095),
            (z + 2.55, 0.059),
            (z + 2.65, 0.12),
            (z + 2.76, 0.11),
        ],
        "iron",
        8,
    )
    lathe(m, x, y, [(z + 2.76, 0.12), (z + 3.16, 0.22)], "lamp-glass", 6)
    for angle in np.arange(6) * math.tau / 6:
        c, s = math.cos(angle), math.sin(angle)
        rod(
            m,
            (x + 0.12 * c, y + 0.12 * s, z + 2.76),
            (x + 0.22 * c, y + 0.22 * s, z + 3.16),
            0.017,
            "iron",
            4,
        )
    lathe(m, x, y, [(z + 3.15, 0.24), (z + 3.21, 0.26), (z + 3.36, 0.095), (z + 3.51, 0)], "iron", 6)


def approach(m):
    # The mapped central flight rises from Moskevská to a projecting lookout.
    # Feet and landings use the same local datum as the surveyed front wall.
    treads, pavement, walls = [], [], []

    def slab(x0, y0, x1, y1, bottom, top, material="granite"):
        ring = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
        for p, q in zip(ring, ring[1:] + ring[:1]):
            m.wall(p, q, bottom, top, "granite")
        Plane(m, np.array([(*p, top) for p in ring])).finish(material)
        treads.append([round(top, 4), ring])

    foot, crest = -28.26, -14.88
    bottom, landing = -7.63, -0.23
    count = 41
    edges = np.linspace(foot, crest, count + 1)
    for i, (v0, v1) in enumerate(zip(edges, edges[1:])):
        z = bottom + (landing - bottom) * (i + 1) / count
        slab(-2.01, v0, 2.01, v1, z - 0.72, z)
    slab(-6.19, crest, 6.19, -10.65, landing - 1.42, landing, "rangherka-setts")
    pavement.append(
        [
            [
                [-2.15, foot],
                [2.15, foot],
                [2.15, crest],
                [6.19, crest],
                [6.19, -10.65],
                [-6.19, -10.65],
                [-6.19, crest],
                [-2.15, crest],
            ]
        ]
    )

    def terrace_rail(a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy)
        n = np.array([-dy, dx]) / length
        p, q = np.array(a), np.array(b)
        for width, z, h in [(0.42, -0.50, 0.19), (0.37, 0.79, 0.92), (0.49, 0.92, 1.04)]:
            plan = [p - n * width / 2, q - n * width / 2, q + n * width / 2, p + n * width / 2]
            for a0, b0 in zip(plan, plan[1:] + plan[:1]):
                m.wall(a0, b0, landing + z, landing + h, "rail")
            m.face([(*pt, landing + h) for pt in plan], "rail")
        for t in np.linspace(0, 1, 1 + round(length / 0.54)):
            x, y = p * (1 - t) + q * t
            m.box(x - 0.088, y - 0.088, x + 0.088, y + 0.088, landing + 0.19, landing + 0.79, "rail")
        for t in np.linspace(0, 1, 1 + math.ceil(length / 4.15)):
            x, y = p * (1 - t) + q * t
            m.box(x - 0.19, y - 0.19, x + 0.19, y + 0.19, landing + 0.19, landing + 0.91, "rail")
        walls.append([[pt.tolist() for pt in [p - n * 0.20, q - n * 0.20, q + n * 0.20, p + n * 0.20]]])

    for side in (-1, 1):
        for a, b in [
            ((side * 2.15, crest), (side * 6.13, crest)),
            ((side * 6.13, crest), (side * 6.13, -12.15)),
            ((side * 6.13, -12.15), (side * 31.15, -12.15)),
        ]:
            terrace_rail(a, b)
        # Raking stone strings and iron handrails on both sides of the flight.
        x = side * 2.14
        for sign in (-1, 1):
            xx = x + sign * 0.14
            m.face(
                [
                    (xx, foot, bottom - 0.36),
                    (xx, crest, landing - 0.36),
                    (xx, crest, landing + 0.29),
                    (xx, foot, bottom + 0.29),
                ][::sign],
                "granite",
            )
        m.face(
            [
                (x - 0.14, foot, bottom + 0.29),
                (x + 0.14, foot, bottom + 0.29),
                (x + 0.14, crest, landing + 0.29),
                (x - 0.14, crest, landing + 0.29),
            ],
            "granite",
        )
        rod(m, (x, foot, bottom + 0.87), (x, crest, landing + 0.87), 0.038, "iron")
        for t in np.linspace(0, 1, 9):
            y = (1 - t) * foot + t * crest
            z = (1 - t) * bottom + t * landing
            rod(m, (x, y, z + 0.23), (x, y, z + 0.87), 0.029, "iron")
        walls.append([[[x - 0.14, foot], [x + 0.14, foot], [x + 0.14, crest], [x - 0.14, crest]]])
        lamp(m, side * 3.1, -13.95, landing)
        lamp(m, side * 2.60, -26.85, bottom + 0.85)

    # A shallow set of granite steps along each group of entrance doors.
    for cx, width in [(-14.18, 13.50), (0, 3.54), (14.18, 13.50)]:
        end = -0.46 if cx == 0 else 0
        for i in range(4):
            half = width / 2 - i * 0.09
            front = end - 1.78 + i * 0.34
            slab(
                cx - half,
                front,
                cx + half,
                front + 0.34 if i < 3 else end,
                0.46 - (4 - i) * 0.18 - 0.48,
                0.46 - (3 - i) * 0.18,
            )
        pavement.append(
            [
                [
                    [cx - width / 2, end - 1.78],
                    [cx + width / 2, end - 1.78],
                    [cx + width / 2, end],
                    [cx - width / 2, end],
                ]
            ]
        )
    return {"walkingFloor": {"pavement": pavement, "walls": walls}, "landmarkTreads": treads}


def finish(mesh):
    facade(mesh)
    for x in [-27.23, 0, 27.23]:
        attic(mesh, x, True, centre=x == 0)
    for sign in (-1, 1):
        for x in [9.07, 15.0, 20.86]:
            attic(mesh, sign * x, False)
    lantern(mesh)
    return approach(mesh)


if __name__ == "__main__":
    print(json.dumps(build(SITE, textures(), square_crs()), separators=(",", ":")))
