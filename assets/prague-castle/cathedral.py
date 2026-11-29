"""St Vitus in its surveyed nave frame. The south porch faces local −Y."""

import math

import numpy as np
from shapely.geometry import Polygon

from craft import at, band, edges, finial, lathe, rect, rod, unit
from masonry import Plane, arch, plane_at


def pinnacle(m, x, y, z, h, r):
    lathe(
        m,
        x,
        y,
        [
            (z, r * 0.75),
            (z + h * 0.30, r * 0.75),
            (z + h * 0.32, r),
            (z + h * 0.38, r),
            (z + h * 0.39, r * 0.78),
            (z + h * 0.9, r * 0.13),
            (z + h, r * 0.04),
        ],
        "sandstone",
        6,
    )
    for t in (0.48, 0.61, 0.73, 0.84):
        size = r * (1.25 - t)
        lathe(
            m,
            x,
            y,
            [(z + h * t, size), (z + h * t + 0.12, size * 1.3), (z + h * t + 0.27, size * 0.85)],
            "carving",
            6,
        )


def rose(p, cx, z, r):
    a = np.arange(48) * math.tau / 48

    def ring(radius):
        return np.column_stack((cx + radius * np.cos(a), z + radius * np.sin(a)))

    outer, inner = ring(r), ring(r * 0.88)
    p.cuts.append(Polygon(outer))
    p.strip(outer, ring(r * 0.95), 0, 0.22, "carving")
    p.strip(ring(r * 0.95), inner, 0.22, -0.38, "sandstone")
    p.fill(Polygon(inner), "leaded", -0.45, (cx - r, z - r, 2 * r, 2 * r))

    def rim(radius, width):
        p.strip(ring(radius + width), ring(radius - width), -0.06, -0.06, "carving")

    rim(r * 0.22, r * 0.026)
    rim(r * 0.61, r * 0.021)
    for i in range(12):
        angle = i * math.tau / 12
        direction = np.array([math.cos(angle), math.sin(angle)])
        tangent = np.array([-direction[1], direction[0]])
        origin = np.array([cx, z])

        # Each petal divides at the outer ring; the light between the forks is real.
        def stroke(a, b, width):
            offset = unit(np.array([b[1] - a[1], a[0] - b[0]])) * width / 2
            p.relief([a + offset, b + offset, b - offset, a - offset], -0.06, "carving", -0.39)

        a0 = origin + direction * r * 0.21
        b = origin + direction * r * 0.63
        stroke(a0, b, r * 0.042)
        for sign in (-1, 1):
            stroke(b, origin + direction * r * 0.86 + sign * tangent * r * 0.14, r * 0.035)
    p.fill(Polygon(ring(r * 0.12)), "leaded", -0.26)
    # The quatrefoils trace the perimeter of the rose; the middle of each
    # petal is still open to the inset glass.
    for i in range(12):
        theta = i * math.tau / 12 + math.pi / 12
        centre = np.array([cx, z]) + r * 0.732 * np.array([math.cos(theta), math.sin(theta)])
        angles = np.arange(25) * math.tau / 24
        radius = r * (0.114 + 0.026 * np.cos(3 * (angles - theta)))
        loop = centre + np.column_stack((np.cos(angles) * radius, np.sin(angles) * radius))
        for a, b in zip(loop, loop[1:]):
            rod(p.mesh, *p.lift([a, b], -0.08), r * 0.014, "sandstone", 5)


def west_portal(f, s, z, w, h):
    # Two bronze leaves below a separate sculpted tympanum. Nested jambs bring
    # the reveal forward in steps; the tympanum sits behind the archivolts.
    f.opening(s, z, w, h, style="pointed", infill="bronze-door", frame=0.33, depth=0.92)
    inner = arch(s, z + 0.28, w - 0.72, h - 0.68, "pointed")
    spring = z + h * 0.57
    for side in (-1, 1):
        width = (w - 0.92) * 0.5
        x = s + side * (width / 2 + 0.09)
        shape = Polygon(arch(x, z + 0.28, width, spring - z - 0.28, "square"))
        f.fill(shape, "bronze-door", -0.83, (x - width / 2, z + 0.28, width, spring - z - 0.28))
    f.relief(arch(s, z + 0.1, 0.24, spring - z, "square"), -0.42, "sandstone", -0.89)
    f.ledge(s, spring, w - 0.62, 0.21, -0.26, "carving")
    panel = Polygon(inner).intersection(Polygon(arch(s, spring + 0.18, w, h, "square")))
    f.fill(panel, "tympanum", -0.42, (s - (w - 0.72) / 2, spring + 0.18, w - 0.72, h * 0.43 - 0.56))
    for j in range(4):
        width = w + 0.30 * j
        outer = arch(s, z - 0.02, width + 0.24, h + 0.29 * j + 0.19, "pointed")
        inner = arch(s, z, width, h + 0.29 * j, "pointed")
        f.strip(outer, inner, 0.03 + j * 0.075, 0.23 + j * 0.09, "sandstone" if j % 2 else "carving")
        for sign in (-1, 1):
            x, y, _ = f.lift([[s + sign * (width * 0.5 + 0.07), z]], 0.16 + j * 0.075)[0]
            lathe(
                f.mesh,
                x,
                y,
                [
                    (z, 0.13),
                    (z + 0.25, 0.18),
                    (z + 0.43, 0.095),
                    (spring - 0.32, 0.095),
                    (spring - 0.22, 0.16),
                    (spring - 0.03, 0.18),
                ],
                "carving",
                7,
            )
    apex = z + h + 5.2
    half = w * 0.68
    f.relief(
        [
            (s - half, spring + 0.56),
            (s, apex),
            (s + half, spring + 0.56),
            (s + half - 0.27, spring + 0.5),
            (s, apex - 0.70),
            (s - half + 0.27, spring + 0.5),
        ],
        0.53,
        "carving",
    )
    for sign in (-1, 1):
        for t in (0.12, 0.30, 0.49, 0.68, 0.86):
            x, y, zz = f.lift([[s + sign * half * (1 - t), spring + 0.6 + t * (apex - spring - 0.6)]], 0.57)[
                0
            ]
            pinnacle(f.mesh, x, y, zz, 0.78, 0.14)
    return apex


def shaft(f, s, z, h, width):
    # Clustered shafts and their stepped bases cast vertical shadows on the
    # otherwise flush survey elevation.
    f.ledge(s, z, width * 1.28, 0.38, 0.58, "sandstone")
    f.ledge(s, z + 0.38, width * 1.15, 0.32, 0.50)
    for fraction, depth, r in ((-0.29, 0.29, 0.17), (0, 0.45, 0.23), (0.29, 0.29, 0.17)):
        x, y, _ = f.lift([[s + width * fraction, z]], depth)[0]
        lathe(
            f.mesh,
            x,
            y,
            [
                (z + 0.68, r * 1.25),
                (z + 1.02, r),
                (z + h - 0.49, r),
                (z + h - 0.28, r * 1.4),
                (z + h, r * 1.52),
            ],
            "carving",
            8,
        )
    top = f.lift([[s, z + h]], 0.41)[0]
    pinnacle(f.mesh, *top, h * 0.19 + 0.5, width * 0.35)


def blind_gallery(f, z):
    a, _, b, _ = f.shape.bounds
    count = round((b - a) / 1.10)
    for i in range(count):
        cx = a + (i + 0.5) * (b - a) / count
        f.fill(Polygon(arch(cx, z, (b - a) / count, 1.0, "square")), "cusps", 0.16, (cx - 0.55, z, 1.1, 1.0))
    f.ledge((a + b) / 2, z - 0.14, b - a, 0.19, 0.39, "carving")
    f.ledge((a + b) / 2, z + 1.00, b - a, 0.22, 0.48, "sandstone")


def facade(m, f, index):
    x0, z0, x1, z1 = f.shape.bounds
    w = x1 - x0
    cx = (x0 + x1) / 2
    if index == 109:  # Three bronze west portals in deep stepped archivolts.
        for fraction, width, height in ((0.19, 5.0, 9.85), (0.50, 6.7, 12.15), (0.81, 5.0, 9.85)):
            s = x0 + w * fraction
            apex = west_portal(f, s, z0 + 0.16, width, height)
            for side in (-1, 1):
                shaft(f, s + side * width * 0.80, z0, apex * 0.79, 0.84)
        for frac in (0.035, 0.33, 0.67, 0.966):
            shaft(f, x0 + w * frac, z0, 18.4, 1.63)
        blind_gallery(f, 18.24)
    elif index == 22:
        rose(f, cx, 29.0, 5.2)
        for side in (-1, 1):
            shaft(f, cx + side * 6.4, 22, 15.85, 0.95)
        for j in range(-3, 4):
            height = 7.7 - abs(j) * 1.62
            s = cx + j * 1.64
            f.opening(s, 39.3, 1.26, height, style="pointed", frame=0.14, infill="leaded")
        for j in range(5):
            x, y, z = f.lift([[cx + (j - 2) * 2.45, 46.4 - abs(j - 2) * 2.45]], 0.14)[0]
            pinnacle(m, x, y, z, 3.2, 0.25)
        for col in range(5):
            f.opening(cx + (col - 2) * 1.5, 36.2, 0.98, 3.7, style="pointed", frame=0.12, infill="shutter")
    elif index in (36, 56):
        base = 18.0 if index == 36 else 9.2
        f.opening(
            cx,
            base,
            w * 0.85,
            36.8 - base,
            style="pointed",
            infill="leaded",
            frame=0.36,
            depth=0.66,
            lights=5,
        )
    elif index in (19, 25, 40, 42, 44, 46, 48, 50, 51, 55, 58, 38):
        n = max(1, round(w / 7.5))
        for j in range(n):
            f.opening(
                x0 + w * (j + 0.5) / n,
                20.8,
                min(w / n * 0.82, 5.7),
                15.8,
                style="pointed",
                infill="leaded",
                frame=0.30,
                depth=0.52,
                lights=3 if w / n > 5 else 2,
            )
        f.ledge(cx, 37.1, w, 0.39, 0.29, "sandstone")
    elif z0 < 2 and 12 < z1 < 27 and w >= 2.8:
        n = max(1, round(w / 6.2))
        for j in range(n):
            f.opening(
                x0 + w * (j + 0.5) / n,
                3.4,
                min(4, w / n * 0.74),
                min(z1 - 4.5, 11.7),
                style="pointed",
                infill="leaded",
                frame=0.26,
                depth=0.52,
                lights=2,
            )
    elif z1 > 36 and w > 3.8:
        for base, height in [(max(22.7, z0 + 0.65), 12.5), (39, 14.6)]:
            f.opening(
                cx,
                base,
                w * 0.74,
                height,
                style="pointed",
                infill="shutter",
                frame=0.29,
                depth=0.62,
                lights=2,
            )
    if index in (406, 439, 440, 407, 408, 441):
        for s in (x0 + 0.55, x1 - 0.55):
            shaft(f, s, 22.5, 15.1, 0.7)
    if w > 4 and z0 < 3 and z1 > 12 and index != 109:
        f.ledge(cx, 1.55, w, 0.28, 0.17, "sandstone")


def west_spire(m, x, y):
    # Open octagonal belfry, crocketed gables and a pierced ribbed spire.
    for z, w, h in [(37.7, 9.9, 0.65), (39, 9.4, 0.33), (51.8, 8.1, 0.44)]:
        band(m, x, y, w, w, z, h, "sandstone")
    square = rect(x, y, 8.8, 8.8)
    for a, b in edges(square):
        f = plane_at(m, (a + b) / 2, unit(b - a), np.linalg.norm(b - a), 38.25, 52.1)
        f.opening(4.4, 39.7, 6.6, 11.4, style="pointed", frame=0.42, infill="shutter", depth=0.70, lights=3)
        f.finish("ashlar")
    for xx, yy in square:
        pinnacle(m, xx, yy, 37.3, 21, 0.62)
    angles = np.arange(8) * math.tau / 8 + math.pi / 8
    octagon = np.column_stack([x + 3.7 * np.cos(angles), y + 3.7 * np.sin(angles)])
    lathe(m, x, y, [(51.7, 4.1), (52.6, 4.1), (53.2, 3.8)], "carving", 8, math.pi / 8)
    for a, b in edges(octagon):
        f = plane_at(m, (a + b) / 2, unit(b - a), np.linalg.norm(b - a), 53, 63.0)
        low, _, high, _ = f.shape.bounds
        c = (low + high) / 2
        f.cuts.append(Polygon(arch(c, 53.5, (high - low) * 0.72, 7.7, "pointed")))
        f.finish("ashlar")
        apex = [*(a + b) / 2, 66.4]
        rod(m, at(a, 61.6), apex, 0.16, "carving", 5)
        rod(m, at(b, 61.6), apex, 0.16, "carving", 5)
        pinnacle(m, *a, 59.7, 7.0, 0.31)
    # Bands of triangular openings between the tapered carved stone ribs.
    for a, b in edges(octagon):
        for lo, hi in ((62.6, 68.4), (68.4, 73.8), (73.8, 78.2), (78.2, 81.9)):

            def point(p, z):
                return at(np.array([x, y]) + (p - [x, y]) * ((84.3 - z) / 21.7), z)

            p, q, r, s = point(a, lo), point(b, lo), point(b, hi), point(a, hi)
            face = Plane(m, np.array([p, q, r, s]))
            left, bottom, right, top = face.shape.bounds
            width = right - left
            # Carved, continuous stone panels with a lancet in each facet.
            # Enough stone remains between the openings to read across the city.
            hole = arch((left + right) / 2, bottom + 0.20, width * 0.48, (top - bottom) * 0.76, "pointed")
            face.cuts.append(Polygon(hole))
            face.strip(hole, hole, 0.01, -0.13, "carving")
            face.finish("ashlar")
            rod(m, p, s, 0.13 if lo > 73 else 0.19, "sandstone", 5)
            for t in (0.25, 0.52, 0.8):
                xx, yy, zz = p + (s - p) * t
                lathe(m, xx, yy, [(zz, 0.19), (zz + 0.14, 0.28), (zz + 0.35, 0.12)], "carving", 6)
    lathe(m, x, y, [(81.8, 0.52), (84, 0.10)], "sandstone", 8)
    finial(m, x, y, 83.9, 1.9, True)


def south_crown(m):
    x, y = -11.56, -19.6
    for z, w, h in [(55.1, 14.5, 0.52), (58.8, 14.7, 0.46), (60.6, 15.3, 0.67)]:
        band(m, x, y, w, w, z, h, "carving")
    for a, b in edges(rect(x, y, 14.5, 14.5)):
        d = unit(b - a)
        f = plane_at(m, (a + b) / 2, d, 14.5, 57, 61)
        c = sum(f.shape.bounds[::2]) / 2
        for j in range(9):
            f.ledge(c + (j - 4) * 1.48, 59.1, 0.22, 1.47, 0.16)
        # A gilded dial above the Gothic belfry on each elevation.
        angles = np.arange(32) * math.tau / 32

        def disc(r):
            return np.column_stack((c + r * np.cos(angles), 55.9 + r * np.sin(angles)))

        f.strip(disc(1.58), disc(1.38), 0.14, 0.24, "gold")
        f.fill(Polygon(disc(1.38)), "clock", 0.21, (c - 1.38, 54.52, 2.76, 2.76))
    for xx, yy in rect(x, y, 12.5, 12.5):
        lathe(m, xx, yy, [(60.9, 0.96), (62.4, 0.93), (64.1, 1.1), (65.2, 0.52), (67.6, 0.16)], "copper", 8)
        finial(m, xx, yy, 67.4, 1.5)
    profile = [
        (61.2, 7.28),
        (62.0, 7.35),
        (64, 6.2),
        (65.8, 5.0),
        (67.7, 4.7),
        (69, 4.95),
        (70.2, 4.6),
        (72.6, 2.85),
        (74.0, 2.0),
        (74.6, 2.12),
    ]
    lathe(m, x, y, profile, "verdigris", 24)
    for a in np.arange(12) * math.tau / 12:

        def rib(z, r):
            return (x + (r + 0.035) * math.cos(a), y + (r + 0.035) * math.sin(a), z)

        for lo, hi in zip(profile, profile[1:]):
            rod(m, rib(*lo), rib(*hi), 0.055, "seam", 4)
    for a in np.arange(8) * math.tau / 8:
        q = (x + 1.8 * math.cos(a), y + 1.8 * math.sin(a))
        lathe(m, *q, [(74.4, 0.22), (74.9, 0.30), (75.3, 0.18), (79.4, 0.16), (79.8, 0.32)], "carving", 8)
    lathe(
        m,
        x,
        y,
        [
            (79.7, 2.35),
            (80.2, 2.65),
            (81.4, 2.25),
            (82.5, 1.34),
            (84, 0.69),
            (85.1, 0.75),
            (86, 0.92),
            (87, 0.43),
            (90, 0.13),
        ],
        "verdigris",
        20,
    )
    finial(m, x, y, 89.9, 5.9, True)


def flyer(m, outer, inner):
    outer, inner = np.array(outer), np.array(inner)
    d = inner - outer
    side = unit(np.array([-d[1], d[0]])) * 0.34
    # The underside is an arch. Sky is visible below each of the two flights.
    for low, high in [(17.4, 27.6), (23.2, 33.7)]:

        def section(t):
            p = outer + d * t
            z = low + (high - low) * t
            soffit = z - 2.5 + 1.65 * math.sin(math.pi * t)
            return np.array([at(p - side, soffit), at(p + side, soffit), at(p + side, z), at(p - side, z)])

        for i in range(6):
            a, b = section(i / 6), section((i + 1) / 6)
            for j in range(4):
                k = (j + 1) % 4
                m.face([a[j], a[k], b[k], b[j]], "sandstone" if j != 0 else "carving")
    pinnacle(m, *outer, 18.4, 9.7, 0.62)
    lathe(
        m, *outer, [(1.3, 1.04), (17, 1.04), (18.0, 1.2), (21, 0.75), (23.3, 0.72)], "ashlar", 4, math.pi / 4
    )


def furnishings(m):
    for x, y in [(-50.7, -10.4), (-51.0, 11.7)]:
        west_spire(m, x, y)
    south_crown(m)
    for x in (-43.4, -36.1, -28.6, -21.1, -13.9, 12.8, 20.1, 27.7, 35.4, 42.6):
        axis = 0.020 * (x + 55) + 0.3
        for sign in (-1, 1):
            if sign < 0 and -22 < x < -7:
                continue
            flyer(m, (x, axis + sign * 18.5), (x, axis + sign * 6.9))
    # Radial chapels carry the thrust of the vault around the eastern ambulatory.
    for a in np.linspace(-math.pi / 2.8, math.pi / 2.8, 5):
        d = np.array([math.cos(a), math.sin(a)])
        flyer(m, np.array([43.1, 2.5]) + d * 18, np.array([43.1, 2.5]) + d * 7.6)
    # South porch: three separate arched entrances and their gold-ground tympana.
    p = plane_at(m, (0.90, -32.65), (1, 0), 15.9, 0.63, 16.7)
    for i, c in enumerate((2.72, 7.95, 13.18)):
        p.opening(c, 0.76, 4.60, 8.65, style="pointed", infill="oak", frame=0.46, depth=0.8)
        p.opening(c, 9.58, 4.86, 5.1, infill=f"judgement-{i}", frame=0.11, depth=0.12)
        shaft(p, c - 2.56, 0.78, 13.7, 0.53)
    p.ledge(7.95, 14.65, 16.1, 0.45, 0.34)
    p.finish("blocks")
    # Slim crossing flèche with a collar and an open lantern below the roof needle.
    x, y = 1.4, 1.55
    lathe(m, x, y, [(50.1, 2.24), (53.9, 1.61), (55.3, 1.39), (56.2, 1.64)], "lead", 8)
    for a in np.arange(8) * math.tau / 8:
        q = (x + 1.32 * math.cos(a), y + 1.32 * math.sin(a))
        rod(m, (*q, 56.1), (*q, 60.5), 0.14, "lead", 5)
    lathe(m, x, y, [(60.4, 1.66), (61.1, 1.77), (65.5, 1.15), (76.0, 0.09)], "slate", 8)
    finial(m, x, y, 75.9, 2.2, True)


def omit(ring):
    x, y, z = ring.mean(0)
    low = ring[:, 2].min()
    return (
        abs(x - 1.1) < 3
        and abs(y - 1.6) < 3
        and low > 47
        or x < -42
        and low > 37.85
        and (abs(y + 10.4) < 6 or abs(y - 11.7) < 6)
        or -21 < x < -3
        and -30 < y < -10
        and low > 60.85
    )
