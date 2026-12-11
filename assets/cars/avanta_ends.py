"""Form the front and rear assemblies on the estate's wrapped bumper surfaces."""

import math
from mathutils import Vector
from sedan_surfaces import lerp


def side_lamps(m, at, s, rows, layers, front):
    """Columns run outwards along the car, with independent upper/lower cuts.
    The optics are nested in the same curved housing as its dark perimeter."""

    def sample(t, v, d):
        f = min(len(rows) - 1.00001, t * (len(rows) - 1))
        i = int(f)
        q, low, high = [lerp(a, b, f - i) for a, b in zip(rows[i], rows[i + 1])]
        return at(s * q, lerp(low, high, v), d)

    out = (1 if front else -1, s * 0.52, 0.14)
    n = (len(rows) - 1) * 3
    for mat, a, b, c, d, depth in layers:
        m.patch(
            mat,
            max(2, round(n * (b - a))),
            max(1, round((d - c) * 4)),
            lambda u, v: sample(lerp(a, b, u), lerp(c, d, v), depth),
            out,
        )
    # Seal the edges of the lens back to the wing. A thin upper lip casts
    # a shadow across the edge of the optic when the sun is overhead.
    for edge in [0, 1]:
        m.patch("Trim", n, 1, lambda u, v: sample(u, edge, 0.014 * v), (0, 0, edge * 2 - 1))
        m.patch("Trim", 1, 3, lambda u, v: sample(edge, v, 0.014 * u), (0, s * (edge * 2 - 1), 0))
    return sample


def finish_ends(body, m, cap, top, steps):
    for k in (1, -1):
        nose = k > 0

        def at(q, z, depth=0.0):
            return cap(k, q, z, depth)

        def band(mat, left, right, base, high, depth, cols=12, rows=1):
            m.patch(
                mat, cols, rows, lambda u, v: at(lerp(left, right, u), lerp(base, high, v), depth), (k, 0, 0)
            )

        def line(mat, path, r=0.004, d=0.007):
            m.tube(mat, [at(q, z, d) for q, z in path], r, 5)

        def abs_q(t):
            return math.sin(math.pi * t / 2)

        # Sample the pressings in actual heights, stopping just under the upper fold.
        cuts = (
            [
                0.211,
                0.222,
                0.242,
                0.266,
                0.30,
                0.335,
                0.366,
                0.397,
                0.431,
                0.461,
                0.483,
                0.504,
                0.524,
                0.552,
                0.597,
                0.64,
                0.676,
                0.691,
                0.706,
            ]
            if nose
            else [
                0.211,
                0.23,
                0.26,
                0.292,
                0.332,
                0.377,
                0.421,
                0.454,
                0.489,
                0.512,
                0.531,
                0.548,
                0.563,
                0.589,
                0.613,
                0.648,
                0.686,
                0.718,
                0.746,
                0.778,
                0.806,
                0.827,
                0.847,
                0.881,
                0.913,
                0.945,
            ]
        )
        qs = [abs_q(2 * t - 1) for t in steps(48)]
        body.grid("Paint", qs, cuts + [None], lambda q, z: at(q, top(k, q) if z is None else z), (k, 0, 0))
        body.grid(
            "Trim", qs, [0, 1], lambda q, v: at(q, 0.211) + Vector((-k * 0.058 * v, 0, -0.038 * v)), (k, 0, -1)
        )
        if nose:
            # Faceted surround pinched in at the waist. The whole throat is
            # let into the hood, with bright leading edges on the upright fins.
            def intake(u, v, d):
                h = lerp(0.49 + 0.013 * u * u, 0.685 + 0.021 * abs(u), v)
                w = 0.418 + 0.106 * v + 0.026 * math.sin(math.pi * v) - 0.042 * abs(2 * v - 1) ** 8
                return at(u * w, h, d)

            m.patch("Trim", 28, 8, lambda u, v: intake(2 * u - 1, v, 0.008), (1, 0, 0))
            for e in (-1, 1):
                for mat, off, r in [("GlassSeal", 0.018, 0.015), ("Chrome", 0.030, 0.007)]:
                    m.tube(
                        mat,
                        [intake(e * t, 0, off) for t in steps(12)]
                        + [intake(e, v, off) for v in steps(10)[1:]]
                        + [intake(e * (1 - t), 1, off) for t in steps(12)[1:]],
                        r,
                        6,
                    )
            for i in range(-10, 11):
                u = i * 0.092

                def fin(v, a):
                    # Align each blade with the rake of the grille rim.
                    f = u * (1 + 0.085 * (1 - v))
                    return intake(f + a, v, 0.013 + 0.012 * (1 - abs(a) / 0.021))

                m.grid("RubStrip", steps(6), [-0.021, 0, 0.021], fin, (1, 0, 0))
                m.grid(
                    "DarkChrome",
                    steps(6),
                    [-0.005, 0.002],
                    lambda v, a: fin(v, a) + Vector((0.002, 0, 0)),
                    (1, 0, 0),
                )
            # The lower intake is a single deep mouth with an inset splitter,
            # flanked by two folded air curtains and a narrow running light.
            m.patch(
                "Trim",
                28,
                6,
                lambda u, v: at((2 * u - 1) * (0.834 - 0.081 * v), 0.228 + 0.151 * v, 0.012),
                (1, 0, 0),
            )
            for z in [0.25, 0.292, 0.335, 0.368]:
                band("RubStrip", -0.747, 0.747, z, z + 0.010, 0.023, 30)
            for j in range(-10, 11):
                band("DoorTrim", j * 0.071 - 0.005, j * 0.071 + 0.005, 0.241, 0.374, 0.019, 1, 5)
            for side in (-1, 1):

                def vent(t, v):
                    q = lerp(0.69 + 0.08 * v, 0.946 - 0.021 * v, t)
                    return at(side * q, 0.234 + 0.212 * v + 0.028 * t, 0.016)

                m.patch("LampHousing", 8, 6, vent, (1, side * 0.4, 0))
                line(
                    "DarkChrome",
                    [(side * q, 0.376 + 0.048 * (q - 0.52)) for q in [0.51, 0.58, 0.68, 0.74, 0.79, 0.84, 0.9]],
                    0.008,
                    0.029,
                )
                line(
                    "Optic",
                    [(side * q, 0.405 + 0.046 * (q - 0.68)) for q in [0.724, 0.77, 0.82, 0.865, 0.90]],
                    0.008,
                    0.028,
                )
                line(
                    "Trim",
                    [(side * 0.937, 0.46), (side * 0.946, 0.51), (side * 0.98, 0.536), (side, 0.54)],
                    0.003,
                )
            line("DarkChrome", [(q, 0.227 + 0.013 * q * q) for q in qs], 0.008, 0.016)
            for s in (-1, 1):
                head = side_lamps(
                    m,
                    at,
                    s,
                    [
                        (0.491, 0.668, 0.705),
                        (0.562, 0.601, 0.714),
                        (0.706, 0.616, 0.736),
                        (0.859, 0.642, 0.758),
                        (0.956, 0.680, 0.771),
                        (0.994, 0.727, 0.758),
                    ],
                    [
                        ("LampHousing", 0, 1, 0, 1, 0.014),
                        ("LensBed", 0.025, 0.98, 0.12, 0.84, 0.018),
                        ("ProjectorGlass", 0.052, 0.96, 0.20, 0.78, 0.021),
                        ("Trim", 0.085, 0.84, 0.25, 0.72, 0.024),
                        ("Lamp", 0.018, 0.978, 0.801, 0.916, 0.027),
                        ("Optic", 0.018, 0.096, 0.37, 0.82, 0.027),
                        ("Indicator", 0.885, 0.966, 0.28, 0.53, 0.025),
                    ],
                    True,
                )
                # Each cut reflector has a dark shelf over a bright return.
                # The crystal ribs continue towards the side marker.
                for pos in (0.252, 0.49):
                    for mat, base, high, depth, half in [
                        ("DarkChrome", 0.177, 0.712, 0.027, 0.117),
                        ("Trim", 0.225, 0.692, 0.031, 0.104),
                        ("LensBed", 0.248, 0.421, 0.034, 0.092),
                        ("Optic", 0.289, 0.342, 0.037, 0.089),
                        ("ProjectorGlass", 0.352, 0.648, 0.036, 0.070),
                        ("Lamp", 0.415, 0.558, 0.040, 0.051),
                    ]:
                        m.patch(
                            mat,
                            4,
                            2,
                            lambda u, v: head(
                                pos + (2 * u - 1) * half + 0.032 * v,
                                lerp(base, high, v),
                                depth + 0.002 * math.sin(math.pi * u),
                            ),
                            (1, s * 0.35, 0),
                        )
                for j in range(5):
                    m.patch(
                        "Optic",
                        1,
                        1,
                        lambda u, v: head(0.643 + 0.044 * j + 0.017 * u + 0.03 * v, 0.255 + 0.373 * v, 0.030),
                        (1, s * 0.5, 0),
                    )
                m.patch(
                    "LensCover",
                    15,
                    4,
                    lambda u, v: head(u, v, 0.045 + 0.006 * math.sin(math.pi * v)),
                    (1, s * 0.5, 0),
                )
                if s > 0:
                    mount = list(head(0.50, 0.476, 0.052))
            # A small inset lozenge shared with the tail, without real badging.
            badge_z = 0.696
        else:
            for s in (-1, 1):
                lamp = side_lamps(
                    m,
                    at,
                    s,
                    [
                        (0.284, 0.796, 0.824),
                        (0.442, 0.766, 0.861),
                        (0.611, 0.741, 0.874),
                        (0.713, 0.732, 0.887),
                        (0.854, 0.697, 0.893),
                        (0.965, 0.725, 0.871),
                        (0.998, 0.791, 0.837),
                    ],
                    [
                        ("Trim", 0, 1, 0, 1, 0.014),
                        ("RedLens", 0.016, 0.986, 0.052, 0.944, 0.017),
                        ("Tail", 0.024, 0.969, 0.708, 0.848, 0.023),
                        ("Tail", 0.732, 0.911, 0.24, 0.715, 0.023),
                        ("Tail", 0.46, 0.799, 0.128, 0.249, 0.023),
                        ("LampHousing", 0.19, 0.727, 0.296, 0.581, 0.020),
                        ("Optic", 0.241, 0.705, 0.367, 0.479, 0.023),
                        ("Indicator", 0.74, 0.888, 0.459, 0.575, 0.024),
                        ("DoorSeam", 0.351, 0.366, 0, 1, 0.027),
                    ],
                    False,
                )
                # Returns at the tailgate cut and the outer faces of each prism.
                for j in range(6):
                    a = 0.512 + 0.031 * j
                    m.patch(
                        "RedLens",
                        1,
                        1,
                        lambda u, v: lamp(a + 0.011 * u + 0.019 * v, 0.494 + 0.201 * v, 0.026),
                        (-1, s * 0.4, 0),
                    )
                line(
                    "DoorSeam",
                    [(s * q, z) for q, z in [(0.65, 0.975), (0.647, 0.916), (0.645, 0.883)]],
                    0.0035,
                    0.009,
                )
                line(
                    "DoorSeam",
                    [
                        (s * q, z)
                        for q, z in [
                            (0.637, 0.744),
                            (0.632, 0.693),
                            (0.623, 0.642),
                            (0.614, 0.59),
                            (0.604, 0.556),
                            (0.584, 0.538),
                            (0.54, 0.533),
                            (0.38, 0.532),
                            (0.18, 0.532),
                            (0, 0.532),
                        ]
                    ],
                    0.0035,
                    0.010,
                )
                line("DoorSeam", [(s * 0.98, 0.758), (s * 0.994, 0.708), (s * 0.998, 0.632), (s, 0.59)], 0.003)
                band("Trim", s * 0.428, s * 0.893, 0.292, 0.335, 0.014, 14, 2)
                band("RedLens", s * 0.466, s * 0.865, 0.303, 0.326, 0.021, 14)
            # Deep number-plate pocket under the handle, a loading guard
            # and a dark lower diffuser set into the painted bumper.
            band("Trim", -0.28, 0.28, 0.734, 0.755, 0.012, 16)
            band("DarkChrome", -0.26, 0.26, 0.752, 0.761, 0.018, 16)
            band("RubStrip", -0.579, 0.579, 0.506, 0.521, 0.011, 24)
            m.grid(
                "Trim",
                qs,
                [0, 0.2, 0.55, 0.88, 1],
                lambda q, v: at(q, lerp(0.211, 0.267 + 0.037 * (1 - q**4), v), 0.009),
                (-1, 0, 0),
            )
            for s in [-1, 1]:
                line(
                    "DarkChrome",
                    [(s * q, 0.238 + 0.012 * q * q) for q in [0.4, 0.46, 0.54, 0.64, 0.71, 0.79, 0.85]],
                    0.008,
                    0.014,
                )
                for q in [0.14, 0.27, 0.39]:
                    band("RubStrip", s * q, s * (q + 0.016), 0.206, 0.252, 0.017, 1, 2)
            # Flush parking sensors across the painted bumper.
            for q in (-0.802, -0.411, 0.411, 0.802):
                m.patch(
                    "DarkChrome",
                    10,
                    1,
                    lambda u, v: at(
                        q + (0.012 + 0.003 * v) * math.cos(math.tau * u),
                        0.433 + (0.010 + 0.002 * v) * math.sin(math.tau * u),
                        0.004,
                    ),
                    (-1, 0, 0),
                )
            badge_z = 0.833
        # The plate must be planar for the seven registration glyphs.
        z = 0.431 if nose else 0.658
        x = max(k * at(q, z + dz).x for q in (0, 0.145, 0.314) for dz in (-0.053, 0, 0.053)) + 0.013
        m.box("Trim", (k * (x - 0.024), 0, z), (0.036, 0.533, 0.124))
        m.patch("Plate", 1, 1, lambda u, v: (k * x, (u - 0.5) * 0.514, z + 0.108 * (v - 0.5)), (k, 0, 0))
        m.patch(
            "EUBlue",
            1,
            1,
            lambda u, v: (k * (x + 0.001), -k * (0.219 + 0.036 * u), z + 0.104 * (v - 0.5)),
            (k, 0, 0),
        )
        d = 0.047 if nose else 0.014
        for mat, size, depth in [("Chrome", 0.047, d), ("Trim", 0.036, d + 0.003)]:
            m.patch(
                mat,
                4,
                1,
                lambda u, v: at(
                    size * v * math.cos(u * math.tau), badge_z + size * 0.66 * v * math.sin(u * math.tau), depth
                ),
                (k, 0, 0),
            )
        line(
            "Chrome",
            [(-0.02, badge_z + 0.006), (0, badge_z - 0.005), (0.02, badge_z + 0.006)],
            0.003,
            d + 0.008,
        )
    return mount
