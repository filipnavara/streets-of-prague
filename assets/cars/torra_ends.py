"""The crossover's split lights, front grille, guards and tailgate."""

import math
from mathutils import Vector
from sedan_surfaces import lerp
from coachwork import side_lamps, steps


def fascia(body, m, cap, crown, width):
    qs = [math.sin((t - 0.5) * math.pi) for t in steps(48)]
    for k in (1, -1):
        nose = k > 0

        def at(q, z, d=0):
            return cap(k, q, z, d)

        def band(mat, left, right, base, high, depth, cols=12, rows=1):
            m.patch(
                mat, cols, rows, lambda u, v: at(lerp(left, right, u), lerp(base, high, v), depth), (k, 0, 0)
            )

        def line(mat, path, r=0.004, d=0.007):
            m.tube(mat, [at(q, z, d) for q, z in path], r, 5)

        heights = (
            [
                0.387,
                0.421,
                0.466,
                0.491,
                0.525,
                0.553,
                0.581,
                0.611,
                0.649,
                0.692,
                0.738,
                0.788,
                0.837,
                0.86,
                0.883,
                0.922,
                0.947,
            ]
            if nose
            else [
                0.53,
                0.582,
                0.606,
                0.634,
                0.66,
                0.695,
                0.731,
                0.77,
                0.827,
                0.86,
                0.893,
                0.927,
                0.954,
                0.988,
                1.016,
                1.054,
                1.099,
                1.129,
            ]
        )
        # One continuous wrap, from the wing under the lamps to the belly pan.
        upper = 0.355 if nose else 0.493

        def join(q):
            return upper - 0.028 * q * q

        def panel(q, z):
            if z is None:
                z = crown(k, q)
            return at(q, z or join(q))

        body.grid("Paint", qs, [0] + heights + [None], panel, (k, 0, 0))

        def guard(q, v):
            z = lerp(0.244, join(q), v)
            return at(q, z) + Vector((-k * 0.042 * (1 - v) ** 3 * (1 - q**6), 0, 0))

        m.grid("Trim", qs, steps(6), guard, (k, 0, 0))
        body.grid(
            "Trim",
            qs,
            [0, 1],
            lambda q, v: guard(q, 0).lerp(Vector((k * 1.72, 0.725 * q, 0.253)), v),
            (0, 0, -1),
        )
        for s in (-1, 1):
            # The cladding returns to the arch on the flank of each wing.
            def wing(u, v):
                p = guard(s, v)
                x = p.x - k * (0.114 if nose else 0.177) * u
                z = p.z + 0.01 * u * v
                return (x, s * (width(x, z) + 0.009 * min(1, u * 4)), z)

            m.grid("Trim", steps(5), steps(6), wing, (0, s, 0))

        def skid(u, v, proud=0.011):
            q = (2 * u - 1) * (0.619 + 0.059 * v)
            p = guard(q, lerp(0.13, 0.74, v) if nose else lerp(0.05, 0.313, v))
            return p + Vector((k * proud, 0, 0))

        m.patch("DarkChrome", 26, 4, skid, (k, 0, -0.3))
        for end in (0, 1):
            m.patch("Trim", 26, 1, lambda u, t: skid(u, end, 0.011 * t), (0, 0, 2 * end - 1))
            m.patch("Trim", 1, 4, lambda t, v: skid(end, v, 0.011 * t), (0, 2 * end - 1, 0))
        m.patch(
            "Chrome",
            26,
            2,
            lambda u, v: skid(0.04 + 0.92 * u, 0.27 + 0.38 * v) + Vector((0.004 * k, 0, 0)),
            (k, 0, -0.3),
        )
        if nose:
            # Outer perimeter follows the broad angled sides of the radiator.
            # The top centre drops away under the bonnet catch.
            def mouth(t, v, d):
                half = lerp(0.478, 0.593, v) + 0.028 * math.sin(math.pi * v) - 0.049 * abs(2 * v - 1) ** 8
                z = lerp(0.645 + 0.008 * t * t, 0.842 + 0.023 * (1 - math.exp(-((t / 0.30) ** 2))), v)
                return at(half * t, z, d)

            m.patch("Trim", 26, 7, lambda u, v: mouth(2 * u - 1, v, 0.008), (1, 0, 0))
            for s in (-1, 1):
                for mat, off, r in [("GlassSeal", 0.017, 0.017), ("Chrome", 0.032, 0.009)]:
                    m.tube(
                        mat,
                        [mouth(s * t, 0, off) for t in steps(11)]
                        + [mouth(s, t, off) for t in steps(9)[1:]]
                        + [mouth(s * (1 - t), 1, off) for t in steps(11)[1:]],
                        r,
                        6,
                    )
            for i in range(-9, 10):
                # Bright cut faces on one edge of a deeper graphite vane.
                def vane(v, t):
                    u = i * 0.098 * (1.025 - 0.025 * v)
                    return mouth(u + t * 0.027, v, 0.013 + 0.015 * (1 - abs(t)))

                m.grid("RubStrip", steps(6), [-1, 0, 1], vane, (1, 0, 0))
                m.grid(
                    "DarkChrome",
                    steps(6),
                    [-0.21, 0.04],
                    lambda v, t: vane(v, t) + Vector((0.003, 0, 0)),
                    (1, 0, 0),
                )
            m.patch(
                "Trim",
                32,
                5,
                lambda u, v: at((2 * u - 1) * (0.851 - 0.187 * v), 0.353 + 0.139 * v, 0.015),
                (1, 0, 0),
            )
            for z in [0.376, 0.405, 0.439, 0.471]:
                band("RubStrip", -0.68, 0.68, z, z + 0.012, 0.023, 24)
            for s in (-1, 1):

                def scoop(u, v, d):
                    return at(
                        s * lerp(0.543 + 0.105 * v, 0.95 - 0.014 * v, u),
                        0.354 + (0.138 + 0.066 * u) * v + 0.01 * u,
                        d,
                    )

                m.patch("Trim", 12, 6, lambda u, v: scoop(u, v, 0.018), (1, s * 0.4, 0))
                for edge in (0, 1):
                    m.patch(
                        "RubStrip",
                        1,
                        6,
                        lambda u, v: scoop(edge, v, -0.003 + 0.022 * u),
                        (0, s * (edge * 2 - 1), 0),
                    )
                    m.patch(
                        "Trim", 12, 1, lambda u, v: scoop(u, edge, -0.003 + 0.022 * v), (0, 0, edge * 2 - 1)
                    )
                m.patch(
                    "RubStrip",
                    8,
                    3,
                    lambda u, v: scoop(0.347 + 0.51 * u, 0.184 + 0.562 * v, 0.026),
                    (1, s * 0.45, 0),
                )
                m.patch(
                    "DarkChrome",
                    9,
                    1,
                    lambda u, v: scoop(0.053 + 0.839 * u, 0.067 + 0.067 * v, 0.031),
                    (1, s * 0.43, 0),
                )
                head = side_lamps(
                    m,
                    at,
                    s,
                    [
                        (0.536, 0.847, 0.871),
                        (0.617, 0.757, 0.881),
                        (0.75, 0.762, 0.901),
                        (0.869, 0.777, 0.924),
                        (0.974, 0.829, 0.928),
                        (0.997, 0.884, 0.914),
                    ],
                    [
                        ("LampHousing", 0, 1, 0, 1, 0.014),
                        ("LensBed", 0.025, 0.97, 0.081, 0.876, 0.018),
                        ("Trim", 0.05, 0.948, 0.168, 0.835, 0.022),
                        ("Lamp", 0.049, 0.975, 0.748, 0.858, 0.027),
                        ("Optic", 0.121, 0.74, 0.139, 0.215, 0.026),
                        ("Indicator", 0.787, 0.943, 0.409, 0.668, 0.029),
                    ],
                    True,
                )
                for j in range(3):
                    a = 0.144 + 0.196 * j
                    for mat, u0, u1, v0, v1, d in [
                        ("DarkChrome", 0, 0.178, 0.234, 0.708, 0.026),
                        ("LensBed", 0.012, 0.166, 0.286, 0.658, 0.03),
                        ("ProjectorGlass", 0.02, 0.16, 0.349, 0.648, 0.034),
                        ("Lamp", 0.043, 0.142, 0.407, 0.509, 0.038),
                    ]:
                        m.patch(
                            mat,
                            3,
                            2,
                            lambda u, v: head(
                                a + lerp(u0, u1, u) + 0.044 * v,
                                lerp(v0, v1, v),
                                d + 0.003 * math.sin(math.pi * u),
                            ),
                            (1, s * 0.45, 0),
                        )
                m.patch(
                    "LensCover",
                    15,
                    4,
                    lambda u, v: head(u, v, 0.045 + 0.004 * math.sin(math.pi * v)),
                    (1, s * 0.48, 0),
                )
                if s > 0:
                    mount = list(head(0.428, 0.46, 0.05))
                lower = side_lamps(
                    m,
                    at,
                    s,
                    [(0.686, 0.64, 0.712), (0.778, 0.648, 0.73), (0.917, 0.678, 0.75)],
                    [
                        ("Trim", 0, 1, 0, 1, 0.014),
                        ("LensBed", 0.07, 0.938, 0.145, 0.839, 0.019),
                        ("ProjectorGlass", 0.103, 0.894, 0.228, 0.77, 0.023),
                        ("Optic", 0.175, 0.818, 0.339, 0.539, 0.027),
                    ],
                    True,
                )
                m.patch("LensCover", 7, 2, lambda u, v: lower(u, v, 0.032), (1, s * 0.6, 0))
                line(
                    "DoorSeam", [(s * 0.947, 0.834), (s * 0.981, 0.778), (s * 0.996, 0.752), (s, 0.736)], 0.003
                )
            badge_z = 0.877
        else:
            for s in (-1, 1):
                # A slim inner wedge on the boot and a deep faceted corner on
                # the wing. Each light has a separate return and reversing strip.
                for inner, profile in [
                    (True, [(0.267, 0.973, 0.988), (0.405, 0.945, 1.007), (0.647, 0.92, 1.031)]),
                    (
                        False,
                        [
                            (0.661, 0.917, 1.034),
                            (0.786, 0.854, 1.052),
                            (0.899, 0.888, 1.047),
                            (0.983, 0.952, 1.035),
                            (0.998, 1.008, 1.039),
                        ],
                    ),
                ]:
                    lens = side_lamps(
                        m,
                        at,
                        s,
                        profile,
                        [
                            ("Trim", 0, 1, 0, 1, 0.014),
                            ("RedLens", 0.016, 0.983, 0.049, 0.95, 0.018),
                            ("Tail", 0.038, 0.964, 0.656, 0.835, 0.024),
                            ("LampHousing", 0.142, 0.894, 0.254, 0.561, 0.023),
                            ("Optic", 0.19, 0.816, 0.323, 0.467, 0.027),
                        ],
                        False,
                    )
                    if not inner:
                        m.patch(
                            "Tail",
                            7,
                            1,
                            lambda u, v: lens(0.046 + 0.579 * u, 0.076 + 0.134 * v, 0.027),
                            (-1, s * 0.51, 0),
                        )
                        for j in range(4):
                            m.patch(
                                "RedLens",
                                1,
                                1,
                                lambda u, v: lens(
                                    0.347 + 0.086 * j + 0.021 * u + 0.078 * v, 0.244 + 0.328 * v, 0.032
                                ),
                                (-1, s * 0.43, 0),
                            )
                line("DoorSeam", [(s * 0.728, 1.161), (s * 0.673, 1.107), (s * 0.653, 1.029)], 0.0035, 0.009)
                line(
                    "DoorSeam",
                    [
                        (s * q, z)
                        for q, z in [
                            (0.65, 0.928),
                            (0.648, 0.863),
                            (0.636, 0.774),
                            (0.627, 0.728),
                            (0.616, 0.69),
                            (0.588, 0.664),
                            (0.523, 0.657),
                            (0.399, 0.655),
                            (0.229, 0.656),
                            (0, 0.656),
                        ]
                    ],
                    0.0035,
                    0.01,
                )
                line("DoorSeam", [(s * 0.954, 0.96), (s * 0.982, 0.898), (s * 0.998, 0.824), (s, 0.795)], 0.003)
                m.patch(
                    "Trim",
                    12,
                    2,
                    lambda u, v: at(s * (0.408 + 0.535 * u), 0.538 + 0.04 * v + 0.031 * u**3, 0.011),
                    (-1, s * 0.42, 0),
                )
                m.patch(
                    "RedLens",
                    12,
                    1,
                    lambda u, v: at(s * (0.426 + 0.488 * u), 0.546 + 0.024 * v + 0.029 * u**3, 0.017),
                    (-1, s * 0.42, 0),
                )
                for q in [0.391, 0.792]:
                    m.patch(
                        "DarkChrome",
                        10,
                        1,
                        lambda u, v: at(
                            s * q + (0.011 + 0.003 * v) * math.cos(math.tau * u),
                            0.609 + (0.01 + 0.003 * v) * math.sin(math.tau * u),
                            0.004,
                        ),
                        (-1, 0, 0),
                    )
            band("Trim", -0.277, 0.277, 0.89, 0.919, 0.017, 16, 2)
            band("DarkChrome", -0.246, 0.246, 0.914, 0.925, 0.023, 16)
            band("RubStrip", -0.493, 0.493, 0.627, 0.645, 0.009, 20)
            # Moulded lower skirt and a full-width satin rubbing strip.
            m.patch(
                "RubStrip",
                32,
                2,
                lambda u, v: at(1.86 * (u - 0.5), 0.402 + 0.036 * v + 0.014 * (2 * u - 1) ** 4, 0.015),
                (-1, 0, 0),
            )
            band("DarkChrome", -0.82, 0.82, 0.427, 0.437, 0.022, 30)
            badge_z = 1.008
        z = 0.561 if nose else 0.807
        x = max(k * at(q, z + dz).x for q in (0, 0.16, 0.318) for dz in (-0.058, 0, 0.058)) + 0.011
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
        for mat, size, d in [("Chrome", 0.047, depth), ("Trim", 0.036, depth + 0.005)]:
            m.patch(
                mat,
                4,
                1,
                lambda u, v: at(
                    size * v * math.cos(math.tau * u), badge_z + size * 0.65 * v * math.sin(math.tau * u), d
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
