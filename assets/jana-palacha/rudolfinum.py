"""Josef Zítek and Josef Schulz's Rudolfinum: the concert bow, terrace and gallery."""

import math
import numpy as np
from craft import rod, lathe
from masonry import plane_at
from statuary import figure
from detail import full_band, sash, column, balustrade, pediment, steps


# The terrace and auditorium drum each bow toward the square. These points are
# the glass/stone planes, in the surveyed concert-hall frame facing south.
def bow(x):
    return float(
        np.interp(
            x,
            [-14.05, -6.32, 0.08, 4.33, 9.52, 13.85],
            [-45.80, -47.60, -47.93, -47.81, -47.02, -45.76],
        )
    )


class Bow:
    def __init__(self, m):
        self.m = m

    def face(self, ps, material, uv=None, normals=None):
        self.m.face([(x, bow(x) + y, z) for x, y, z in ps], material, uv)


def front_face(r):
    return (
        r[:, 1].max() < -45.6
        and r[:, 0].min() > -14.2
        and r[:, 0].max() < 14.2
        and r[:, 2].min() < 2
    )


def vase(m, x, y, z, size):
    prof = [
        (0, 0.29),
        (0.12, 0.34),
        (0.20, 0.20),
        (0.31, 0.14),
        (0.48, 0.35),
        (0.78, 0.44),
        (0.90, 0.33),
        (0.99, 0.31),
        (1.05, 0.39),
    ]
    lathe(m, x, y, [(z + h * size, r * size) for h, r in prof], "trim", 12)


def drum_face(f, span):
    a, b, c, d = f.shape.bounds
    # The upper row of relief panels is separated from the terrace by real windows.
    n = max(1, round(span / 3.6))
    for j in range(n):
        xx = a + (j + 0.5) * (c - a) / n
        ww = min(2.40, (c - a) / n * 0.74)
        sash(f, xx, 19.65, min(1.38, ww * 0.75), 2.56, "concert", j, trim="stone")
        if ww < 0.9 or d < 25:
            continue
        z = 24.34
        f.ledge(xx, z - 1.6, ww, 3.18, 0.16, "trim")
        f.ledge(xx, z - 1.46, ww - 0.19, 2.88, 0.18, "stone")
        rr = min(ww * 0.31, 0.72)
        coords = np.array(
            [
                (xx + rr * math.cos(t), z + 0.04 + rr * math.sin(t))
                for t in np.linspace(0, math.tau, 21)
            ]
        )
        for p, q in zip(coords, coords[1:]):
            pp, qq = f.lift([p, q], 0.23)
            rod(f.mesh, pp, qq, 0.060, "dark-trim", 5)
        f.relief(
            [
                (xx - 0.29, z + 0.35),
                (xx + 0.28, z + 0.35),
                (xx + 0.21, z - 0.12),
                (xx, z - 0.41),
                (xx - 0.24, z - 0.13),
            ],
            0.26,
            "trim",
        )
        for side in (-1, 1):
            for i in range(3):
                x0 = xx + side * (ww * 0.34 - i * 0.07)
                z0 = z + 0.95 - i * 0.20
                f.relief(
                    [(x0 - 0.12, z0), (x0, z0 - 0.18), (x0 + 0.12, z0 + 0.05)],
                    0.25,
                    "dark-trim",
                )
    full_band(f, 22.58, 0.22, 0.21, "trim")
    full_band(f, d - 0.31, 0.29, 0.28, "trim")
    f.finish("stucco")


def face(m, f, r):
    a, b, c, d = f.shape.bounds
    w = c - a
    if front_face(r):
        return
    if b > 17.5 and r[:, 1].max() < -10.5 and w > 1.3 and d > 25:
        drum_face(f, w)
        return
    if w < 1.6 or d - b < 3.6:
        return f.finish("stucco")
    f.bands = [(-2, 8.45, "rud-rustic")]
    south_wing = r[:, 1].max() < -45.6 and d < 20 and w > 6
    gallery = w > 26 and r[:, 1].mean() > 0 and b < 2
    n = 1 if south_wing else max(1, round(w / (4.0 if gallery else 4.7)))
    dx = w / n
    for i in range(n):
        x = a + (i + 0.5) * dx
        if b < 2:
            sash(f, x, 1.08, min(1.0, dx * 0.32), 1.03, "concert", i, trim="stone")
            sash(f, x, 3.72, min(2.21, dx * 0.63), 3.7, "concert", i, arched=True)
        if b < 11.5:
            ww = min(2.44, dx * 0.68)
            style = not south_wing
            if sash(f, x, 9.45, ww, 5.63, "concert", i + 1, arched=style) and (
                south_wing or (r[:, 1].mean() > 0 and not gallery)
            ):
                pediment(f, x, 15.17, ww + 0.64, 0.66, "trim")
            if gallery and i:
                # The long gallery wings have a pilaster between every pair of arches.
                u = a + i * dx
                f.ledge(u, 8.85, 0.64, 7.92, 0.17, "stone")
                f.ledge(u, 8.73, 0.91, 0.26, 0.25, "trim")
                f.ledge(u, 16.28, 0.97, 0.45, 0.28, "trim")
        if not south_wing and d > 20 and b < 17:
            sash(f, x, 16.3, min(1.06, dx * 0.39), 1.44, "concert", i, trim="stone")
        if b > 20 and w > 4:
            sash(f, x, b + 0.4, min(2.0, dx * 0.65), min(2.1, d - b - 1), "concert", i)
    for z, dep in [(2.86, 0.24), (8.42, 0.34), (8.76, 0.23), (16.68, 0.22)]:
        if b < z < d - 0.45:
            full_band(f, z, 0.19, dep, "trim")
    if w > 3:
        full_band(f, d - 0.56, 0.18, 0.23, "stone")
        full_band(f, d - 0.28, 0.29, 0.40, "trim")
    if gallery:
        for u in np.arange(a + 0.24, c - 0.17, 0.76):
            f.ledge(u, d - 0.75, 0.31, 0.31, 0.31, "trim")
    f.finish("stucco")


def detail(m):
    wrap = Bow(m)
    width = 27.8
    f = plane_at(wrap, (0, 0), (1, 0), width, 0.65, 19.11)
    first = f.shape.bounds[0]
    xs = [-10.65, -5.27, 0, 5.24, 10.64]
    f.bands = [(-2, 8.53, "rud-rustic")]
    for j, x in enumerate(xs):
        u = first + width / 2 + x
        f.opening(
            u,
            3.18,
            3.06,
            4.74,
            style="round",
            infill="timber",
            trim="stone",
            frame=0.15,
            depth=0.57,
        )
        sash(f, u, 9.44, 3.20, 6.53, "concert", j, arched=True, depth=0.59)
        # A fanlight below the arch stones, and framed lower panes set back from the sill.
        center = (x, 0.38, 14.39)
        for t in (math.pi * 0.22, math.pi * 0.5, math.pi * 0.78):
            rod(
                wrap,
                center,
                (x + 1.40 * math.cos(t), 0.38, 14.39 + 1.40 * math.sin(t)),
                0.043,
                "wood",
                5,
            )
        for xx in (x - 0.52, x + 0.52):
            rod(wrap, (xx, 0.38, 9.75), (xx, 0.38, 14.39), 0.045, "wood", 5)
        rod(wrap, (x - 1.42, 0.38, 14.39), (x + 1.42, 0.38, 14.39), 0.067, "wood", 5)
        balustrade(
            m,
            (x - 1.60, bow(x - 1.60) - 0.30),
            (x + 1.6, bow(x + 1.6) - 0.30),
            8.65,
            0.88,
            0.34,
        )
    for x in [-13.48, -7.95, -2.62, 2.63, 7.93, 13.48]:
        y = bow(x) - 0.27
        # The lower paired shafts are banded; the taller Ionic shafts sit above the string-course.
        for s in (-0.43, 0.43):
            column(m, x + s, y, 3.05, 5.24, 0.285, "stone", "trim")
            for z in np.arange(3.75, 7.9, 0.61):
                lathe(m, x + s, y, [(z, 0.302), (z + 0.085, 0.315)], "trim", 9)
            column(m, x + s, y, 9.16, 7.73, 0.34, "stone", "trim", True)
    for z, h, dep in [
        (2.62, 0.35, 0.29),
        (8.22, 0.31, 0.36),
        (8.56, 0.21, 0.53),
        (16.97, 0.33, 0.31),
        (17.36, 0.27, 0.54),
        (18.45, 0.35, 0.45),
        (18.82, 0.33, 0.6),
    ]:
        full_band(f, z, h, dep, "trim")
    for u in np.arange(first + 0.28, first + width - 0.1, 0.77):
        f.ledge(u, 17.74, 0.35, 0.36, 0.33, "stone")
    f.finish("stucco")
    for a, b in zip(np.linspace(-14, 14, 9), np.linspace(-14, 14, 9)[1:]):
        balustrade(m, (a, bow(a)), (b, bow(b)), 19.12, 1.09, 0.46)
    for x in (-13.72, -9.41, -5.02, 0, 5.02, 9.41, 13.72):
        y = bow(x)
        m.box(x - 0.34, y - 0.28, x + 0.34, y + 0.28, 19.10, 20.33, "stone")
        vase(m, x, y, 20.32, 0.83)
    # The composition's raised approach: sixteen mapped steps from the front plaza.
    steps(m, 0, -53.55, 17.1, 5.71, 2.44, 16, 0.73)
    for x in [-8.85, 8.85]:
        m.box(x - 0.44, -52.7, x + 0.44, -47.33, 0.68, 1.38, "steps")
        m.box(x - 0.51, -49.74, x + 0.51, -47.30, 0.68, 3.03, "stone")
        figure(m, np.array([x, -48.44, 3.03]), 1.06, int(x > 0), "bronze")
    # Sixteen composers, eight per outer terrace sequence including the front corners.
    for side in [-1, 1]:
        balustrade(m, (side * 14.1, -46.8), (side * 21.9, -46.8), 19.09, 1.15)
        balustrade(m, (side * 22.05, -46.7), (side * 22.05, -39.0), 19.09, 1.12)
        for y in np.linspace(-38.3, -10.65, 7)[:-1]:
            balustrade(m, (side * 27.4, y), (side * 27.4, y + 4.44), 18.33, 1.1)
        for i, (x, y, z) in enumerate(
            [
                (21.8, -46.65, 19.1),
                (14.6, -46.71, 19.1),
                (27.4, -38.16, 18.3),
                (27.4, -32.62, 18.3),
                (27.4, -27.1, 18.3),
                (27.4, -21.6, 18.3),
                (27.4, -16.1, 18.3),
                (27.4, -10.68, 18.3),
            ]
        ):
            xx = side * x
            m.box(xx - 0.42, y - 0.44, xx + 0.42, y + 0.44, z, z + 1.18, "stone")
            figure(m, np.array([xx, y, z + 1.18]), 1.21, i + int(side > 0), "dark-trim")
        # Tall bronze candelabra flank the staircase, outside the tram corridor.
        x = side * 20.17
        y = -51.0
        lathe(
            m,
            x,
            y,
            [
                (0.66, 0.68),
                (0.94, 0.73),
                (1.20, 0.52),
                (2.28, 0.45),
                (2.52, 0.62),
                (2.76, 0.41),
                (5.45, 0.23),
                (5.60, 0.32),
                (9.02, 0.16),
                (9.16, 0.33),
            ],
            "bronze",
            12,
        )
        for angle in np.linspace(0, 2 * math.pi, 6, endpoint=False):
            dx, dy = math.cos(angle), math.sin(angle)
            rod(m, (x, y, 4.7), (x + 1.04 * dx, y + 1.04 * dy, 5.55), 0.069, "bronze")
            lathe(
                m,
                x + dx * 1.04,
                y + dy * 1.04,
                [(5.5, 0.15), (5.83, 0.27), (6.1, 0.20), (6.19, 0.06)],
                "trim",
                6,
            )
        figure(m, np.array([x, y, 9.15]), 0.72, i, "brass")
    # Glazed pyramidal roof over the gallery at the northern end; the survey sets
    # its ridge, individual panels and glazing bars are built on the four planes.
    corners = [
        np.array(p)
        for p in [
            (-13.73, 7.21, 26.24),
            (13.85, 7.49, 26.24),
            (13.8, 34.67, 26.24),
            (-13.98, 34.51, 26.24),
        ]
    ]
    peak = np.array([-0.05, 21.02, 31.02])
    for a, b in zip(corners, corners[1:] + corners[:1]):
        for t in np.linspace(0, 1, 16)[:-1]:
            lo = (1 - t) * a + t * b
            rod(m, lo + [0, 0, 0.05], peak + [0, 0, 0.05], 0.047, "copper-edge", 4)
        for v in [0.22, 0.44, 0.66, 0.85]:
            rod(
                m,
                (1 - v) * a + v * peak + [0, 0, 0.05],
                (1 - v) * b + v * peak + [0, 0, 0.05],
                0.052,
                "copper-edge",
                4,
            )
    for x in [-7.77, 7.77]:
        for y in [-31.15, -19.8]:
            lathe(
                m,
                x,
                y,
                [(31.58, 0.20), (31.84, 0.22), (32.18, 0.16), (32.41, 0.03)],
                "brass",
                8,
            )
    for a, b in [
        ((-7.7, -30.9), (7.7, -30.9)),
        ((-7.7, -19.8), (7.7, -19.8)),
        ((-7.7, -30.9), (-7.7, -19.8)),
        ((7.7, -30.9), (7.7, -19.8)),
    ]:
        for z in [31.74, 32.09]:
            rod(m, (*a, z), (*b, z), 0.055, "bronze")
        n = math.ceil(math.dist(a, b) / 0.88)
        for t in np.linspace(0, 1, n):
            x, y = np.array(a) * (1 - t) + np.array(b) * t
            rod(m, (x, y, 31.70), (x, y, 32.15), 0.027, "brass", 5)
    for x, y in [(-23.51, 1.05), (-23.50, 41.02), (23.55, 41.06), (23.56, 1.04)]:
        lathe(
            m,
            x,
            y,
            [
                (25.20, 0.24),
                (25.41, 0.32),
                (25.63, 0.19),
                (25.82, 0.12),
                (26.42, 0.035),
            ],
            "brass",
            8,
        )
