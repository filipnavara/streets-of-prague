"""Entrance terrace, three flights and the fountain on Václavské náměstí.
The scrolled pool follows the outline of the water in the map. All elevations
are measured from 214.51 m, including the negative levels down on the square.
"""

import math
import numpy as np
from castings import rod
from statuary import sweep
from museum_roofs import rect
from stone import Wall


def relief(m, x, y, z, h, side):
    # The seated Čechie and reclining river figures. Taper joined elliptical
    # sections along the folds of a robe and over the shoulder and knee.
    def p(i, j, k):
        return np.array([x + i * h, y + j * h, z + k * h])

    def shape(rows, material="carving", sides=9, fold=0):
        sweep(
            m,
            [p(i, j, k) for i, j, k, _, _ in rows],
            [a * h for _, _, _, a, _ in rows],
            [b * h for _, _, _, _, b in rows],
            material,
            sides,
            fold,
        )

    lean = side * 0.16
    shape(
        [
            (0, 0.174, 0.017, 0.238, 0.222),
            (0.014, 0.215, 0.084, 0.227, 0.211),
            (-0.021, 0.18, 0.244, 0.203, 0.212),
            (0, 0.149, 0.346, 0.225, 0.231),
            (0.038 * side, 0.035, 0.444, 0.191, 0.167),
            (0.077 * side, 0.012, 0.514, 0.137, 0.134),
            (0.103 * side, 0.023, 0.642, 0.163, 0.141),
            (0.121 * side, 0.036, 0.741, 0.181, 0.113),
            (lean, 0.017, 0.814, 0.074, 0.059),
        ],
        "carving",
        14,
        0.104,
    )
    # A bent head and a sweep of hair behind the ears.
    shape(
        [
            (lean, 0.014, 0.761, 0.059, 0.059),
            (lean, 0.053, 0.823, 0.055, 0.051),
            (lean, 0.081, 0.854, 0.053, 0.067),
            (lean, 0.058, 0.911, 0.083, 0.093),
            (lean, 0.042, 0.972, 0.077, 0.079),
            (lean, 0.037, 0.994, 0.044, 0.036),
        ],
        "trim",
        10,
    )
    shape(
        [
            (lean, -0.023, 0.804, 0.084, 0.049),
            (lean, -0.018, 0.932, 0.109, 0.089),
            (lean, 0.017, 0.982, 0.089, 0.092),
            (lean, 0.041, 1.008, 0.051, 0.056),
        ],
        "stone",
        10,
        0.075,
    )
    shape(
        [
            (lean, 0.136, 0.889, 0.018, 0.014),
            (lean, 0.158, 0.909, 0.019, 0.016),
            (lean, 0.122, 0.941, 0.012, 0.009),
        ],
        "trim",
        6,
    )
    for s in (-1, 1):
        shape(
            [(lean + 0.035 * s, 0.133, 0.924, 0.009, 0.006), (lean + 0.067 * s, 0.101, 0.918, 0.012, 0.009)],
            "darkstone",
            5,
        )
        shoulder = (0.12 * side + 0.141 * s, 0.014, 0.731)
        elbow = (0.227 * s + 0.38 * lean, 0.123, 0.497)
        hand = (0.143 * s, 0.286, 0.404)
        if side == s:
            elbow = (0.303 * s, 0.105, 0.532)
            hand = (0.373 * s, 0.148, 0.351)
        if not side and s == 1:
            elbow = (0.246, 0.155, 0.557)
            hand = (0.157, 0.179, 0.745)
        shape([(*shoulder, 0.078, 0.073), (*elbow, 0.053, 0.055), (*hand, 0.028, 0.034)], "carving", 8)
        shape([(*hand, 0.046, 0.039), (hand[0], hand[1] + 0.026, hand[2] - 0.056, 0.031, 0.018)], "trim", 7)
        # Interleaved folds over the bent knees connect the skirts to the plinth.
        shift = 0.079 * side if s == side else 0
        shape(
            [
                (0.081 * s, 0.173, 0.389, 0.128, 0.09),
                (0.143 * s, 0.327, 0.326, 0.11, 0.102),
                (0.113 * s + shift, 0.331, 0.216, 0.085, 0.081),
                (0.193 * s + shift, 0.308, 0.038, 0.06, 0.098),
            ],
            "stone",
            10,
            0.125,
        )
        for t in [0.044, 0.123]:
            shape(
                [
                    (t * s, 0.143, 0.61, 0.039, 0.028),
                    ((t + 0.054) * s, 0.241, 0.413, 0.04, 0.031),
                    (t * s, 0.384, 0.298, 0.031, 0.024),
                    ((t + 0.052) * s, 0.377, 0.048, 0.024, 0.021),
                ],
                "trim",
                6,
            )
    if side:
        m.turned(
            p(0.376 * side, 0.152, 0)[:2],
            [
                (z, 0.126 * h),
                (z + h * 0.091, 0.183 * h),
                (z + h * 0.208, 0.149 * h),
                (z + h * 0.278, 0.076 * h),
                (z + h * 0.295, 0.109 * h),
            ],
            "darkstone",
            10,
        )
    else:
        m.turned(
            p(0, 0.026, 0)[:2],
            [(z + h * 0.959, 0.107 * h), (z + h, 0.078 * h), (z + h * 1.024, 0.103 * h)],
            "gold",
            9,
        )


def fountain(m):
    # Three half-round bowls above a stone coping, on the mapped pool.
    c = 1.583
    w = Wall(m, (c, 53.637), (0, 1))
    w.panel(-6.962, 6.962, -2.16, 2.095, "ashlar")
    for z, d in [(-1.054, 0.369), (0.561, 0.216), (1.593, 0.343)]:
        w.cornice(-6.967, 6.967, z, d)
    for s in (-1, 1):
        x = c + 5.982 * s
        m.box(x - 0.967, 51.989, x + 0.967, 54.028, -1.815, 2.322, "plinth")
        m.box(x - 1.024, 51.904, x + 1.024, 54.131, 2.295, 2.493, "stone")
        m.box(x - 0.712, 52.129, x + 0.712, 53.879, 2.482, 2.737, "grey")
        relief(m, x, 52.913, 2.727, 2.432, s)
        # Recessed plaques and the adjoining straight ends of the pool.
        w.block(5.96 * s - 0.628, 5.96 * s + 0.628, -0.414, 1.421, 0.522, "darkstone")
        w.panel(5.96 * s - 0.525, 5.96 * s + 0.525, -0.309, 1.295, "plinth", 0.532)
        m.box(x - 1.197, 53.524, x + 1.197, 55.691, -2.416, 1.231, "ashlar")
        m.box(x - 1.259, 53.391, x + 1.259, 55.753, 1.222, 1.38, "trim")
        m.box(x - 1.133, 53.612, x + 1.133, 55.765, -2.17, -0.608, "plinth")
        m.box(x - 1.182, 53.632, x + 1.182, 55.873, -0.613, -0.47, "grey")
    m.box(c - 1.832, 51.719, c + 1.832, 54.049, 1.237, 2.422, "plinth")
    m.box(c - 1.985, 51.581, c + 1.985, 54.206, 2.386, 2.614, "trim")
    m.box(c - 1.216, 51.676, c + 1.216, 53.721, 2.591, 3.291, "stone")
    relief(m, c, 52.435, 3.274, 3.126, 0)
    for s in (-1, 1):
        relief(m, c + s * 2.836, 52.854, 2.04, 2.145, s)

    def sector(cy, profile, mat, n=24):
        for (z, r), (h, t) in zip(profile, profile[1:]):
            for i in range(n):

                def point(j, rad, height):
                    a = math.pi * j / n
                    return (c + rad * math.cos(a), cy + rad * math.sin(a), height)

                pts = [point(i, r, z), point(i + 1, r, z), point(i + 1, t, h), point(i, t, h)]
                m.face(pts[:3] if t == 0 else pts, mat)

    sector(
        55.39,
        [(-2.343, 4.889), (-0.628, 4.889), (-0.483, 5.005), (-0.334, 5.005), (-0.326, 4.522), (-1.388, 4.522)],
        "grey",
    )
    sector(55.39, [(-0.529, 4.77), (-0.522, 0)], "pool")
    m.box(c - 5.142, 53.431, c + 5.142, 55.447, -2.282, -0.533, "pool")
    for j, (r, z) in enumerate([(3.994, -0.357), (3.146, 0.318), (2.237, 1.029)]):
        sector(
            53.929,
            [
                (z - 0.995, r - 0.482),
                (z - 0.331, r - 0.422),
                (z - 0.12, r - 0.067),
                (z - 0.079, r),
                (z, r),
                (z, r - 0.179),
                (z - 0.087, r - 0.211),
            ],
            "plinth",
            18,
        )
        sector(53.929, [(z - 0.379, r - 0.405), (z - 0.315, r - 0.381)], "darkstone", 18)
        sector(53.929, [(z - 0.049, r - 0.261), (z - 0.049, 0)], "pool", 18)
        sector(53.929, [(z - 0.085, r + 0.018), (z - 0.013, r + 0.026)], "trim", 18)
        # Thin, tapering ribbons spill over the lip and end on the water below.
        for theta in np.linspace(0.139, math.pi - 0.139, 16 - j * 3):

            def flow(t, s):
                radius = r - 0.088 + 0.348 * math.sqrt(t)
                a = theta + 0.023 * s * (1 - 0.41 * t)
                return (
                    c + radius * math.cos(a),
                    53.929 + radius * math.sin(a),
                    z + 0.009 - (0.186 if j == 0 else 0.75) * t,
                )

            for a, b in [(0, 0.106), (0.106, 0.387), (0.387, 1)]:
                m.face([flow(b, -1), flow(b, 1), flow(a, 1), flow(a, -1)], "spill")

    sector(53.911, [(0.966, 1.269), (1.317, 1.238), (1.667, 1.829), (1.853, 1.851), (1.884, 0)], "stone", 18)


def terrace(m, treads):
    # The two shipped height grids differ by more than two metres under
    # this landing. Use the same tread polygons for the visible steps and
    # the walkable surface; the street and the basin retain surveyed ground.
    centre = 0.79
    floor = []
    walls = []

    def walk(x0, y0, x1, y1, h, mat, base=-2.299):
        ring = rect((x1 + x0) * 0.5, (y1 + y0) * 0.5, x1 - x0, y1 - y0).tolist()
        m.box(x0, y0, x1, y1, base, h, mat)
        treads.append([h, ring])
        return ring

    def block(x, y, w, d):
        walls.append([rect(x, y, w, d).tolist()])

    def cheek(a, b, base=-2.461):
        x0, y0, z0 = a
        x1, y1, z1 = b
        for bottom, top, depth, mat in [
            (None, 0, 0, "ashlar"),
            (0, 0.15, 0.062, "trim"),
            (0.15, 0.256, 0.024, "stone"),
        ]:
            zl = base if bottom is None else z0 + bottom
            zr = base if bottom is None else z1 + bottom
            m.face(
                [
                    (x1, y1 + depth, zr),
                    (x0, y0 + depth, zl),
                    (x0, y0 + depth, z0 + top),
                    (x1, y1 + depth, z1 + top),
                ],
                mat,
            )
            m.face(
                [
                    (x0, y0 + depth, z0 + top),
                    (x0, y0 - 0.531, z0 + top),
                    (x1, y1 - 0.531, z1 + top),
                    (x1, y1 + depth, z1 + top),
                ],
                "grey",
            )
        for x, y, z in [a, b]:
            m.box(x - 0.206, y - 0.548, x + 0.206, y + 0.122, base, z + 0.371, "plinth")
            m.box(x - 0.249, y - 0.604, x + 0.249, y + 0.16, z + 0.354, z + 0.471, "trim")
        walls.append([[[x0, y0 - 0.52], [x1, y1 - 0.52], [x1, y1 + 0.09], [x0, y0 + 0.09]]])

    low, high = 1.941, 4.093
    walk(-15.36, 34.281, 16.948, 45.426, high, "paving")
    floor.append([rect(centre, 39.853, 32.298, 11.145).tolist()])
    block(centre, 34.186, 25.374, 0.211)
    for s in (-1, 1):
        block(centre + s * 7.343, 35.94, 1.118, 3.35)
        left, right = sorted([centre + s * 6.272, centre + s * 16.152])
        walk(left, 45.426, right, 48.254, high, "plinth")
        floor.append([rect((left + right) * 0.5, 46.84, right - left, 2.828).tolist()])
        wall = Wall(m, ((left + right) * 0.5, 48.29), (0, 1))
        wall.balustrade(-4.81, 4.81, high)
        wall.cornice(-4.909, 4.909, high - 0.445, 0.27)
        block((left + right) * 0.5, 48.298, 9.754, 0.49)
        for x in [left + 0.221, right - 0.221]:
            m.box(x - 0.244, 47.947, x + 0.244, 48.568, high, high + 1.203, "stone")
            m.box(x - 0.311, 47.89, x + 0.311, 48.616, high + 1.19, high + 1.34, "trim")
        # Angled side approaches, split into shallow courses. These meet
        # the upper promenade on either side of the entrance.
        for j in range(24):
            x0, x1 = sorted([centre + s * (16.15 + j * 0.825), centre + s * (16.15 + (j + 1) * 0.825)])
            y = 48.25 - 0.506 * j
            z = high - 0.183 * (j + 1)
            walk(x0, 34.283, x1, y, z, "grey")
        ends = [(centre + s * 16.151, 48.791, high + 0.209), (centre + s * 35.95, 36.645, high - 4.096)]
        cheek(*sorted(ends))
        floor.append(
            [
                [
                    [centre + 16.14 * s, 34.283],
                    [centre + 35.95 * s, 34.283],
                    [centre + 35.95 * s, 36.618],
                    [centre + 16.14 * s, 48.247],
                ]
            ]
        )
    # Wide central flight down to the sculpture landing.
    for j in range(16):
        walk(
            centre - 6.272,
            45.426 + 0.299 * j,
            centre + 6.272,
            45.426 + 0.299 * (j + 1),
            high - (j + 1) * (high - low) / 16,
            "grey",
        )
    landing = walk(centre - 7.144, 50.21, centre + 7.144, 53.357, low, "paving")
    floor.append([rect(centre, 47.818, 12.544, 4.784).tolist()])
    floor.append([landing])
    for s in [-1, 1]:
        left, right = sorted([centre + s * 7.144, centre + s * 16.384])
        run = 9.24 / 23
        for i in range(23):
            a, b = sorted([centre + s * (7.144 + run * i), centre + s * (7.144 + run * (i + 1))])
            walk(a, 49.819, b, 53.427, low - 0.156 * (i + 1), "grey")
        cheek(*sorted([(centre + s * 7.144, 54.086, low + 0.221), (centre + s * 16.384, 54.086, -0.702)]))

        # A continuous handrail follows the descending outer edge.
        def rail(t, delta=0):
            return (centre + s * (7.144 + 9.24 * t), 53.351, low - 3.588 * t + delta)

        rod(m, rail(0, 0.981), rail(1, 0.981), 0.043, "iron", 7)
        for t in np.linspace(0.035, 0.965, 7):
            rod(m, rail(t, -0.173), rail(t, 0.99), 0.036, "iron", 6)
        floor.append([rect((left + right) * 0.5, 51.623, right - left, 3.608).tolist()])
        m.box(left, 48.184, right, 49.86, -2.441, 1.941, "plinth")
        m.box(left - 0.064, 48.269, right + 0.064, 49.865, 1.92, 2.066, "stone")
        block((left + right) * 0.5, 49.018, right - left, 1.592)
        # Cover the original retaining wall ends with the pilasters
        # that carry the two cheeks of the lower flight.
        x = 1.583 + s * 11.914
        m.box(x - 1.026, 53.491, x + 1.026, 55.966, -2.61, 0.798, "plinth")
        m.box(x - 1.103, 53.401, x + 1.103, 56.014, 0.791, 0.97, "trim")
        block(x, 54.719, 2.139, 2.517)
        x0, x1 = sorted([1.583 + s * 7.031, 1.583 + s * 11.142])
        m.box(x0, 53.803, x1, 55.682, -2.346, 0.81, "ashlar")
        m.box(x0, 53.744, x1, 55.844, 0.806, 0.962, "grey")
        block((x0 + x1) / 2, 54.789, x1 - x0, 2.084)
    fountain(m)
    block(1.583, 53.789, 14.136, 3.56)
    # Meet the square below the plinth. The basin remains solid in the
    # collision mask, with only the dry apron added to the walkable paths.
    for s in (-1, 1):
        x0, x1 = sorted([1.583 + s * 5.02, 1.583 + s * 12.971])
        for j in range(3):
            # Low plinth runs down to the level of the square.
            floor.append(
                [walk(x0, 55.824 + j * 0.914, x1, 55.824 + (j + 1) * 0.914, -1.283 - 0.145 * j, "paving")]
            )
    block(1.583, 55.979, 9.917, 1.741)
    # Trim only high spots in the pre-existing relief. Distances follow
    # each line from its first point, heights use the museum's datum.
    grades = [
        {"edge": [[16.6, 56.484], [-14.5, 56.484]], "grade": [[0, -1.709], [31.1, -1.709]]},
        {
            "edge": [[17.45, 50.43], [-15.87, 50.43]],
            "grade": [
                [0, -1.773],
                [1, -1.773],
                [9.78, 1.496],
                [23.54, 1.496],
                [32.32, -1.773],
                [33.32, -1.773],
            ],
        },
        {"edge": [[6.912, 46.419], [-5.336, 46.419]], "grade": [[0, 1.538], [12.248, 1.538]]},
    ]
    return {"landmarkTreads": treads, "underSteps": grades, "walkingFloor": {"pavement": floor, "walls": walls}}
