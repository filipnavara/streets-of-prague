"""Large swept lamps and a vertical tailgate for the five-door city car."""

import math
from mathutils import Vector
from sedan_surfaces import lerp, smooth
from coachwork import side_lamps, steps


def fascia(body, m, cap, crown):
    qs = [math.sin((t - 0.5) * math.pi) for t in steps(44)]
    for k in (1, -1):
        nose = k > 0

        def at(q, z, d=0):
            return cap(k, q, z, d)

        def band(mat, left, right, base, high, depth, cols=12, rows=1):
            m.patch(
                mat, cols, rows, lambda u, v: at(lerp(left, right, u), lerp(base, high, v), depth), (k, 0, 0)
            )

        def line(mat, path, r=0.0035, d=0.008):
            m.tube(mat, [at(q, z, d) for q, z in path], r, 5)

        heights = (
            [
                0.217,
                0.241,
                0.273,
                0.312,
                0.345,
                0.382,
                0.418,
                0.459,
                0.509,
                0.542,
                0.568,
                0.598,
                0.64,
                0.677,
                0.701,
            ]
            if nose
            else [
                0.217,
                0.248,
                0.291,
                0.32,
                0.351,
                0.38,
                0.433,
                0.487,
                0.518,
                0.549,
                0.589,
                0.615,
                0.652,
                0.694,
                0.742,
                0.805,
                0.859,
                0.927,
                0.981,
            ]
        )
        body.grid("Paint", qs, heights + [None], lambda q, z: at(q, crown(k, q) if z is None else z), (k, 0, 0))

        def lip(q, v):
            return at(q, 0.217) + Vector((-k * 0.046 * v, -0.014 * q * v, -0.038 * v))

        body.grid("Trim", qs, [0, 1], lip, (k, 0, -1))
        body.grid(
            "Trim",
            qs,
            [0, 1],
            lambda q, v: lip(q, 1).lerp(Vector((k * 1.286, 0.625 * q, 0.245)), v),
            (0, 0, -1),
        )
        for s in (-1, 1):
            body.patch(
                "Trim",
                2,
                2,
                lambda u, v: lip(s, v) + Vector((-k * (0.054 if nose else 0.029) * u, 0.007 * s * u, 0)),
                (0, s, 0),
            )
        if nose:
            # Compact grille with a shallow V below the bonnet latch.
            def intake(t, v, d):
                half = lerp(0.353, 0.451, v) - 0.028 * (2 * v - 1) ** 8
                z = lerp(0.558 + 0.012 * t * t, 0.655 + 0.018 * smooth(abs(t) / 0.522), v)
                return at(half * t, z, d)

            m.patch("Trim", 21, 5, lambda u, v: intake(2 * u - 1, v, 0.008), (1, 0, 0))
            for s in (-1, 1):
                for mat, off, r in [("GlassSeal", 0.014, 0.011), ("Chrome", 0.024, 0.005)]:
                    m.tube(
                        mat,
                        [intake(s * t, 0, off) for t in steps(9)]
                        + [intake(s, v, off) for v in steps(6)[1:]]
                        + [intake(s * (1 - t), 1, off) for t in steps(10)[1:]],
                        r,
                        5,
                    )
            for i in range(-7, 8):
                m.grid(
                    "DarkChrome",
                    steps(4),
                    [-1, 0, 1],
                    lambda v, t: intake(i * 0.119 + 0.024 * t, v, 0.013 + 0.008 * (1 - abs(t))),
                    (1, 0, 0),
                )
            m.patch(
                "Trim",
                21,
                5,
                lambda u, v: at((2 * u - 1) * (0.552 - 0.063 * v), 0.249 + 0.118 * v, 0.013),
                (1, 0, 0),
            )
            for z in [0.272, 0.304, 0.339]:
                band("RubStrip", -0.502, 0.502, z, z + 0.012, 0.021, 19)
            for j in range(-7, 8):
                band("DoorTrim", j * 0.067 - 0.005, j * 0.067 + 0.005, 0.257, 0.359, 0.018, 1, 3)
            for s in (-1, 1):
                # One large mirrored bowl and an outboard amber chamber.
                # A continuous bent light guide runs under the lens.
                head = side_lamps(
                    m,
                    at,
                    s,
                    [
                        (0.402, 0.607, 0.641),
                        (0.495, 0.592, 0.684),
                        (0.662, 0.599, 0.731),
                        (0.792, 0.613, 0.749),
                        (0.909, 0.653, 0.753),
                        (0.982, 0.715, 0.743),
                    ],
                    [
                        ("LampHousing", 0, 1, 0, 1, 0.014),
                        ("LensBed", 0.025, 0.977, 0.099, 0.89, 0.018),
                        ("Chrome", 0.073, 0.896, 0.194, 0.799, 0.022),
                        ("Trim", 0.154, 0.722, 0.253, 0.746, 0.026),
                        ("Lamp", 0.071, 0.85, 0.103, 0.188, 0.027),
                        ("Indicator", 0.751, 0.916, 0.349, 0.748, 0.029),
                    ],
                    True,
                )
                for mat, lo, hi, d0, d1 in [
                    ("DarkChrome", 0.83, 1, 0.027, 0.035),
                    ("Chrome", 0.693, 0.83, 0.038, 0.029),
                    ("ProjectorGlass", 0.002, 0.693, 0.043, 0.033),
                ]:

                    def optic(t, v):
                        r = lerp(lo, hi, v)
                        return head(
                            0.397 + 0.142 * r * math.cos(t), 0.515 + 0.293 * r * math.sin(t), lerp(d0, d1, v)
                        )

                    m.grid(mat, [t * math.tau for t in steps(16)], [0, 1], optic, (1, s * 0.31, 0))
                m.patch(
                    "Lamp",
                    5,
                    1,
                    lambda u, v: head(0.352 + 0.08 * u, 0.471 + 0.088 * v, 0.044),
                    (1, s * 0.34, 0),
                )
                for j in range(4):
                    m.patch(
                        "Chrome" if j % 2 == 0 else "LensBed",
                        2,
                        2,
                        lambda u, v: head(
                            0.573 + 0.041 * (j + u), 0.265 + 0.462 * v, 0.027 + 0.009 * (2 * u - 1) ** 2
                        ),
                        (1, s * 0.59, 0),
                    )
                m.patch(
                    "LensCover",
                    15,
                    4,
                    lambda u, v: head(u, v, 0.047 + 0.005 * math.sin(math.pi * v)),
                    (1, s * 0.43, 0),
                )
                if s > 0:
                    mount = list(head(0.397, 0.515, 0.053))
                line("DoorSeam", [(s * 0.884, 0.664), (s * 0.96, 0.609), (s * 0.994, 0.572), (s, 0.557)], 0.003)

                def pocket(u, v, d):
                    return at(
                        s * lerp(0.586 - 0.031 * v, 0.909 + 0.02 * v, u), 0.276 + 0.096 * v + 0.008 * u, d
                    )

                m.patch("Trim", 9, 4, lambda u, v: pocket(u, v, 0.014), (1, s * 0.52, 0))
                for mat, a, b, c, d, off in [
                    ("LensBed", 0.18, 0.859, 0.172, 0.84, 0.019),
                    ("ProjectorGlass", 0.214, 0.817, 0.22, 0.77, 0.023),
                    ("Optic", 0.298, 0.768, 0.36, 0.594, 0.029),
                ]:
                    m.patch(mat, 5, 2, lambda u, v: pocket(lerp(a, b, u), lerp(c, d, v), off), (1, s * 0.56, 0))
            badge_z = 0.681
        else:
            for s in (-1, 1):
                tail = side_lamps(
                    m,
                    at,
                    s,
                    [
                        (0.706, 0.707, 0.904),
                        (0.748, 0.68, 0.982),
                        (0.854, 0.686, 1.008),
                        (0.944, 0.719, 0.985),
                        (0.99, 0.823, 0.95),
                    ],
                    [
                        ("Trim", 0, 1, 0, 1, 0.014),
                        ("RedLens", 0.034, 0.962, 0.034, 0.966, 0.018),
                        ("Tail", 0.095, 0.886, 0.708, 0.914, 0.023),
                        ("Tail", 0.719, 0.901, 0.142, 0.768, 0.024),
                        ("Tail", 0.115, 0.843, 0.092, 0.225, 0.024),
                        ("LampHousing", 0.134, 0.656, 0.234, 0.708, 0.022),
                        ("LensBed", 0.182, 0.625, 0.267, 0.681, 0.026),
                        ("Optic", 0.219, 0.59, 0.312, 0.424, 0.03),
                        ("Indicator", 0.219, 0.59, 0.523, 0.623, 0.03),
                    ],
                    False,
                )
                for j in range(4):
                    m.patch(
                        "RedLens",
                        5,
                        1,
                        lambda u, v: tail(0.151 + 0.526 * u, 0.738 + j * 0.048 + 0.021 * v, 0.029),
                        (-1, s * 0.46, 0),
                    )
                # Vertical tailgate cut follows the light and turns into
                # a high loading lip above the plate in the bumper.
                line(
                    "DoorSeam",
                    [
                        (s * q, z)
                        for q, z in [
                            (0.724, 1.016),
                            (0.688, 0.956),
                            (0.684, 0.886),
                            (0.693, 0.776),
                            (0.685, 0.711),
                            (0.663, 0.677),
                            (0.608, 0.655),
                            (0.487, 0.651),
                            (0.279, 0.651),
                            (0, 0.651),
                        ]
                    ],
                    0.004,
                    0.008,
                )
                line(
                    "DoorSeam", [(s * 0.958, 0.769), (s * 0.985, 0.716), (s * 0.998, 0.679), (s, 0.639)], 0.003
                )
                line(
                    "RedLens",
                    [(s * q, 0.29 + 0.012 * q * q) for q in [0.62, 0.739, 0.826, 0.914]],
                    0.013,
                    0.011,
                )
                for q in [0.427, 0.868]:
                    m.patch(
                        "DarkChrome",
                        10,
                        1,
                        lambda u, v: at(
                            s * q + (0.014 + 0.003 * v) * math.cos(math.tau * u),
                            0.415 + (0.01 + 0.003 * v) * math.sin(math.tau * u),
                            0.005,
                        ),
                        (-1, 0, 0),
                    )
            band("Trim", -0.087, 0.087, 0.697, 0.727, 0.011, 7)
            band("DarkChrome", -0.071, 0.071, 0.721, 0.735, 0.016, 7)
            band("RubStrip", -0.58, 0.58, 0.61, 0.625, 0.007, 18)
            band("Trim", -0.279, 0.279, 0.507, 0.521, 0.012, 14)
            badge_z = 0.86
        z = 0.455 if nose else 0.416
        x = max(k * at(q, z + dz).x for q in (0, 0.174, 0.365) for dz in (-0.058, 0, 0.058)) + 0.011
        m.box("Trim", (k * (x - 0.025), 0, z), (0.038, 0.534, 0.127))
        m.patch("Plate", 1, 1, lambda u, v: (k * x, (u - 0.5) * 0.514, z + 0.108 * (v - 0.5)), (k, 0, 0))
        m.patch(
            "EUBlue",
            1,
            1,
            lambda u, v: (k * (x + 0.002), -k * (0.219 + 0.036 * u), z + 0.104 * (v - 0.5)),
            (k, 0, 0),
        )
        depth = 0.035 if nose else 0.014
        for mat, size, d in [("Chrome", 0.049, depth), ("Trim", 0.037, depth + 0.005)]:
            m.patch(
                mat,
                4,
                1,
                lambda u, v: at(
                    size * v * math.cos(math.tau * u), badge_z + size * 0.64 * v * math.sin(math.tau * u), d
                ),
                (k, 0, 0),
            )
        line(
            "Chrome",
            [(-0.02, badge_z + 0.006), (0, badge_z - 0.006), (0.02, badge_z + 0.006)],
            0.003,
            depth + 0.011,
        )
    return mount
