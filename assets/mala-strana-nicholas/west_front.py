"""The three bays facing the upper part of Malostranské náměstí.

Horizontal and vertical positions follow the rectified west elevation at
258 × 340 px. Depths are in metres, positive toward the square.
"""

import math
from itertools import pairwise

import numpy as np
import shapely
from craft import rod
from PIL import Image, ImageFilter, ImageOps
from shapely.geometry import Polygon, box

SKYLINE = [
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
# The central bay swells into the square between the two concave returns.
STATIONS = np.linspace(0, 257, 37)
OFFSETS = 0.68 + 0.86 * np.cos((STATIONS - 129) * math.tau / 122)
STONE = "carving"


def masonry_texture(elevation):
    # Keep weathering and fine stucco relief in the otherwise bare wall fields.
    # Soften the baked shadows and mask details now built into the mesh.
    im = elevation.resize((340, 448), Image.Resampling.LANCZOS)
    rgb = np.asarray(im, dtype=float)
    soft = np.asarray(im.filter(ImageFilter.GaussianBlur(9)), dtype=float)
    sample = np.array([211, 199, 177]) + 0.70 * (rgb - soft) + 0.25 * (soft - [170, 162, 145])
    yy, xx = np.mgrid[0:448, 0:340]
    u, v = xx * 257 / 339, yy * 339 / 447
    exclusions = [
        (61, 194, 218, 337),
        (106, 148, 49, 101),
        (109, 149, 18, 51),
        (13, 57, 167, 225),
        (199, 243, 167, 225),
        (14, 57, 240, 338),
        (200, 244, 240, 338),
    ]
    for x0, x1, y0, y1 in exclusions:
        distance = np.maximum.reduce([x0 - u, u - x1, y0 - v, v - y1])
        blend = np.clip(distance / 3, 0, 1)[:, :, None]
        sample = sample * blend + np.array([211, 199, 177]) * (1 - blend)
    return Image.fromarray(np.uint8(np.clip(sample, 0, 255)))


def light_carved_stone(elevation):
    # The balcony casts a deep shadow onto its capitals and the arms in the
    # reference. Recover the carving in limestone tones; the mesh casts its own shadow.
    out = elevation.copy()
    for left, top, right, bottom in [(59, 159, 70, 170), (118, 248, 143, 268)]:
        region = (
            int(left * out.width / 257),
            int(top * out.height / 339),
            math.ceil(right * out.width / 257),
            math.ceil(bottom * out.height / 339),
        )
        relief = ImageOps.autocontrast(out.crop(region).convert("L"), cutoff=1)
        out.paste(ImageOps.colorize(relief, (134, 116, 93), (214, 200, 174)), region)
    return out


def lathe(m, x, y, profile, mat, sides):
    # Share radial normals around the shaft; each bead still has its own profile
    # break. This also keeps the many small balusters within the indexed mesh.
    angles = np.arange(sides) * math.tau / sides
    rays = np.column_stack((np.cos(angles), np.sin(angles)))
    for (z, r), (h, s) in pairwise(profile):
        normals = np.column_stack((rays * (h - z), np.full(sides, r - s)))
        normals /= np.linalg.norm(normals, axis=1)[:, None]
        lo = np.column_stack(((x, y) + r * rays, np.full(sides, z)))
        hi = np.column_stack(((x, y) + s * rays, np.full(sides, h)))
        for i in range(sides):
            j = (i + 1) % sides
            m.face(
                [lo[i], lo[j], hi[j], hi[i]],
                mat,
                [(i / sides, 1), ((i + 1) / sides, 1), ((i + 1) / sides, 0), (i / sides, 0)],
                normals[[i, j, j, i]],
            )
    m.face(hi, mat)


def point(u, v, depth=0):
    # The west door is uphill from the tower. At its threshold the pavement
    # stands 5.95 m above the model origin; below the balcony fit the levels
    # between here and the sill, then extend the foundation into the slope.
    height = np.interp(v, [0, 235, 335, 415], [42.5, 13.04, 6.20, -2])
    return np.array([-38.78 - np.interp(u, STATIONS, OFFSETS) - depth, 17.45 - 31.18 * u / 257, height])


def photo(m, coords, depth):
    m.face([point(u, v, depth) for u, v in coords], "west-front", [(u / 257, v / 339) for u, v in coords])


def arch(u, half, sill, spring, rise):
    crown = [(u + half * math.cos(a), spring - rise * math.sin(a)) for a in np.linspace(0, math.pi, 13)]
    return [(u - half, sill), (u + half, sill), *crown]


def join(m, a, b, material):
    for i in range(len(a)):
        j = (i + 1) % len(a)
        m.face([a[i], a[j], b[j], b[i]], material)


def opening(m, u, half, sill, spring, rise, depth, kind):
    """Splayed stone jamb and a stepped architrave around one actual wall opening."""

    def ring(extra, offset):
        return [point(x, y, offset) for x, y in arch(u, half + extra, sill + extra, spring, rise + extra)]

    rings = [
        ring(2.8, -0.06),
        ring(2.8, 0.19),
        ring(2.25, 0.29),
        ring(1.58, 0.23),
        ring(0.84, 0.32),
        ring(0, 0.29),
        ring(0, 0),
        ring(-0.76, -depth),
    ]
    if kind == "door":
        # A planar door assembly within the bowed front. Its transom, leaves
        # and panels all reference the same rebate.
        door_x = point(u, 0, -depth)[0]
        for p in rings[-1]:
            p[0] = door_x
    for a, b in pairwise(rings):
        join(m, a, b, STONE)
    back = arch(u, half - 0.76, sill - 0.76, spring, rise - 0.76)
    if kind == "door":
        # Heavy double leaves with a glazed iron transom above.
        m.face(rings[-1], "oak")

        def door_panel(left, right, top, bottom, z0, z1, mat):
            m.box(
                door_x - z1,
                point(right, top)[1],
                door_x - z0,
                point(left, top)[1],
                point(left, bottom)[2],
                point(right, top)[2],
                mat,
            )

        for side in [-1, 1]:
            centre = u + side * half * 0.46
            for y0, y1 in [(308, 318.9), (321, 332)]:
                door_panel(centre - half * 0.36, centre + half * 0.36, y0, y1, 0, 0.095, "oak-bead")
                door_panel(centre - half * 0.28, centre + half * 0.28, y0 + 0.9, y1 - 0.9, 0.095, 0.14, "oak")
            handle = point(u + side * 1.45, 319)
            handle[0] = door_x - 0.18
            rod(m, handle, handle + [0, 0, 0.34], 0.045, "gold", 8)
        door_panel(u - 0.25, u + 0.25, 304, 334, 0, 0.075, "oak-bead")
        door_panel(u - half + 0.8, u + half - 0.8, 303.8, 305.6, 0, 0.17, "oak-bead")
        transom = [
            (u - half + 0.85, 303.8),
            (u + half - 0.85, 303.8),
            (u + half - 0.85, 290),
            (u - half + 0.85, 290),
        ]
        pane = [point(x, y) for x, y in transom]
        for p in pane:
            p[0] = door_x - 0.035
        m.face(pane, "west-front", [(x / 257, y / 339) for x, y in transom])
    elif kind == "niche":
        m.face(rings[-1], "sandstone")
    else:
        photo(m, back, -depth)
        # Set the main glazing bars in front of the leaded glass.
        for f in (-0.48, 0, 0.48):
            x = u + f * (half - 0.76)
            top = spring - (rise - 0.76) * math.sqrt(1 - f * f)
            rod(m, point(x, sill - 0.85, -depth + 0.05), point(x, top + 0.22, -depth + 0.05), 0.039, "lead", 6)
        for y in np.arange(spring + 4, sill - 1, 12):
            rod(
                m,
                point(u - half + 0.85, y, -depth + 0.06),
                point(u + half - 0.85, y, -depth + 0.06),
                0.04,
                "lead",
                6,
            )


def block(m, left, right, top, bottom, back, front, mat):
    outline = [(left, bottom), (right, bottom), (right, top), (left, top)]
    a, b = ([point(u, v, d) for u, v in outline] for d in [back, front])
    join(m, a, b, mat)
    m.face(b, mat)


def beam(m, path, thickness, back, front, mat):
    """A moulding that follows the wall in plan and the pediment in elevation."""

    def section(x, y):
        return [
            point(x, y + dy, d)
            for dy, d in [
                (0, back),
                (0, front),
                (0.22 * thickness, front + 0.09),
                (0.56 * thickness, front),
                (thickness, front - 0.11),
                (thickness, back),
            ]
        ]

    for (x, y), (u, v) in pairwise(path):
        a, b = section(x, y), section(u, v)
        # Outward-facing top, fascia and underside, even along the rising arches.
        join(m, a, b, mat)
    m.face(section(*path[0])[::-1], mat)
    m.face(section(*path[-1]), mat)


def masonry(m, openings):
    outer = Polygon([*SKYLINE, (257, 415), (0, 415)])
    holes = [arch(*o[:5]) for o in openings]
    wall = Polygon(outer.exterior.coords, holes)
    # Slice in plan before triangulating to retain the three bay curves across
    # the flat areas between openings. The facing stops at each stone reveal.
    for left, right in pairwise(STATIONS):
        # The slope changes the vertical scale at the balcony and threshold.
        # Keep those breaks in the UV mapping, particularly beside the door.
        for top, bottom in [(-5, 235), (235, 335), (335, 420)]:
            shape = wall.intersection(box(left, top, right, bottom))
            for tri in shapely.constrained_delaunay_triangles(shape).geoms:
                coords = list(tri.exterior.coords)[:3]
                if tri.exterior.is_ccw:
                    coords.reverse()
                m.face(
                    [point(x, y) for x, y in coords],
                    "west-stucco",
                    [(x / 257, min(y / 339, 1)) for x, y in coords],
                )
        # Cap the full rear face behind the deepest door and statue niche.
        for tri in shapely.constrained_delaunay_triangles(outer.intersection(box(left, -5, right, 420))).geoms:
            coords = list(tri.exterior.coords)[:3]
            if not tri.exterior.is_ccw:
                coords.reverse()
            m.face([point(x, y, -2) for x, y in coords], "plaster")
    outline = list(outer.exterior.coords)[:-1]
    join(m, [point(x, y) for x, y in outline], [point(x, y, -2) for x, y in outline], STONE)


def carving(m, outline, depth, edge=STONE):
    # Project only this cartouche or tympanum onto its carved stone backing.
    polygon = shapely.orient_polygons(Polygon(outline), exterior_cw=True)
    loop = list(polygon.exterior.coords)[:-1]
    join(m, [point(x, y, -0.04) for x, y in loop], [point(x, y, depth) for x, y in loop], edge)
    for tri in shapely.constrained_delaunay_triangles(polygon).geoms:
        coords = list(tri.exterior.coords)[:3]
        photo(m, coords[::-1] if tri.exterior.is_ccw else coords, depth)


def window_hoods(m):
    # The side bays have a scalloped hood upstairs, a broken pediment below
    # and upturned scrolls on either side of the square lower grille.
    for u in (35, 221):
        for y, profile in [
            (
                186,
                [
                    (-17, -8),
                    (-14, -8),
                    (-12, -10),
                    (-10, -14),
                    (-6, -16),
                    (0, -17),
                    (6, -16),
                    (10, -14),
                    (12, -10),
                    (14, -8),
                    (17, -8),
                ],
            ),
            (255, [(-18, 0), (-16, -3), (-10, -7), (-5, -9), (0, -9), (5, -9), (10, -7), (16, -3), (18, 0)]),
            (
                294,
                [(-19, -10), (-16, -7), (-13, -4), (-7, -4), (0, -7), (7, -4), (13, -4), (16, -7), (19, -10)],
            ),
        ]:
            path = [(u + dx, y + dy) for dx, dy in profile]
            carving(m, [(u - 13, y + 1), (u + 13, y + 1), *reversed(path)], 0.25)
            beam(m, path, 1.8, 0.15, 0.53, STONE)
        for rail in [223, 287, 333]:
            beam(m, [(u - 13, rail), (u + 13, rail)], 1.65, -0.03, 0.43, STONE)
    # Scrolled shoulders and the stone lip along the crown of the central attic.
    for pts in [
        [(44, 111), (56, 104), (64, 94), (70, 81), (73, 68)],
        [(213, 112), (203, 104), (193, 92), (185, 77), (182, 64)],
    ]:
        path = sorted(pts)
        beam(m, path, 2.0, -0.03, 0.34, STONE)
    path = [
        (73, 58),
        (85, 54),
        (97, 48),
        (108, 43),
        (115, 41),
        (125, 45),
        (131, 49),
        (138, 46),
        (149, 42),
        (160, 40),
        (173, 41),
        (181, 44),
    ]
    beam(m, path, 2.2, -0.03, 0.53, STONE)


def portal_and_balcony(m, saint):
    # Stone stoop fitted to the slope of the square. Each lower tread
    # continues beneath the one above it so the sides are closed from the lane.
    for i in range(7):
        front = 2.25 - i * 0.31
        m.box(-40.31 - front, -0.52 + i * 0.025, -38.7, 4.10 - i * 0.025, 4.54, 5.04 + i * 0.193, "granite")
    # Paired columns, individual square plinths and scrolling capitals
    # carry the balcony clear of the door. Local photo panels supply the
    # carving on the faces of the projecting capitals.
    for u in (78.5, 92, 168.5, 179.5):
        p = point(u, 335, 0.92)
        x, y = p[:2]
        m.box(x - 0.61, y - 0.65, x + 0.60, y + 0.65, 4.05, 6.84, "sandstone")
        lathe(
            m,
            x,
            y,
            [
                (6.83, 0.62),
                (7.0, 0.68),
                (7.12, 0.57),
                (7.19, 0.61),
                (7.32, 0.49),
                (8.65, 0.51),
                (10.67, 0.42),
                (10.85, 0.47),
                (10.98, 0.52),
                (11.08, 0.43),
                (11.25, 0.53),
                (11.53, 0.68),
                (11.62, 0.66),
            ],
            "sandstone",
            16,
        )
        m.box(x - 0.69, y - 0.69, x + 0.68, y + 0.69, 11.58, 12.36, STONE)
        for sign in [-1, 1]:
            # Spiral volutes curl underneath the square abacus.
            theta = np.linspace(0, math.tau * 1.35, 12)
            spiral = [
                np.array(
                    [
                        x - 0.61,
                        y + sign * (0.42 + 0.18 * math.exp(-a * 0.18) * math.cos(a)),
                        11.65 + 0.18 * math.exp(-a * 0.18) * math.sin(a),
                    ]
                )
                for a in theta
            ]
            for a, b in pairwise(spiral):
                rod(m, a, b, 0.043, STONE, 5)
        # Acanthus carving from the pilaster above, clear of the shadow cast
        # by the projecting balcony in the ground-floor photograph.
        m.face(
            [
                [x - 0.70, y + 0.67, 11.60],
                [x - 0.70, y - 0.67, 11.60],
                [x - 0.70, y - 0.67, 12.23],
                [x - 0.70, y + 0.67, 12.23],
            ],
            "west-front",
            [(60 / 257, 169 / 339), (69 / 257, 169 / 339), (69 / 257, 160 / 339), (60 / 257, 160 / 339)],
        )
    # Advance the balcony slab across the columns, with a pierced parapet.
    path = [(x, 237 + 1.25 * math.cos((x - 129) * math.pi / 65)) for x in np.linspace(64, 193, 20)]
    beam(m, path, 9.6, -0.06, 1.83, "sandstone")
    rail = [(x, y - 10.3) for x, y in path]
    beam(m, rail, 1.6, 1.24, 1.81, STONE)
    for u in np.linspace(65.5, 191.5, 30):
        v = 237 + 1.25 * math.cos((u - 129) * math.pi / 65)
        x, y, z = point(u, v, 1.52)
        h = point(u, v - 9.0)[2] - z
        lathe(
            m,
            x,
            y,
            [(z, 0.15), (z + 0.15 * h, 0.18), (z + 0.48 * h, 0.11), (z + 0.66 * h, 0.17), (z + h, 0.13)],
            STONE,
            7,
        )
    for u in (79, 93, 170, 183):
        p = point(u, 227 + 1.25 * math.cos((u - 129) * math.pi / 65), 1.52)
        m.box(p[0] - 0.34, p[1] - 0.36, p[0] + 0.34, p[1] + 0.36, p[2] - 0.18, p[2] + 0.20, "sandstone")
        saint(m, p + [0, 0, 0.2])
    # Broken, scrolled stone hood over the portal plaque. The arms over the
    # keystone sit forward on their own shaped backing.
    hood = [
        (108, 278),
        (114, 278),
        (120, 277),
        (125, 274),
        (130, 273),
        (135, 274),
        (141, 277),
        (147, 278),
        (152, 278),
    ]
    beam(m, hood, 3.0, 0, 0.72, STONE)
    arms = [
        (123, 269),
        (137, 269),
        (140, 263),
        (142, 257),
        (137, 254),
        (134, 249),
        (127, 249),
        (125, 253),
        (120, 254),
        (119, 258),
        (122, 263),
    ]
    carving(m, arms, 0.58)
    shield = [(130, 265.3), (134.2, 262), (135, 256.3), (131.5, 254.2), (126.2, 255.1), (125.8, 260.8)]
    carving(m, shield, 0.72)
    plaque = [(117, 275), (143, 275), (139, 268), (121, 268)]
    carving(m, plaque, 0.68)
    for sign in (-1, 1):
        line = [(130 + sign * x, y) for x, y in [(8, 271), (11, 267), (12, 262), (15, 260), (16, 258)]]
        beam(m, sorted(line), 1.2, 0.08, 0.49, STONE)
    for u in (114.4, 145.6):
        block(m, u - 1.9, u + 1.9, 282, 335, 0, 0.51, "sandstone")
        block(m, u - 2.8, u + 2.8, 280, 284, 0, 0.65, STONE)
    beam(m, [(116, 286), (144, 286)], 2.5, -0.02, 0.65, STONE)


def west_front(m, saint):
    openings = [
        (130, 11, 335, 289, 1.2, 1.25, "door"),
        (130, 11.3, 222, 151, 7.4, 0.81, "window"),
        (130, 11.0, 96, 62, 10.2, 0.90, "niche"),
    ]
    for u in (35, 221):
        openings.extend(
            [
                (u, 10.1, 222, 190, 4.0, 0.52, "window"),
                (u, 9.1, 287, 258, 6.3, 0.57, "window"),
                (u, 9.0, 335, 299, 2.6, 0.54, "window"),
            ]
        )
    masonry(m, openings)
    for o in openings:
        opening(m, *o)

    # The three curved pediments have a moulded upper course and a separate
    # return below. Pilasters rise through the storeys at their springings.
    for left, right, peak, spring in [(0, 73, 128, 138), (76, 187, 115, 141), (189, 257, 128, 138)]:
        curve = [
            (x, spring - (spring - peak) * math.sin(math.pi * (x - left) / (right - left)) ** 1.35)
            for x in np.linspace(left, right, 19)
        ]
        beam(m, curve, 3.75, -0.05, 0.74, STONE)
    lower = [(x, 146.0 + 2.8 * math.cos((x - 76) * math.tau / 112)) for x in np.linspace(0, 257, 45)]
    beam(m, lower, 5.0, -0.05, 0.79, "sandstone")
    for u in (3, 66, 82, 95, 163, 178, 191, 254):
        for top, bottom in [(154, 223), (247, 339)]:
            if top == 247 and u in (82, 95, 163, 178):
                continue
            block(m, u - 2.2, u + 2.2, top + 3, bottom, 0, 0.23, "plaster")
            block(m, u - 3.2, u + 3.2, top - 1, top + 2, 0, 0.42, STONE)
            block(m, u - 2.8, u + 2.8, bottom - 2, bottom, 0, 0.39, STONE)
    # Continuous stringcourse at the spring of the balcony over both outer bays.
    for left, right in [(0, 64), (193, 257)]:
        beam(m, [(u, 231) for u in np.linspace(left, right, 10)], 6.1, -0.03, 0.54, STONE)
    window_hoods(m)
    portal_and_balcony(m, saint)

    # The upper gable bears St Nicholas in a deep niche below the gilded IHS.
    p = point(130, 96, -0.29)
    m.box(p[0] - 0.45, p[1] - 0.62, p[0] + 0.38, p[1] + 0.62, p[2] - 0.06, p[2] + 0.40, STONE)
    saint(m, p + [0, 0, 0.4])
    lathe(
        m,
        p[0] - 0.06,
        p[1] + 0.03,
        [(p[2] + 2.36, 0.16), (p[2] + 2.50, 0.21), (p[2] + 2.76, 0.035)],
        "sandstone",
        8,
    )
    rod(m, p + [-0.19, 0.44, 0.35], p + [-0.20, 0.44, 2.9], 0.047, "gold", 6)
    for u in (78, 93, 166, 178):
        top = float(np.interp(u, [72, 93, 130, 167, 184], [55, 50, 47, 47, 44]))
        block(m, u - 2.1, u + 2.1, top + 1, 104, -0.03, 0.25, "plaster")
        block(m, u - 2.8, u + 2.8, top, top + 2, -0.03, 0.46, STONE)
    medallion = [(130, 51), (143, 43), (148, 29), (136, 22), (125, 23), (113, 31), (115, 43)]
    carving(m, medallion, 0.32)
    beam(m, SKYLINE, 2.0, -0.10, 0.40, STONE)
    for u in (80, 93, 168, 177):
        b = point(u, np.interp(u, *np.array(SKYLINE).T))
        lathe(
            m,
            *b[:2],
            [
                (b[2] - 0.18, 0.28),
                (b[2] + 0.2, 0.37),
                (b[2] + 0.47, 0.19),
                (b[2] + 0.79, 0.34),
                (b[2] + 1.14, 0.19),
                (b[2] + 1.52, 0.04),
            ],
            STONE,
            10,
        )
    for u in (3, 64, 193, 254):
        saint(m, point(u, np.interp(u, *np.array(SKYLINE).T)))
    cross = point(130, 18)
    rod(m, cross, cross + [0, 0, 3.4], 0.11, "gold")
    rod(m, cross + [0, -0.92, 2.48], cross + [0, 0.92, 2.48], 0.10, "gold")
