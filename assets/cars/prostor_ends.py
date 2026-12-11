"""Horizontal radiator, turned reflectors and broad rear hatch of the family MPV."""

import math
from mathutils import Vector
from sedan_surfaces import lerp
from coachwork import side_lamps, steps


def fascia(body, m, cap, crown):
    qs = [math.sin((t - 0.5) * math.pi) for t in steps(48)]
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
                0.228,
                0.251,
                0.282,
                0.312,
                0.354,
                0.387,
                0.421,
                0.458,
                0.493,
                0.539,
                0.571,
                0.612,
                0.654,
                0.69,
                0.718,
                0.74,
            ]
            if nose
            else [
                0.228,
                0.261,
                0.294,
                0.335,
                0.384,
                0.428,
                0.475,
                0.509,
                0.532,
                0.554,
                0.584,
                0.611,
                0.649,
                0.699,
                0.749,
                0.792,
                0.847,
                0.903,
                0.946,
                0.985,
                1.027,
                1.065,
            ]
        )
        body.grid("Paint", qs, heights + [None], lambda q, z: at(q, crown(k, q) if z is None else z), (k, 0, 0))

        def lip(q, v):
            return at(q, 0.228) + Vector((-k * 0.046 * v, -0.014 * q * v, -0.038 * v))

        body.grid("Trim", qs, [0, 1], lip, (k, 0, -1))
        body.grid(
            "Trim", qs, [0, 1], lambda q, v: lip(q, 1).lerp(Vector((k * 1.63, 0.687 * q, 0.238)), v), (0, 0, -1)
        )
        for s in (-1, 1):
            body.patch(
                "Trim",
                3,
                2,
                lambda u, v: (
                    lip(s, v)
                    + Vector((-k * (0.098 if nose else 0.211) * u, s * 0.01 * u, -0.026 * u + 0.014 * v * u))
                ),
                (0, s, 0),
            )
        if nose:
            # The two bright strips level out under the lamps and fold
            # around the central shield. The plate sits on the bumper below.
            m.patch(
                "Trim",
                24,
                6,
                lambda u, v: at((2 * u - 1) * lerp(0.419, 0.494, v), lerp(0.577, 0.717, v), 0.011),
                (1, 0, 0),
            )
            for z in [0.581, 0.616, 0.664, 0.704]:
                band("RubStrip", -0.45, 0.45, z, z + 0.012, 0.018, 22)
            for z in [0.593, 0.682]:
                band("Chrome", -0.467, 0.467, z, z + 0.008, 0.026, 22)
            for j in range(-5, 6):
                band("DoorTrim", j * 0.071 - 0.005, j * 0.071 + 0.005, 0.582, 0.701, 0.018, 1, 4)
            m.patch(
                "Trim",
                29,
                6,
                lambda u, v: at((2 * u - 1) * (0.675 - 0.049 * v), 0.246 + 0.151 * v, 0.012),
                (1, 0, 0),
            )
            for z in [0.26, 0.294, 0.333, 0.369]:
                band("RubStrip", -0.629, 0.629, z, z + 0.012, 0.023, 26)
            for j in range(-7, 8):
                band("DoorTrim", j * 0.078 - 0.006, j * 0.078 + 0.006, 0.254, 0.388, 0.019, 1, 5)
            for s in (-1, 1):

                def fog(u, v, d):
                    return at(
                        s * lerp(0.582 + 0.039 * v, 0.936 - 0.017 * v, u), 0.248 + 0.158 * v + 0.018 * u, d
                    )

                m.patch("Trim", 10, 5, lambda u, v: fog(u, v, 0.014), (1, s * 0.5, 0))
                for mat, base, high, start, end, d in [
                    ("LensBed", 0.182, 0.792, 0.113, 0.871, 0.021),
                    ("ProjectorGlass", 0.224, 0.736, 0.153, 0.825, 0.026),
                    ("Optic", 0.368, 0.584, 0.229, 0.777, 0.03),
                ]:
                    m.patch(
                        mat,
                        6,
                        2,
                        lambda u, v: fog(lerp(start, end, u), lerp(base, high, v), d),
                        (1, s * 0.42, 0),
                    )
                line(
                    "Chrome",
                    [
                        (s * q, 0.241 + 0.018 * q * q)
                        for q in [0.0, 0.24, 0.43, 0.58, 0.69, 0.759, 0.846, 0.918]
                    ],
                    0.005,
                    0.023,
                )
                head = side_lamps(
                    m,
                    at,
                    s,
                    [
                        (0.396, 0.606, 0.661),
                        (0.496, 0.561, 0.719),
                        (0.672, 0.589, 0.751),
                        (0.814, 0.603, 0.776),
                        (0.94, 0.659, 0.788),
                        (0.993, 0.751, 0.783),
                    ],
                    [
                        ("LampHousing", 0, 1, 0, 1, 0.014),
                        ("LensBed", 0.03, 0.96, 0.091, 0.909, 0.019),
                        ("Trim", 0.096, 0.918, 0.185, 0.845, 0.023),
                        ("Optic", 0.07, 0.962, 0.807, 0.914, 0.026),
                        ("Lamp", 0.073, 0.821, 0.117, 0.209, 0.029),
                        ("Indicator", 0.786, 0.937, 0.378, 0.698, 0.03),
                    ],
                    True,
                )
                # Projector in an angular bright surround, long reflector
                # with five facets under the outer end of the same cover.
                for mat, lo, hi, d0, d1 in [
                    ("Chrome", 0.789, 1, 0.033, 0.026),
                    ("LensBed", 0.605, 0.789, 0.029, 0.033),
                    ("ProjectorGlass", 0.001, 0.605, 0.042, 0.032),
                ]:

                    def optic(t, v):
                        r = lerp(lo, hi, v)
                        return head(
                            0.32 + 0.093 * r * math.cos(t), 0.51 + 0.263 * r * math.sin(t), lerp(d0, d1, v)
                        )

                    m.grid(mat, [t * math.tau for t in steps(16)], [0, 1], optic, (1, s * 0.32, 0))
                m.patch(
                    "Lamp",
                    4,
                    1,
                    lambda u, v: head(0.281 + 0.076 * u, 0.47 + 0.112 * v, 0.043),
                    (1, s * 0.28, 0),
                )
                for j in range(5):
                    m.patch(
                        "LensBed" if j % 2 else "Chrome",
                        2,
                        2,
                        lambda u, v: head(
                            0.433 + 0.06 * (j + u) + 0.062 * v,
                            0.286 + 0.462 * v,
                            0.027 + 0.01 * (2 * u - 1) ** 2,
                        ),
                        (1, s * 0.49, 0),
                    )
                m.patch(
                    "Lamp",
                    5,
                    1,
                    lambda u, v: head(0.493 + 0.196 * u, 0.444 + 0.096 * v, 0.041),
                    (1, s * 0.42, 0),
                )
                m.patch(
                    "LensCover",
                    15,
                    4,
                    lambda u, v: head(u, v, 0.046 + 0.005 * math.sin(math.pi * v)),
                    (1, s * 0.48, 0),
                )
                if s > 0:
                    mount = list(head(0.562, 0.49, 0.054))
                line(
                    "DoorSeam", [(s * 0.918, 0.662), (s * 0.966, 0.646), (s * 0.994, 0.622), (s, 0.614)], 0.003
                )
            badge_z = 0.645
        else:
            for s in (-1, 1):
                for inner, profile in [
                    (True, [(0.319, 0.916, 0.948), (0.42, 0.863, 0.968), (0.619, 0.819, 0.969)]),
                    (
                        False,
                        [
                            (0.633, 0.818, 0.969),
                            (0.746, 0.797, 0.968),
                            (0.886, 0.823, 0.95),
                            (0.98, 0.891, 0.947),
                            (0.997, 0.929, 0.938),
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
                            ("RedLens", 0.011, 0.984, 0.046, 0.948, 0.018),
                            ("Tail", 0.046, 0.956, 0.668, 0.851, 0.024),
                            ("Tail", 0.107, 0.863, 0.135, 0.26, 0.024),
                            ("LampHousing", 0.103, 0.925, 0.282, 0.598, 0.021),
                            ("Optic", 0.17, 0.862, 0.363, 0.522, 0.026),
                        ],
                        False,
                    )
                    if not inner:
                        for j in range(6):
                            m.patch(
                                "RedLens",
                                1,
                                1,
                                lambda u, v: lens(
                                    0.314 + 0.076 * j + 0.026 * u - 0.065 * v, 0.281 + 0.365 * v, 0.032
                                ),
                                (-1, s * 0.41, 0),
                            )
                line("DoorSeam", [(s * 0.72, 1.094), (s * 0.672, 1.032), (s * 0.625, 0.968)], 0.0035, 0.009)
                line(
                    "DoorSeam",
                    [
                        (s * q, z)
                        for q, z in [
                            (0.626, 0.821),
                            (0.641, 0.754),
                            (0.668, 0.68),
                            (0.678, 0.613),
                            (0.649, 0.574),
                            (0.602, 0.548),
                            (0.531, 0.534),
                            (0.423, 0.531),
                            (0.231, 0.531),
                            (0, 0.531),
                        ]
                    ],
                    0.0035,
                    0.01,
                )
                line(
                    "DoorSeam", [(s * 0.942, 0.887), (s * 0.973, 0.824), (s * 0.996, 0.753), (s, 0.717)], 0.003
                )
                m.patch(
                    "Trim",
                    11,
                    2,
                    lambda u, v: at(s * (0.55 + 0.364 * u), 0.318 + 0.048 * v + 0.025 * u * u, 0.01),
                    (-1, s * 0.41, 0),
                )
                m.patch(
                    "RedLens",
                    11,
                    1,
                    lambda u, v: at(s * (0.571 + 0.322 * u), 0.327 + 0.026 * v + 0.021 * u * u, 0.016),
                    (-1, s * 0.41, 0),
                )
                for q in [0.376, 0.825]:
                    m.patch(
                        "DarkChrome",
                        10,
                        1,
                        lambda u, v: at(
                            s * q + (0.011 + 0.003 * v) * math.cos(math.tau * u),
                            0.415 + (0.011 + 0.003 * v) * math.sin(math.tau * u),
                            0.005,
                        ),
                        (-1, 0, 0),
                    )
            band("Trim", -0.277, 0.277, 0.741, 0.762, 0.014, 15)
            band("DarkChrome", -0.246, 0.246, 0.757, 0.769, 0.019, 15)
            band("DarkChrome", -0.554, 0.554, 0.507, 0.52, 0.008, 20)
            m.patch(
                "Trim",
                29,
                3,
                lambda u, v: at((2 * u - 1) * (0.839 - 0.28 * v), 0.222 + 0.082 * v, 0.012),
                (-1, 0, 0),
            )
            band("RubStrip", -0.521, 0.521, 0.26, 0.279, 0.022, 18)
            badge_z = 0.891
        z = 0.477 if nose else 0.654
        x = max(k * at(q, z + dz).x for q in (0, 0.16, 0.321) for dz in (-0.058, 0, 0.058)) + 0.011
        m.box("Trim", (k * (x - 0.025), 0, z), (0.038, 0.534, 0.127))
        m.patch("Plate", 1, 1, lambda u, v: (k * x, (u - 0.5) * 0.514, z + 0.108 * (v - 0.5)), (k, 0, 0))
        m.patch(
            "EUBlue",
            1,
            1,
            lambda u, v: (k * (x + 0.002), -k * (0.219 + 0.036 * u), z + 0.104 * (v - 0.5)),
            (k, 0, 0),
        )
        # A bright ring around an inset shield, common to both ends.
        depth = 0.035 if nose else 0.014
        for mat, size, d in [("Chrome", 0.069, depth), ("Trim", 0.058, depth + 0.005)]:
            m.patch(
                mat,
                18,
                3,
                lambda u, v: at(
                    size * v * math.cos(math.tau * u), badge_z + size * 0.81 * v * math.sin(math.tau * u), d
                ),
                (k, 0, 0),
            )
        line(
            "Chrome",
            [(-0.032, badge_z + 0.018), (0, badge_z - 0.017), (0.032, badge_z + 0.018)],
            0.004,
            depth + 0.011,
        )
    return mount
