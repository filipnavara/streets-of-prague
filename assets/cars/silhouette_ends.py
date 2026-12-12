"""Raised projector lights, ductwork, engine-cover lip and rear body of the coupé."""

import math
from mathutils import Vector
from sedan_surfaces import lerp
from coachwork import steps
from cargo_ends import plate


def fascia(body, m, cap, crown, deck, front, back):
    qs = [math.sin((t - 0.5) * math.pi) for t in steps(48)]
    for k in (1, -1):
        nose = k > 0
        end = front if nose else back

        def at(q, z, d=0):
            return cap(k, q, z, d)

        def band(mat, left, right, base, high, depth, cols=12, rows=1):
            m.patch(
                mat, cols, rows, lambda u, v: at(lerp(left, right, u), lerp(base, high, v), depth), (k, 0, 0)
            )

        levels = (
            [
                0.181,
                0.202,
                0.221,
                0.245,
                0.288,
                0.331,
                0.358,
                0.389,
                0.419,
                0.443,
                0.468,
                0.491,
                0.53684,
            ]
            if nose
            else [
                0.181,
                0.213,
                0.246,
                0.297,
                0.321,
                0.342,
                0.366,
                0.382,
                0.439,
                0.486,
                0.522,
                0.552,
                0.584,
                0.619,
                0.639,
                0.68,
                0.705,
            ]
        )

        def panel(q, z):
            return at(q, z if z else crown(k, q))

        # Match the side panel samples over the rolled shoulder. A long
        # chord on one side of the join cuts through the other panel.
        upper = [0.751, 0.79, 0.812, 0.84, 0.88, 0.918, 0.952, 0.98, 1]
        start = 0.64 if nose else 0.751
        if not nose:
            levels = levels[:-2] + [lerp(0.181, crown(k, 1), start)]
        body.grid("Paint", qs, levels, panel, (k, 0, 0))
        body.grid(
            "Paint",
            qs,
            [start] + [v for v in upper if v > start],
            lambda q, v: at(q, lerp(levels[-1], crown(k, q), (v - start) / (1 - start))),
            (k, 0, 1),
        )

        def splitter(q, v):
            return at(q, levels[0]) + Vector(
                (k * (0.026 * math.sin(math.pi * v) - 0.014 * v), 0.014 * q * math.sin(math.pi * v), -0.046 * v)
            )

        m.grid("Trim", qs, [0, 0.317, 0.577, 1], splitter, (k, 0, 0))
        body.grid(
            "Trim",
            qs,
            [0, 1],
            lambda q, v: splitter(q, 1).lerp(Vector((end - k * 0.019, 0.57 * q, 0.149)), v),
            (0, 0, -1),
        )
        if nose:
            # One grille under the plate, two side ducts with turned vanes.
            def intake(u, v, d):
                return at(u * (0.448 - 0.042 * v - 0.018 * abs(2 * v - 1) ** 6), 0.206 + 0.151 * v, d)

            m.patch("Trim", 24, 5, lambda u, v: intake(2 * u - 1, v, 0.012), (1, 0, 0))
            for z in [0.229, 0.268, 0.309, 0.341]:
                m.grid(
                    "RubStrip",
                    steps(18),
                    [-1, 0, 1],
                    lambda u, v: at(0.787 * (u - 0.5), z + 0.009 * v, 0.034 - 0.016 * abs(v)),
                    (1, 0, 0),
                )
            for s in (-1, 1):

                def vent(u, v, d):
                    return at(
                        s * lerp(0.539 + 0.047 * v, 0.922 - 0.022 * v, u),
                        0.222 + 0.186 * v + 0.01 * u - 0.023 * (2 * v - 1) ** 4 * u,
                        d,
                    )

                m.patch("Trim", 14, 6, lambda u, v: vent(u, v, 0.009), (1, s * 0.57, 0))
                for e in [0, 1]:
                    m.patch("RubStrip", 12, 1, lambda u, v: vent(u, e, 0.006 + 0.027 * v), (0, 0, 1 - 2 * e))
                    m.patch(
                        "RubStrip", 1, 6, lambda u, v: vent(e, v, 0.006 + 0.027 * u), (0, s * (1 - 2 * e), 0)
                    )
                for j in range(4):
                    m.grid(
                        "DarkChrome",
                        steps(5),
                        [-1, 0, 1],
                        lambda t, v: vent(
                            0.133 + 0.224 * j + 0.075 * t + 0.036 * v, 0.026 + 0.933 * t, 0.042 - 0.027 * abs(v)
                        ),
                        (1, s * 0.46, 0),
                    )
                m.patch(
                    "Optic",
                    12,
                    1,
                    lambda u, v: at(s * (0.559 + 0.327 * u), 0.429 + 0.016 * v + 0.009 * u, 0.01),
                    (1, s * 0.46, 0),
                )
                m.tube(
                    "DoorSeam",
                    [at(q * s, z, 0.007) for q, z in [(0.941, 0.477), (0.984, 0.474), (1, 0.469)]],
                    0.0035,
                    5,
                )
                mount = headlamp(m, at, s)
            # Small enamel badge at the front of the luggage lid.
            for mat, r, d in [("DarkChrome", 0.053, 0.006), ("Trim", 0.041, 0.009)]:
                m.patch(
                    mat,
                    6,
                    1,
                    lambda u, v: (
                        deck(1, 0.87 + r * math.cos(u * math.tau) * v, r * math.sin(u * math.tau) * v)
                        + Vector((0, 0, d))
                    ),
                    (1, 0, 1),
                )
            plate(m, k, max(at(0, z).x for z in [0.307, 0.362, 0.414]) + 0.012, 0, 0.354)
        else:
            # The lip is pressed directly into the engine cover. The shut
            # line follows the rolled trailing edge back to the rear wings.
            m.tube("DoorSeam", [deck(-1, 0.979, 0.747 * q) + Vector((-0.003, 0, 0.002)) for q in qs], 0.0035, 5)

            # The shallow middle lens flows directly into deep outer housings.
            def lights(u, v, d):
                a = abs(u)
                z = 0.736 + 0.026 * a * a + (0.069 + 0.067 * a**4) * (v - 0.5)
                return at(0.993 * u, z, d)

            m.grid("Trim", qs, steps(5), lambda u, v: lights(u, v, 0.009), (-1, 0, 0))
            m.grid("RedLens", qs, steps(4), lambda u, v: lights(u, 0.084 + 0.823 * v, 0.014), (-1, 0, 0))
            m.grid("Tail", qs, [0.59, 0.763], lambda u, v: lights(u, v, 0.022), (-1, 0, 0))
            for s in (-1, 1):
                m.patch(
                    "Tail",
                    12,
                    2,
                    lambda u, v: lights(s * (0.606 + 0.372 * u), 0.178 + 0.167 * v + 0.069 * u, 0.022),
                    (-1, s * 0.3, 0),
                )
                for j in range(5):
                    m.patch(
                        "LensBed",
                        2,
                        1,
                        lambda u, v: lights(s * (0.657 + 0.047 * j + 0.031 * u), 0.387 + 0.111 * v, 0.025),
                        (-1, s * 0.32, 0),
                    )
                m.tube(
                    "DoorSeam",
                    [
                        at(s * q, z, 0.007)
                        for q, z in [(0.929, 0.681), (0.971, 0.645), (0.996, 0.616), (1, 0.599)]
                    ],
                    0.0035,
                    5,
                )
                band("RedLens", 0.617 * s, 0.911 * s, 0.411, 0.435, 0.009, 14)
            m.grid(
                "LensCover",
                qs,
                steps(4),
                lambda u, v: lights(u, v, 0.026 + 0.008 * math.sin(math.pi * v)),
                (-1, 0, 0.22),
            )
            band("Trim", -0.326, 0.326, 0.513, 0.529, 0.015, 18)
            m.grid(
                "Trim", qs, steps(5), lambda q, v: at(q, 0.181 + (0.163 - 0.108 * q**6) * v, 0.012), (-1, 0, 0)
            )
            for s in (-1, 1):
                # Rolled stainless outlets sunk into the lower valance.
                def oval(a, r, d):
                    return Vector(
                        (-2.173 - d, s * (0.554 + 0.096 * math.cos(a) * r), 0.255 + 0.049 * math.sin(a) * r)
                    )

                angles = [t * math.tau for t in steps(20)]
                for mat, rows in [
                    ("RubStrip", [(1.218, -0.093), (1.136, 0.008)]),
                    ("Chrome", [(1.031, -0.052), (1, 0.027), (0.949, 0.033), (0.873, 0.029)]),
                    ("Trim", [(0.873, 0.029), (0.818, -0.049), (0.001, -0.059)]),
                ]:
                    m.grid(mat, angles, rows, lambda a, p: oval(a, *p), (-1, 0, 0))
                for q in [0.189, 0.373]:
                    m.patch(
                        "DoorTrim",
                        2,
                        1,
                        lambda u, v: (
                            -2.013 - 0.183 * u - 0.023 * v,
                            s * (q + 0.025 * u),
                            0.155 + 0.038 * u + 0.081 * v,
                        ),
                        (-1, s, 0),
                    )
            plate(m, k, max(-at(0.319, z).x for z in [0.362, 0.417, 0.471]) + 0.009, 0, 0.417)
    return mount


def headlamp(m, at, s):
    # A raked, elliptical bucket seated on the curved wing. Keep the four
    # corner elements and projector within the perimeter of the clear glass.
    def lens(u, v, d):
        return at(s * (0.732 + 0.178 * u + 0.021 * v), 0.582 + 0.091 * v + 0.018 * u, d)

    def ring(a, r, d):
        return lens(r * math.cos(a), r * math.sin(a), d)

    angles = [math.tau * t for t in steps(32)]
    out = (1, s * 0.41, 0.831)
    for mat, rows in [
        ("Trim", [(1.025, -0.005), (1.014, 0.009), (0.968, 0.015)]),
        ("DarkChrome", [(0.968, 0.015), (0.915, 0.017), (0.87, 0.014)]),
        ("LampHousing", [(0.87, 0.014), (0.648, 0.012), (0.001, 0.009)]),
    ]:
        m.grid(mat, angles, rows, lambda a, p: ring(a, *p), out)
    for mat, rows in [
        ("Chrome", [(0.419, 0.013), (0.384, 0.028), (0.331, 0.028)]),
        ("ProjectorGlass", [(0.331, 0.028), (0.218, 0.033), (0.001, 0.038)]),
    ]:
        m.grid(mat, angles[::2], rows, lambda a, p: ring(a, *p), out)
    for i in (-1, 1):
        for j in (-1, 1):
            for mat, w, h, d in [("LensBed", 0.194, 0.127, 0.019), ("Lamp", 0.142, 0.064, 0.026)]:
                m.patch(
                    mat,
                    4,
                    2,
                    lambda u, v: lens(
                        i * (0.471 + w * (2 * u - 1)), j * (0.426 + h * (2 * v - 1) - 0.059 * u), d
                    ),
                    out,
                )
    m.patch("Lamp", 7, 1, lambda u, v: lens(0.314 * (u - 0.5), 0.073 * (v - 0.5), 0.042), out)
    m.grid(
        "LensCover",
        angles,
        [(0.974, 0.018), (0.814, 0.034), (0.587, 0.042), (0.317, 0.046), (0.001, 0.048)],
        lambda a, p: ring(a, *p),
        out,
    )
    return list(lens(0, 0, 0.059))
