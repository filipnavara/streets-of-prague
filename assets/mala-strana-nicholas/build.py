"""Build St Nicholas on Malostranské náměstí from the Prague survey and façade panels.

Coordinates are metres east, north and up from the survey origin in FRAME.
"""

import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "assets/old-town-square"))
from craft import Atlas, Building, at, edges, lathe, rod, survey
from bays import Bay
from nave import courses, courtyard, roof, south
from west_front import light_carved_stone, masonry_texture, west_front

FRAME = (-4460, 3150, 17, 0)
DOME = np.array([11.53, 0.56])
TOWER = np.array([25.30, -13.0])


def circle(n, phase=0):
    angles = np.arange(n) * math.tau / n + phase
    return np.column_stack((np.cos(angles), np.sin(angles)))


def weathered_copper():
    # Standing seams follow the fall of the metal. Stagger the transverse joints.
    rng = np.random.default_rng(1752)
    size = 192
    im = Image.new("RGB", (size, size))
    draw = ImageDraw.Draw(im)
    for i in range(4):
        for j in range(-1, 6):
            x, y = 48 * i, 42 * j + (i % 2) * 21
            v = int(rng.integers(-5, 6))
            draw.rectangle((x, y, x + 47, y + 41), fill=(101 + v, 149 + v, 133 + v))
            draw.line((x, y, x + 47, y), fill=(88 + v, 125 + v, 114 + v))
        draw.line((x, 0, x, size), fill=(73, 110, 101))
        draw.line((x + 1, 0, x + 1, size), fill=(128, 164, 149))
    patina = np.asarray(im) + rng.normal(0, 2.3, (size, size, 1))
    return Image.fromarray(np.uint8(np.clip(patina, 0, 255)))


def tiled_roof(sample):
    # A single world-scale field covers the complete nave. Stagger the fine
    # overlapping clay courses, with a little variation across a run of tiles.
    rng = np.random.default_rng(1709)
    w, h = 1536, 640
    colour = np.median(np.array(sample).reshape(-1, 3), axis=0)
    out = Image.new("RGB", (w, h))
    brush = ImageDraw.Draw(out)
    for row, y in enumerate(range(-10, h, 7)):
        for x in range(-6 + (row % 2) * 2, w, 5):
            c = colour + rng.normal(0, 6) + np.array([9, 3, -2])
            brush.rectangle((x, y, x + 4, y + 8), fill=tuple(c.astype(int)))
            brush.line((x + 4, y, x + 4, y + 5), fill=tuple((c - [7, 5, 4]).astype(int)))
            brush.line((x + 1, y + 6, x + 3, y + 6), fill=tuple((c - [15, 12, 10]).astype(int)))
    return out


def enamel_dial(photo):
    # Keep the photographed hour marks. Inpaint the two original gold hands
    # from the enamel at the same radius before fitting the raised metal hands.
    rgb = np.array(photo).copy()
    yy, xx = np.indices(rgb.shape[:2])
    x, y = xx - 85, yy - 84
    angle = np.arctan2(y, x)
    radius = np.hypot(x, y)
    mask = (radius < 53) | (
        (radius < 66) & (((angle > -2.32) & (angle < -1.98)) | ((angle > -1.36) & (angle < -0.95)))
    )
    # Fill from clear enamel between IX and the hub. Keep the narrow gold
    # numeral strokes at the outer edge of the two hand tips.
    rgb[mask] = rgb[65 + (yy[mask] % 21), 34 + (xx[mask] % 18)]
    return Image.fromarray(rgb)


def metal_roof(m, centre, profile, sides=48, square=False):
    # The tower helm has four slightly bowed faces and clipped arrises.
    # Dome sectors are round. The hips and meridians have raised copper rolls.
    rays = circle(sides)
    if square:
        rays /= np.sum(abs(rays) ** 6, axis=1)[:, None] ** (1 / 6)
    z0, z1 = profile[0][0], profile[-1][0]
    for (z, r), (h, s) in zip(profile, profile[1:]):
        lo, hi = centre + rays * r, centre + rays * s
        for i in range(sides):
            j = (i + 1) % sides
            sector = sides // 8
            u = (i % sector) / sector
            v, vv = (z1 - z) / (z1 - z0), (z1 - h) / (z1 - z0)
            m.face(
                [at(lo[i], z), at(lo[j], z), at(hi[j], h), at(hi[i], h)],
                "metal",
                [(u, v), (u + 1 / sector, v), (u + 1 / sector, vv), (u, vv)],
            )
            if i % sector == (sector // 2 if square else 0):
                rod(m, at(lo[i], z), at(hi[i], h), min(0.09, s * 0.12), "seam", 6)
    m.face([at(centre + ray * profile[-1][1], z1) for ray in rays], "copper")


def dormers(m, centre, radius, z, phase):
    # A deep copper reveal joins the oval face to the roof all around. A flat
    # panel across a convex dome disappears into the metal between its ends.
    angles = circle(24)
    for n in circle(4, phase):
        side = np.array([-n[1], n[0]])

        def rim(scale, depth):
            return [
                at(centre + n * (radius + depth - 0.28 * v) + side * (1.12 * scale * u), z + 1.36 * scale * v)
                for u, v in angles
            ]

        rings = [rim(1, -1.65), rim(1, 0), rim(0.86, 0.12), rim(0.79, 0.05)]
        for outer, inner in zip(rings, rings[1:]):
            for i in range(len(angles)):
                j = (i + 1) % len(angles)
                m.face([outer[i], outer[j], inner[j], inner[i]], "copper")
        m.face(rings[-1], "dormer", [(0.5 + 0.43 * u, 0.5 - 0.43 * v) for u, v in angles])


def sunburst(m, centre, start, height):
    # Gilded orb and radiating finial, with thickness visible along the nave too.
    x, y = centre
    top = start + height
    lathe(
        m,
        x,
        y,
        [
            (start, 0.28),
            (start + 0.35, 0.28),
            (start + 0.6, 0.54),
            (start + 0.95, 0.63),
            (start + 1.25, 0.49),
            (start + 1.47, 0.14),
            (top - 0.65, 0.09),
        ],
        "gold",
        16,
    )
    hub = np.array([x, y, top - 0.85])
    for i, (dx, dz) in enumerate(circle(20)):
        radius = 0.86 if i % 2 == 0 else 0.60
        rod(m, hub, hub + radius * np.array([dx * 0.83, dx * 0.55, dz]), 0.045, "gold", 5)
    lathe(m, x, y, [(hub[2] - 0.25, 0.10), (hub[2], 0.29), (hub[2] + 0.26, 0.07)], "gold", 10)


def saint(m, p):
    # Stone figures on plinths along the balustrades. Fold the robe around a
    # slightly bent knee and bring the forearm across the chest.
    x, y, z = p
    lathe(
        m,
        x,
        y,
        [
            (z, 0.43),
            (z + 0.18, 0.44),
            (z + 0.28, 0.32),
            (z + 0.39, 0.37),
            (z + 1.03, 0.27),
            (z + 1.52, 0.29),
            (z + 1.65, 0.19),
        ],
        "sandstone",
        9,
    )
    lathe(
        m,
        x - 0.06,
        y + 0.03,
        [(z + 1.51, 0.12), (z + 1.67, 0.18), (z + 1.85, 0.20), (z + 1.98, 0.13), (z + 2.04, 0.05)],
        "carving",
        10,
    )
    rod(m, (x, y - 0.23, z + 1.52), (x - 0.17, y - 0.31, z + 1.04), 0.105, "carving")
    rod(m, (x - 0.17, y - 0.31, z + 1.04), (x - 0.26, y + 0.09, z + 1.34), 0.09, "carving")


def dome(m):
    # Eight window bays alternate with pairs of projecting piers. The western
    # drum meets the high nave roof, hiding the lower part of those windows.
    directions = circle(8)
    ring = []
    for n in directions:
        side = np.array([-n[1], n[0]])
        mid = DOME + 10.87 * n
        ring.extend([mid - 2.85 * side, mid + 2.85 * side])
    ring = np.array(ring)
    # Build the sixteen drum faces down into the crossing. The eight broad
    # bays have full-depth arched jambs; the narrower piers carry the cornice.
    for i, (a, b) in enumerate(edges(ring)):
        if i % 2 == 0:
            bay = Bay(m, a, b)
            bay.opening(26.0, 47.95, 32.0, 41.72, 1.78, 1.60, depth=0.88)
            for u in (-2.47, 2.47):
                bay.pilaster(u, 31.45, 45.3, 0.56)
            bay.band(-2.80, 2.80, 46.02, 47.15, 0.12, "plaster")
        else:
            m.wall(a, b, 26.0, 47.95, "plaster")
            centre = (a + b) / 2
            z = 33.15
            m.box(
                centre[0] - 0.44, centre[1] - 0.44, centre[0] + 0.44, centre[1] + 0.44, z, z + 0.37, "sandstone"
            )
            saint(m, at(centre, z + 0.37))
        for z, r, h in [(32.1, 0.33, 0.7), (33, 0.24, 11.4), (44.4, 0.42, 0.45)]:
            lathe(m, *a, [(z, r), (z + h, r)], "carving", 8)
    for z, r in [(44.95, 0.22), (45.35, 0.39), (47.5, 0.36)]:
        m.course(ring, (z, 0), (z + 0.30, r), "carving")
    metal_roof(
        m,
        DOME,
        [
            (47.92, 11.42),
            (48.32, 11.53),
            (49.1, 10.97),
            (50.6, 10.76),
            (52.2, 10.0),
            (53.7, 8.95),
            (55, 7.40),
            (56.15, 5.6),
            (57.4, 3.14),
        ],
    )
    dormers(m, DOME, 11.42, 50.66, math.pi / 8)
    # The lantern has daylight between its stone piers.
    lathe(m, *DOME, [(57.34, 3.24), (57.63, 3.35), (58.03, 2.86)], "carving", 32)
    for ray in circle(8, math.pi / 8):
        p = DOME + 2.43 * ray
        lathe(
            m,
            *p,
            [(57.9, 0.45), (58.35, 0.48), (58.55, 0.33), (61.53, 0.29), (61.78, 0.50), (62.15, 0.48)],
            "plaster",
            12,
        )
    # Arched heads bridge the lantern piers; the low iron gallery stands
    # outside them on the copper shoulder.
    lantern = DOME + 2.44 * circle(8, math.pi / 8)
    for a, b in edges(lantern):
        bay = Bay(m, a, b)
        for f, g in zip(np.linspace(-1, 1, 9), np.linspace(-1, 1, 9)[1:]):
            x, y = f * bay.width / 2, g * bay.width / 2
            z = 61.1 + 0.62 * math.sqrt(max(0, 1 - f * f))
            h = 61.1 + 0.62 * math.sqrt(max(0, 1 - g * g))
            quad = [bay.p(x, z), bay.p(y, h), bay.p(y, 62.12), bay.p(x, 62.12)]
            m.face(quad, "carving")
            m.face(quad[::-1], "plaster")
            rod(m, quad[0], quad[1], 0.075, "carving", 6)
    rail = DOME + 3.14 * circle(16)
    for a, b in edges(rail):
        rod(m, at(a, 58.62), at(b, 58.62), 0.046, "iron")
        for f in (0, 0.5):
            u = a + (b - a) * f
            rod(m, at(u, 57.67), at(u, 58.62), 0.035, "iron", 5)
    lathe(m, *DOME, [(61.97, 2.90), (62.30, 3.16), (62.52, 2.95)], "carving", 32)
    metal_roof(
        m,
        DOME,
        [
            (62.50, 2.95),
            (62.96, 2.77),
            (63.35, 2.36),
            (64.2, 2.38),
            (64.8, 1.89),
            (65.43, 1.06),
            (66.14, 0.66),
            (66.65, 0.27),
        ],
        32,
    )
    sunburst(m, DOME, 66.6, 5.6)


def municipal_arms(bay):
    # Trace the shell, mantling and shield on the photograph of the actual
    # civic arms. Each part has its own relief, with stone sides at the edge.
    bay.band(-1.34, 1.34, 3.62, 3.88, 0.39)

    def relief(loop, centre, depth):
        cu, cv = centre

        def p(u, v, d):
            return bay.p((u - 229) * 0.0050, 4.50 + (525 - v) * 0.0050, d)

        for a, b in zip(loop, loop[1:] + loop[:1]):
            # The rim recedes into the underlying stone; the heraldic face
            # bulges gently out to its highest part at centre.
            bay.m.face([p(*a, 0.08), p(*b, 0.08), p(*b, depth), p(*a, depth)], "carving")
            bay.m.face(
                [p(*a, depth), p(*b, depth), p(cu, cv, depth + 0.09)],
                "civic-arms",
                [(a[0] / 459, a[1] / 571), (b[0] / 459, b[1] / 571), (cu / 459, cv / 571)],
            )

    # Counterclockwise when viewed from the square (image Y points down).
    relief(
        [
            (227, 521),
            (301, 510),
            (320, 454),
            (391, 432),
            (421, 377),
            (442, 317),
            (428, 224),
            (390, 182),
            (325, 150),
            (304, 102),
            (304, 64),
            (272, 31),
            (222, 17),
            (178, 26),
            (149, 59),
            (144, 111),
            (113, 135),
            (68, 159),
            (31, 200),
            (17, 275),
            (25, 324),
            (61, 366),
            (52, 401),
            (103, 448),
            (146, 457),
            (164, 501),
        ],
        (224, 283),
        0.26,
    )
    relief(
        [
            (219, 408),
            (263, 402),
            (289, 377),
            (299, 291),
            (283, 263),
            (245, 248),
            (212, 248),
            (170, 258),
            (152, 281),
            (157, 352),
            (177, 390),
        ],
        (223, 324),
        0.42,
    )
    relief(
        [
            (223, 151),
            (269, 135),
            (294, 101),
            (296, 66),
            (267, 35),
            (214, 23),
            (173, 41),
            (151, 73),
            (158, 115),
            (186, 140),
        ],
        (225, 92),
        0.40,
    )


def hanging_bell(m):
    x, y = TOWER
    # A flared bronze mouth with an inner lip, hung on a timber yoke behind
    # the sloping louvres. The clapper can be glimpsed between the boards.
    profile = [
        (31.18, 1.29),
        (31.35, 1.31),
        (31.55, 1.13),
        (32.05, 0.85),
        (32.92, 0.67),
        (33.16, 0.47),
        (33.26, 0.24),
    ]
    lathe(m, x, y, profile, "bronze", 24)
    mouth = TOWER + circle(24) * 1.29
    for a, b in edges(mouth):
        m.face(
            [
                at(b, 31.18),
                at(a, 31.18),
                at(TOWER + (a - TOWER) * 0.82, 31.48),
                at(TOWER + (b - TOWER) * 0.82, 31.48),
            ],
            "bronze",
        )
    rod(m, [x, y, 30.89], [x, y, 32.7], 0.087, "iron", 8)
    lathe(m, x, y, [(30.83, 0.10), (31.00, 0.22), (31.23, 0.15)], "iron", 10)
    m.box(x - 2.85, y - 0.19, x + 2.85, y + 0.19, 33.26, 33.68, "oak")
    for dx in (-2.56, 2.56):
        m.box(x + dx - 0.14, y - 0.21, x + dx + 0.14, y + 0.21, 28.65, 33.60, "oak")


def tower(m):
    # Square tower above the louvres, stone gallery, clock stage and copper helm.
    # The corners are chamfered on the two stone stages and on the clock housing.
    def stage(width, bevel, base, top, storey):
        half = width / 2
        ring = TOWER + np.array(
            [
                (-half + bevel, -half),
                (half - bevel, -half),
                (half, -half + bevel),
                (half, half - bevel),
                (half - bevel, half),
                (-half + bevel, half),
                (-half, half - bevel),
                (-half, -half + bevel),
            ]
        )
        for i, (a, b) in enumerate(edges(ring)):
            bay = Bay(m, a, b)
            if i % 2 or storey == "clock":
                m.wall(a, b, base, top, "plaster")
                continue
            if storey == "entrance":
                # OSM places the public entrance at (24.7,-19.0), on the south.
                if i == 0:
                    bay = Bay(m, a, b - [1.18, 0])
                    m.wall(b - [1.18, 0], b, base, top, "plaster")
                    bay.opening(base, top, 0.17, 3.04, 0.91, 0.40, depth=0.67, fill="door")
                    municipal_arms(bay)
                else:
                    bay.opening(base, top, 3.45, 6.75, 0.90, 0.69, depth=0.60, fill="vent")
            elif storey == "shaft":
                bay.opening(base, top, base + 2.22, top - 4.46, 1.28, 1.07, depth=0.76)
            elif storey == "belfry":
                bay.opening(base, top, base + 1.48, top - 3.03, 1.41, 1.25, depth=0.76, fill="bell")
            else:
                bay.opening(base, top, base + 1.56, top - 2.46, 1.24, 1.10, depth=0.61, fill="watch")
            for sign in (-1, 1):
                bay.pilaster(sign * (bay.width / 2 - 0.47), max(base + 0.14, 0.30), top - 0.36, 0.81)
        m.face([at(p, top) for p in ring], "sandstone")
        m.face([at(p, base) for p in ring[::-1]], "plaster")
        return ring

    # The survey's shaft below the first bell stage is pinched between the
    # attached choir and the lane. Keep its broad corners and narrower faces.
    base = stage(12.7, 2.65, -0.20, 12.4, "entrance")
    stage(12.7, 2.65, 12.4, 28.44, "shaft")
    # Turn the plinth back into the jambs of the public door. A full
    # horizontal course here would run straight across the recessed leaves.
    for i, (a, b) in enumerate(edges(base)):
        bay = Bay(m, a, b)
        w = bay.width / 2
        spans = [(-w, -1.81), (0.63, w)] if i == 0 else [(-w, w)]
        for l, r in spans:
            bay.band(l, r, -0.28, 1.24, 0.14, "sandstone")
            bay.band(l, r, 1.24, 1.55, 0.31, "carving")
    for z in (12.4, 27.8):
        m.course(base, (z, 0), (z + 0.36, 0.34), "carving")
    hanging_bell(m)
    lo = stage(10.7, 1.32, 28.35, 40.1, "belfry")
    m.course(lo, (39.8, 0), (40.26, 0.65), "carving")
    m.course(lo, (40.26, 0.65), (40.62, 0.52), "sandstone")
    for a, b in edges(lo):
        rod(m, at(a, 42.15), at(b, 42.15), 0.105, "iron")
        for f in np.linspace(0, 1, max(2, int(np.linalg.norm(b - a) / 0.55)), endpoint=False):
            p = a + f * (b - a)
            rod(m, at(p, 40.55), at(p, 42.15), 0.052, "iron", 5)
        lathe(m, *a, [(40.45, 0.31), (42.1, 0.27), (42.29, 0.36)], "carving", 8)
    hi = stage(7.8, 0.63, 40.35, 50.70, "watch")
    m.course(hi, (50.27, 0), (50.72, 0.36), "carving")
    clock = stage(7.88, 0.68, 50.65, 55.8, "clock")
    for a, b in list(edges(clock))[::2]:
        mid = (a + b) / 2
        axis = (b - a) / np.linalg.norm(b - a)
        normal = np.array([axis[1], -axis[0]])
        # Concentric stone bezel and a circular photographic dial, in relief.
        curves = circle(48)

        def rim(radius, offset):
            return [at(mid + axis * (u * radius) + normal * offset, 53.30 + v * radius) for u, v in curves]

        rings = [rim(2.32, 0.01), rim(2.38, 0.18), rim(2.16, 0.32), rim(1.99, 0.33)]
        for outer, inner in zip(rings, rings[1:]):
            for i, j in zip(range(48), np.roll(np.arange(48), -1)):
                m.face([outer[i], outer[j], inner[j], inner[i]], "carving")
        m.face(rings[-1], "dial", [(0.5 + 0.5 * u, 0.5 - 0.5 * v) for u, v in curves])
        # The static dial keeps its Roman numerals. Hands and boss stand off
        # the enamel and cast separate shadows across the four clock faces.
        origin = at(mid + normal * 0.405, 53.30)
        for dx, dz in [(-0.78, 1.27), (0.47, 0.94)]:
            hand = [
                origin + at(axis * u, h)
                for u, h in [(0, -0.22), (dx * 0.75 - 0.09, dz * 0.75), (dx, dz), (dx * 0.75 + 0.09, dz * 0.75)]
            ]
            m.face(hand, "gold")
            m.face(hand[::-1], "gold")
        rod(m, origin - [*normal * 0.12, 0], origin + [*normal * 0.08, 0], 0.14, "gold", 12)
    metal_roof(
        m,
        TOWER,
        [
            (55.74, 4.30),
            (56.11, 4.52),
            (56.50, 4.13),
            (59.76, 3.72),
            (60.12, 4.05),
            (60.48, 3.97),
            (61.35, 3.01),
            (62.90, 2.14),
            (64.4, 1.64),
            (65.20, 1.49),
            (65.53, 1.70),
            (65.87, 1.38),
            (66.43, 1.28),
            (66.95, 0.82),
            (67.5, 0.39),
        ],
        32,
        square=True,
    )
    dormers(m, TOWER, 4.48, 57.98, 0)
    # Arched clock hoods and four small stone pinnacles interrupt the square
    # transition between limestone and copper.
    for n in circle(4):
        side = np.array([-n[1], n[0]])
        points = [
            at(TOWER + 4.11 * n + u * side, 55.15 + 0.87 * math.cos(u * math.pi / 5.7))
            for u in np.linspace(-2.85, 2.85, 15)
        ]
        for a, b in zip(points, points[1:]):
            rod(m, a, b, 0.16, "carving", 7)
    for ray in circle(4, math.pi / 4):
        p = TOWER + 4.66 * ray
        lathe(
            m,
            *p,
            [(55.45, 0.30), (56.08, 0.38), (56.41, 0.19), (56.72, 0.31), (57.12, 0.20), (57.47, 0.06)],
            "sandstone",
            10,
        )
    sunburst(m, TOWER, 67.46, 5.0)


def choir(m):
    # The central east bay projects two metres between the bell tower and
    # the adjoining wing. Follow the setbacks all the way down to the street.
    front = [(28.75, -7.2), (28.75, -4.56), (30.66, -4.56), (30.75, 5.87), (28.78, 5.94), (29.0, 19.74)]
    for a, b in zip(front, front[1:]):
        a, b = np.array(a), np.array(b)
        d = np.linalg.norm(b - a)
        if d < 3:
            m.wall(a, b, 0.16, 29.74, "plaster")
            continue
        count = 2 if d > 12 else 1
        for i in range(count):
            p, q = a + (b - a) * i / count, a + (b - a) * (i + 1) / count
            bay = Bay(m, p, q)
            bay.opening(-0.25, 5.0, 0.55, 2.85, 0.60, 0.42, depth=0.42, fill="vent", hood=False)
            bay.opening(5.0, 16.1, 7.4, 12.4, 1.09, 1.05, depth=0.70)
            bay.opening(16.1, 29.74, 19.9, 25.8, 1.10, 1.02, depth=0.76)
            for z, h in [(4.98, 15.9), (16.2, 29.4)]:
                for sign in (-1, 1):
                    bay.pilaster(sign * (bay.width / 2 - 0.57), z, h, 0.78)
            courses(bay, [5.0, 16.1, 29.7])
    # Corniced pediment over the projecting central bay; the parapet and its
    # stone figures screen the short roofs where they meet the drum.
    gable = [(30.78, -4.65, 29.7), (30.78, 6.1, 29.7), (30.78, 0.72, 32.10)]
    m.face(gable, "choir-window", [(0, 0.19), (1, 0.19), (0.5, 0)])
    for p in gable[:2]:
        rod(m, p, gable[2], 0.22, "carving", 8)
    for a, b in zip(front, front[1:]):
        a, b = np.array(a), np.array(b)
        length = np.linalg.norm(b - a)
        # Stone parapet with pierced bays, a top rail and vase-shaped balusters.
        m.wall(a, b, 29.65, 30.04, "carving")
        rod(m, at(a, 31.13), at(b, 31.13), 0.16, "carving", 8)
        for f in np.linspace(0, 1, max(2, round(length / 0.70)), endpoint=False):
            lathe(
                m,
                *(a + (b - a) * f),
                [(30, 0.17), (30.27, 0.13), (30.47, 0.19), (30.79, 0.09), (31.09, 0.14)],
                "carving",
                8,
            )
    for y in (-6.5, 0.72, 8.2, 17.6):
        x, z = (30.78, 32.1) if y == 0.72 else (28.8, 31.22)
        saint(m, (x, y, z))


def stair_lantern(m):
    # A separate onion-capped lantern stands on the north-east cross roof.
    # Sections of the photomesh put its shaft at (19.4,15.8) and tip at 46.9.
    c = np.array([19.4, 15.8])
    lathe(m, *c, [(32, 1.6), (34.3, 1.74), (34.72, 1.97), (35.05, 1.55)], "copper", 16)
    for r in circle(8, math.pi / 8):
        lathe(m, *(c + r * 1.26), [(34.97, 0.21), (35.20, 0.23), (37.64, 0.17), (37.91, 0.27)], "seam", 8)
    metal_roof(
        m,
        c,
        [
            (37.8, 1.60),
            (38.18, 1.87),
            (38.45, 1.52),
            (39.25, 1.12),
            (39.88, 0.83),
            (40.15, 1.06),
            (40.42, 0.95),
        ],
        24,
    )
    for r in circle(8):
        rod(m, at(c + 0.65 * r, 40.35), at(c + 0.65 * r, 41.92), 0.118, "copper", 6)
    metal_roof(
        m, c, [(41.85, 1.08), (42.10, 1.22), (42.57, 1.05), (43.22, 0.70), (43.80, 0.21), (44.4, 0.14)], 24
    )
    lathe(m, *c, [(44.31, 0.14), (44.62, 0.34), (44.98, 0.20), (46.87, 0.045)], "gold", 10)


def build():
    tris, _ = survey("mikulas-ms", FRAME)
    # Only the sampled details are packed; the source clay panel sets the tile colour.
    names = (
        "base-stone",
        "choir-window",
        "civic-arms",
        "dial",
        "dormer",
        "drum-bay",
        "nave-capital",
        "nave-hood",
        "watch-room",
        "west-front",
    )
    panels = {name: Image.open(HERE / f"{name}.webp").convert("RGB") for name in names}
    panels.update(
        {
            "louvre": Image.new("RGB", (8, 8), (54, 52, 48)),
            "bronze": Image.new("RGB", (8, 8), (112, 89, 56)),
            "metal": weathered_copper(),
            "roof-tiles": tiled_roof(Image.open(HERE / "clay.webp")),
            "dial": enamel_dial(panels["dial"]),
            "west-stucco": masonry_texture(panels["west-front"]),
            "west-front": light_carved_stone(panels["west-front"]),
            "oak": Image.new("RGB", (8, 8), (94, 70, 53)),
            "oak-bead": Image.new("RGB", (8, 8), (120, 94, 70)),
        }
    )
    mesh = Building(Atlas(2048, panels))
    xy = tris[:, :, :2]
    on_drum = np.linalg.norm(xy - DOME, axis=2).max(1) < 12.4
    on_tower = np.linalg.norm(xy - TOWER, axis=2).max(1) < 9.7
    roof(mesh, tris[~(on_drum | on_tower) | (tris[:, :, 2].max(1) < 37)])
    south(mesh)
    courtyard(mesh)
    stair_lantern(mesh)
    choir(mesh)
    west_front(mesh, saint)
    dome(mesh)
    tower(mesh)
    mesh.save(
        ROOT / "public/mala-strana-nicholas.glb",
        "St Nicholas on Malostranské náměstí",
        "CC BY-SA 4.0. Survey: IPR Praha (CC BY 4.0). Civic arms: Joker Island (public domain). "
        "Adapted photographs: Ludek, Radler59, Matěj Orlický and "
        "Petr Šmerkl, Wikipedia. See assets/SOURCES.md, St Nicholas in Malá Strana.",
    )


if __name__ == "__main__":
    build()
