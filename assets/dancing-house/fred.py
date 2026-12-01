"""Fred and the river wing of Tančící dům. Model metres east/north, 195 m datum.

Sections through IPR's textured survey give the widening concrete tower, the
recessed shopfront and the roof silhouette. The LOD3 gives the rear wall and
party-wall returns. The Medusa, window boxes and concrete seams are modelled.
"""

import math

import numpy as np
from PIL import Image, ImageDraw
from shapely import constrained_delaunay_triangles, get_parts
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient

from craft import lathe, rod

COLORS = {
    "fred-concrete": (221, 217, 204),
    "fred-soffit": (197, 194, 179),
    "fred-joint": (145, 145, 133),
    "fred-rail": (129, 137, 135),
    "fred-rim": (157, 162, 155),
    "fred-reveal": (87, 94, 92),
    "fred-roof": (135, 140, 137),
    "fred-zinc": (144, 151, 148),
    "fred-steel": (156, 162, 157),
    "fred-wire": (103, 113, 114),
    "fred-dark": (67, 76, 78),
    "fred-brass": (183, 174, 151),
}


def images():
    images = {}
    y, x = np.mgrid[:96, :64]
    for i in range(4):
        # A cool sky above the dark, warm reflection of the embankment.
        skyline = 28 + 9 * np.sin((x + i * 11) * 0.065) - 7 * np.cos(x * 0.17 + i)
        sunlight = 8 * np.cos((x - 8 * i) / 24) + 10 * (1 - y / 96)
        low = np.where(y > skyline, -14, 6)
        c = (76 + i * 2, 102 + i * 2, 108 + i * 2) + (sunlight + low)[:, :, None]
        im = Image.fromarray(np.uint8(c))
        d = ImageDraw.Draw(im)
        for u in (1, 31, 62):
            d.line((u, 0, u, 96), fill=(164, 168, 155), width=2)
        d.line((0, 21, 64, 21), fill=(170, 170, 155), width=2)
        images[f"fred-pane-{i}"] = im
    im = Image.new("RGB", (80, 128))
    d = ImageDraw.Draw(im)
    for y in range(128):
        shade = 7 * math.cos(y * 0.025)
        d.line((0, y, 80, y), fill=tuple(int(c + shade) for c in (64, 89, 87)))
    for x in (3, 42, 76):
        d.line((x, 0, x, 128), fill=(78, 86, 80), width=2)
        d.line((x + 1, 0, x + 1, 128), fill=(142, 151, 134))
    d.line((0, 42, 80, 42), fill=(156, 156, 139), width=2)
    images["fred-shop"] = im
    return images


def cap(m, outline, z, material, down=False):
    for tri in get_parts(constrained_delaunay_triangles(Polygon(outline).buffer(0))):
        points = list(orient(tri, -1 if down else 1).exterior.coords)[:3]
        m.face([(x, y, z) for x, y in points], material)


def patch(m, points, mat):
    # The formed concrete twists; explicitly triangulate every nonplanar quad.
    m.face([points[0], points[1], points[2]], mat)
    m.face([points[0], points[2], points[3]], mat)


def window(m, skin, left, right, base, head, variant):
    # Four splayed cheeks take a flat projecting sash off a curved, moving wall.
    corners = [skin(left, base), skin(right, base), skin(right, head), skin(left, head)]
    mid = (left + right) / 2
    axis = skin(right, (base + head) / 2) - skin(left, (base + head) / 2)
    axis[2] = 0
    axis /= np.linalg.norm(axis)
    normal = np.array([axis[1], -axis[0], 0])
    centre = skin(mid, (base + head) / 2) + normal * (0.39 + 0.07 * math.sin(variant))
    w = np.linalg.norm((corners[1] - corners[0])[:2]) / 2
    h = (head - base) / 2
    outer, inner, glass = [], [], []
    for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        outer.append(centre + axis * (sx * w) + [0, 0, sz * h])
        inner.append(centre + axis * (sx * (w - 0.105)) + [0, 0, sz * (h - 0.11)])
        glass.append(inner[-1] - normal * 0.105)
    for i in range(4):
        j = (i + 1) % 4
        patch(m, [corners[i], corners[j], outer[j], outer[i]], "fred-reveal")
        patch(m, [outer[i], outer[j], inner[j], inner[i]], "fred-rim")
        patch(m, [inner[i], inner[j], glass[j], glass[i]], "fred-dark")
    m.face(glass, f"fred-pane-{variant % 4}", [(0, 1), (1, 1), (1, 0), (0, 0)])


def faced_bay(m, skin, low, high, variant, width=0.56):
    # Skin maps fractional bay position and height to the surveyed wall. Window
    # boundaries stay level while the thin casting joint runs continuously.
    left, right = 0.5 - width / 2, 0.5 + width / 2
    if high(0.5) - low(0.5) < 1.65:
        patch(m, [skin(0, low(0)), skin(1, low(1)), skin(1, high(1)), skin(0, high(0))], "fred-concrete")
        return
    sill = low(0.5) + 0.55
    head = min(sill + 2.06, high(0.5) - 0.25)
    for u, v in ((0, left), (left, right), (right, 1)):
        heights = [(low(u), low(v), sill, sill), (head, head, high(u) - 0.025, high(v) - 0.025)]
        if u != left:
            heights.append((sill, sill, head, head))
        for z0, z1, h0, h1 in heights:
            patch(m, [skin(u, z0), skin(v, z1), skin(v, h1), skin(u, h0)], "fred-concrete")
        patch(
            m,
            [skin(u, high(u) - 0.025), skin(v, high(v) - 0.025), skin(v, high(v)), skin(u, high(u))],
            "fred-joint",
        )
    window(m, skin, left, right, sill, head, variant)


def tower_point(angle, z):
    # IPR cross-sections at z=7, 16, 24 and 29 m show the westward lean.
    t = np.clip((z - 4.5) / 24.6, 0, 1)
    cx = -7.15 - 2.08 * t
    cy = 7.24 + 0.23 * t
    rx = 4.30 + 1.31 * t
    ry = 5.26 + 1.48 * t
    return np.array([cx + rx * math.cos(angle), cy + ry * math.sin(angle), z])


def tower(m):
    bays = 12
    tau = math.tau

    # Window sills and casting courses climb and fall around the tower.
    def level(row, angle):
        if row == 0:
            return 4.43 + 0.17 * math.sin(angle + 0.4)
        if row == 6:
            return 29.10 + 0.33 * math.sin(angle + 0.2)
        return 4.5 + 4.08 * row + 0.80 * math.sin(angle * 2.0 + 0.39 * row)

    for i in range(bays):

        def theta(u):
            return (i + u) * tau / bays + 0.17

        def skin(u, z):
            return tower_point(theta(u), z)

        for row in range(6):
            faced_bay(
                m, skin, lambda u: level(row, theta(u)), lambda u: level(row + 1, theta(u)), i * 3 + row, 0.50
            )
    angles = np.linspace(0, tau, 43)[:-1] + 0.17
    # Match the window bays at the rim; connect to a flat surveyed roof terrace.
    end = []
    for i in range(bays):
        for u in (0, 0.25, 0.75):
            a = (i + u) * tau / bays + 0.17
            end.append(tower_point(a, level(6, a)))
    center = [-9.23, 7.47, 29.06]
    for a, b in zip(end, np.roll(end, -1, axis=0)):
        m.face([center, a, b], "fred-roof")
    lower = []
    for i in range(bays):
        for u in (0, 0.25, 0.75):
            a = (i + u) * tau / bays + 0.17
            lower.append(tower_point(a, level(0, a)))
    for a, b in zip(lower, np.roll(lower, -1, axis=0)):
        m.face([[-7.15, 7.24, 4.52], b, a], "fred-soffit")
    for a, b in zip(angles, np.roll(angles, -1)):
        rod(m, tower_point(a, 29.18), tower_point(b, 29.18), 0.045, "fred-rail", 5)
    x, y, r = FEET[0]
    lathe(m, x, y, [(-4.4, r), (4.18, r), (4.53, r + 0.08)], "fred-concrete", 32)


# Ground-floor storefront from the southern party wall to the Ginger return.
# Also used by the runtime collision-footprint generator.
FRONT = [
    (-10.65, -17.4),
    (-10.55, -12.0),
    (-10.10, -7.0),
    (-9.50, -3.0),
    (-7.30, 0.0),
    (-5.15, 2.4),
    (-4.90, 6.6),
    (-3.50, 9.05),
    (3.1, 9.3),
]
FEET = [(-9.10, 7.70, 1.04), (-12.05, -7.15, 0.62), (-11.93, -14.65, 0.62)]

# The east and south are party walls. The east courtyard still gets roof-level
# and service windows. The surveyed notch wraps the curved rear stair.
REAR = [(7.6, 9.6), (9.77, -7.9), (7.55, -8.2), (5.63, -10.0), (5.20, -11.7), (5.55, -17.1)]
CORE = [*FRONT, *REAR]


def shopfront(m):
    # Reverse the public wall so that its normals and glazing face the footway.
    for i, (q, p) in enumerate(zip(FRONT, FRONT[1:])):
        q, p = np.array(q), np.array(p)
        n = max(1, round(np.linalg.norm(p - q) / 1.8))
        for j in range(n):
            a, b = p + (q - p) * j / n, p + (q - p) * (j + 1) / n
            top = 4.65 if i >= 4 else 2.45

            def span(z, h, material):
                m.face([(*a, z), (*b, z), (*b, h), (*a, h)], material, [(0, 1), (1, 1), (1, 0), (0, 0)])

            span(-4.5, -1.80, "fred-reveal")
            span(-1.80, top, "fred-shop")
            rod(m, (*a, -2.36), (*a, top), 0.041, "fred-rail", 5)
            rod(m, (*a, 0.55), (*b, 0.55), 0.033, "fred-rim", 5)
        for z in (-1.84, 1.42):
            rod(m, (*p, z), (*q, z), 0.055, "fred-rim", 5)
        if i in (0, 5):
            # Paired full-height door leaves have pulls projecting into the arcade.
            tangent = (q - p) / np.linalg.norm(q - p)
            outward = np.array([tangent[1], -tangent[0]])
            for gap in (-0.14, 0.14):
                xy = (q + p) / 2 + tangent * gap + outward * 0.095
                rod(m, (*xy, -0.97), (*xy, -0.34), 0.025, "fred-steel", 6)


def wing_west(y, z):
    # The concrete bows over its recessed base. Its greatest projection is in
    # the middle storeys, measurable along the river at y=-8 in the raw mesh.
    x = np.interp(y, [-17.6, -14, -8, -3, 1.1, 4.7], [-12.52, -12.62, -13.02, -12.82, -11.3, -8.05])
    belly = 0.53 * math.sin(math.pi * np.clip((z - 1.6) / 25, 0, 1))
    return np.array([x - belly, y, z])


def river_wing(m):
    divisions = np.linspace(4.7, -17.6, 9)
    for i, (a, b) in enumerate(zip(divisions, divisions[1:])):

        def skin(u, z):
            return wing_west(a + (b - a) * u, z)

        def course(row, u):
            y = a + (b - a) * u
            if row == 0:
                return 1.65 + 0.08 * math.cos(y / 5)
            if row == 7:
                return 26.40 + 0.20 * math.cos(y / 3.7)
            return 1.65 + 3.54 * row + 0.58 * math.sin(y * 0.26 + row * 0.54)

        for row in range(7):
            faced_bay(m, skin, lambda u: course(row, u), lambda u: course(row + 1, u), row + i, 0.52)
    for x, y, r in FEET[1:]:
        lathe(m, x, y, [(-4.3, r), (1.60, r), (1.74, r + 0.09)], "fred-concrete", 24)
    west = [tuple(wing_west(y, 1.66)[:2]) for y in divisions]
    # The north end of the slab enters Fred. This is the sheltered underside,
    # visible when looking up from between the freestanding columns and café.
    deck = [*west, FRONT[0], *FRONT[1:7]]
    cap(m, deck, 1.67, "fred-soffit", down=True)
    front = [(-5.6, 9.1), (-7.3, 6.05), *west]
    ring = [*front, *REAR[::-1], (3.1, 9.3), (-4.4, 10.3)]
    cap(m, ring, 26.50, "fred-roof")
    # Narrow returns under the eaves close the slightly rising/falling crown.
    for j, (a, b) in enumerate(zip(divisions, divisions[1:])):
        for u, v in ((0, 0.24), (0.24, 0.76), (0.76, 1)):
            y = a + (b - a) * u
            yy = a + (b - a) * v
            p = wing_west(y, 26.4 + 0.20 * math.cos(y / 3.7))
            q = wing_west(yy, 26.4 + 0.20 * math.cos(yy / 3.7))
            patch(m, [p, q, [q[0], q[1], 26.68], [p[0], p[1], 26.68]], "fred-rim")
    # Remainder of the survey envelope, from the party wall through the rear
    # lightwell, across the north street return, and behind the glass tower.
    back = [front[-1], *REAR[::-1], (3.1, 9.3), (-4.4, 10.3), front[0], front[1], front[2]]
    for i, (a, b) in enumerate(zip(back, back[1:])):
        a, b = np.array(a), np.array(b)
        span = np.linalg.norm(b - a)
        n = max(1, round(span / 2.95))
        z0 = -4.1 if i < 7 else 4.43
        if i == 0 or span < 1.6:
            m.face([(*a, z0), (*b, z0), (*b, 26.50), (*a, 26.50)], "fred-soffit")
            continue
        for j in range(n):

            def skin(u, z):
                return np.array([*(a + (b - a) * ((j + u) / n)), z])

            for row in range(7):
                low, high = 1.65 + 3.55 * row, 1.65 + 3.55 * (row + 1)
                if high < z0:
                    continue
                faced_bay(m, skin, lambda u: max(z0, low), lambda u: high, i + j + row, 0.53)
            if z0 < 1.65:
                m.face(
                    [skin(0, z0), skin(1, z0), skin(1, 1.65), skin(0, 1.65)],
                    "fred-shop",
                    [(0, 1), (1, 1), (1, 0), (0, 0)],
                )
    # Stepped penthouse roof from IPR: it stands behind the river parapet.
    rooftop = [
        (-5.5, -16.3),
        (3.8, -16.0),
        (3.35, -11.5),
        (4.1, -8.50),
        (5.4, -6.64),
        (8.50, -5.42),
        (6.84, 7.48),
        (2.5, 6.95),
        (-2.8, 5.1),
        (-7.9, -1.6),
        (-9.34, -7.9),
        (-7.0, -11.3),
    ]
    cap(m, rooftop, 29.24, "fred-zinc")
    for a, b in zip(rooftop, np.roll(rooftop, -1, axis=0)):
        m.face(
            [(*a, 26.42), (*b, 26.42), (*b, 29.24), (*a, 29.24)],
            "fred-shop",
            [(0, 1), (1, 1), (1, 0), (0, 0)],
        )
        rod(m, (*a, 29.19), (*b, 29.19), 0.075, "fred-rim", 5)
    plant = [(-1.56, -1.01), (2.07, -4.30), (5.96, 0.01), (2.33, 3.29)]
    cap(m, plant, 32.25, "fred-roof")
    for a, b in zip(plant, np.roll(plant, -1, axis=0)):
        m.face([(*a, 29.1), (*b, 29.1), (*b, 32.25), (*a, 32.25)], "fred-zinc")


def medusa(m):
    # Perforated stainless strips cross in both directions. Each is built as
    # two slender rolled edges, with a much finer diagonal weave between them.
    cx, cy = -9.48, 7.58
    for i in range(21):
        a = i * math.tau / 21
        direction = 1 if i % 2 else -1
        length = 1.06 + 0.18 * math.sin(i * 2.7)
        radius = 3.43 + 0.23 * math.cos(i * 1.7)
        edges = [[], []]
        for j in range(17):
            t = j / 16
            arch = t * length
            phi = a + direction * (1.60 * arch + 0.12 * math.sin(arch * 5 + i))
            r = radius * (1 - 0.64 * arch**1.5) + 0.30 * math.sin(arch * 5 + i)
            z = 29.12 + 4.13 * math.sin(min(arch, 1.12) * 1.62)
            # Some strips peel away and rise past the central tangle.
            if i % 3 == 0:
                r += 0.94 * t**5
                z += 1.05 * t**6
            center = np.array([cx + r * math.cos(phi), cy + r * math.sin(phi), z])
            offset = np.array([-math.sin(phi), math.cos(phi), 0.32 * math.sin(arch * 4 + i)]) * (
                0.12 + 0.05 * t
            )
            for k, s in enumerate((-1, 1)):
                edges[k].append(center + offset * s)
        for j in range(16):
            for e in edges:
                rod(m, e[j], e[j + 1], 0.037, "fred-steel", 5)
            # Folded metal strip with an open woven portion on alternate bands.
            if i % 3 == 1:
                patch(m, [edges[0][j], edges[1][j], edges[1][j + 1], edges[0][j + 1]], "fred-zinc")
                patch(m, [edges[0][j + 1], edges[1][j + 1], edges[1][j], edges[0][j]], "fred-zinc")
            else:
                rod(m, edges[0][j], edges[1][j + 1], 0.023, "fred-wire", 4)
                rod(m, edges[1][j], edges[0][j + 1], 0.023, "fred-wire", 4)
    for z, r in ((29.12, 3.62), (29.46, 3.52)):
        points = [(cx + r * math.cos(t), cy + r * math.sin(t), z) for t in np.arange(32) * math.tau / 32]
        for p, q in zip(points, np.roll(points, -1, axis=0)):
            rod(m, p, q, 0.065, "fred-rim", 6)


def build(mesh):
    shopfront(mesh)
    river_wing(mesh)
    tower(mesh)
    medusa(mesh)
