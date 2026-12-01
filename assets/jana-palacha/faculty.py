"""Charles University Faculty of Arts. The seven west arches open into a single loggia."""

import math
import numpy as np
from shapely import union_all
from shapely.geometry import Polygon, box
from craft import rod
from masonry import arch, plane_at
from detail import full_band, sash, column, balustrade, steps

LEFT, RIGHT = -20.95, 21.78
FRONT, BACK = -29.80, -26.48
BAY = (RIGHT - LEFT) / 7
CENTRES = [LEFT + (i + 0.5) * BAY for i in range(7)]
OPEN = 3.62
DECK = 1.38


def generic(f, r):
    a, b, c, d = f.shape.bounds
    w = c - a
    if w < 1.6 or d - b < 3.1:
        return f.finish("ochre")
    f.bands.extend([(-1, 6.70, "faculty-rustic"), (6.7, 7.0, "faculty-trim")])
    n = max(1, round(w / 4.15))
    dx = w / n
    for i in range(n):
        x = a + (i + 0.5) * dx
        for row, (base, height) in enumerate(
            [
                (1.9, 3.55),
                (8.2, 3.40),
                (13.0, 3.3),
                (17.65, 3.12),
                (22.55, 2.85),
                (26.9, 1.9),
            ]
        ):
            sash(
                f,
                x,
                base,
                min(1.86, dx * 0.63),
                height,
                "campus",
                row + i,
                depth=0.34,
                trim="faculty-trim",
            )
    for z, dep in [(6.70, 0.20), (11.98, 0.12), (21.72, 0.24)]:
        if b + 0.1 < z < d - 0.35:
            full_band(f, z, 0.28, dep, "faculty-trim")
    if w > 3:
        full_band(f, d - 0.37, 0.33, 0.23, "faculty-trim")
    f.finish("ochre")


def south_or_north_end(f, r):
    # The loggia is also entered from each flank. Its interior remains connected
    # to these two lateral flights even if the adjacent courtyard gate is shut.
    a, b, c, d = f.shape.bounds
    x = (a + c) / 2
    outline = arch(x, 0.38, min(3.35, c - a - 0.32), 5.65, "round")
    f.cuts.append(Polygon(outline))
    f.strip(outline, outline, 0, -0.55, "faculty-rustic")
    generic(f, r)


def is_front(r):
    return r[:, 1].max() < -29.72 and np.ptp(r[:, 0]) > 38


def side_of_portico(r):
    return (
        r[:, 1].min() < -29.7
        and r[:, 1].max() > -25.2
        and np.ptp(r[:, 0]) < 0.45
        and np.ptp(r[:, 1]) > 4
    )


def face(m, f, r):
    if is_front(r):
        return
    if side_of_portico(r):
        south_or_north_end(f, r)
    elif (
        abs(r[:, 1].mean() + 24.8) < 0.18
        and np.ptp(r[:, 1]) < 0.10
        and np.max(np.abs(r[:, 0])) > 27
    ):
        # Set-back flanks of the columned west front: broad blind plaster panels.
        f.bands = [(-1, 6.91, "faculty-rustic")]
        for z in [6.9, 8.0, 12.9, 17.6, 22.9]:
            full_band(f, z, 0.21, 0.23, "faculty-trim")
        f.finish("ochre")
    else:
        generic(f, r)


def detail(m):
    mid = (LEFT + RIGHT) / 2
    f = plane_at(m, (mid, FRONT), (1, 0), RIGHT - LEFT, 0.39, 23.34)
    # Plane coordinates measure from the left jamb.
    a = f.shape.bounds[0]
    points = [a + (i + 0.5) * BAY for i in range(7)]
    f.bands = [(-2, 7.02, "faculty-rustic"), (7.02, 18.55, "faculty-stone")]
    for i, x in enumerate(points):
        poly = arch(x, 0.25, OPEN, 6.12, "round")
        f.cuts.append(Polygon(poly))
        f.strip(poly, poly, 0, -0.72, "faculty-rustic")
        # Broad coursed voussoirs follow the arch instead of crossing its opening.
        spring = 0.25 + 6.12 - OPEN / 2
        for j in range(11):
            a0 = j * math.pi / 11 + 0.012
            a1 = (j + 1) * math.pi / 11 - 0.012
            ring = [
                (x + r * math.cos(t), spring + r * math.sin(t))
                for r, t in [
                    (OPEN / 2, a0),
                    (OPEN / 2 + 0.38, a0),
                    (OPEN / 2 + 0.38, a1),
                    (OPEN / 2, a1),
                ]
            ]
            f.relief(ring, 0.065, "faculty-stone")
        for z, h in [(8.18, 3.48), (13.23, 3.32), (19.05, 3.32)]:
            if sash(f, x, z, 2.63, h, "campus", i, depth=0.55, trim="limestone"):
                f.ledge(x, z + h, 2.84, 0.17, 0.22, "faculty-trim")
                for du in [-0.41, 0.41]:
                    f.ledge(x + du, z + 0.16, 0.065, h - 0.30, -0.30, "mullion")
                f.ledge(x, z + h * 0.66, 2.30, 0.078, -0.28, "mullion")
        worldx = CENTRES[i]
        balustrade(
            m,
            (worldx - 1.42, FRONT - 0.17),
            (worldx + 1.42, FRONT - 0.17),
            7.26,
            0.78,
            0.34,
            "faculty-trim",
        )
        # Slender piers in pairs between bays and the two outside pairs.
    for j in range(8):
        x = LEFT + j * BAY
        for sign in (-1, 1):
            xx = x + sign * 0.57
            if LEFT + 0.14 < xx < RIGHT - 0.14:
                column(
                    m, xx, FRONT - 0.28, 7.12, 10.43, 0.34, "faculty-stone", "limestone"
                )
        u = a + j * BAY
        if j > 0 and j < 7:
            f.ledge(u, 16.98, 1.58, 1.18, 0.27, "faculty-trim")
            f.relief(
                [
                    (u - 0.42, 17.92),
                    (u + 0.42, 17.92),
                    (u + 0.31, 17.40),
                    (u, 17.23),
                    (u - 0.31, 17.40),
                ],
                0.34,
                "limestone",
            )
    for z, h, dep in [
        (6.9, 0.27, 0.39),
        (7.22, 0.16, 0.28),
        (17.77, 0.33, 0.43),
        (18.14, 0.28, 0.53),
        (22.8, 0.22, 0.33),
        (23.14, 0.27, 0.41),
    ]:
        full_band(f, z, h, dep, "faculty-trim")
    f.finish("ochre")
    # Arched openings at the depth of the portico lead to glazed wood entry doors.
    back = plane_at(m, (mid, BACK), (1, 0), RIGHT - LEFT, DECK, 7.44)
    for i, x in enumerate(points):
        back.opening(
            x,
            DECK + 0.02,
            2.43,
            3.81,
            infill="timber",
            trim="faculty-trim",
            depth=0.30,
            frame=0.13,
        )
        if i in (0, 3, 6):
            back.fill(
                Polygon(arch(x, 5.55, 3.3, 0.47, "square")),
                "university-sign",
                0.06,
                (x - 1.65, 5.55, 3.3, 0.47),
            )
    back.finish("faculty-rustic")
    m.box(LEFT, FRONT + 0.16, RIGHT, BACK + 0.1, DECK - 0.17, DECK, "steps")
    m.face(
        [
            (LEFT, FRONT, 6.46),
            (LEFT, BACK, 6.46),
            (RIGHT, BACK, 6.46),
            (RIGHT, FRONT, 6.46),
        ],
        "faculty-trim",
    )
    for x in CENTRES:
        steps(m, x, FRONT - 1.53, OPEN + 0.36, 1.60, 0.91, 7, DECK - 0.91)
    for x in [-21.0, 21.85]:
        outside = -1 if x < 0 else 1
        for i in range(7):
            a = x + outside * 1.52 * (1 - i / 7)
            b = x + outside * 1.52 * (1 - (i + 1) / 7)
            m.box(
                min(a, b),
                FRONT + 0.75,
                max(a, b),
                BACK - 0.04,
                DECK - 1,
                DECK - 0.91 + 0.91 * (i + 1) / 7,
                "steps",
            )
    # Light stone parapet between the attic and the set-back copper roof.
    for i, x in enumerate(CENTRES):
        balustrade(
            m,
            (x - BAY * 0.42, FRONT + 0.1),
            (x + BAY * 0.42, FRONT + 0.1),
            23.36,
            0.71,
            0.40,
            "faculty-trim",
        )
    for x in (-19.7, 20.2):
        m.box(
            x - 0.28, FRONT + 0.2, x + 0.28, FRONT + 1.15, 23.26, 23.98, "faculty-trim"
        )
    rod(m, (0.40, -21.6, 28), (0.40, -21.6, 34.2), 0.047, "rail", 7)
    for x0, x1 in [(0, 0.75), (0.75, 1.5)]:
        for zz, mat in [(0, "flag-red"), (0.43, "flag-white")]:
            pts = [
                (0.4 + x0, -21.59 + 0.14 * x0, 33 + zz),
                (0.4 + x1, -21.59 + 0.14 * x1, 33 + zz - 0.12 * x1),
                (0.4 + x1, -21.59 + 0.14 * x1, 33 + zz + 0.43 - 0.12 * x1),
                (0.4 + x0, -21.59 + 0.14 * x0, 33 + zz + 0.43 - 0.12 * x0),
            ]
            m.face(pts, mat)
            m.face(pts[::-1], mat)
    pts = [(0.39, -21.62, 33), (0.39, -21.62, 33.85), (1.2, -21.55, 33.40)]
    m.face(pts, "flag-blue")
    m.face(pts[::-1], "flag-blue")


def floor_plan():
    patch = box(LEFT - 1.57, FRONT - 1.8, RIGHT + 1.57, BACK + 0.65)
    walls = [box(LEFT, BACK, RIGHT, BACK + 0.65)]
    for i in range(8):
        x = LEFT + i * BAY
        walls.append(
            box(
                max(LEFT, x - (BAY - OPEN) / 2),
                FRONT,
                min(RIGHT, x + (BAY - OPEN) / 2),
                FRONT + 0.72,
            )
        )
    stone = union_all(walls)

    def rings(shape):
        return [
            [
                np.round(np.array(r.coords)[:-1], 3).tolist()
                for r in [p.exterior, *p.interiors]
            ]
            for p in getattr(shape, "geoms", [shape])
            if p.geom_type == "Polygon"
        ]

    return {"pavement": rings(patch.difference(stone)), "walls": rings(stone)}
