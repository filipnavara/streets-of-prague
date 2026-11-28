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
from craft import Atlas, Building, at, drum, edges, lathe, rod, shell, survey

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


def sculpted_front(m):
    # Trace the balustrade, scrolls and central gable on the rectified west
    # elevation. The three bays bow in plan; the central door sits behind columns.
    outline = [
        (0, 109),
        (8, 114),
        (23, 118),
        (40, 117),
        (54, 113),
        (63, 106),
        (68, 91),
        (71, 68),
        (72, 55),
        (83, 51),
        (92, 48),
        (103, 39),
        (110, 29),
        (122, 21),
        (132, 18),
        (144, 18),
        (155, 21),
        (167, 26),
        (178, 36),
        (184, 39),
        (181, 51),
        (181, 69),
        (185, 81),
        (192, 94),
        (196, 105),
        (208, 114),
        (221, 118),
        (238, 118),
        (250, 114),
        (257, 109),
    ]

    # Pixel positions on the 258 x 340 reference (image Y increases down).
    def point(px, py, offset=0):
        u = px / 257
        depth = 0.54 + 0.53 * math.cos(math.tau * (u - 0.50) * 2)
        return np.array([-38.71 - depth - offset, 17.45 - u * 31.18, (1 - py / 339) * 42.5])

    for (x0, y0), (x1, y1) in zip(outline, outline[1:]):
        a, b = point(x0, y0), point(x1, y1)
        bottom = [point(x0, 339), point(x1, 339)]
        m.face(
            [*bottom, b, a],
            "west-front",
            [(x0 / 257, 1), (x1 / 257, 1), (x1 / 257, y1 / 339), (x0 / 257, y0 / 339)],
        )
        back = np.array([1.55, 0, 0])
        m.face([a, b, b + back, a + back], "carving")
        m.face([a + back, b + back, bottom[1] + back, bottom[0] + back], "plaster")
        # Shallow stone ledges across the balcony and under the three pediments.
        for py, projection in [(231, 0.26), (240, 0.39)]:
            p, q = point(x0, py, projection), point(x1, py, projection)
            m.face([p, q, q + [0, 0, 0.18], p + [0, 0, 0.18]], "sandstone")
            m.face(
                [p + [0, 0, 0.18], q + [0, 0, 0.18], q + [projection, 0, 0.18], p + [projection, 0, 0.18]],
                "carving",
            )
    for x, y in (outline[0], outline[-1]):
        a, b = point(x, 339), point(x, y)
        side = [a, b, b + [1.55, 0, 0], a + [1.55, 0, 0]]
        m.face(side if x == 0 else side[::-1], "plaster")
    for px in (80, 93, 168, 177):
        b = point(px, np.interp(px, *np.array(outline).T))
        lathe(
            m,
            *b[:2],
            [
                (b[2] - 0.26, 0.30),
                (b[2] + 0.20, 0.37),
                (b[2] + 0.46, 0.19),
                (b[2] + 0.79, 0.34),
                (b[2] + 1.16, 0.21),
                (b[2] + 1.53, 0.04),
            ],
            "carving",
            10,
        )
    for px in (3, 64, 193, 254):
        saint(m, point(px, np.interp(px, *np.array(outline).T)))
    p = point(130, 18)
    rod(m, p, p + [0, 0, 3.4], 0.11, "gold")
    rod(m, p + [0, -0.92, 2.48], p + [0, 0.92, 2.48], 0.10, "gold")
    for px in (78, 92, 163, 177):
        p = point(px, 339, 0.14)
        lathe(
            m,
            *p[:2],
            [
                (0, 0.71),
                (1.7, 0.71),
                (1.89, 0.55),
                (2.12, 0.62),
                (2.43, 0.48),
                (10.36, 0.41),
                (10.57, 0.55),
                (10.86, 0.68),
                (11.2, 0.65),
            ],
            "sandstone",
            14,
        )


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
    drum(m, ring, 30.9, 47.95, "plaster")
    for i, (a, b) in enumerate(edges(ring)):
        if i % 2 == 0:
            n = directions[i // 2]
            m.wall(a + 0.04 * n, b + 0.04 * n, 31.3, 45.20, "drum-bay")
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


def tower(m):
    # Square tower above the louvres, stone gallery, clock stage and copper helm.
    # The corners are chamfered on the two stone stages and on the clock housing.
    def stage(width, bevel, base, top, texture):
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
        drum(m, ring, base, top, "plaster")
        for i, (a, b) in enumerate(edges(ring)):
            if i % 2 == 0 and texture:
                out = (a + b) / 2 - TOWER
                out *= 0.035 / np.linalg.norm(out)
                m.wall(a + out, b + out, base, top, texture)
        return ring

    # The survey's shaft below the first bell stage is pinched between the
    # attached choir and the lane. Keep its broad corners and narrower faces.
    base = stage(12.7, 2.65, -0.20, 12.4, "lower-window")
    stage(12.7, 2.65, 12.4, 28.44, "lower-window")
    for z in (1.2, 12.4, 27.8):
        m.course(base, (z, 0), (z + 0.36, 0.34), "carving")
    lo = stage(10.7, 1.32, 28.35, 40.1, "bells")
    m.course(lo, (39.8, 0), (40.26, 0.65), "carving")
    m.course(lo, (40.26, 0.65), (40.62, 0.52), "sandstone")
    for a, b in edges(lo):
        rod(m, at(a, 42.15), at(b, 42.15), 0.105, "iron")
        for f in np.linspace(0, 1, max(2, int(np.linalg.norm(b - a) / 0.55)), endpoint=False):
            p = a + f * (b - a)
            rod(m, at(p, 40.55), at(p, 42.15), 0.052, "iron", 5)
        lathe(m, *a, [(40.45, 0.31), (42.1, 0.27), (42.29, 0.36)], "carving", 8)
    hi = stage(7.8, 0.63, 40.35, 50.70, "watch-room")
    m.course(hi, (50.27, 0), (50.72, 0.36), "carving")
    clock = stage(7.88, 0.68, 50.65, 55.8, None)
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
            m.wall(p, q, 0.16, 2, "sandstone")
            m.wall(p, q, 2, 29.74, "plaster")
            outward = np.array([q[1] - p[1], p[0] - q[0]]) / np.linalg.norm(q - p)
            left, right = 0.75 * p + 0.25 * q + 0.04 * outward, 0.25 * p + 0.75 * q + 0.04 * outward
            for sill, lintel in [(4.3, 11.8), (18.3, 26.3)]:
                m.face(
                    [at(left, sill), at(right, sill), at(right, lintel), at(left, lintel)],
                    "lower-window",
                    [(0.19, 0.94), (0.82, 0.94), (0.82, 0.34), (0.19, 0.34)],
                )
                m.wall(left + 0.12 * outward, right + 0.12 * outward, sill - 0.21, sill, "carving")
            pilaster = p + (q - p) * 0.06
            lathe(
                m,
                *pilaster,
                [(2, 0.33), (2.5, 0.39), (2.8, 0.28), (28.4, 0.28), (28.8, 0.43), (29.4, 0.43)],
                "carving",
                8,
            )
        for z in (2, 15, 29.7):
            out = np.array([(b - a)[1], (a - b)[0]]) / d * 0.32
            m.wall(a + out, b + out, z - 0.35, z, "carving")
            m.face([at(a + out, z), at(b + out, z), at(b, z), at(a, z)], "sandstone")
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


def nave(m, tris):
    # The survey ends the nave ridge in a triangular west wall. The real
    # roof is hipped behind the freestanding scrolls of the west front.
    xy = tris[:, :, :2]
    old_west_wall = xy[:, :, 0].max(1) < -38.3
    tris = tris[~old_west_wall].copy()
    tip = (tris[:, :, 0] < -38.3) & (tris[:, :, 2] > 41)
    tris[:, :, 0][tip] = -28.2
    # East walls now have modelled bays and cornices. Retain the roofs and
    # the narrow returns, including the original connection with the college.
    # On the short roof east of the drum, the aerial texture projects pieces
    # of the tower and sky onto the clay. Map clean courses over its slopes.
    p = tris[:, :, :3]
    normals = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    choir_roof = (
        (p[:, :, 0].mean(1) > 14)
        & (p[:, :, 2].min(1) > 26)
        & (normals[:, 2] > 0.14 * np.linalg.norm(normals, axis=1))
    )
    shell(m, tris[~choir_roof], 100)
    for tri in p[choir_roof]:
        m.face(tri, "clay", np.column_stack(((tri[:, 1] + 20) / 41, (tri[:, 0] - 5) / 29)))
    m.face(
        [(-38.39, 17.45, 27.68), (-38.62, -13.72, 27.60), (-28.2, 1.6, 41.4)],
        "clay",
        [(0, 1), (1, 1), (0.5, 0)],
    )


def build():
    tris, photo = survey("mikulas-ms", FRAME)
    panels = {p.stem: Image.open(p).convert("RGB") for p in sorted(HERE.glob("*.webp"))}
    mesh = Building(Atlas(2048, dict(panels, survey=photo, metal=weathered_copper())))
    xy = tris[:, :, :2]
    on_drum = np.linalg.norm(xy - DOME, axis=2).max(1) < 12.4
    on_tower = np.linalg.norm(xy - TOWER, axis=2).max(1) < 9.7
    nave(mesh, tris[~(on_drum | on_tower)])
    shell(mesh, tris[on_drum], 32)
    choir(mesh)
    sculpted_front(mesh)
    dome(mesh)
    tower(mesh)
    mesh.save(
        ROOT / "public/mala-strana-nicholas.glb",
        "St Nicholas on Malostranské náměstí",
        "CC BY-SA 4.0. Survey: IPR Praha (CC BY 4.0). Adapted photographs: Ludek, Radler59 and "
        "Petr Šmerkl, Wikipedia. See assets/SOURCES.md, St Nicholas in Malá Strana.",
    )


if __name__ == "__main__":
    build()
