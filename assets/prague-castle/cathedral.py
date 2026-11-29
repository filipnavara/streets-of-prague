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


# Five outward facets of each surveyed corner stair turret, in perimeter order.
SOUTH_TURRETS = (range(332, 337), range(358, 363), range(577, 582), range(591, 596))


def south_masonry(f, index):
    turret = any(index in group for group in SOUTH_TURRETS)
    if not turret and index not in (477, 478, 480, 481, 483):
        return False
    a, z, b, top = f.shape.bounds
    width = b - a
    mid = (a + b) / 2
    # Open the Renaissance gallery in the surveyed walls themselves. A second
    # facade in front would leave the old stone showing through its openings.
    f.bands.append((55.85, top + 0.05, "blocks"))
    count = 1 if turret or width < 6 else 2
    for j in range(count):
        cx = a + width * (j + 0.5) / count
        f.opening(
            cx,
            57.05,
            min(width / count * 0.69, 2.78),
            2.65,
            style="round" if turret else "square",
            frame=0.12,
            depth=0.48,
            infill="recess",
        )
    if not turret:
        return False
    f.bands.append((z - 0.05, 55.85, "weathered-ashlar"))
    # The corner buttresses break up the shaft with weathered mouldings,
    # slender colonnettes and pointed blind niches at successive levels.
    for base, height in [(18.40, 15.85), (36.15, 17.90)]:
        if base < z or width < 1.05:
            continue
        f.opening(
            mid,
            base + 0.46,
            width * 0.64,
            height - 1.1,
            style="pointed",
            frame=0.105,
            depth=0.19,
            infill="spire-stone",
        )
        f.ledge(mid, base - 0.10, width + 0.12, 0.25, 0.17, "sandstone")
        c = f.lift([[a + 0.10, base]], 0.125)[0]
        lathe(
            f.mesh,
            *c[:2],
            [
                (base, 0.15),
                (base + 0.23, 0.18),
                (base + 0.44, 0.115),
                (base + height - 0.40, 0.103),
                (base + height - 0.22, 0.17),
                (base + height, 0.19),
            ],
            "carving",
            7,
        )
    if index in (333, 335, 359, 361, 577, 580, 591, 594):
        # Little gabled hoods step out from the shafts. Their weathered soffits
        # and pale ridge mouldings read separately from the stone behind them.
        for level in (31.9, 49.1):
            if z > level or top < level + 3.2:
                continue
            side = width * 0.45
            left, right, peak = f.lift([[mid - side, level], [mid + side, level], [mid, level + 2.6]], 0.29)
            nose = f.lift([[mid, level - 0.22]], 0.90)[0]
            m = f.mesh
            m.face([left, nose, peak], "spire-stone")
            m.face([nose, right, peak], "sandstone")
            m.face([right, nose, left], "spire-stone")
            rod(m, left, peak, 0.088, "carving", 6)
            rod(m, right, peak, 0.088, "carving", 6)
            pinnacle(m, *peak, 1.64, 0.18)
    for level in (35.0, 54.91, 60.46):
        if top > level > z:
            f.ledge(mid, level, width + 0.10, 0.30, 0.18, "sandstone")
    return True


def facade(m, f, index):
    x0, z0, x1, z1 = f.shape.bounds
    w = x1 - x0
    cx = (x0 + x1) / 2
    if south_masonry(f, index):
        return
    if index in (449, 598):
        # These survey walls close the south porch just behind the arcade.
        for xx in (-4.33, 0.90, 6.13):
            c = f.flat(np.array([[xx, -32.5, 0.0]]))[0, 0]
            f.cuts.append(Polygon(arch(c, 0.40, 4.68, 9.47, "pointed")))
        return
    if index == 481:
        from palaces import cornice

        f.opening(
            cx, 2.5, w * 0.64, 13.55, style="pointed", infill="leaded", frame=0.34, depth=0.62, lights=3
        )
        f.opening(cx, 20.0, w * 0.73, 14.3, style="pointed", infill="parler-grille", frame=0.34, depth=0.54)
        f.opening(cx, 41.0, w * 0.72, 14.30, style="pointed", infill="recess", frame=0.34, depth=0.65)
        for x in (cx - w * 0.164, cx + w * 0.164):
            rim = arch(x, 41.23, w * 0.326, 7.42, "pointed")
            light = arch(x, 41.38, w * 0.286, 7.03, "pointed")
            f.strip(rim, light, -0.06, -0.11, "carving")
            f.fill(Polygon(light), "bell-rosettes", -0.46, (x - w * 0.143, 41.38, w * 0.286, 7.03))
        angles = np.arange(48) * math.tau / 48
        disc = np.column_stack((cx + 2.0 * np.cos(angles), 51.32 + 2.0 * np.sin(angles)))
        f.fill(Polygon(disc), "parler-dial", 0.13, (cx - 2, 49.32, 4, 4))
        f.strip(disc, [cx, 51.32] + (disc - [cx, 51.32]) * 0.94, 0.18, 0.22, "gold")
        for j in range(7):
            c = x0 + w * (j + 0.5) / 7
            f.opening(c, 36.5, 0.87, 2.50, style="pointed", frame=0.10, infill="shutter", depth=0.30)
        for level in (16.75, 35.8, 39.4, 55.65):
            cornice(f, level, x0, x1, 0.32, "sandstone")
        for c in (x0 + 0.26, x1 - 0.26):
            for base, height in [(1.2, 15.2), (17.5, 18.1), (38.9, 16.5)]:
                shaft(f, c, base, height, 0.87)
        return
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
    elif index == 36:
        from transept import window

        window(f)
    elif index == 56:
        base = 9.2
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


def crocket(m, origin, outward, size):
    """A projecting stone leaf turns up at its tip and folds about a central ridge."""
    radial = np.array([*outward, 0.0])
    tangent = np.array([-outward[1], outward[0], 0.0])
    up = np.array([0, 0, 1])
    rings = []
    for reach, height, width, depth in [
        (0, 0, 0.15, 0.24),
        (0.38, 0.19, 0.31, 0.22),
        (0.68, 0.40, 0.42, 0.20),
        (0.78, 0.69, 0.32, 0.14),
        (0.63, 0.95, 0.08, 0.07),
    ]:
        centre = np.asarray(origin) + size * (reach * radial + height * up)
        rings.append(
            [centre + size * v for v in (radial * depth, tangent * width, -radial * depth, -tangent * width)]
        )
    for lower, upper in zip(rings, rings[1:]):
        for i in range(4):
            j = (i + 1) % 4
            m.face([lower[i], lower[j], upper[j], upper[i]], "sandstone")
    m.face(rings[-1], "carving")


def blind_trefoil(face, cx, z, radius, depth):
    angles = np.arange(30) * math.tau / 30
    r = radius * (0.79 + 0.21 * np.cos(3 * (angles - math.pi / 2)))
    offset = np.column_stack([r * np.cos(angles), r * np.sin(angles)])
    centre = np.array([cx, z])
    face.strip(centre + offset, centre + offset * 0.79, depth, depth + 0.07, "sandstone")
    face.fill(Polygon(centre + offset * 0.79), "spire-stone", depth + 0.006)


def west_spire(m, x, y):
    centre = np.array([x, y])
    square = rect(x, y, 8.8, 8.8)
    band(m, x, y, 9.55, 9.55, 37.7, 0.67, "sandstone")
    # Paired bell openings, with the stone jambs continuing into the shoulders.
    for a, b in edges(square):
        f = plane_at(m, (a + b) / 2, unit(b - a), 8.8, 38.24, 53.35)
        f.opening(
            4.4, 39.25, 6.48, 12.85, style="pointed", frame=0.40, infill="shutter", depth=0.68, lights=2
        )
        for offset in (0.42, 8.38):
            shaft(f, offset, 38.35, 13.55, 0.53)
        f.finish("ashlar")
    for zz, w, h in [(51.92, 9.06, 0.23), (52.22, 9.40, 0.38), (52.69, 9.17, 0.50)]:
        band(m, x, y, w, w, zz, h, "sandstone")

    # Sloping stone shoulders carry the square tower into the octagonal crown.
    direction = np.column_stack(
        [np.cos(np.arange(8) * math.tau / 8 + math.pi / 8), np.sin(np.arange(8) * math.tau / 8 + math.pi / 8)]
    )
    ring = centre + 4.03 * direction
    outer = centre + 4.49 * direction / np.max(np.abs(direction), axis=1)[:, None]
    # Include the corners of the square under the diagonal facets.
    for i, (a, b) in enumerate(edges(ring)):
        j = (i + 1) % 8
        bottom = [at(outer[i], 53.12)]
        if np.all(np.sign(direction[i]) == np.sign(direction[j])):
            bottom.append(at(centre + 4.49 * np.sign(direction[i]), 53.12))
        bottom.append(at(outer[j], 53.12))
        m.face([*bottom, at(b, 55.0), at(a, 55.0)], "sandstone")

    for a, b in edges(ring):
        width = np.linalg.norm(b - a)
        f = plane_at(m, (a + b) / 2, unit(b - a), width, 54.94, 63.05)
        c = width / 2
        f.opening(
            c, 56.08, width * 0.77, 5.79, style="pointed", frame=0.19, infill="shutter", depth=0.45, lights=2
        )
        f.ledge(c, 55.60, width, 0.27, 0.16, "carving")
        f.ledge(c, 61.98, width + 0.06, 0.27, 0.15, "sandstone")
        # A solid gable rises in front of each facet at the base of the spire.
        f.relief([(0, 62.30), (width, 62.30), (c, 65.30)], 0.11, "ashlar")
        blind_trefoil(f, c, 63.18, 0.72, 0.13)
        for s in (0, width):
            rod(m, *f.lift([[s, 62.32], [c, 65.36]], 0.18), 0.13, "carving", 6)
        f.finish("ashlar")
    for xx, yy in square:
        # Clustered corner pinnacles overlap the belfry and frame the octagon.
        pinnacle(m, xx, yy, 45.0, 14.65, 0.74)
    for p in ring:
        pinnacle(m, *p, 59.65, 6.13, 0.32)

    # The steep stone spire has blind panels between its ribs. All eight faces
    # meet at every course, including behind the gables and below the finial.
    profile = [(62.70, 4.07), (68.15, 3.01), (73.40, 2.09), (78.30, 1.17), (83.20, 0.20)]
    for tier, ((lo, r0), (hi, r1)) in enumerate(zip(profile, profile[1:])):
        lower, upper = centre + r0 * direction, centre + r1 * direction
        for i, (a, b) in enumerate(edges(lower)):
            j = (i + 1) % 8
            face = Plane(m, np.array([at(a, lo), at(b, lo), at(upper[j], hi), at(upper[i], hi)]))
            left, bottom, right, top = face.shape.bounds
            # Carved panels sit between horizontal courses on the solid facets.
            for t in (0.27, 0.63):
                width = ((1 - t) * r0 + t * r1) * 2 * math.sin(math.pi / 8)
                z = bottom + t * (top - bottom)
                mid = (left + right) / 2
                if tier < 3:
                    blind_trefoil(face, mid, z, min(0.51, width * 0.24), 0.045)
                rod(
                    m,
                    *face.lift([[mid - width * 0.46, z - 0.65], [mid + width * 0.46, z - 0.65]], 0.04),
                    0.053,
                    "sandstone",
                    5,
                )
            face.finish("spire-stone")
            rod(m, at(a, lo), at(upper[i], hi), 0.142 - 0.018 * tier, "sandstone", 6)
            if tier:
                rod(m, at(a, lo), at(b, lo), 0.076, "sandstone", 5)
            for t in (0.12, 0.37, 0.62, 0.87):
                root = (1 - t) * at(a, lo) + t * at(upper[i], hi)
                crocket(m, root, direction[i], 0.65 - 0.085 * tier)
    # The photograph shows a stone cross-flower on both tips.
    lathe(
        m,
        x,
        y,
        [
            (83.13, 0.24),
            (83.52, 0.24),
            (83.69, 0.39),
            (83.91, 0.21),
            (84.17, 0.23),
            (84.43, 0.34),
            (84.75, 0.16),
            (85.12, 0.055),
        ],
        "sandstone",
        8,
    )
    for d in direction[::2]:
        crocket(m, [x, y, 83.76], d, 0.71)


def tower_lion(m, x, y, z):
    """Small gilded rampant lion above the terminal ball, modelled on both sides."""

    def p(u, v, h):
        return np.array([x + u, y + v, z + h])

    def limb(points, radii):
        for a, b, r in zip(points, points[1:], radii):
            rod(m, p(*a), p(*b), r, "gold", 8)

    # Torso, haunch and mane overlap the limbs; the lifted forepaws and forked
    # tail keep their distinct outlines against the sky.
    for dx, dy, dz, profile in [
        (0, 0, 0.66, [(0, 0.14), (0.18, 0.34), (0.58, 0.37), (0.91, 0.22)]),
        (-0.22, 0, 1.20, [(0, 0.21), (0.29, 0.31), (0.70, 0.39), (1.00, 0.28)]),
        (-0.40, 0, 2.00, [(0, 0.28), (0.18, 0.37), (0.44, 0.33), (0.60, 0.20)]),
        (-0.64, 0, 2.16, [(0, 0.16), (0.10, 0.23), (0.28, 0.20)]),
    ]:
        lathe(m, x + dx, y + dy, [(z + dz + h, r) for h, r in profile], "gold", 10)
    limb([(0, 0, 0.92), (0.33, 0.11, 0.58), (0.17, 0.11, 0.14), (-0.12, 0.11, 0.08)], [0.17, 0.12, 0.11])
    limb(
        [(-0.10, -0.11, 1.01), (-0.46, -0.10, 0.86), (-0.63, -0.10, 0.52), (-0.90, -0.10, 0.51)],
        [0.17, 0.11, 0.09],
    )
    for dy, base, rise in [(0.12, 1.87, 0.56), (-0.13, 1.54, 0.12)]:
        limb(
            [
                (-0.38, dy, base),
                (-0.73, dy, base - 0.02),
                (-0.96, dy, base + rise),
                (-1.18, dy, base + rise + 0.09),
            ],
            [0.14, 0.10, 0.10],
        )
    for side in (-1, 1):
        limb(
            [
                (0.22, 0, 1.11),
                (0.65, side * 0.09, 1.46),
                (0.84, side * 0.12, 1.81),
                (0.74 + side * 0.13, side * 0.16, 2.13),
                (0.55 + side * 0.22, side * 0.14, 2.43),
                (0.68 + side * 0.25, side * 0.14, 2.68),
            ],
            [0.09, 0.09, 0.085, 0.07, 0.095],
        )
    for dx in (-0.59, -0.39, -0.19):
        lathe(m, x + dx, y, [(z + 2.49, 0.09), (z + 2.65, 0.095), (z + 2.84, 0.016)], "gold", 6)


def south_crown(m):
    x, y = -11.56, -19.6
    # The gallery cornice carries a four-sided roof, followed by a lobed
    # octagonal helmet. Close the undersides of projecting copper eaves.
    band(m, x, y, 14.68, 14.68, 55.74, 0.25, "sandstone")
    band(m, x, y, 15.16, 15.16, 60.59, 0.39, "carving")

    def copper(profile, sides=8, phase=math.pi / 8):
        angles = np.arange(sides) * math.tau / sides + phase
        ring = np.column_stack((np.cos(angles), np.sin(angles)))
        # Each sheet bows gently between its raised seams. Keep the UVs
        # continuous down each sheet, including where the roof changes pitch.
        divisions = 3 if sides == 8 else 1
        unit_ring = []
        for a, b in edges(ring):
            for u in np.arange(divisions) / divisions:
                unit_ring.append(((1 - u) * a + u * b) * (1 + 0.035 * math.sin(math.pi * u)))
        ring = np.array(unit_ring)
        z0, z1 = profile[0][0], profile[-1][0]
        for (base, r), (top, t) in zip(profile, profile[1:]):
            lower = (x, y) + r * ring
            upper = (x, y) + t * ring
            finish = "seam" if t > r + 0.12 and top - base < 0.40 else "verdigris"
            for i in range(len(ring)):
                j = (i + 1) % len(ring)
                u0 = (i % divisions) / divisions
                u1 = u0 + 1 / divisions
                v0, v1 = (z1 - base) / (z1 - z0), (z1 - top) / (z1 - z0)
                m.face(
                    [at(lower[i], base), at(lower[j], base), at(upper[j], top), at(upper[i], top)],
                    finish,
                    [(u0, v0), (u1, v0), (u1, v1), (u0, v1)],
                )
                if i % divisions == 0:
                    rod(m, at(lower[i], base), at(upper[i], top), 0.036, "seam", 5)
        base, r = profile[0]
        top, t = profile[-1]
        m.face([at(v, base) for v in ((x, y) + r * ring)[::-1]], "seam")
        m.face([at(v, top) for v in (x, y) + t * ring], "copper")

    copper(
        [(60.91, 10.66), (61.22, 10.80), (61.51, 10.40), (62.35, 8.20), (63.22, 7.14), (63.48, 7.02)],
        4,
        math.pi / 4,
    )
    copper(
        [
            (63.28, 7.19),
            (63.65, 7.24),
            (64.15, 6.52),
            (64.92, 5.70),
            (65.32, 5.45),
            (65.64, 5.54),
            (65.93, 6.22),
            (66.31, 6.50),
            (66.89, 6.51),
            (67.56, 6.28),
            (68.22, 5.88),
            (68.93, 5.21),
            (69.59, 4.48),
            (70.06, 4.20),
            (70.37, 4.20),
            (70.57, 4.47),
            (70.84, 4.46),
        ]
    )

    def lantern(base, height, radius, bays):
        angles = np.arange(8) * math.tau / 8 + math.pi / 8
        ring = np.column_stack((x + radius * np.cos(angles), y + radius * np.sin(angles)))
        # Set a dark interior behind the columns. The openings still have
        # real depth and a little daylight at their oblique edges.
        lathe(m, x, y, [(base + 0.07, radius * 0.72), (base + height - 0.06, radius * 0.72)], "recess", 16)
        for a, b in edges(ring):
            width = np.linalg.norm(b - a)
            f = plane_at(m, (a + b) / 2, unit(b - a), width, base, base + height)
            pitch = width / bays
            for i in range(bays):
                opening = arch((i + 0.5) * pitch, base + 0.24, pitch * 0.73, height - 0.55, "round")
                f.cuts.append(Polygon(opening))
                f.strip(opening, opening, 0.015, -0.27, "seam")
                if i:
                    # Paired arcade, with a smaller secondary column at the mullion.
                    xx, yy, _ = f.lift([[i * pitch, base]], 0.06)[0]
                    lathe(
                        m,
                        xx,
                        yy,
                        [
                            (base, 0.14),
                            (base + 0.30, 0.17),
                            (base + 0.46, 0.11),
                            (base + height - 0.51, 0.10),
                            (base + height - 0.35, 0.18),
                        ],
                        "copper",
                        8,
                    )
            f.finish("copper")
        for xx, yy in ring:
            lathe(
                m,
                xx,
                yy,
                [
                    (base, 0.24),
                    (base + 0.25, 0.30),
                    (base + 0.43, 0.19),
                    (base + height - 0.45, 0.165),
                    (base + height - 0.28, 0.27),
                    (base + height - 0.10, 0.31),
                ],
                "copper",
                9,
            )

    lantern(70.81, 4.58, 3.95, 2)
    copper(
        [
            (75.34, 3.99),
            (75.50, 4.54),
            (75.88, 4.68),
            (76.25, 4.48),
            (76.95, 4.02),
            (77.75, 3.67),
            (78.45, 3.23),
            (79.22, 2.45),
            (79.75, 2.26),
            (80.07, 2.26),
            (80.30, 2.50),
            (80.51, 2.48),
        ]
    )
    lantern(80.49, 3.78, 2.20, 1)
    copper(
        [
            (84.24, 2.22),
            (84.51, 2.68),
            (84.87, 2.82),
            (85.25, 2.69),
            (85.76, 2.30),
            (86.14, 2.00),
            (86.32, 1.99),
            (86.50, 2.31),
            (86.75, 2.18),
            (87.56, 1.49),
            (88.55, 1.09),
            (89.78, 0.64),
            (91.10, 0.23),
            (91.48, 0.16),
        ]
    )
    lathe(
        m,
        x,
        y,
        [(91.42, 0.17), (91.75, 0.19), (91.93, 0.35), (92.23, 0.41), (92.49, 0.27), (92.65, 0.15)],
        "gold",
        12,
    )
    tower_lion(m, x, y, 92.60)
    rod(m, (x, y, 91.46), (x, y, 95.95), 0.052, "gold", 6)

    # Four little onion helmets sit directly on the surveyed octagonal corner
    # turrets, with a waist, round bulb, point, and a ball on a slender stem.
    for xx, yy in [(-17.86, -25.39), (-5.30, -25.24), (-18.02, -13.85), (-5.43, -13.54)]:
        lathe(
            m,
            xx,
            yy,
            [
                (60.73, 1.93),
                (61.18, 2.01),
                (61.53, 1.84),
                (62.25, 1.38),
                (62.68, 1.30),
                (63.08, 1.39),
                (63.55, 1.67),
                (64.21, 1.83),
                (64.85, 1.74),
                (65.45, 1.41),
                (66.02, 0.97),
                (66.64, 0.54),
                (67.37, 0.29),
                (68.04, 0.15),
            ],
            "verdigris",
            16,
        )
        finial(m, xx, yy, 67.97, 2.50)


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
        outer = arch(c, 0.65, 4.75, 8.79, "pointed")
        inner = arch(c, 0.70, 4.29, 8.53, "pointed")
        p.cuts.append(Polygon(outer))
        p.strip(outer, inner, 0.16, -0.14, "carving")
        p.strip(inner, inner, -0.14, -2.75, "sandstone")
        p.fill(Polygon(inner), "shutter", -2.78, (c - 2.15, 0.7, 4.29, 8.53))
        for j in range(11):
            u = c + (j - 5) * 0.326
            p.relief(arch(u, 0.72, 0.047, 4.68 - 0.05 * abs(j - 5), "square"), -1.78, "iron", -1.84)
        for zz in (1.35, 3.25, 4.55):
            p.relief(arch(c, zz, 4.15, 0.068, "square"), -1.75, "iron", -1.83)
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
