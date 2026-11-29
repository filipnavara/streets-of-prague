"""St George's Baroque west front, Romanesque belfries and castle courtyard elevations."""

import math

import numpy as np
from shapely.geometry import Polygon

from craft import finial, lathe, rod, unit
from masonry import arch, plane_at


def front_of_basilica(m):
    # An independent, stepped and scrolled screen in front of the Romanesque nave.
    p = plane_at(m, (-22.8, 1.4), (0, -1), 18, 3.6, 27)
    cx = 9
    half = [
        (9, 3.55),
        (9, 14.9),
        (8.74, 15.35),
        (7.9, 15.7),
        (7.48, 16.35),
        (7.1, 17.8),
        (6.32, 18.25),
        (5.52, 18.05),
        (5.1, 17.25),
        (4.72, 17.4),
        (4.16, 18.3),
        (3.86, 20.6),
        (3.86, 22.35),
        (4.28, 22.48),
        (4.1, 23.12),
        (2.9, 23.42),
        (1.7, 24.46),
        (0, 25.12),
    ]
    outline = np.array([(cx + x, z) for x, z in half] + [(cx - x, z) for x, z in half[-2::-1]])
    p.shape = Polygon(outline)
    p.opening(cx, 3.8, 3.05, 5.55, style="round", infill="oak", frame=0.32, depth=0.68)
    p.opening(cx, 15.7, 2.15, 4.55, style="round", infill="sash", frame=0.25, depth=0.35)
    for s in (3.0, 15.0):
        p.opening(s, 7.2, 1.62, 3.55, style="round", infill="shutter", frame=0.20, depth=0.34)
        # Sandstone figures stand clear of the dark niche bottoms.
        x, y, z = p.lift([[s, 7.34]], -0.04)[0]
        lathe(
            m,
            x,
            y,
            [
                (z, 0.32),
                (z + 0.2, 0.34),
                (z + 1.3, 0.19),
                (z + 1.6, 0.31),
                (z + 1.79, 0.16),
                (z + 1.94, 0.19),
                (z + 2.12, 0.13),
                (z + 2.19, 0.04),
            ],
            "carving",
            9,
        )
    for s in (0.65, 4.63, 5.36, 12.64, 13.37, 17.35):
        p.ledge(s, 3.8, 0.84, 0.75, 0.41)
        p.ledge(s, 4.55, 0.62, 8.75, 0.27)
        p.ledge(s, 13.30, 0.97, 0.48, 0.44)
    for s in (5.75, 12.25):
        p.ledge(s, 15.3, 0.65, 6.1, 0.28)
        p.ledge(s, 21.35, 0.91, 0.48, 0.46)
    for z, width, height in [
        (13.80, 18.3, 0.24),
        (14.16, 18.55, 0.38),
        (14.72, 18.45, 0.29),
        (21.94, 8.25, 0.34),
        (22.42, 8.54, 0.31),
    ]:
        p.ledge(cx, z, width, height, 0.42)
    p.relief([(6.7, 9.0), (9, 10.55), (11.3, 9.0), (11.0, 8.78), (9, 10.0), (7, 8.78)], 0.5, "carving")
    for side in (-1, 1):
        # The pale volute follows the upward curl of the two red shoulders.
        pts = []
        for theta in np.linspace(0, math.pi * 1.75, 15):
            radius = 0.67 * (1 - 0.77 * theta / (math.pi * 1.75))
            pts.append(
                p.lift(
                    [[cx + side * (6.55 + radius * math.cos(theta)), 17.09 + radius * math.sin(theta)]], 0.13
                )[0]
            )
        for a, b in zip(pts, pts[1:]):
            rod(m, a, b, 0.115, "cream", 6)
    p.finish("vermilion")
    # Close the parapet above the nave, including the backs of the scrolls.
    p.strip(outline, outline, -0.8, 0, "carving")
    for i in range(len(outline) - 1):
        if min(outline[i, 1], outline[i + 1, 1]) > 14.8:
            rod(m, *p.lift(outline[i : i + 2], 0.11), 0.12, "cream", 6)
    finial(m, -22.6, 1.4, 25.0, 2.25, True)


def basilica_wall(m, f, index):
    a, z, b, top = f.shape.bounds
    w = b - a
    if index in (77, 78, 79, 80, 86, 87, 88, 89):
        # Paired/triple lights are cut right through the white campanili.
        for row, height, count in [(24.2, 3.15, 2), (28.25, 3.6, 3)]:
            for col in range(count):
                x = a + w * (0.13 + 0.74 * (col + 0.5) / count)
                shape = arch(x, row, w * 0.60 / count, height, "round")
                f.cuts.append(Polygon(shape))
                inner = arch(x, row + 0.08, w * 0.60 / count - 0.14, height - 0.16, "round")
                f.strip(shape, inner, 0.03, -0.36, "sandstone")
            f.ledge((a + b) / 2, row - 0.36, w + 0.14, 0.23, 0.14)
        f.ledge((a + b) / 2, 32.55, w + 0.24, 0.4, 0.22)
        return "ivory"
    if w > 2.5 and top - z > 6:
        count = max(1, round(w / 4.8))
        for col in range(count):
            x = a + w * (col + 0.5) / count
            f.opening(
                x, top - 5.1, min(w / count * 0.48, 1.48), 3.5, style="round", infill="leaded", frame=0.18
            )
    return "blocks"


def palace_wall(f, name, index, bid, ground):
    a, z, b, top = f.shape.bounds
    w = b - a
    cx = (a + b) * 0.5
    if w < 1.5 or top - z < 2.1:
        return
    if name in ("mihulka", "daliborka", "white-tower", "black-tower"):
        if w > 2.0:
            for level in (top - 4, top - 10, top - 15):
                if level < ground + 0.75:
                    continue
                f.opening(
                    cx,
                    level,
                    min(1.18, w * 0.47),
                    1.66,
                    style="round",
                    infill="shutter",
                    frame=0.19,
                    depth=0.43,
                )
        if w > 1.4:
            f.ledge(cx, top - 0.74, w, 0.30, 0.15, "sandstone")
        return
    if name == "golden-lane":
        if f.normal[1] < -0.52 and w > 2.15 and top > ground + 1.45:
            door = a + w * 0.26
            floor = max(ground - 0.11, z + 0.04)
            door_height = min(1.92, top - floor - 0.13)
            if door_height > 1.55 and f.opening(
                door, floor, 0.90, door_height, infill="oak", frame=0.07, depth=0.15
            ):
                f.ledge(door, floor - 0.025, 1.06, 0.075, 0.19, "granite")
                if bid == 69102:
                    plaque = Polygon(arch(door + 0.63, floor + 1.35, 0.31, 0.21, "square"))
                    f.fill(plaque, "house-number", 0.045, (door + 0.475, floor + 1.35, 0.31, 0.21))
            f.opening(
                a + w * 0.71, ground + 0.79, min(0.99, w * 0.3), 1.05, infill="sash", frame=0.10, depth=0.19
            )
            f.ledge(a + w * 0.71, ground + 0.73, min(1.2, w * 0.37), 0.12, 0.17)
            if w > 3.65:
                for side in (-1, 1):
                    f.ledge(a + w * 0.71 + side * 0.64, ground + 0.79, 0.26, 1.02, 0.055, "seam")
        return
    if name == "all-saints":
        count = max(1, round(w / 5.6))
        for col in range(count):
            f.opening(
                a + w * (col + 0.5) / count,
                top - 10,
                min(w / count * 0.66, 2.7),
                8.3,
                style="pointed",
                infill="leaded",
                frame=0.22,
                depth=0.43,
                lights=2,
            )
        if w > 3:
            f.ledge(cx, top - 0.62, w, 0.32, 0.24)
        return
    gate_front = name == "royal-palace" and index == 443
    if gate_front:
        matthias_gate(f, ground)
    if w < 2.3 or top - z < 3.9:
        return
    # The large cross windows of Vladislav Hall sit above the lower palace tiers.
    hall = name == "royal-palace" and index in (570, 638)
    spacing = 6.35 if hall else 3.38 if name == "convent" else 3.68
    count = max(1, round(w / spacing))
    pitch = 4.35 if hall else 3.85
    level = top - (6.65 if hall else 3.35)
    row = 0
    while level >= max(z + 0.35, ground - 0.25):
        for col in range(count):
            x = a + w * (col + 0.5) / count
            if gate_front and abs(x - 12.11) < 5.75 and level < ground + 10.5:
                continue
            broad = hall and row == 0
            width = min(w / count * 0.58, 3.15 if broad else 1.4)
            height = 4.5 if broad else (2.42 if row == 1 else 2.12)
            if f.opening(
                x, level, width, height, frame=0.19 if broad else 0.12, depth=0.43 if broad else 0.23
            ):
                f.ledge(x, level - 0.08, width + 0.3, 0.15, 0.24)
                if broad:
                    f.ledge(x, level + 0.2, 0.17, height - 0.36, 0.06)
                    f.ledge(x, level + 2.8, width - 0.20, 0.15, 0.06)
                elif row == 1 and name in ("royal-palace", "rosenberg", "lobkowicz"):
                    f.ledge(x, level + height + 0.08, width + 0.37, 0.13, 0.25)
        row += 1
        level -= pitch
    if w > 4.5 and f.shape.covers(Polygon(arch(cx, top - 0.77, w - 0.20, 0.39, "square"))):
        f.ledge(cx, top - 0.60, w + 0.13, 0.30, 0.25, "cream")


def roof_fittings(m, p):
    """Dormers on the wide outward slopes, seated on the actual roof plane."""
    a, b, c, d = p.shape.bounds
    if c - a < 12 or d - b < 4.4 or not 0.42 < p.normal[2] < 0.94:
        return
    run = unit(p.normal[:2])
    side = p.right[:2]
    z = b + 1.35
    count = max(1, int((c - a) / 8.0))
    for i in range(count):
        x = a + (i + 0.5) * (c - a) / count
        if not p.shape.covers(Polygon(arch(x, z - 0.18, 2.15, 2.65, "square"))):
            continue
        centre = p.lift([[x, z]])[0]

        def pt(u, v, h):
            return np.array([*(centre[:2] + side * u + run * v), centre[2] + h])

        lo, hi, ridge = -0.22, 1.33, 1.94
        A, B, C, D = pt(-0.76, 0, lo), pt(0.76, 0, lo), pt(0.76, 0, hi), pt(-0.76, 0, hi)
        E, F, G = pt(-0.76, -1.8, hi), pt(0.76, -1.8, hi), pt(0, 0, ridge)
        m.face([A, B, C, D], "ivory")
        m.face([D, C, G], "carving")
        m.face([A, D, E], "lead")
        m.face([B, F, C], "lead")
        H = pt(0, -2.0, ridge)
        m.face([D, G, H, E], "slate")
        m.face([G, C, F, H], "slate")
        m.face(
            [pt(u, 0.025, h) for u, h in [(-0.45, 0.14), (0.45, 0.14), (0.45, 1.11), (-0.45, 1.11)]], "sash"
        )
        if i % 3 == 1:
            q = p.lift([[x + 1.4, z + 1.8]])[0]
            lathe(
                m,
                *q[:2],
                [(q[2] - 0.8, 0.44), (q[2] + 1.7, 0.44), (q[2] + 1.76, 0.54), (q[2] + 2.02, 0.54)],
                "blocks",
                4,
                math.pi / 4,
            )


def matthias_gate(f, ground):
    # First courtyard, western front of the palace. Recess the triumphal
    # arch to the path, then build the ashlar piers, attic and broken pediment.
    c = 12.11
    width = 4.85
    gate = arch(c, ground - 0.15, width, 5.68, "round")
    f.cuts.append(Polygon(gate))
    shoulder = arch(c, ground - 0.16, width + 1.18, 6.49, "round")
    f.strip(shoulder, gate, 0.45, 0.32, "sandstone")
    f.strip(gate, gate, 0.32, -0.48, "blocks")
    for sign in (-1, 1):
        for dx in (3.35, 4.46):
            x = c + sign * dx
            f.ledge(x, ground, 1.10, 0.47, 0.70, "granite")
            for j in range(9):
                f.ledge(x, ground + 0.48 + j * 0.52, 0.77, 0.49, 0.50 if j % 2 else 0.63, "sandstone")
            f.ledge(x, ground + 5.18, 1.11, 0.45, 0.74)
        f.opening(
            c + sign * 7, ground + 0.02, 1.67, 3.18, style="round", infill="oak", frame=0.23, depth=0.38
        )
    for dz, w, h, depth in [
        (5.69, 10.4, 0.24, 0.66),
        (6.00, 10.9, 0.40, 0.85),
        (6.52, 9.8, 0.24, 0.68),
        (6.76, 6.45, 1.36, 0.42),
        (8.16, 7.0, 0.28, 0.68),
    ]:
        f.ledge(c, ground + dz, w, h, depth, "sandstone")
    f.relief(
        [
            (c - 3.7, ground + 8.40),
            (c, ground + 10.32),
            (c + 3.7, ground + 8.4),
            (c + 3.36, ground + 8.37),
            (c, ground + 9.84),
            (c - 3.36, ground + 8.37),
        ],
        0.75,
        "carving",
    )
    f.relief(
        [
            (c - 0.55, ground + 8.96),
            (c + 0.55, ground + 8.96),
            (c + 0.49, ground + 8.35),
            (c, ground + 8.02),
            (c - 0.49, ground + 8.35),
        ],
        0.81,
        "gold",
    )
    for sign in (-1, 1):
        for dx in (3.3, 4.45):
            x, y, z = f.lift([[c + sign * dx, ground + 6.79]], 0.4)[0]
            lathe(
                f.mesh,
                x,
                y,
                [(z, 0.24), (z + 0.25, 0.18), (z + 0.41, 0.32), (z + 0.68, 0.21), (z + 0.82, 0.05)],
                "carving",
                10,
            )
