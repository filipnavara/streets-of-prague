"""Museum roofscape. Heights from the Prague LOD3 survey, above 214.51 m."""

import math
import numpy as np
from castings import rod
from stone import Wall, figure


def rect(x, y, w, d):
    return np.array(
        [(x - w / 2, y - d / 2), (x + w / 2, y - d / 2), (x + w / 2, y + d / 2), (x - w / 2, y + d / 2)]
    )


def hoop(m, ring, base, z, mat):
    m.course(ring, (base, 0), (z, 0), mat)


def hip(m, x, y, w, d, z, rise, material, beams=False):
    # Four independent slopes meet at a short horizontal ridge.
    a, b, c, e = rect(x, y, w, d)
    run = abs(d - w) * 0.5
    if w > d:
        a, b, c, e = b, c, e, a
        ends = [np.array((x + run, y, z + rise)), np.array((x - run, y, z + rise))]
    else:
        ends = [np.array((x, y - run, z + rise)), np.array((x, y + run, z + rise))]
    for i, (l, r) in enumerate([(a, b), (b, c), (c, e), (e, a)]):
        p, q = (*l, z), (*r, z)
        if i in (0, 2):
            end = ends[i // 2]
            m.face([p, q, end], material, [(0, 1), (1, 1), (0.5, 0)])
            for pt in [p, q]:
                rod(m, pt, end, 0.099, "lead", 5)
        else:
            left, right = ends if i == 1 else ends[::-1]
            m.face([p, q, right, left], material)
            if beams:
                for t in np.linspace(0.08, 0.92, 9):
                    rod(
                        m, np.array(p) * (1 - t) + np.array(q) * t, left * (1 - t) + right * t, 0.042, "lead", 4
                    )
    if run > 0.01:
        rod(m, *ends, 0.132, "lead", 6)


def turret(m, x, y):
    # A stone attic, then an octagonal slate dome with gilded arrises.
    centre = np.array((x, y))
    ring = np.array([(math.cos(a), math.sin(a)) for a in np.arange(8) * math.pi / 4 + math.pi / 8])
    hoop(m, rect(x, y, 11.86, 11.86), 28.32, 29.03, "lead")
    hoop(m, ring * 5.837 + centre, 29, 30.73, "stone")
    for lower, upper, mat in [
        ((30.73, 5.84), (30.958, 6.014), "trim"),
        ((30.958, 6.014), (31.38, 5.863), "darkstone"),
        ((31.38, 5.863), (32.144, 5.439), "carving"),
        ((32.144, 5.439), (32.404, 5.725), "trim"),
    ]:
        m.course(
            ring * 5.4 + centre,
            (lower[0], (lower[1] - 5.4) * 0.924),
            (upper[0], (upper[1] - 5.4) * 0.924),
            mat,
            cap=False,
        )
    profile = [
        (32.404, 5.449),
        (33.123, 5.228),
        (34.18, 4.869),
        (35.237, 4.272),
        (36.327, 3.376),
        (37.236, 2.284),
        (37.773, 1.311),
        (38.092, 1.074),
    ]
    for i in range(8):
        a, b = ring[i], ring[(i + 1) % 8]
        for j, ((z, r), (h, s)) in enumerate(zip(profile, profile[1:])):
            m.face(
                [
                    (*pt, k)
                    for pt, k in [
                        (centre + r * a, z),
                        (centre + r * b, z),
                        (centre + s * b, h),
                        (centre + s * a, h),
                    ]
                ],
                "slate",
            )
            p, q = centre + r * a, centre + s * a
            # A broad metal rib with a thinner sunlit edge.
            m.face(
                [(*(p + (b - a) * t + 0.041 * a), z) for t in [0, 0.29]]
                + [(*(q + (b - a) * t + 0.041 * a), h) for t in [0.29, 0]],
                "gold",
            )
    m.turned(centre, [(38, 1.21), (38.28, 1.21), (38.53, 0.81), (38.84, 0.85), (39.1, 0.419)], "gold", 10)
    m.turned(
        centre,
        [(39.04, 0.445), (39.32, 0.577), (40.02, 0.424), (40.619, 0.501), (41.32, 0.226), (41.84, 0.085)],
        "gilt",
        8,
    )


def dome(m):
    # The Pantheon is capped by a glazed square vault, not a circular cone.
    x, y = 0.785, 20.981
    r = 8.534
    ring = rect(x, y, 2 * r, 2 * r)
    m.course(ring, (28.26, 1.864), (32.413, 1.644), "stone")
    m.course(ring, (32.399, 1.711), (35.839, -0.298), "zinc")
    m.course(ring, (35.839, -0.298), (36.198, 0.197), "trim")
    for nx, ny in [(0, 1), (1, 0), (0, -1), (-1, 0)]:
        w = Wall(m, (x + nx * r, y + ny * r), (nx, ny))
        w.panel(-r, r, 35.917, 43.841, "stone", -1.27)
        for i in [-1, 0, 1]:
            centre = i * 4.29
            w.opening(
                centre - 2.145, centre + 2.145, 36.16, 43.641, 36.683, 41.925, 3.092, depth=0.829, rich=True
            )
        for i in [-1, 1]:
            w.panel(min(6.435 * i, r * i), max(6.435 * i, r * i), 36.16, 43.641, "stone")
            w.block(i * 7.327 - 0.582, i * 7.327 + 0.582, 36.312, 43.62, 0.307)
            w.column(i * 2.15, 36.219, 43.02, 0.315, 0.259)
        w.cornice(-r - 0.19, r + 0.19, 42.784, 0.533)
        w.pediment(0, 43.268, 6.832, 1.364, 0.44)
        w.balustrade(-r, -3.45, 43.377)
        w.balustrade(3.45, r, 43.377)
    m.course(ring, (43.247, 0.167), (43.73, -0.074), "lead")
    for i in (-1, 1):
        for j in (-1, 1):
            cx, cy = x + i * 7.527, y + j * 7.527
            hoop(m, rect(cx, cy, 1.42, 1.42), 43.578, 44.945, "stone")
            figure(Wall(m, (cx, cy), (0, j)), 0, 44.945, 4.072, 0, i)
    profile = [
        (43.691, 6.46),
        (44.734, 6.441),
        (46.937, 6.357),
        (49.13, 6.107),
        (51.229, 5.619),
        (53.188, 4.884),
        (54.877, 3.808),
        (56.101, 2.688),
        (56.823, 1.759),
    ]
    for normal in [(0, 1), (-1, 0), (0, -1), (1, 0)]:
        w = Wall(m, (x, y), normal)
        for i, ((z, a), (h, b)) in enumerate(zip(profile, profile[1:])):
            for j in range(6):
                lo, hi = j / 3 - 1, (j + 1) / 3 - 1

                def p(u, v, d=0):
                    r = a * (1 - v) + b * v
                    return w.p(r * u, z + (h - z) * v, r + 0.109 * (1 - u * u) + d)

                m.face([p(lo, 0), p(hi, 0), p(hi, 1), p(lo, 1)], "crown")
                thick = 0.034 if j else 0.06
                m.face(
                    [p(lo, 0, 0.022), p(lo + thick, 0, 0.022), p(lo + thick, 1, 0.022), p(lo, 1, 0.022)], "gold"
                )
            rod(m, w.p(-a, z, a), w.p(-b, h, b), 0.329, "gold", 6)
            if i in (1, 3, 5):
                rod(m, w.p(-a, z, a + 0.106), w.p(a, z, a + 0.106), 0.107, "gilt", 6)
    c = np.array((x, y))
    m.turned(c, [(56.397, 2.494), (56.622, 2.52), (57.031, 2.04), (57.44, 2.128), (57.761, 1.874)], "lead", 16)
    m.turned(c, [(57.721, 1.27), (61.206, 1.332)], "seam", 12)
    for i in range(8):
        a = i * math.pi / 4
        m.turned(
            c + np.array((math.cos(a), math.sin(a))) * 1.656,
            [(57.561, 0.213), (60.907, 0.17), (61.223, 0.281)],
            "gold",
            6,
        )
    m.turned(
        c,
        [(61.14, 2.237), (61.621, 2.192), (62.16, 1.67), (63.336, 1.271), (64.352, 0.533), (64.68, 0.183)],
        "bronze",
        12,
    )
    for z, r in [(61.339, 2.24), (62.39, 1.72), (63.21, 1.38), (64.058, 0.824)]:
        m.turned(c, [(z, r), (z + 0.147, r)], "gilt", 12)
    m.turned(c, [(64.369, 0.22), (65.289, 0.156), (65.594, 0.349), (65.924, 0.156), (67.32, 0.022)], "gilt", 8)


def roofs(m):
    # A continuous ceiling stops light entering where the roofs overlap.
    m.box(-49.82, -41.24, 51.181, 28.517, 27.807, 28.346, "lead")
    for x in [-25.41, 26.86]:
        ring = rect(x, -6.314, 22.17, 44.479)
        hoop(m, ring, 28.32, 29.073, "seam")
        m.course(ring, (29.059, 0.13), (29.273, 0.14), "lead")
        hip(m, x, -6.314, 21.82, 44.214, 29.272, 3.249, "rooflight", True)
    m.box(-10.59, -19.35, 12.08, 7.23, 28.238, 30.81, "zinc")
    m.box(-8.52, -17.68, 10.12, 5.69, 30.79, 31.42, "lead")
    hip(m, 0.805, -6.19, 17.886, 22.189, 31.412, 3.84, "crown", True)
    hoop(m, rect(0.805, -6.19, 4.251, 5.24), 34.426, 36.519, "lead")
    for s in (-1, 1):
        x = -45.055 if s < 0 else 46.41
        m.box(x - 4.237, -33.4, x + 4.237, 21.46, 28.332, 30.376, "slate")
        a, b = x + s * 5.61, x + s * 0.288
        m.face([(a, -35, 28.378), (a, 23, 28.378), (b, 23, 32.01), (b, -35, 32.01)][::s], "zinc")
        for y in [-31, -18, -9, 3, 15]:
            m.box(x - 1.071, y - 1.127, x + 0.712, y + 0.311, 30.01, 32.384, "lead")
            m.box(x - 1.144, y - 1.194, x + 0.79, y + 0.39, 32.37, 32.565, "seam")
        for y in [-27.8, -19.6, 1.17, 8.94]:
            cx = 0.73 + s * 12.69
            m.box(cx - 0.511, y - 0.663, cx + 0.511, y + 0.663, 28.225, 30.024, "plinth")
            m.box(cx - 0.578, y - 0.732, cx + 0.578, y + 0.732, 30.018, 30.2, "seam")
        for y in [-37.15, 25.016]:
            turret(m, x, y)
    for y0, y1 in [(19.891, 28.467), (-41.245, -32.937)]:
        m.box(-40.5, y0, 42, y1, 28.311, 30.801, "slate")
        y = y0 if y0 < 0 else y1
        z = y + 4.89 * (1 if y0 < 0 else -1)
        m.face(
            [(-42.11, y, 28.408), (43.119, y, 28.408), (43.119, z, 31.228), (-42.11, z, 31.228)][
                :: 1 if y0 < 0 else -1
            ],
            "zinc",
        )
    hip(m, 0.755, -39.55, 24.644, 14.379, 28.223, 4.049, "zinc")
    for x in [-3.119, 4.643]:
        hoop(m, rect(x, -24.39, 4.51, 6.34), 28.292, 29.762, "seam")
        hip(m, x, -24.39, 4.56, 6.392, 29.756, 1.516, "rooflight")
    dome(m)
