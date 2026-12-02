"""The two arms of the Heermann staircase, following the mapped paths to the hall."""

import math
from itertools import pairwise

import numpy as np
from craft import lathe, rod
from shapely import union_all
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient
from statuary import sweep

HALL_FLOOR = 5.85
CY = -5.72
LOW = 0.49
START, END = 0.30, math.pi - 0.44
STEPS = 30


def arc(theta, offset, side):
    return np.array([side * (6.55 + offset) * math.sin(theta), CY - (4.64 + offset) * math.cos(theta)])


def block(m, plan, bottom, top, stone, cap=None):
    pts = np.array(orient(Polygon(plan), 1).exterior.coords[:-1])
    for i, p in enumerate(pts):
        q = pts[(i + 1) % len(pts)]
        m.face([(*p, bottom), (*q, bottom), (*q, top), (*p, top)], stone)
    m.face([(*p, top) for p in pts], cap or stone)


def post(m, x, y, z, width, height):
    for dz, h, size in [(0, 0.13, 1.16), (0.13, height - 0.15, 0.89), (height - 0.15, height, 1.14)]:
        r = width * size / 2
        m.box(x - r, y - r, x + r, y + r, z + dz, z + h, "carved")


def baluster(m, x, y, z):
    lathe(
        m,
        x,
        y,
        [
            (z, 0.12),
            (z + 0.09, 0.15),
            (z + 0.20, 0.095),
            (z + 0.29, 0.15),
            (z + 0.37, 0.158),
            (z + 0.48, 0.085),
            (z + 0.53, 0.075),
            (z + 0.59, 0.13),
        ],
        "carved",
        7,
    )


def sculpture(m, base, size, angle, pose, bust=False, fallen=False):
    """Draped Olympians, cropped busts and leaning giants, turned toward the well."""
    tilt = 0.94 if fallen else 0.10 * math.sin(1.7 * pose)
    c, s = math.cos(angle), math.sin(angle)
    ct, st = math.cos(tilt), math.sin(tilt)

    def pt(x, y, z):
        px, h = ct * x + st * z, ct * z - st * x
        return np.array(base) + size * np.array([px * c - y * s, px * s + y * c, h])

    def shape(points, widths, depths, n=7, folded=0, material="carved"):
        sweep(
            m, [pt(*p) for p in points], np.array(widths) * size, np.array(depths) * size, material, n, folded
        )

    if bust:
        shape(
            [(0, 0, 0), (0.01, 0, 0.13), (0, -0.02, 0.37), (0.03, 0.02, 0.57), (0, 0, 0.68)],
            [0.16, 0.19, 0.39, 0.45, 0.17],
            [0.15, 0.16, 0.22, 0.21, 0.13],
            9,
            0.10,
        )
        neck = 0.66
    else:
        # Offset knee and free ankle break the straight hem of the mantle.
        for hand in (-1, 1):
            x = 0.14 * hand
            shape(
                [(x, 0.14, 0), (x, 0, 0.13), (x + 0.05, 0.10 * hand, 0.50), (0.12 * hand, 0, 0.89)],
                [0.14, 0.085, 0.12, 0.17],
                [0.21, 0.08, 0.105, 0.17],
            )
        shape(
            [
                (-0.09, -0.01, 0.14),
                (-0.07, 0, 0.29),
                (0.01, 0.01, 0.73),
                (0.035, 0, 0.91),
                (-0.045, -0.02, 1.20),
                (0.01, 0, 1.46),
                (0.04, 0.04, 1.55),
            ],
            [0.34, 0.38, 0.28, 0.23, 0.20, 0.32, 0.13],
            [0.23, 0.25, 0.19, 0.18, 0.16, 0.20, 0.12],
            11,
            0.15,
        )
        for hand in (-1, 1):
            high = hand == (1 if pose % 2 else -1)
            wrist = (
                hand * (0.44 if high else 0.30),
                0.20 if high else 0.13,
                (1.80 if pose % 3 else 1.53) if high else 0.88,
            )
            elbow = (hand * 0.42, 0.01, 1.38 if high else 1.14)
            shape(
                [
                    (hand * 0.24, 0, 1.43),
                    elbow,
                    wrist,
                    (wrist[0] + 0.02 * hand, wrist[1] + 0.05, wrist[2] + 0.08),
                ],
                [0.13, 0.105, 0.066, 0.059],
                [0.13, 0.09, 0.062, 0.060],
            )
            if high and pose % 3 == 1 and not fallen:
                rod(
                    m,
                    pt(wrist[0] - 0.12, wrist[1], 0.13),
                    pt(wrist[0] + 0.06, wrist[1], 2.20),
                    0.034 * size,
                    "stone",
                )
                for dx in (-0.11, 0, 0.11):
                    rod(
                        m,
                        pt(wrist[0] + 0.06, wrist[1], 2.12),
                        pt(wrist[0] + 0.06 + dx, wrist[1], 2.36),
                        0.022 * size,
                        "carved",
                    )
        neck = 1.52
    shape(
        [
            (0.04, 0, neck),
            (0.04, 0.01, neck + 0.09),
            (0.03, 0.06, neck + 0.17),
            (0, 0.03, neck + 0.32),
            (-0.02, 0, neck + 0.38),
        ],
        [0.105, 0.10, 0.15, 0.15, 0.065],
        [0.10, 0.10, 0.137, 0.15, 0.09],
        9,
    )
    shape(
        [(0.025, 0.17, neck + 0.25), (0.025, 0.207, neck + 0.193), (0.025, 0.166, neck + 0.177)],
        [0.035, 0.04, 0.034],
        [0.027, 0.036, 0.028],
        5,
    )
    # Waves at the nape, the loose knot of hair, and a diagonal fold on the breast.
    shape(
        [
            (-0.035, -0.03, neck + 0.38),
            (-0.05, -0.09, neck + 0.31),
            (-0.09, -0.122, neck + 0.21),
            (-0.085, -0.105, neck + 0.13),
        ],
        [0.08, 0.13, 0.115, 0.06],
        [0.06, 0.08, 0.08, 0.055],
        8,
        0.13,
        "stone",
    )
    shape(
        [(-0.25, 0.12, neck - 0.08), (-0.09, 0.205, neck - 0.19), (0.17, 0.18, neck - 0.27)],
        [0.058, 0.046, 0.062],
        [0.052, 0.038, 0.06],
        6,
    )


def rail_segment(m, a, b, offset, side, za, zb, width, lower, upper, material):
    cross = [
        (a, offset - width / 2, za),
        (a, offset + width / 2, za),
        (b, offset + width / 2, zb),
        (b, offset - width / 2, zb),
    ]
    if side < 0:
        cross.reverse()
    lo = [(*arc(t, r, side), z + lower) for t, r, z in cross]
    hi = [(*arc(t, r, side), z + upper) for t, r, z in cross]
    m.face(hi, material)
    for i, j in [(0, 1), (1, 2), (2, 3), (3, 0)]:
        m.face([lo[i], lo[j], hi[j], hi[i]], material)


def garden_stairs(mesh):
    treads, pavement, rails = [], [], []

    def slab(ring, low, z):
        block(mesh, ring, low, z, "stone", "tread")
        poly = Polygon(ring)
        pavement.append(poly)
        treads.append([round(z, 4), np.round(poly.exterior.coords[:-1], 4).tolist()])

    def rise(t):
        return LOW + (HALL_FLOOR - LOW) * np.clip((t - START) / (END - START), 0, 1)

    angles = np.r_[
        np.linspace(0, START, 4)[:-1], np.linspace(START, END, STEPS + 1), np.linspace(END, math.pi, 5)[1:]
    ]
    base_rail = 1.37
    for side in (-1, 1):
        for a, b in pairwise(angles):
            za, zb = rise(a), rise(b)
            ring = [arc(a, -1.62, side), arc(a, 1.62, side), arc(b, 1.62, side), arc(b, -1.62, side)]
            slab(ring, HALL_FLOOR - 0.31 if a >= END - 0.001 else -0.45, zb)
            # Sandstone string and pierced rails; the inner rail encloses the void
            # all the way round. The outer rail opens at the garden and the portal.
            for offset in (-base_rail, base_rail):
                if offset > 0 and (a < START - 0.001 or b > END + 0.001):
                    continue
                rail_segment(mesh, a, b, offset, side, za, zb, 0.42, 0.00, 0.16, "stone")
                rail_segment(mesh, a, b, offset, side, za, zb, 0.38, 0.72, 0.86, "stone")
                rail_segment(mesh, a, b, offset, side, za, zb, 0.48, 0.86, 0.96, "carved")
                ba = (a + b) / 2
                baluster(mesh, *arc(ba, offset, side), rise(ba) + 0.15)
                rails.append(
                    Polygon(
                        [
                            arc(a, offset - 0.17, side),
                            arc(a, offset + 0.17, side),
                            arc(b, offset + 0.17, side),
                            arc(b, offset - 0.17, side),
                        ]
                    )
                )
        for rank, t in enumerate(np.linspace(START, END, 5)):
            for offset in (-base_rail, base_rail):
                x, y = arc(t, offset, side)
                z = rise(t)
                post(mesh, x, y, z, 0.72, 1.02)
                angle = math.atan2(y - CY, x) + math.pi / 2
                if offset > 0:
                    sculpture(mesh, (x, y, z + 1.02), 0.90, angle + math.pi, rank + int(side > 0), bust=True)
                else:
                    sculpture(mesh, (x, y, z + 1.02), 1.03 if rank < 3 else 1.20, angle, rank + int(side > 0))

    # The upper landing bridges the grotto. The ground-floor arch remains visible
    # in the palace wall through the central opening between the stair arms.
    slab([(-2.87, -1.30), (2.87, -1.30), (2.70, 0.30), (-2.70, 0.30)], HALL_FLOOR - 0.31, HALL_FLOOR)
    for side in (-1, 1):
        x = side * 2.50
        post(mesh, x, -1.47, 0.18, 0.87, HALL_FLOOR - 0.18)
        sculpture(mesh, (x + side * 0.11, -1.95, 0.28), 1.66, side * 0.57, 3, fallen=True)

    # Three broad entry steps outside the foot of the oval.
    for j in range(3):
        rad = 2.40 - 0.10 * j
        y = -13.26 + 0.35 * j
        slab(
            [(-rad, y), (rad, y), (rad - 0.06, y + 0.35), (-rad + 0.06, y + 0.35)], -0.43, LOW - (2 - j) * 0.16
        )
    slab([(-2.10, -12.21), (2.10, -12.21), (2.10, -11.63), (-2.10, -11.63)], -0.42, LOW)

    # The grotto floor has radial paving inside the stairs. The garden lawn ends
    # at the outer shell. Keep this paving entirely under the lip of the well.
    angles = np.linspace(0, math.tau, 33)
    for i, (a, b) in enumerate(pairwise(angles)):
        outer = [(5.05 * math.cos(t), CY + 3.17 * math.sin(t), 0.34) for t in (a, b)]
        inner = [(2.1 * math.cos(t), CY + 1.30 * math.sin(t), 0.34) for t in (a, b)]
        mesh.face([outer[0], outer[1], inner[1], inner[0]], "rock" if i % 4 else "stone")
        mesh.face([(0, CY, 0.34), *inner], "rock")

    # Broken rock around the inner wall and two fallen giants in the central well.
    rng = np.random.default_rng(1708)
    for i in range(28):
        t = i * math.tau / 28
        x, y = 4.46 * math.sin(t), CY - 2.71 * math.cos(t)
        h = rng.uniform(0.49, 0.98) + 1.2 * (1 - math.cos(t))
        lathe(
            mesh,
            x,
            y,
            [(-0.12, 0.42), (0.18, 0.62), (0.53 * h, 0.44), (0.82 * h, 0.40), (h, 0.13)],
            "rock" if i % 4 else "stone",
            5,
            phase=t,
        )
    for side in (-1, 1):
        sculpture(mesh, (side * 1.65, -6.29 + 0.48 * side, 0.42), 1.18, side * 1.21, 4, fallen=True)

    def rings(poly):
        return [np.round(r.coords[:-1], 3).tolist() for r in (poly.exterior, *poly.interiors)]

    return {
        "landmarkTreads": treads,
        "walkingFloor": {
            "pavement": [rings(union_all(pavement).buffer(0.005).simplify(0.015))],
            "walls": [rings(p) for p in union_all(rails).geoms],
        },
    }
