"""Pickup grille, stacked lamps, steel bumpers and drop tailgate."""

import math
from mathutils import Vector
from coachwork import rear_optic, side_lamps, steps
from cargo_ends import plate
from sedan_surfaces import lerp


def fascia(body, m, cap, belt, width, sill, front, back):
    qs = [math.sin((t - 0.5) * math.pi) for t in steps(44)]
    for k in (1, -1):
        nose = k > 0
        x = front if nose else back

        def at(q, z, d=0):
            return cap(k, q, z, d)

        def band(mat, left, right, z0, z1, d, cols=12, rows=1):
            m.patch(mat, cols, rows, lambda u, v: at(lerp(left, right, u), lerp(z0, z1, v), d), (k, 0, 0))

        def top(q):
            return at(q, belt(x) + (0.036 * (1 - q * q) if nose else 0))

        lo = sill(x)
        join = 0.774 if nose else 0.752
        heights = (
            [lo, 0.482, 0.499, 0.537, 0.566, 0.586, 0.626, 0.661, 0.722, 0.747, join]
            if nose
            else [lo, 0.491, 0.525, 0.59, 0.614, 0.67, 0.691, 0.712, 0.732, 0.744, join]
        )
        m.grid("RubStrip", qs, heights, lambda q, z: at(q, z), (k, 0, 0))

        def lip(q, v):
            return at(q, lo) + Vector((-k * 0.058 * v, -q * 0.017 * v, -0.049 * v))

        m.grid("Trim", qs, [0, 1], lip, (k, 0, -1))
        body.grid(
            "Trim",
            qs,
            [0, 1],
            lambda q, v: lip(q, 1).lerp(Vector((x - k * 0.354, 0.71 * q, 0.48)), v),
            (0, 0, -1),
        )
        levels = (
            [join, 0.798, 0.824, 0.868, 0.927, 1.022, 1.104, 1.144, 1.178, 1.203, 1.228]
            if nose
            else [
                join,
                0.784,
                0.833,
                0.88,
                0.898,
                0.922,
                0.948,
                0.992,
                1.038,
                1.08,
                1.127,
                1.173,
                1.195,
                1.219,
                1.258,
                1.281,
                1.31,
                1.354,
            ]
        )
        body.grid("Paint", qs, levels + [None], lambda q, z: at(q, z) if z else top(q), (k, 0, 0))
        # Cap the top edge of the tailgate and turn both bumper corners
        # along the sides until the arch mouldings take over.
        if not nose:
            m.grid(
                "Trim", qs, [0, 1], lambda q, v: top(q).lerp(Vector((-2.776, q * 0.858, 1.389)), v), (0, 0, 1)
            )
            band("Trim", -0.994, 0.994, 1.361, 1.391, 0.008, 36)
        for s in (-1, 1):

            def corner(u, v):
                z = lerp(lo, join, v)
                last = k * (1.9 + math.sqrt(0.547**2 - (z - 0.42) ** 2))
                a = lerp(x, last, u)
                h = lerp(sill(a), join - 0.023 * u, v)
                return (a, s * (width(a, h) + 0.008 * min(1, u * 7)), h)

            m.patch("RubStrip", 10, 7, corner, (0, s, 0))
            m.patch("Trim", 1, 7, lambda u, v: Vector(corner(1, v)) - Vector((0, s * 0.035 * u, 0)), (-k, 0, 0))
            body.tube("DoorSeam", [corner(t, 1) for t in steps(9)], 0.004, 5)
            for q in [0.448, 0.867]:
                m.patch(
                    "DarkChrome",
                    10,
                    1,
                    lambda u, v: at(
                        s * q + (0.012 + 0.004 * v) * math.cos(math.tau * u),
                        0.637 + (0.011 + 0.004 * v) * math.sin(math.tau * u),
                        0.005,
                    ),
                    (k, 0, 0),
                )
        if nose:

            def mouth(t, v, d):
                w = 0.615 + 0.024 * v - 0.037 * abs(2 * v - 1) ** 6
                return at(w * t, lerp(0.751 + 0.012 * t * t, 1.203 - 0.007 * t * t, v), d)

            m.patch("Trim", 28, 9, lambda u, v: mouth(2 * u - 1, v, 0.009), (1, 0, 0))
            for s in (-1, 1):
                for mat, d, r in [("DoorTrim", 0.029, 0.026), ("DarkChrome", 0.052, 0.009)]:
                    m.tube(
                        mat,
                        [mouth(s * t, 0, d) for t in steps(9)]
                        + [mouth(s, v, d) for v in steps(10)[1:]]
                        + [mouth(s * (1 - t), 1, d) for t in steps(9)[1:]],
                        r,
                        6,
                    )
            # Deep louvres between the upper and lower bright cross-bars.
            for j in range(-9, 10):
                band("DoorTrim", j * 0.059 - 0.006, j * 0.059 + 0.006, 0.774, 1.182, 0.016, 1, 6)
            for j in range(1, 9):
                bright = j in (3, 6)
                m.grid(
                    "DarkChrome" if bright else "RubStrip",
                    steps(18),
                    [-1, -0.38, 0.48, 1],
                    lambda t, v: mouth(
                        1.924 * (t - 0.5),
                        j / 9 + v * (0.049 if bright else 0.026),
                        0.046 - 0.019 * abs(v) + (0.008 if bright else 0),
                    ),
                    (1, 0, 0),
                )
                if bright:
                    m.patch(
                        "Chrome",
                        20,
                        1,
                        lambda u, v: mouth(1.91 * (u - 0.5), j / 9 + 0.019 * v, 0.058),
                        (1, 0, 0),
                    )
            for mat, dx, dz, d in [("Chrome", 0.136, 0.055, 0.063), ("Trim", 0.126, 0.047, 0.067)]:
                m.patch(
                    mat,
                    24,
                    1,
                    lambda u, v: mouth(
                        dx * math.cos(u * math.tau) * v / 0.567, 0.5 + dz * math.sin(u * math.tau) * v / 0.45, d
                    ),
                    (1, 0, 0),
                )
            m.tube(
                "Chrome",
                [
                    mouth(q, v, 0.074)
                    for q, v in [(-0.129, 0.49), (-0.052, 0.532), (0.028, 0.441), (0.13, 0.552)]
                ],
                0.006,
                5,
            )
            m.patch(
                "Trim",
                26,
                5,
                lambda u, v: at((2 * u - 1) * (0.548 + 0.053 * v), 0.507 + 0.153 * v, 0.012),
                (1, 0, 0),
            )
            for s in (-1, 1):
                head = side_lamps(
                    m,
                    at,
                    s,
                    [
                        (0.629, 0.808, 1.173),
                        (0.673, 0.773, 1.2),
                        (0.81, 0.784, 1.206),
                        (0.926, 0.812, 1.199),
                        (0.984, 0.849, 1.165),
                        (0.997, 0.895, 1.143),
                    ],
                    [
                        ("Trim", 0, 1, 0, 1, 0.014),
                        ("LensBed", 0.021, 0.975, 0.036, 0.962, 0.02),
                        ("LampHousing", 0.03, 0.96, 0.064, 0.94, 0.024),
                        ("Lamp", 0.051, 0.863, 0.821, 0.896, 0.032),
                        ("Lamp", 0.053, 0.852, 0.118, 0.185, 0.032),
                        ("Lamp", 0.693, 0.797, 0.171, 0.859, 0.032),
                        ("Indicator", 0.81, 0.961, 0.263, 0.733, 0.033),
                    ],
                    True,
                )
                for e in [0, 1]:
                    m.patch(
                        "DarkChrome",
                        15,
                        1,
                        lambda u, v: head(u, e + (1 - 2 * e) * 0.047 * v, 0.014 + 0.025 * v),
                        (1, s * 0.4, 2 * e - 1),
                    )
                    m.patch(
                        "Trim",
                        1,
                        5,
                        lambda u, v: head(e + (1 - 2 * e) * 0.04 * u, v, 0.014 + 0.025 * u),
                        (1, s * (2 * e - 1), 0),
                    )
                # Two bevelled projector pods behind a single C-shaped running light.
                for h in [0.352, 0.652]:

                    def optic(u, v, d):
                        return head(0.356 + u * (0.235 - 0.038 * abs(v) ** 4), h + v * 0.108, d)

                    for mat, sx, sy, d in [
                        ("Chrome", 1, 1, 0.031),
                        ("LensBed", 0.91, 0.83, 0.035),
                        ("ProjectorGlass", 0.77, 0.748, 0.038),
                        ("Lamp", 0.367, 0.224, 0.043),
                    ]:
                        m.patch(
                            mat,
                            5,
                            3,
                            lambda u, v: optic(
                                (2 * u - 1) * sx, (2 * v - 1) * sy, d + 0.002 * math.sin(math.pi * u)
                            ),
                            (1, s * 0.31, 0),
                        )
                m.patch(
                    "LensCover",
                    15,
                    5,
                    lambda u, v: head(u, v, 0.047 + 0.009 * math.sin(math.pi * u) * math.sin(math.pi * v)),
                    (1, s * 0.5, 0),
                )
                if s > 0:
                    mount = list(head(0.344, 0.653, 0.056))
                m.patch(
                    "Trim",
                    8,
                    3,
                    lambda u, v: at(s * (0.638 + 0.26 * u - 0.031 * v), 0.557 + 0.131 * v, 0.014),
                    (1, s * 0.38, 0),
                )
                band("Optic", s * 0.677, s * 0.832, 0.602, 0.634, 0.023, 7, 2)
                band("DarkChrome", s * 0.36, s * 0.915, 0.699, 0.721, 0.009, 14)
            plate(m, k, max(at(0, z).x for z in [0.54, 0.604, 0.666]) + 0.019, 0, 0.604)
        else:
            for s in (-1, 1):
                lens = side_lamps(
                    m,
                    at,
                    s,
                    [
                        (0.801, 0.805, 1.31),
                        (0.826, 0.777, 1.342),
                        (0.919, 0.786, 1.343),
                        (0.978, 0.814, 1.312),
                        (0.999, 0.846, 1.25),
                    ],
                    [
                        ("Trim", 0, 1, 0, 1, 0.014),
                        ("RedLens", 0.032, 0.961, 0.025, 0.973, 0.02),
                        ("Tail", 0.113, 0.848, 0.801, 0.912, 0.026),
                        ("Tail", 0.105, 0.87, 0.084, 0.173, 0.026),
                        ("Tail", 0.691, 0.844, 0.128, 0.85, 0.026),
                        ("Tail", 0.08, 0.177, 0.107, 0.86, 0.026),
                    ],
                    False,
                )
                rear_optic(
                    m,
                    lens,
                    s,
                    [(0.412, 0.327, 0.218, 0.122, "Optic"), (0.421, 0.641, 0.205, 0.117, "RedLens")],
                    12,
                )

                # Continue the lens and its seal around the corner of the bed.
                def wrap(u, v, d):
                    a = back + u * (0.128 - 0.039 * (2 * v - 1) ** 4)
                    z = lerp(0.846 + 0.063 * u, 1.25 - 0.041 * u, v)
                    end = Vector((a, s * (width(a, z) + 0.006 + d), z))
                    return lens(1, v, d).lerp(end, u)

                m.patch("Trim", 5, 6, lambda u, v: wrap(u, v, 0.013), (0, s, 0))
                m.patch(
                    "RedLens",
                    5,
                    6,
                    lambda u, v: wrap(u * 0.93, 0.031 + 0.938 * v, 0.019 + 0.009 * math.sin(math.pi * u)),
                    (0, s, 0),
                )
                m.patch("Tail", 4, 1, lambda u, v: wrap(0.061 + 0.71 * u, 0.692 + 0.114 * v, 0.032), (0, s, 0))
                m.tube(
                    "DoorSeam",
                    [
                        at(s * q, z, 0.007)
                        for q, z in [
                            (0.793, 1.386),
                            (0.791, 1.225),
                            (0.789, 1.01),
                            (0.782, 0.862),
                            (0.749, 0.798),
                            (0.683, 0.776),
                            (0.49, 0.773),
                            (0.21, 0.773),
                            (0, 0.773),
                        ]
                    ],
                    0.005,
                    5,
                )
                band("RedLens", s * 0.571, s * 0.861, 0.553, 0.581, 0.013)
                # Foot pads sit on the nearly horizontal bumper step.
                band("Trim", s * 0.418, s * 0.919, 0.733, 0.751, 0.005, 15, 3)
                for j in range(10):
                    m.patch(
                        "RubStrip",
                        1,
                        2,
                        lambda u, v: (
                            at(s * (0.446 + j * 0.044 + u * 0.021), 0.734 + 0.015 * v, 0.007)
                            + Vector((0, 0, 0.005))
                        ),
                        (0, 0, 1),
                    )
            band("Trim", -0.148, 0.148, 1.202, 1.278, 0.011, 11, 4)
            band("DarkChrome", -0.109, 0.109, 1.233, 1.261, 0.022, 10, 2)
            for mat, dx, dz, d in [("Chrome", 0.093, 0.044, 0.017), ("Trim", 0.084, 0.036, 0.022)]:
                m.patch(
                    mat,
                    16,
                    1,
                    lambda u, v: at(dx * math.cos(u * math.tau) * v, 1.08 + dz * math.sin(u * math.tau) * v, d),
                    (-1, 0, 0),
                )
            m.tube(
                "Chrome",
                [at(q, h, 0.027) for q, h in [(0.05, 1.08), (0.024, 1.094), (-0.014, 1.062), (-0.052, 1.096)]],
                0.005,
                5,
            )
            plate(m, k, max(-at(0.262, z).x for z in [0.544, 0.60, 0.663]) + 0.012, 0, 0.602)
    return mount
