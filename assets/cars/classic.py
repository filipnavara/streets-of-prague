"""Schade 140 L. A narrow, rear-engined Czech saloon in metres, X forward, Z up.
blender -b --factory-startup --python-exit-code 1 -P assets/cars/classic.py
"""

import math
import sys
from pathlib import Path
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from coachwork import Skin, export, finish, glazing, side, steps
from sedan_surfaces import curve, lerp, smooth
from cargo_ends import plate

FRONT, BACK = 1.844, -1.847
AXLES = (1.31, -1.15)
R, ARCH = 0.29, 0.326
COWL, HINGE, POST, LATCH, DECK = 0.813, 0.75, -0.15, -1.035, -1.347


def belt(x):
    return curve(
        [
            (BACK, 0.856),
            (-1.61, 0.876),
            (DECK, 0.884),
            (-0.91, 0.893),
            (-0.15, 0.88),
            (COWL, 0.855),
            (1.225, 0.819),
            (1.622, 0.769),
            (FRONT, 0.729),
        ],
        x,
    )


def sill(x):
    return 0.183 + 0.053 * smooth((abs(x) - 1.385) / 0.357)


def width(x, z):
    # Straight door skins with a small return at the bottom and a sharp
    # crease along the length of the car, under the window rubber.
    w = curve(
        [
            (BACK, 0.744),
            (-1.556, 0.778),
            (-1.138, 0.787),
            (-0.385, 0.78),
            (0.623, 0.781),
            (1.303, 0.789),
            (1.62, 0.776),
            (FRONT, 0.748),
        ],
        x,
    )
    h = (z - sill(x)) / (belt(x) - sill(x))
    lip = min(math.hypot(x - a, z - R) for a in AXLES)
    return (
        w
        - 0.049 * (1 - smooth(h / 0.161))
        - 0.038 * smooth((h - 0.817) / 0.183)
        + 0.006 * math.exp(-(((h - 0.791) / 0.036) ** 2))
        + 0.009 * math.exp(-(((lip - ARCH - 0.028) / 0.067) ** 2))
    )


def cap(k, q, z, d=0):
    a = abs(q)
    x = FRONT if k > 0 else BACK
    if k > 0:
        l = curve(
            [
                (0.236, 0.044),
                (0.347, 0.097),
                (0.462, 0.125),
                (0.496, 0.113),
                (0.528, 0.082),
                (0.683, 0.076),
                (0.716, 0.108),
                (0.756, 0.083),
            ],
            z,
        )
    else:
        l = curve(
            [
                (0.236, 0.051),
                (0.35, 0.113),
                (0.512, 0.119),
                (0.569, 0.1),
                (0.636, 0.084),
                (0.761, 0.09),
                (0.812, 0.119),
                (0.881, 0.104),
            ],
            z,
        )
        l -= (
            0.023
            * (1 - smooth((a - 0.337) / 0.081))
            * smooth((z - 0.53) / 0.071)
            * (1 - smooth((z - 0.714) / 0.074))
        )
    f = math.sqrt(max(0, 1 - a**10))
    return Vector((x + k * (l * f + d * (0.26 + 0.74 * f)), q * (width(x, z) + d * a**3), z))


def deck(k, t, q):
    # The front lid falls away to a shallow radiator panel. The engine
    # cover behind the rear glass is almost horizontal.
    start, end = (COWL, FRONT) if k > 0 else (DECK, BACK)
    x = lerp(start, end, t)
    h = belt(x) + (0.016 + 0.006 * (1 - t)) * (1 - q**6) + 0.006 * (1 - q * q)
    h += 0.007 * math.exp(-(((abs(q) - 0.802) / 0.039) ** 2)) * math.sin(t * math.pi)
    e = cap(k, q, belt(end) + 0.016 * (1 - q**6) + 0.006 * (1 - q * q))
    return Vector((x + lerp(k * 0.04 * (1 - q * q), e.x - end, t), lerp(q * width(x, belt(x)), e.y, t**4), h))


def roof(t, q):
    x = lerp(0.303, -0.886, t)
    half = curve([(0, 0.578), (0.157, 0.611), (0.5, 0.628), (0.868, 0.615), (1, 0.593)], t)
    z = curve([(0, 1.289), (0.129, 1.326), (0.438, 1.35), (0.77, 1.346), (0.951, 1.326), (1, 1.302)], t)
    return Vector(
        (
            x + (0.071 * (1 - t) ** 4 - 0.044 * t**4) * (1 - q * q),
            half * q,
            z + 0.028 * (1 - q**12) + 0.016 * (1 - q * q),
        )
    )


def screen(k, q, v):
    a = deck(k, 0, q)
    return a.lerp(roof(0 if k > 0 else 1, q), v) + Vector(
        (k * 0.023 * (1 - q * q), 0.009 * q, 0.011)
    ) * math.sin(math.pi * v)


def pull(mesh, s, start, end):
    # The rectangular lift flap pivots over a black finger pocket.
    x = start + 0.151
    z = 0.741 - 0.013 * x

    def field(u, v, d):
        a = x + 0.153 * (u - 0.5)
        h = z + 0.055 * (v - 0.5)
        return (a, s * (width(a, h) + d), h)

    mesh.patch("DoorPaint", 5, 2, lambda u, v: field(u, v, 0.004), (0, s, 0))
    mesh.patch("Trim", 5, 2, lambda u, v: field(0.032 + 0.936 * u, 0.064 + 0.872 * v, 0.007), (0, s, 0))
    mesh.patch(
        "Chrome", 4, 2, lambda u, v: field(0.092 + 0.816 * u, 0.513 + 0.337 * v, 0.021 - 0.009 * v), (0, s, 0.4)
    )
    mesh.patch("DoorTrim", 4, 1, lambda u, v: field(0.092 + 0.816 * u, 0.513, 0.008 + 0.013 * v), (0, 0, -1))
    if end == HINGE:
        for mat, r, d in [("DarkChrome", 0.013, 0.005), ("Trim", 0.008, 0.009)]:
            mesh.patch(
                mat,
                10,
                1,
                lambda u, v: field(
                    1.165 + v * r * math.cos(u * math.tau) / 0.153,
                    0.56 + v * r * math.sin(u * math.tau) / 0.055,
                    d,
                ),
                (0, s, 0),
            )
    # A manual window winder on the inner card.
    mesh.tube("DoorTrim", [(end - 0.145, s * 0.663, 0.629), (end - 0.199, s * 0.644, 0.583)], 0.012, 6)
    mesh.ellipsoid("Trim", (end - 0.201, s * 0.629, 0.581), (0.019, 0.024, 0.019), 8, 4)


def wing_mirror(mesh, s):
    p = Vector((0.631, s * 0.852, 0.961))
    mesh.tube(
        "Trim", [(0.653, s * 0.729, 0.851), (0.653, s * 0.777, 0.916), (0.629, s * 0.828, 0.953)], 0.017, 7
    )

    def ring(a, i):
        def soft(k):
            return math.copysign(abs(k) ** 0.32, k)

        x, w, h = [
            (0.038, 0.059, 0.034),
            (0.019, 0.088, 0.056),
            (-0.028, 0.091, 0.057),
            (-0.038, 0.082, 0.048),
        ][i]
        y = w * soft(math.cos(a))
        return p + Vector((x - 0.22 * y, s * y, h * soft(math.sin(a))))

    angles = [math.tau * t for t in steps(16)]
    mesh.grid(
        "Trim",
        angles,
        [0, 1, 2, 3],
        ring,
        lambda u, v: (0.53 - v, s * math.cos(math.tau * u), math.sin(math.tau * u)),
    )
    for i, mat, dx in [(0, "RubStrip", 0.04), (3, "DoorMirror", -0.037)]:
        mesh.grid(
            mat,
            angles,
            [0.001, 1],
            lambda a, v: (p + Vector((dx, 0, 0))).lerp(ring(a, i), v),
            (1 if i == 0 else -1, 0, 0),
        )


def cabin(body, doors):
    body.patch("Paint", 17, 20, lambda t, v: roof(t, 2 * v - 1), (0, 0, 1))
    body.patch("Seat", 9, 6, lambda t, v: roof(t, 2 * v - 1) - Vector((0, 0, 0.026)), (0, 0, -1))
    for k in (-1, 1):
        glazing(
            body,
            lambda u, v: screen(k, 2 * u - 1, v),
            (0.037, 0.037, 0.045, 0.041),
            (k, 0, 1.17),
            ("Paint",) * 4,
            "Window",
            18,
        )
        for v in (0.048, 0.954):
            body.tube(
                "GlassSeal",
                [screen(k, 1.84 * (u - 0.5), v) + Vector((k * 0.003, 0, 0.002)) for u in steps(15)],
                0.009,
                5,
            )
    for a, b in [(0.763, -0.02), (-0.073, -0.812)]:
        body.tube(
            "Trim",
            [screen(1, lerp(a, b, t), 0.11 + 0.047 * t) + Vector((0.005, 0, 0.003)) for t in steps(9)],
            0.008,
            5,
        )
        body.tube(
            "DarkChrome",
            [screen(1, a, 0.032), screen(1, (a + b) * 0.5, 0.133) + Vector((0.008, 0, 0.005))],
            0.006,
            5,
        )
    for s in (-1, 1):
        for a, b, t0, t1, i in [
            (COWL, HINGE, 0, 0.023, 0),
            (HINGE, POST, 0.023, 0.383, 1),
            (POST, LATCH, 0.383, 0.842, 3),
            (LATCH, DECK, 0.842, 1, 0),
        ]:

            def window(u, v):
                x = lerp(a, b, u)
                p = Vector((x, s * width(x, belt(x)), belt(x))).lerp(roof(lerp(t0, t1, u), s), v)
                return p + Vector((0, s * 0.009, 0.011)) * math.sin(math.pi * v)

            out = (0, s, 0.33)
            if not i:
                body.patch("Paint", 6, 10, window, out)
                if a == LATCH:
                    # Small, louvred cabin extractors under the rain gutter.
                    def vent(u, v, d):
                        return window(0.107 + 0.766 * u, 0.439 + 0.216 * v) + Vector((0, s * d, 0.002))

                    body.patch("Trim", 6, 3, lambda u, v: vent(u, v, 0.005), out)
                    for j in range(5):
                        body.patch(
                            "RubStrip",
                            1,
                            2,
                            lambda u, v: vent(
                                0.052 + 0.18 * j + 0.079 * u + 0.053 * v, 0.074 + 0.852 * v, 0.009 + 0.009 * u
                            ),
                            out,
                        )
                continue
            door = doors[i + (s < 0)]
            glazing(door, window, (0.041, 0.039, 0.037, 0.046), out, ("Paint",) * 4, "Window", 12)
            door.tube("DarkChrome", [window(u, 0.034) + Vector((0, s * 0.003, 0)) for u in steps(10)], 0.008, 5)
            if i == 3:
                door.patch(
                    "GlassSeal",
                    1,
                    6,
                    lambda u, v: (
                        window(0.714 + 0.026 * u + 0.118 * v, 0.044 + 0.903 * v) + Vector((0, s * 0.002, 0))
                    ),
                    out,
                )
            else:
                wing_mirror(door, s)
            body.tube("DoorTrim", [window(1, t) - Vector((0, s * 0.041, 0.016)) for t in steps(7)], 0.031, 6)
        body.tube("DarkChrome", [roof(t, s) + Vector((0, s * 0.006, 0)) for t in steps(20)], 0.009, 6)
        body.box("DoorTrim", (POST, s * 0.661, 0.556), (0.062, 0.063, 0.676))


def lids(body):
    for k in (-1, 1):
        body.patch("Paint", 15, 30, lambda t, u: deck(k, t, 2 * u - 1), (0, 0, 1))
        for s in (-1, 1):
            body.tube(
                "DoorSeam",
                [deck(k, t, s * (0.791 + 0.038 * t)) + Vector((0, 0, 0.003)) for t in steps(16)],
                0.0035,
                5,
            )
        body.tube(
            "DoorSeam", [deck(k, 0.959, 1.65 * (t - 0.5)) + Vector((0, 0, 0.003)) for t in steps(17)], 0.0035, 5
        )
    body.patch(
        "Trim",
        16,
        3,
        lambda u, v: deck(1, 0.059 + 0.079 * v, 1.034 * (u - 0.5)) + Vector((0, 0, 0.005)),
        (0, 0, 1),
    )
    for j in range(-10, 11):
        body.patch(
            "RubStrip",
            1,
            2,
            lambda u, v: deck(1, 0.057 + 0.08 * v, 0.048 * j + 0.014 * u) + Vector((0, 0, 0.011)),
            (0, 0, 1),
        )
    # Louver blades drop back into a broad dark exhaust slot on the rear deck.
    body.patch(
        "Trim",
        20,
        4,
        lambda u, v: deck(-1, 0.614 + 0.28 * v, 1.472 * (u - 0.5)) + Vector((0, 0, 0.005)),
        (0, 0, 1),
    )
    for j in range(4):

        def louvre(u, v):
            q = 1.455 * (u - 0.5)
            return deck(-1, 0.613 + 0.069 * j + 0.058 * v, q) + Vector(
                (0, 0, (0.014 + 0.022 * v + 0.004 * j) * (1 - 0.19 * q**4))
            )

        body.patch("RubStrip", 18, 2, louvre, (0, 0, 1))
        body.patch("Trim", 18, 1, lambda u, v: louvre(u, 1) - Vector((0, 0, 0.009 * v)), (-1, 0, 0))
    for s in (-1, 1):
        body.patch(
            "Paint",
            5,
            2,
            lambda u, v: (
                deck(-1, 0.608 + 0.294 * u, s * (0.723 + 0.046 * v))
                + Vector((0, 0, (0.031 + 0.021 * u) * (1 - v)))
            ),
            (0, s, 1),
        )


def make():
    body, m = Skin(), Skin()
    doors = {j: Skin() for j in range(1, 5)}
    for s in (-1, 1):
        for a, b, n in [(BACK, LATCH, 0), (LATCH, POST, 3), (POST, HINGE, 1), (HINGE, FRONT, 0)]:
            mesh = doors[n + (s < 0)] if n else body
            side(
                mesh,
                s,
                a,
                b,
                bool(n),
                axles=AXLES,
                arch=ARCH,
                belt=belt,
                foot=sill,
                width=width,
                lining=0.694,
                radius=R,
                handle=pull,
                lift=-0.052,
            )
            x0, x1 = max(a + 0.006, -0.869), min(b - 0.006, 0.989)
            if x1 > x0:

                def strip(u, v):
                    x = lerp(x0, x1, u)
                    z = 0.516 - 0.012 * x + 0.039 * v
                    return (x, s * (width(x, z) + 0.006 + 0.008 * math.sin(math.pi * v)), z)

                mesh.patch("RubStrip", 11, 3, strip, (0, s, 0))
        body.box("Trim", (0.071, s * 0.697, 0.187), (1.816, 0.099, 0.063))
        body.box("Seat", (0.02, s * 0.662, 0.261), (1.759, 0.049, 0.147))
        for axle in AXLES:
            for d in (-1, 1):
                x = axle + d * (ARCH + 0.016)
                body.patch(
                    "Trim",
                    1,
                    3,
                    lambda u, v: (
                        x,
                        s * lerp(0.561, width(x, lerp(sill(x), R, v)) - 0.005, u),
                        lerp(sill(x), R, v),
                    ),
                    (-d, 0, 0),
                )
    body.box("Seat", (-0.174, 0, 0.341), (2.20, 1.298, 0.043))
    for x in [0.75, -1.29]:
        body.box("DoorTrim", (x, 0, 0.59), (0.052, 1.364, 0.538))
    body.box("DoorTrim", (-1.12, 0, 0.822), (0.433, 1.32, 0.061))
    cabin(body, doors)
    lids(body)
    mount = ends(body, m)
    return finish("classic", body, m, doors, mount, [(HINGE, 0.79807258), (POST, 0.79622227)])


def ends(body, m):
    qs = [math.sin((t - 0.5) * math.pi) for t in steps(40)]
    for k in (1, -1):
        nose = k > 0
        end = FRONT if nose else BACK

        def at(q, z, d=0):
            return cap(k, q, z, d)

        def band(mat, left, right, base, high, depth, cols=10, rows=1):
            m.patch(
                mat, cols, rows, lambda u, v: at(lerp(left, right, u), lerp(base, high, v), depth), (k, 0, 0)
            )

        levels = (
            [0.236, 0.304, 0.347, 0.405, 0.462, 0.496, 0.528, 0.582, 0.634, 0.683, 0.716]
            if nose
            else [0.236, 0.35, 0.422, 0.512, 0.549, 0.57, 0.606, 0.636, 0.688, 0.73, 0.761, 0.793, 0.812, 0.84]
        )
        body.grid("Paint", qs, levels + [None], lambda q, z: at(q, z) if z else deck(k, 1, q), (k, 0, 0))
        body.grid(
            "Trim",
            qs,
            [0, 1],
            lambda q, v: at(q, 0.236).lerp(Vector((end - k * 0.295, q * 0.581, 0.259)), v),
            (0, 0, -1),
        )

        # Rolled rubber impact beam wraps on to the wing. Continuous matched
        # sections across the cap and both returns keep the corner closed.
        low = 0.307 if nose else 0.342
        sections = [(0, 0.009), (0.017, 0.068), (0.032, 0.086), (0.127, 0.087), (0.144, 0.076), (0.154, 0.007)]

        def beam(q, row):
            h, depth = sections[row]
            z = low + h
            # Work from one reference contour. Following every indentation
            # in the pressed steel here makes a rubber bumper look buckled.
            return at(q, 0.423, depth) + Vector((0, 0, z - 0.423))

        m.grid("RubStrip", qs, range(6), beam, (k, 0, 0))
        m.patch(
            "Chrome",
            36,
            1,
            lambda u, v: beam(math.sin((u - 0.5) * math.pi), 3) + Vector((k * 0.004, 0, 0.011 * v)),
            (k, 0, 0),
        )
        for s in (-1, 1):

            def turn(t, row):
                h, d = sections[row]
                x = lerp(end, end - 0.157 * k, t)
                p = Vector((x, s * (width(x, low + h) + 0.009 + 0.546 * d), low + h))
                return beam(s, row).lerp(p, t)

            m.grid("RubStrip", steps(6), range(6), turn, (0, s, 0))
            m.grid(
                "Trim", [0, 1], range(6), lambda v, i: turn(1, i) - Vector((0, s * 0.081 * v, 0)), (-k, 0, 0)
            )
            m.patch("Chrome", 6, 1, lambda u, v: turn(u, 3) + Vector((0, s * 0.004, 0.011 * v)), (0, s, 0))
        if nose:
            band("Trim", -0.96, 0.96, 0.49, 0.711, 0.012, 32, 6)
            for i in range(6):
                h = 0.507 + i * 0.035
                m.grid(
                    "RubStrip",
                    steps(12),
                    [-1, 0, 1],
                    lambda t, v: at(1.027 * (t - 0.5), h + 0.011 * v, 0.037 - 0.018 * abs(v)),
                    (1, 0, 0),
                )
            for s in (-1, 1):

                def reflect(u, v, d):
                    return at(s * (0.512 + 0.349 * u), 0.517 + 0.179 * v, d)

                m.patch("DarkChrome", 8, 5, lambda u, v: reflect(u, v, 0.027), (1, s * 0.25, 0))
                m.patch(
                    "Trim",
                    8,
                    5,
                    lambda u, v: reflect(0.023 + 0.956 * u, 0.041 + 0.918 * v, 0.031),
                    (1, s * 0.25, 0),
                )
                m.patch(
                    "LensBed",
                    8,
                    5,
                    lambda u, v: reflect(0.044 + 0.913 * u, 0.074 + 0.852 * v, 0.035),
                    (1, s * 0.25, 0),
                )

                # The shallow rectangular bowl has a small bulb shield under
                # fluted glass. Leave the bright edge visible behind the gasket.
                def bowl(u, v):
                    x, y = 2 * u - 1, 2 * v - 1
                    return reflect(
                        0.503 + 0.434 * x * (1 - 0.054 * y**8),
                        0.503 + 0.391 * y * (1 - 0.059 * x**8),
                        0.037 + 0.017 * (x * x + y * y) * 0.68,
                    )

                m.patch("Chrome", 10, 6, bowl, (1, s * 0.25, 0))
                m.patch(
                    "Lamp",
                    6,
                    4,
                    lambda u, v: bowl(0.16 + 0.68 * u, 0.262 + 0.476 * v) + Vector((0.002, 0, 0)),
                    (1, s * 0.25, 0),
                )
                m.patch(
                    "DarkChrome",
                    10,
                    1,
                    lambda u, v: reflect(
                        0.49 + 0.063 * v * math.cos(u * math.tau),
                        0.487 + 0.064 * v * math.sin(u * math.tau),
                        0.052,
                    ),
                    (1, s * 0.2, 0),
                )
                for i in range(13):
                    m.patch(
                        "Optic",
                        1,
                        3,
                        lambda u, v: reflect(0.076 + i * 0.069 + 0.013 * u, 0.108 + 0.783 * v, 0.058),
                        (1, s * 0.3, 0),
                    )
                m.patch(
                    "LensCover",
                    10,
                    5,
                    lambda u, v: reflect(
                        0.033 + 0.932 * u, 0.061 + 0.878 * v, 0.061 + 0.006 * math.sin(math.pi * u)
                    ),
                    (1, s * 0.2, 0),
                )
                band("Indicator", s * 0.872, s * 0.993, 0.513, 0.692, 0.03, 8, 4)
                for j in range(4):
                    band("DarkChrome", s * 0.878, s * 0.989, 0.525 + 0.039 * j, 0.529 + 0.039 * j, 0.033, 6)
                m.patch(
                    "Indicator",
                    4,
                    2,
                    lambda u, v: (
                        1.677 + 0.076 * u,
                        s * (width(1.677 + 0.076 * u, 0.673) + 0.004),
                        0.657 + 0.032 * v,
                    ),
                    (0, s, 0),
                )
                if s > 0:
                    mount = list(reflect(0.507, 0.51, 0.068))
            for mat, r, d in [("Chrome", 0.049, 0.057), ("Trim", 0.041, 0.062)]:
                m.patch(
                    mat,
                    18,
                    1,
                    lambda u, v: at(
                        r * math.cos(u * math.tau) * v / 0.742, 0.607 + r * math.sin(u * math.tau) * v, d
                    ),
                    (1, 0, 0),
                )
            m.tube(
                "Chrome", [at(q, z, 0.068) for q, z in [(-0.03, 0.622), (0, 0.589), (0.03, 0.622)]], 0.004, 5
            )
            plate(m, k, beam(0, 3).x + 0.014, 0, 0.385)
        else:
            for s in (-1, 1):
                band("Trim", s * 0.404, s * 0.989, 0.54, 0.779, 0.018, 16, 6)
                # Black dividers and individual rolled cell walls, seen through
                # an unbroken curved lens. The upper stop strip spans all three.
                band("RedLens", s * 0.421, s * 0.985, 0.551, 0.767, 0.023, 16, 5)
                for mat, a, b, base, hi in [
                    ("Tail", 0.431, 0.971, 0.678, 0.755),
                    ("Optic", 0.434, 0.596, 0.566, 0.66),
                    ("RedLens", 0.617, 0.789, 0.566, 0.66),
                    ("Indicator", 0.804, 0.974, 0.566, 0.66),
                ]:

                    def cell(u, v, d):
                        return at(s * lerp(a, b, u), lerp(base, hi, v), d)

                    for e in (0, 1):
                        m.patch(
                            "LampHousing",
                            6,
                            1,
                            lambda u, v: cell(u, e + (0.09 - 0.18 * e) * v, 0.026 + 0.017 * v),
                            (-1, s * 0.25, 0),
                        )
                        m.patch(
                            "RubStrip",
                            1,
                            3,
                            lambda u, v: cell(e + (0.059 - 0.118 * e) * u, v, 0.026 + 0.017 * u),
                            (-1, s * 0.25, 0),
                        )
                    m.patch(
                        mat,
                        8,
                        4,
                        lambda u, v: cell(
                            0.048 + 0.904 * u,
                            0.067 + 0.866 * v,
                            0.029 + 0.009 * ((2 * u - 1) ** 2 + (2 * v - 1) ** 2) * 0.62,
                        ),
                        (-1, s * 0.25, 0),
                    )
                    for f in [0.244, 0.481, 0.711]:
                        m.patch(
                            "RedLens" if mat in ("Tail", "RedLens") else "LensBed",
                            7,
                            1,
                            lambda u, v: cell(0.061 + 0.878 * u, f + 0.026 * v, 0.043),
                            (-1, s * 0.25, 0),
                        )
                m.patch(
                    "LensCover",
                    16,
                    5,
                    lambda u, v: at(
                        s * (0.408 + 0.579 * u), 0.55 + 0.217 * v, 0.048 + 0.007 * math.sin(math.pi * u)
                    ),
                    (-1, s * 0.36, 0),
                )
                m.tube(
                    "DoorSeam",
                    [
                        at(s * q, z, 0.004)
                        for q, z in [(0.798, 0.864), (0.796, 0.831), (0.722, 0.807), (0.43, 0.802), (0, 0.802)]
                    ],
                    0.0035,
                    5,
                )
            band("Trim", -0.364, 0.364, 0.721, 0.759, 0.015, 18, 2)
            band("DarkChrome", -0.283, 0.283, 0.752, 0.764, 0.022, 14, 2)
            plate(m, k, max(-at(0.345, z).x for z in [0.585, 0.649, 0.699]) + 0.018, 0, 0.637)

            # Narrow rolled exhaust tail, dark inside.
            def tip(t, d, r):
                return (-1.84 - d, -0.486 + r * math.cos(t), 0.262 + r * math.sin(t) - 0.021 * d)

            angles = [t * math.tau for t in steps(16)]
            m.grid(
                "DarkChrome",
                angles,
                [0, 0.173, 0.179],
                lambda t, d: tip(t, d, 0.025),
                lambda u, v: (0, math.cos(u * math.tau), math.sin(u * math.tau)),
            )
            m.grid(
                "Trim",
                angles,
                [0.119, 0.179],
                lambda t, d: tip(t, d, 0.022),
                lambda u, v: (0, -math.cos(u * math.tau), -math.sin(u * math.tau)),
            )
            m.grid("Trim", angles, [0, 0.022], lambda t, r: tip(t, 0.122, r), (-1, 0, 0))
            m.grid("Chrome", angles, [0.022, 0.025], lambda t, r: tip(t, 0.179, r), (-1, 0, 0))
    return mount


if __name__ == "__main__":
    export("classic", make)
