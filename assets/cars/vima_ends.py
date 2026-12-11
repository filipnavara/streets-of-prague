"""Combination lamps, low grille and folded hatch for the compact five-door."""

import math
from mathutils import Vector
from coachwork import side_lamps, steps
from sedan_surfaces import lerp


def ends(body, m, cap, crown):
    qs = [math.sin((t - 0.5) * math.pi) for t in steps(44)]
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
                0.216,
                0.242,
                0.268,
                0.298,
                0.333,
                0.352,
                0.377,
                0.409,
                0.462,
                0.509,
                0.538,
                0.572,
                0.617,
                0.652,
                0.679,
                0.7,
            ]
            if nose
            else [
                0.216,
                0.251,
                0.293,
                0.326,
                0.379,
                0.437,
                0.48,
                0.515,
                0.543,
                0.573,
                0.604,
                0.626,
                0.652,
                0.691,
                0.74,
                0.79,
                0.814,
                0.838,
                0.856,
                0.882,
                0.906,
                0.941,
                0.982,
                1.008,
            ]
        )
        body.grid("Paint", qs, heights + [None], lambda q, z: at(q, crown(k, q) if z is None else z), (k, 0, 0))

        def lip(q, v):
            return at(q, 0.216) + Vector((-k * 0.046 * v, -0.014 * q * v, -0.032 * v))

        body.grid("Trim", qs, [0, 1], lip, (k, 0, -1))
        body.grid(
            "Trim",
            qs,
            [0, 1],
            lambda q, v: lip(q, 1).lerp(Vector((k * 1.415, q * 0.651, 0.258)), v),
            (0, 0, -1),
        )
        for s in (-1, 1):
            # Fold the lower valance around the corner into the wheel well.
            m.patch(
                "Trim",
                2,
                1,
                lambda u, v: (
                    lip(s, v)
                    + Vector(
                        (-k * (0.06 if nose else 0.067) * u * (1 - 0.64 * v), -0.012 * s * u, 0.012 * u * v)
                    )
                ),
                (0, s, 0),
            )
        if nose:
            # Compact grille with a narrow polished surround and a deep
            # upright centre. The blade tips meet a black plenum behind it.
            def mouth(t, v, d):
                half = lerp(0.407, 0.536, v) - 0.032 * abs(2 * v - 1) ** 7
                return at(half * t, lerp(0.527 + 0.01 * t * t, 0.674 + 0.012 * t * t, v), d)

            m.patch("Trim", 22, 6, lambda u, v: mouth(2 * u - 1, v, 0.008), (1, 0, 0))
            for s in (-1, 1):
                for mat, off, r in [("GlassSeal", 0.015, 0.013), ("Chrome", 0.025, 0.006)]:
                    m.tube(
                        mat,
                        [mouth(s * t, 0, off) for t in steps(10)]
                        + [mouth(s, t, off) for t in steps(7)[1:]]
                        + [mouth(s * (1 - t), 1, off) for t in steps(10)[1:]],
                        r,
                        6,
                    )
            for i in range(-8, 9):

                def blade(v, t):
                    u = i * 0.11 * (1.042 - 0.042 * v)
                    return mouth(u + t * 0.028, v, 0.014 + 0.012 * (1 - abs(t)))

                m.grid("RubStrip", steps(5), [-1, 0, 1], blade, (1, 0, 0))
                m.grid(
                    "DarkChrome",
                    steps(5),
                    [-0.12, 0.12],
                    lambda v, t: blade(v, t) + Vector((0.003, 0, 0)),
                    (1, 0, 0),
                )
            # Separately inset lower grille and fog lamps; keep the outer
            # end of each fog lamp inside the tapered bumper, ahead of the tyre.
            m.patch(
                "Trim",
                26,
                5,
                lambda u, v: at((2 * u - 1) * (0.592 - 0.08 * v), 0.228 + 0.134 * v, 0.012),
                (1, 0, 0),
            )
            for z in [0.246, 0.278, 0.311, 0.342]:
                band("RubStrip", -0.535, 0.535, z, z + 0.012, 0.021, 24)
            for s in (-1, 1):

                def duct(u, v, d):
                    return at(
                        s * lerp(0.544 + 0.12 * v, 0.928 - 0.019 * v, u), 0.231 + 0.136 * v + 0.013 * u, d
                    )

                m.patch("Trim", 11, 5, lambda u, v: duct(u, v, 0.012), (1, 0.5 * s, 0))
                m.patch(
                    "DarkChrome",
                    9,
                    1,
                    lambda u, v: duct(0.12 + 0.806 * u, 0.18 + 0.07 * v, 0.021),
                    (1, 0.5 * s, 0),
                )
                for mat, a, b, c, d, off in [
                    ("LensBed", 0.419, 0.878, 0.33, 0.766, 0.022),
                    ("ProjectorGlass", 0.46, 0.86, 0.371, 0.717, 0.026),
                    ("Optic", 0.503, 0.817, 0.448, 0.602, 0.031),
                ]:
                    m.patch(mat, 5, 2, lambda u, v: duct(lerp(a, b, u), lerp(c, d, v), off), (1, 0.42 * s, 0))
                line(
                    "DoorSeam", [(s * 0.913, 0.667), (s * 0.969, 0.587), (s * 0.994, 0.553), (s, 0.539)], 0.003
                )
                # The projector sits inboard of a faceted reflector under
                # one long eyebrow. Seven LED cells follow the lower edge.
                head = side_lamps(
                    m,
                    at,
                    s,
                    [
                        (0.479, 0.652, 0.685),
                        (0.532, 0.556, 0.703),
                        (0.688, 0.579, 0.728),
                        (0.814, 0.605, 0.743),
                        (0.935, 0.658, 0.757),
                        (0.989, 0.73, 0.754),
                    ],
                    [
                        ("LampHousing", 0, 1, 0, 1, 0.014),
                        ("LensBed", 0.034, 0.969, 0.105, 0.894, 0.018),
                        ("Trim", 0.085, 0.947, 0.156, 0.869, 0.023),
                        ("Optic", 0.07, 0.945, 0.806, 0.863, 0.026),
                        ("Indicator", 0.799, 0.937, 0.383, 0.714, 0.03),
                    ],
                    True,
                )
                for j in range(7):
                    m.patch(
                        "Lamp",
                        2,
                        1,
                        lambda u, v: head(0.143 + 0.083 * j + u * 0.068, 0.148 + 0.092 * v, 0.031),
                        (1, s * 0.35, 0),
                    )
                for mat, inner, outer, z0, z1 in [
                    ("DarkChrome", 0.79, 1, 0.035, 0.026),
                    ("Chrome", 0.728, 0.79, 0.036, 0.035),
                    ("ProjectorGlass", 0.003, 0.728, 0.043, 0.030),
                ]:

                    def optic(t, v):
                        r = lerp(inner, outer, v)
                        return head(
                            0.323 + 0.109 * r * math.cos(t), 0.522 + 0.269 * r * math.sin(t), lerp(z0, z1, v)
                        )

                    m.grid(mat, [t * math.tau for t in steps(16)], [0, 1], optic, (1, s * 0.31, 0))
                m.patch(
                    "Lamp", 4, 1, lambda u, v: head(0.29 + 0.069 * u, 0.49 + 0.077 * v, 0.044), (1, s * 0.28, 0)
                )
                for j in range(5):

                    def facet(u, v):
                        return head(
                            0.457 + 0.054 * j + 0.053 * u + 0.057 * v,
                            0.307 + 0.420 * v,
                            0.026 + 0.012 * (2 * u - 1) ** 2,
                        )

                    m.patch("Chrome" if j % 2 == 0 else "LensBed", 2, 2, facet, (1, s * 0.5, 0))
                m.patch(
                    "Lamp",
                    4,
                    1,
                    lambda u, v: head(0.518 + 0.151 * u, 0.442 + 0.116 * v, 0.041),
                    (1, s * 0.41, 0),
                )
                m.patch(
                    "LensCover",
                    15,
                    4,
                    lambda u, v: head(u, v, 0.045 + 0.005 * math.sin(v * math.pi)),
                    (1, s * 0.45, 0),
                )
                if s > 0:
                    mount = list(head(0.328, 0.511, 0.054))
            badge_z = 0.690
        else:
            # Tall corner lamps leave the gate clear. The angled return
            # joins the leading edge of each lens to the pressed hatch seam.
            for s in (-1, 1):
                tail = side_lamps(
                    m,
                    at,
                    s,
                    [
                        (0.603, 0.861, 0.922),
                        (0.669, 0.694, 0.93),
                        (0.795, 0.713, 0.919),
                        (0.896, 0.742, 0.907),
                        (0.955, 0.788, 0.886),
                        (0.995, 0.827, 0.863),
                    ],
                    [
                        ("Trim", 0, 1, 0, 1, 0.014),
                        ("RedLens", 0.016, 0.983, 0.043, 0.961, 0.018),
                        ("Tail", 0.038, 0.943, 0.772, 0.898, 0.024),
                        ("Tail", 0.171, 0.252, 0.161, 0.78, 0.024),
                        ("Tail", 0.209, 0.878, 0.111, 0.246, 0.024),
                        ("LampHousing", 0.264, 0.861, 0.278, 0.699, 0.023),
                        ("Optic", 0.297, 0.81, 0.345, 0.599, 0.027),
                        ("Indicator", 0.634, 0.807, 0.372, 0.58, 0.03),
                    ],
                    False,
                )
                line(
                    "DoorSeam", [(s * 0.948, 0.808), (s * 0.982, 0.724), (s * 0.997, 0.645), (s, 0.603)], 0.003
                )
                for j in range(7):
                    m.patch(
                        "LensBed",
                        1,
                        1,
                        lambda u, v: tail(0.323 + j * 0.066 + 0.013 * u + 0.032 * v, 0.324 + 0.301 * v, 0.031),
                        (-1, s * 0.43, 0),
                    )
                line(
                    "DoorSeam",
                    [
                        (s * q, z)
                        for q, z in [
                            (0.684, 1.032),
                            (0.638, 0.967),
                            (0.591, 0.917),
                            (0.591, 0.852),
                            (0.612, 0.801),
                            (0.591, 0.728),
                            (0.556, 0.668),
                            (0.519, 0.62),
                            (0.482, 0.596),
                            (0.393, 0.592),
                            (0.213, 0.592),
                            (0, 0.592),
                        ]
                    ],
                    0.0035,
                    0.009,
                )
                # Reflectors live in the painted bumper, not in the lower lip.
                line(
                    "Trim",
                    [(s * q, 0.329 + 0.011 * q) for q in [0.508, 0.626, 0.741, 0.845, 0.914]],
                    0.016,
                    0.008,
                )
                line(
                    "RedLens",
                    [(s * q, 0.329 + 0.011 * q) for q in [0.523, 0.625, 0.74, 0.842, 0.90]],
                    0.010,
                    0.018,
                )
                for q in [0.384, 0.845]:
                    m.patch(
                        "DarkChrome",
                        10,
                        1,
                        lambda u, v: at(
                            s * q + (0.01 + 0.003 * v) * math.cos(math.tau * u),
                            0.445 + (0.009 + 0.003 * v) * math.sin(math.tau * u),
                            0.004,
                        ),
                        (-1, 0, 0),
                    )
            band("Trim", -0.306, 0.306, 0.813, 0.844, 0.017, 20, 2)
            band("DarkChrome", -0.246, 0.246, 0.833, 0.845, 0.023, 16)
            band("RubStrip", -0.426, 0.426, 0.556, 0.566, 0.010, 19)
            m.grid(
                "Trim",
                qs,
                [0, 0.5, 1],
                lambda q, v: at(q, 0.216 + (0.062 - 0.045 * q**4) * v, 0.009),
                (-1, 0, -0.2),
            )
            badge_z = 0.913
        z = 0.45 if nose else 0.741
        x = max(k * at(q, z + dz).x for q in (0, 0.16, 0.339) for dz in (-0.058, 0, 0.058)) + 0.011
        m.box("Trim", (k * (x - 0.025), 0, z), (0.038, 0.534, 0.127))
        m.patch("Plate", 1, 1, lambda u, v: (k * x, (u - 0.5) * 0.514, z + 0.108 * (v - 0.5)), (k, 0, 0))
        m.patch(
            "EUBlue",
            1,
            1,
            lambda u, v: (k * (x + 0.002), -k * (0.219 + 0.036 * u), z + 0.104 * (v - 0.5)),
            (k, 0, 0),
        )
        # Same fictional lozenge as the family estate.
        depth = 0.035 if nose else 0.014
        for mat, size, d in [("Chrome", 0.046, depth), ("Trim", 0.035, depth + 0.005)]:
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
