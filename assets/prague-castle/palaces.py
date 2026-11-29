"""Exterior bays of the royal, chapter and Hradčany palaces, in metres.

Face numbers follow CityGML sheet BD3_Prah_7-1. Horizontal positions run from
the left jamb when looking at a facade. Levels are metres above the 250 m datum.
"""

import math

import numpy as np
from shapely.geometry import Polygon, box

from craft import lathe
from masonry import arch, polygons


def ornament(f, shape, material, depth, rear=0):
    """An individually textured carving, with a projecting stone edge."""
    ring = np.array(shape)
    f.strip(ring, ring, rear, depth, "carving")
    poly = Polygon(ring)
    a, z, b, t = poly.bounds
    f.fill(poly, material, depth, (a, z, b - a, t - z))


def pediment(f, x, z, w, h, curved=False, mat="cream"):
    if curved:
        dx = np.linspace(-w / 2, w / 2, 11)
        points = [(x + d, z + h * (1 - (2 * d / w) ** 2)) for d in dx]
    else:
        points = [(x - w / 2, z), (x, z + h), (x + w / 2, z)]
    f.relief(points + [(xx, yy - 0.13) for xx, yy in reversed(points)], 0.24, mat)
    f.ledge(x, z - 0.16, w * 0.97, 0.13, 0.18, mat)


def cornice(f, z, start, end, depth=0.25, mat="cream"):
    # Intersect with the actual face at this level so the ends follow gables
    # and changes of roof height.
    for dz, height, projection in [(0, 0.10, depth * 0.47), (0.1, 0.19, depth), (0.29, 0.09, depth * 0.83)]:
        for part in polygons(f.shape.intersection(box(start, z + dz, end, z + dz + height))):
            f.relief(np.array(part.exterior.coords[:-1]), projection, mat)


def pilaster(f, x, z, h, w=0.66, mat="ivory", capital=True):
    f.ledge(x, z, w * 1.34, 0.28, 0.24, mat)
    f.ledge(x, z + 0.28, w * 1.13, 0.23, 0.20, mat)
    f.ledge(x, z + 0.51, w, max(0.10, h - 0.98), 0.135, mat)
    if capital:
        f.ledge(x, z + h - 0.47, w * 1.13, 0.18, 0.19, mat)
        f.ledge(x, z + h - 0.29, w * 1.42, 0.29, 0.28, mat)


def bays(f, centres, rows, *, frame="cream", hoods=False):
    for level, height, width, style in rows:
        for j, x in enumerate(centres):
            if not f.opening(
                x,
                level,
                width,
                height,
                style=style,
                infill="palace-glass",
                trim=frame,
                frame=0.135,
                depth=0.25,
            ):
                continue
            f.ledge(x, level - 0.105, width + 0.22, 0.15, 0.22, frame)
            if hoods and level == rows[0][0]:
                pediment(f, x, level + height + 0.14, width + 0.44, 0.34, j % 2 == 0, frame)


def axis_bays(f, count, margin=None):
    a, _, b, _ = f.shape.bounds
    half = (b - a) / (2 * count) if margin is None else margin
    return np.linspace(a + half, b - half, count) if count > 1 else [(a + b) / 2]


def portal(f, x, z, w, h, *, ornate=False, passage=False):
    rim = arch(x, z, w + 0.52, h + 0.36, "round")
    door = arch(x, z + 0.04, w, h, "round")
    # Keep the through-route open all the way down to the survey foundation.
    if passage:
        f.cuts.append(Polygon(door).union(box(x - w / 2, f.shape.bounds[1] - 0.1, x + w / 2, z + 0.12)))
    else:
        f.cuts.append(Polygon(door))
        f.fill(Polygon(door), "panel-door", -0.45, (x - w / 2, z, w, h))
    f.strip(rim, door, 0.30, 0.32, "sandstone")
    f.strip(door, door, 0.32, -0.50, "blocks")
    spring = z + h - min(h * 0.53, w / 2)
    # The stones follow the round head of the opening.
    for i in range(11):
        a, b = i * math.pi / 11 + 0.016, (i + 1) * math.pi / 11 - 0.016
        r = w / 2
        f.relief(
            [
                (x + rad * math.cos(t), spring + rad * math.sin(t))
                for rad, t in [(r, a), (r + 0.34, a), (r + 0.34, b), (r, b)]
            ],
            0.37,
            "carving",
            0.28,
        )
    for sign in (-1, 1):
        pilaster(f, x + sign * (w / 2 + 0.62), z, h + 0.20, 0.70, "sandstone")
    if ornate:
        pediment(f, x, z + h + 0.48, w + 2.0, 0.83, True, "carving")


def rail(f, x, z, w, depth=0.78):
    f.ledge(x, z - 0.2, w, 0.20, depth + 0.13)
    from craft import rod

    lo, hi = x - w / 2, x + w / 2
    for level in (z + 0.12, z + 0.89):
        for start, end in (
            (f.lift([[lo, level]], 0.02)[0], f.lift([[lo, level]], depth)[0]),
            (f.lift([[lo, level]], depth)[0], f.lift([[hi, level]], depth)[0]),
            (f.lift([[hi, level]], depth)[0], f.lift([[hi, level]], 0.02)[0]),
        ):
            rod(f.mesh, start, end, 0.034, "iron", 5)
    n = max(4, round(w / 0.31))
    for s in np.linspace(lo + 0.05, hi - 0.05, n):
        f.relief(arch(s, z + 0.12, 0.033, 0.77, "square"), depth, "iron", depth - 0.035)
        angle = np.linspace(0, math.tau * 1.1, 11)
        pts = f.lift(
            np.column_stack([s + 0.10 * np.sin(angle), z + 0.49 + 0.22 * np.cos(angle)]), depth + 0.018
        )
        for p, q in zip(pts, pts[1:]):
            rod(f.mesh, p, q, 0.016, "iron", 4)


def arcade(f, count, floor, spring, top, *, clear_width=None, depth=2.0, stone="carving", back=True):
    """Vaulted bays opening onto a shaded return wall or an actual gallery."""
    a, _, b, _ = f.shape.bounds
    pitch = (b - a) / count
    w = clear_width or pitch * 0.79
    for x in axis_bays(f, count):
        opening = arch(x, floor, w, spring - floor + w / 2, "round")
        f.cuts.append(Polygon(opening))
        rim = arch(x, floor - 0.03, w + 0.38, spring - floor + w / 2 + 0.24, "round")
        f.strip(rim, opening, 0.16, 0.10, stone)
        f.strip(opening, opening, 0.10, -depth, stone)
        if back:
            f.fill(Polygon(opening), "ivory", -depth, (x - w / 2, floor, w, spring - floor + w / 2))
            door = arch(x, floor + 0.04, w * 0.42, spring - floor + 0.18, "square")
            f.fill(
                Polygon(door), "panel-door", -depth + 0.025, (x - w * 0.21, floor, w * 0.42, spring - floor)
            )
        for sign in (-1, 1):
            f.ledge(x + sign * (w / 2 + 0.08), spring - 0.12, 0.43, 0.17, 0.26, stone)
    cornice(f, top - 0.4, a, b, 0.33)


def royal(f, index, ground):
    a, z, b, top = f.shape.bounds
    w = b - a
    if 487 <= index <= 504:  # Chapel of the Holy Cross projects into the Second Courtyard.
        if index == 492:
            xs = axis_bays(f, 7)
            bays(f, xs[1:-1], [(11.4, 5.65, 1.65, "round")])
            for x in (xs[0], xs[-1]):
                portal(f, x, ground, 1.76, 3.1, ornate=True)
            for x in xs[:-1] + np.diff(xs) / 2:
                pilaster(f, x, 10.45, 8.75, 0.55)
        elif w > 2.0 and top > 20:
            bays(f, axis_bays(f, max(1, round(w / 3.45))), [(11.4, 5.6, min(1.65, w * 0.56), "round")])
        cornice(f, 19.35, a, b, 0.38)
        return "chapel-stucco"
    if index in (570, 638, 560, 579, 565, 566, 568, 569):
        # Tall mullioned cross windows, continuous stringcourses and deep hoods
        # distinguish Vladislav Hall and the adjoining Louis Wing from Pacassi's ranges.
        hall = index in (570, 638)
        count = max(1, round(w / (10.7 if hall else 5.1)))
        for x in axis_bays(f, count):
            s = top - (12.5 if hall else 6.5)
            width = min(5.65 if hall else 2.9, w / count * 0.74)
            h = 6.7 if hall else 4.35
            if f.opening(x, s, width, h, infill="palace-glass", frame=0.24, depth=0.53):
                for off in np.linspace(-width / 2, width / 2, 5 if hall else 3)[1:-1]:
                    f.ledge(x + off, s + 0.19, 0.16, h - 0.37, 0.09)
                f.ledge(x, s + h * 0.64, width - 0.18, 0.17, 0.12)
                f.ledge(x, s - 0.14, width + 0.37, 0.27, 0.37)
                f.ledge(x, s + h + 0.27, width + 0.7, 0.27, 0.43)
        for s in (top - 14.45, top - 7.35 if not hall else top - 2.2):
            cornice(f, s, a, b, 0.31, "sandstone")
        if not hall:
            bays(f, axis_bays(f, count), [(top - 13.0, 3.8, min(w / count * 0.6, 2.6), "square")])
        return "warm-lime"
    if not (416 <= index <= 519 and w > 2.1 and top - z > 6):
        return None
    f.bands.append((z - 0.1, top - 13.50, "rusticated"))
    if index == 443:
        from precinct import matthias_gate

        matthias_gate(f, ground)
    # North, courtyard and garden ranges are one survey building. Their eaves
    # line up while the ground falls nearly fifteen metres toward the gardens.
    pitch = 3.86 if index in (482, 483, 484, 485, 486, 505) else 3.36
    count = max(1, round(w / pitch))
    xs = axis_bays(f, count)
    rows = [
        (top - 12.54, 3.12, 1.55, "square"),
        (top - 7.46, 2.45, 1.44, "square"),
        (top - 2.48, 1.28, 1.30, "square"),
        (top - 16.72, 2.20, 1.32, "square"),
    ]
    for row in rows:
        selected = [
            x
            for x in xs
            if row[0] + 0.25 >= ground
            and not (index == 443 and abs(x - 12.11) < 5.7 and row[0] < ground + 10.6)
        ]
        bays(f, selected, [row], hoods=(row == rows[0] and index in (457, 458, 459, 470, 473, 474)))
    for level in (top - 13.5, top - 8.36, top - 3.08, top - 0.60):
        cornice(f, level, a, b, 0.25)
    if count >= 4:
        for j in range(1, count):
            if j % 3 == 0:
                x = (xs[j] + xs[j - 1]) / 2
                if index != 443 or abs(x - 12.11) > 5.8:
                    pilaster(f, x, top - 13.1, 10.0, 0.54, "cream")
    return "imperial-lime"


def italian_palace(f, name, index, ground):
    a, z, b, top = f.shape.bounds
    w = b - a
    if top - z < 4.9 or w < 2.6:
        return None
    rosen = name == "rosenberg"
    if z < ground + 1.0:
        f.bands.append((z - 0.06, min(ground + 1.0, top - 2.0), "rusticated"))
    if rosen and index in (216, 218, 219):
        arcade(f, max(1, round(w / 3.65)), ground + 0.03, ground + 2.12, ground + 4.3, depth=2.35)
    if rosen and index in (201, 202, 203, 204):
        # Garden elevation: blind panels continue the order between actual windows.
        count = max(1, round(w / 3.16))
        xs = axis_bays(f, count)
        for j, x in enumerate(xs):
            for s, h in [(top - 7.65, 2.77), (top - 3.0, 1.81), (top - 13.75, 2.50)]:
                if j % 5 != 2:
                    bays(f, [x], [(s, h, 1.35, "square")])
                else:
                    f.relief(arch(x, s, 1.35, h, "square"), 0.035, "chapel-stucco")
                if s == top - 7.65:
                    pediment(f, x, s + h + 0.22, 1.86, 0.38, j % 2 == 1)
        for level in (top - 14.1, top - 8.7, top - 3.84, top - 0.64):
            cornice(f, level, a, b, 0.31)
        for x in xs[2::4]:
            pilaster(f, x + 1.46, top - 13.6, 10.1, 0.58)
        return "chapel-stucco"
    count = max(1, round(w / (4.67 if rosen else 2.85)))
    xs = axis_bays(f, count)
    door_pos = []
    if name == "lobkowicz" and index == 99:
        door_pos = [a + 6.8, a + 30.8]
    if rosen and index == 177:
        door_pos = [a + w * 0.265]
    for x in door_pos:
        portal(f, x, ground - 0.04, 2.42, 3.92, ornate=True)
    for k, (s, h) in enumerate([(top - 8.65, 2.70), (top - 3.72, 2.65), (top - 13.7, 2.30)]):
        if s + h < ground + 0.75:
            continue
        chosen = [x for x in xs if s > ground + 4.02 or all(abs(x - d) > 2.1 for d in door_pos)]
        bays(f, chosen, [(s, h, min(w / count * 0.54, 1.43), "square")], hoods=k == 0)
    if w > 6:
        for s in (top - 9.28, top - 4.73, top - 0.53):
            cornice(f, s, a, b, 0.22)
    return "warm-lime" if rosen else "chapel-stucco"


def saint(f, x, z):
    """A cloaked figure with Wenceslas's long lance in a projecting corner niche."""
    from craft import rod

    pos = f.lift([[x, z]], 0.35)[0]
    xx, yy, zz = pos
    lathe(f.mesh, xx, yy, [(zz - 0.35, 0.12), (zz - 0.10, 0.41), (zz, 0.43)], "carving", 8)
    lathe(
        f.mesh,
        xx,
        yy,
        [
            (zz, 0.29),
            (zz + 0.22, 0.31),
            (zz + 0.7, 0.22),
            (zz + 1.12, 0.25),
            (zz + 1.25, 0.30),
            (zz + 1.39, 0.15),
            (zz + 1.52, 0.12),
            (zz + 1.64, 0.18),
            (zz + 1.86, 0.14),
            (zz + 1.94, 0.045),
        ],
        "statue",
        10,
    )
    for sign in (-1, 1):
        rod(
            f.mesh,
            *f.lift([[x + sign * 0.21, z + 1.3], [x + sign * 0.32, z + 0.94]], 0.40),
            0.088,
            "statue",
            7,
        )
    rod(f.mesh, *f.lift([[x + 0.35, z + 0.12], [x + 0.35, z + 2.4]], 0.48), 0.032, "iron", 6)
    f.relief(
        [
            (x - 0.36, z + 1.2),
            (x - 0.09, z + 1.18),
            (x - 0.11, z + 0.82),
            (x - 0.24, z + 0.65),
            (x - 0.37, z + 0.84),
        ],
        0.64,
        "carving",
    )
    f.ledge(x, z + 2.18, 0.9, 0.17, 0.55)
    pediment(f, x, z + 2.39, 1.12, 0.46)


def old_provost(f, index, ground):
    a, z, b, top = f.shape.bounds
    w = b - a
    if index not in (16, 17, 18, 19) or w < 6:
        return "warm-lime"
    n = {16: 7, 17: 5, 18: 4, 19: 3}[index]
    xs = axis_bays(f, n, 1.7)
    base = 7.3
    f.bands.append((z - 0.1, base + 3.36, "rusticated"))
    for level, h in [(base + 4.65, 2.85), (base + 10.04, 1.92), (base + 1.42, 1.47)]:
        for j, x in enumerate(xs):
            if index == 16 and j == n // 2 and level < base + 3.5:
                continue
            bays(f, [x], [(level, h, 1.55, "square")], frame="carving")
    if index == 16:
        portal(f, xs[n // 2], base, 2.1, 3.18, ornate=True)
    if index in (16, 17):
        # The painted cartouches are clipped at the corners and set inside a
        # white stucco border. A smaller panel sits beneath each window.
        paint = "oxide" if index == 16 else "apricot"
        for x in (xs[1:] + xs[:-1]) * 0.5:
            for level, h, width in [(base + 4.6, 2.96, 1.65), (base + 10.05, 1.86, 1.64)]:
                r = width / 2
                cut = 0.31
                pts = [
                    (x - r + cut, level),
                    (x + r - cut, level),
                    (x + r, level + cut),
                    (x + r, level + h - cut),
                    (x + r - cut, level + h),
                    (x - r + cut, level + h),
                    (x - r, level + h - cut),
                    (x - r, level + cut),
                ]
                f.relief(pts, 0.048, paint)
        for x in xs:
            for level in (base + 3.68, base + 9.18):
                f.ledge(x, level, 1.39, 0.54, 0.042, paint)
        for level in (base + 3.35, base + 8.54, top - 0.59):
            cornice(f, level, a, b, 0.23)
        for x in (a + 0.28, b - 0.28):
            for h in np.arange(base + 0.45, base + 3.3, 0.48):
                f.ledge(x, h, 0.54, 0.39, 0.11, "granite")
        if index == 16:
            saint(f, b - 0.32, base + 5.0)
    return "chapel-stucco"


def new_provost(f, index, ground):
    a, z, b, top = f.shape.bounds
    w = b - a
    if w < 3.0 or top - z < 4:
        return "buff-brick"
    if index == 38:
        ends = (a + 3.20, b - 3.35)
        xs = np.linspace(a + 7.8, b - 8.1, 7)
        for level, h in [(6.15, 2.75), (10.7, 3.05)]:
            bays(
                f,
                [x for j, x in enumerate(xs) if j != 3 or level > 7],
                [(level, h, 1.45, "square")],
                frame="carving",
            )
            for x in ends:
                bays(f, [x - 0.86, x + 0.86], [(level, h, 1.38, "square")], frame="carving")
        portal(f, xs[3], 4.96, 2.42, 3.79)
        for x in ends:
            for j in (-1, 0, 1):
                bays(f, [x + j * 1.00], [(15.18, 1.70 if j else 2.13, 0.77, "round")], frame="carving")
            f.ledge(x, 14.8, 4.05, 0.24, 0.34)
        for level in (9.05, 14.18):
            cornice(f, level, a, b, 0.25)
        for x in np.arange(a + 0.9, b - 0.5, 0.79):
            if f.shape.covers(box(x - 0.10, 14.4, x + 0.10, 14.82)):
                f.ledge(x, 14.38, 0.25, 0.46, 0.26)
        saint(f, a + 0.5, 9.65)
    else:
        n = max(1, round(w / 3.64))
        bays(f, axis_bays(f, n), [(6.4, 2.45, 1.32, "round"), (10.7, 2.55, 1.40, "square")])
        if w > 5:
            cornice(f, 9.4, a, b)
    return "buff-brick"


def archbishop(f, index, ground):
    a, z, b, top = f.shape.bounds
    w = b - a
    if index not in (239, 256, 265, 266):
        return None
    if w < 3:
        return "chapel-stucco"
    n = 3 if index == 239 else 4
    xs = axis_bays(f, n, 1.78 if n == 4 else 2.35)
    f.bands.append((z - 0.1, 13.30, "rusticated"))
    if index == 239:
        portal(f, xs[1], ground, 2.9, 4.50, ornate=True, passage=True)
    for j, x in enumerate(xs):
        principal = index == 239 or (index == 256 and j == 0) or (index == 265 and j == n - 1)
        bays(
            f,
            [x],
            [
                (9.10, 3.25, 1.62, "square"),
                (14.15, 3.03, 1.60, "square"),
                (19.55, 4.60 if principal else 3.78, 1.9, "round" if principal else "square"),
            ],
        )
        if not (index == 239 and j == 1):
            if principal:
                ts = np.arange(28) * math.tau / 28
                ring = np.column_stack([x + 0.76 * np.cos(ts), 26.02 + 0.76 * np.sin(ts)])
                f.cuts.append(Polygon(ring))
                inner = ring * 0.89 + np.array([x, 26.02]) * 0.11
                f.strip(ring, inner, 0.13, -0.12, "carving")
                f.fill(Polygon(inner), "palace-glass", -0.18, (x - 0.76, 25.26, 1.52, 1.52))
            else:
                f.opening(x, 25.43, 1.28, 1.44, infill="palace-glass", frame=0.13)
        if principal:
            rail(f, x, 19.46, 2.49, 0.82)
        else:
            ornament(f, arch(x, 23.55, 2.17, 0.68, "square"), "rococo-shell", 0.21)
        if principal:
            for s in (x - 1.42, x + 1.42):
                pilaster(f, s, 18.08, 9.32, 0.67, "cream")
        for s in (a + 0.47, b - 0.48) if j == 0 else ():
            pilaster(f, s, 18.08, 9.32, 0.76)
    for s in (13.34, 17.75, 27.22):
        cornice(f, s, a, b, 0.43)
    if index == 239:
        c = xs[1]
        rail(f, c, 13.88, 5.15, 1.00)
        for j in (-1, 1):
            pilaster(f, c + j * 2.42, 18.15, 9.20, 0.70)
        # The central entablature rises in an arc behind the shield.
        wave = np.linspace(-4.55, 4.55, 25)
        crown = 27.65 + 2.00 * (1 + np.cos(wave * math.pi / 4.55)) * 0.5
        f.relief([*zip(c + wave, crown), *zip((c + wave)[::-1], np.full(len(wave), 27.42))], 0.37, "ivory")
        for h, depth in [(0, 0.46), (0.20, 0.57)]:
            f.relief(
                [*zip(c + wave, crown + h + 0.15), *zip((c + wave)[::-1], (crown + h)[::-1])], depth, "cream"
            )
        for x in (a + 0.48, b - 0.48):
            pilaster(f, x, 29.1, 5.05, 0.68)
        pediment(f, c, 34.02, (b - a) * 1.03, 2.46, mat="carving")
        # The archbishop's shield stands off the entablature. Only the carving
        # on its surface is photographic.
        ornament(
            f,
            [
                (c - 1.85, 27.2),
                (c - 1.53, 25.95),
                (c, 24.85),
                (c + 1.53, 25.95),
                (c + 1.85, 27.2),
                (c + 1.51, 28.7),
                (c, 29.12),
                (c - 1.51, 28.7),
            ],
            "archiepiscopal-arms",
            0.55,
        )
        bays(f, axis_bays(f, 3, 2.2), [(30.1, 3.40, 1.66, "round")], hoods=True)
        cornice(f, 33.92, a, b, 0.35)
    for x in axis_bays(f, n + 1, 0.48):
        if index == 239:
            continue
        xx, yy, zz = f.lift([[x, 27.70]], 0.14)[0]
        lathe(
            f.mesh,
            xx,
            yy,
            [(zz, 0.26), (zz + 0.24, 0.2), (zz + 0.36, 0.37), (zz + 0.72, 0.26), (zz + 1.09, 0.06)],
            "sandstone",
            8,
        )
    return "chapel-stucco"


def renaissance_gable(f, zbase):
    a, _, b, top = f.shape.bounds
    w = b - a
    cx = (a + b) / 2
    for level in np.arange(zbase, top - 0.2, 1.65):
        cornice(f, level, a, b, 0.23, "cream")
    for j in range(-3, 4):
        x = cx + j * w * 0.114
        sill = zbase + 0.62
        h = (top - sill) * (1 - abs(j) * 0.22)
        if h > 0.85:
            f.opening(x, sill, min(0.84, w * 0.065), h * 0.57, style="round", infill="shutter", frame=0.10)
    for side in (-1, 1):
        for n in range(1, 4):
            u = n / 4
            x = cx + side * w * 0.5 * u
            zz = top - (top - zbase) * u
            # Scrolls spring from each stepped shoulder of the gable.
            angles = np.linspace(-0.3, math.pi * 1.65, 19)
            r = 0.54 * (1 - np.linspace(0, 0.72, 19))
            outer = np.column_stack((x + side * r * np.cos(angles), zz + r * np.sin(angles)))
            inner = np.column_stack(
                (x + side * (r - 0.115) * np.cos(angles), zz + (r - 0.115) * np.sin(angles))
            )
            for i in range(len(outer) - 1):
                f.relief([outer[i], outer[i + 1], inner[i + 1], inner[i]], 0.2, "cream")
    xx, yy, zz = f.lift([[cx, top - 0.09]], 0.05)[0]
    lathe(f.mesh, xx, yy, [(zz, 0.22), (zz + 0.25, 0.30), (zz + 0.6, 0.21), (zz + 1.0, 0.05)], "carving", 8)


def smaller_palace(f, name, index, ground):
    a, z, b, top = f.shape.bounds
    w = b - a
    cx = (a + b) / 2
    if name == "old-provostry":
        return old_provost(f, index, ground)
    if name == "new-provostry":
        return new_provost(f, index, ground)
    if name == "archbishop":
        face = archbishop(f, index, ground)
        if face:
            return face
    material = {
        "schwarzenberg": "diamond-sgraffito",
        "martinic": "ochre-sgraffito",
        "salm": "sand-lime",
        "tuscan": "apricot",
        "sternberg": "warm-lime",
        "burgraviate": "warm-lime",
        "deanery": "sand-lime",
        "little-lobkowicz": "chapel-stucco",
        "vikarska": "warm-lime",
    }.get(name, "chapel-stucco")
    if name == "schwarzenberg" and index in (31, 32, 33, 71, 73):
        renaissance_gable(f, max(z, top - 6.25))
        return material
    if w < 3 or top - z < 4.15:
        return material
    baroque = name in ("archbishop", "sternberg", "tuscan", "salm")
    renaissance = name in ("schwarzenberg", "martinic", "burgraviate")
    pitch = 5.8 if renaissance else 3.65 if baroque else 3.35
    count = max(1, round(w / pitch))
    xs = axis_bays(f, count)
    if name == "tuscan" and index in (83, 89):
        portal(f, cx, ground - 0.05, 3.15, 4.15, ornate=True, passage=True)
        rail(f, cx, ground + 5.2, 4.9, 0.9)
    if name == "burgraviate" and index in (4, 8):
        portal(f, cx, ground, 1.48, 2.9, ornate=False)
    if name == "deanery" and index == 5:
        portal(f, xs[0], ground, 1.72, 3.52, ornate=True)
    # Paired windows under a single broad lintel in the Renaissance wings.
    for row, (below, h) in enumerate(((3.05, 1.95), (7.64, 2.8), (12.2, 2.43), (16.72, 1.9))):
        level = top - below
        if level + h < ground + 0.9:
            continue
        for j, x in enumerate(xs):
            if renaissance and w / count > 4.8:
                bays(f, [x - 0.71, x + 0.71], [(level, h, 1.09, "square")])
                f.ledge(x, level + h + 0.12, 2.91, 0.17, 0.26)
            else:
                bays(f, [x], [(level, h, min(1.48, w / count * 0.61), "square")], hoods=baroque and row == 1)
    if w > 4.1:
        for s in (top - 0.54, top - 8.1) if baroque else (top - 0.53,):
            cornice(f, s, a, b, 0.30)
    if baroque and count >= 4:
        for x in xs[1::3]:
            pilaster(f, x + w / (2 * count), max(ground, top - 12.5), min(11.6, top - ground - 0.85), 0.58)
    if name == "schwarzenberg" and w > 5:
        n = max(1, round(w / 2.6))
        span = w / n
        for j in range(n):
            l = a + j * span
            f.fill(
                f.shape.intersection(box(l, top - 1.22, l + span, top - 0.65)),
                "graffito-frieze",
                0.018,
                (l, top - 1.22, span, 0.57),
            )
    return material


def rosenberg_portico(f, index):
    # The fan-shaped entrance on St George's Square is solid in CityGML.
    # Preserve its roof and plinth and open the curved front between the columns.
    a, _, b, top = f.shape.bounds
    floor = 5.18
    cap = 12.32
    f.cuts.append(box(a - 0.12, floor, b + 0.12, cap))
    cornice(f, 12.38, a, b, 0.31, "cream")
    cornice(f, 13.04, a, b, 0.24, "cream")
    if index in (180, 182, 184, 186, 188):
        x = (a + b) / 2
        xx, yy, _ = f.lift([[x, 0]], -0.33)[0]
        lathe(
            f.mesh,
            xx,
            yy,
            [
                (floor, 0.55),
                (floor + 0.20, 0.54),
                (floor + 0.31, 0.45),
                (floor + 0.49, 0.47),
                (floor + 0.63, 0.38),
                (cap - 0.83, 0.32),
                (cap - 0.62, 0.35),
                (cap - 0.49, 0.46),
                (cap - 0.31, 0.49),
                (cap - 0.24, 0.54),
                (cap, 0.54),
            ],
            "carving",
            14,
        )
        for off in (-0.32, 0.32):
            vx, vy, vz = f.lift([[x + off, cap - 0.44]], 0.02)[0]
            lathe(f.mesh, vx, vy, [(vz - 0.14, 0.13), (vz, 0.18), (vz + 0.14, 0.12)], "carving", 8)
    return "warm-lime"


def portico_interior(m, faces):
    from masonry import plane_at

    # The straight rear line joins the extremities of the surveyed curved porch.
    first = faces[180][1][:, :2]
    last = faces[188][1][:, :2]
    p = first[first[:, 0].argmax()]
    q = last[last[:, 1].argmin()]
    width = np.linalg.norm(p - q)
    face = plane_at(m, (p + q) / 2, (q - p) / width, width, 5.17, 12.32)
    x = sum(face.shape.bounds[::2]) / 2
    portal(face, x, 5.18, 2.85, 4.65, ornate=True)
    face.finish("chapel-stucco")
    pts = np.vstack([r[:, :2] for _, r, _ in faces[180:189]])
    ring = np.asarray(Polygon(pts).convex_hull.exterior.coords)[:-1]
    from shapely.geometry.polygon import orient

    ring = np.array(orient(Polygon(ring), 1).exterior.coords)[:-1]
    m.face([[*p, 5.18] for p in ring], "granite")
    m.face([[*p, 12.32] for p in ring[::-1]], "ivory")


def obelisk(m, foot):
    from shapely.geometry.polygon import orient
    from craft import rod

    ring = np.array(orient(Polygon(foot).minimum_rotated_rectangle, 1).exterior.coords)[:4]
    for z, h, r, s, mat in [
        (7.12, 7.38, 1.19, 1.19, "granite"),
        (7.38, 7.52, 1.19, 1.05, "granite"),
        (7.52, 23.70, 1.0, 0.78, "monolith"),
    ]:
        for a, b in zip(ring, np.roll(ring, -1, axis=0)):
            m.face([[*(a * r), z], [*(b * r), z], [*(b * s), h], [*(a * s), h]], mat)
    m.face([[*(p * 0.78), 23.7] for p in ring], "granite")
    for p in ring:
        rod(m, [*(p * 0.76), 23.70], [0, 0, 26.18], 0.026, "gold", 6)
