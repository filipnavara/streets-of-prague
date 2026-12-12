"""Street mesh of the rear-engined Kronberg sports coupé. Metres, X forward, Z up.
blender -b --factory-startup --python-exit-code 1 -P assets/cars/coupe.py
"""

import math
from mathutils import Vector
from coachwork import Skin, finish, glazing, mirror, side, steps
from coupe import AXLES, RADIUS, HINGE, LATCH, COWL, DECK
from sedan_surfaces import curve, lerp, smooth
from silhouette_ends import fascia

FRONT, BACK = 1.776, -1.883
ARCH = 0.391


def belt(x):
    return curve(
        [
            (BACK, 0.863),
            (DECK, 0.915),
            (-1.267, 0.958),
            (-0.873, 0.935),
            (LATCH, 0.908),
            (-0.2, 0.879),
            (0.443, 0.857),
            (COWL, 0.862),
            (1.25, 0.875),
            (1.528, 0.847),
            (FRONT, 0.737),
        ],
        x,
    )


def sill(x):
    return 0.139 + 0.042 * smooth((abs(x) - 1.385) / 0.363)


def width(x, z):
    # A single shoulder runs from the front wing through the door and
    # rolls over the wider rear tyre. Pull in the waist below the rear glass.
    half = curve(
        [
            (BACK, 0.862),
            (-1.676, 0.927),
            (-1.228, 0.965),
            (-0.897, 0.949),
            (LATCH, 0.922),
            (-0.174, 0.886),
            (0.409, 0.886),
            (0.842, 0.905),
            (1.263, 0.932),
            (1.517, 0.912),
            (FRONT, 0.839),
        ],
        x,
    )
    h = (z - sill(x)) / (belt(x) - sill(x))
    roll = 0.094 + 0.081 * math.exp(-(((x + 1.238) / 0.612) ** 2)) - 0.022 * smooth((x - 1.42) / 0.344)
    # A quarter-ellipse at the wing crest meets the lid nearly horizontally.
    # A vertical tangent here would leave a dark line over the front wheel.
    shoulder = min(1, max(0, (h - 0.784) / 0.216))
    arc = 1 - math.sqrt(1 - shoulder**2)
    w = half - roll * arc - 0.084 * (1 - smooth(h / 0.218))
    door = smooth((x + 0.957) / 0.621) * smooth((1.114 - x) / 0.482)
    w -= door * (
        0.039 * math.exp(-(((h - 0.361) / 0.314) ** 2))
        + 0.032 * smooth((h - 0.129) / 0.091) * (1 - smooth((h - 0.246) / 0.256))
    )
    r = min(math.hypot(x - a, z - RADIUS) for a in AXLES)
    return w + 0.012 * math.exp(-(((r - ARCH - 0.028) / 0.071) ** 2))


def crown(k, q):
    mid = 1 - q * q
    if k > 0:
        return belt(FRONT) - 0.154 * mid + 0.024 * math.exp(-(((abs(q) - 0.81) / 0.207) ** 2)) * (1 - q**10)
    return belt(BACK) + 0.016 * mid


def cap(k, q, z, d=0):
    x = FRONT if k > 0 else BACK
    b = abs(q)
    if k > 0:
        l = curve(
            [
                (0.166, 0.39),
                (0.202, 0.441),
                (0.239, 0.438),
                (0.328, 0.444),
                (0.391, 0.463),
                (0.446, 0.459),
                (0.491, 0.423),
                (0.559, 0.36),
                (0.61, 0.296),
                (0.683, 0.198),
                (0.752, 0.087),
            ],
            z,
        )
        l -= (
            0.049
            * (1 - smooth((b - 0.387) / 0.082))
            * smooth((z - 0.199) / 0.035)
            * (1 - smooth((z - 0.34) / 0.041))
        )
        l -= (
            0.051
            * smooth((b - 0.482) / 0.092)
            * (1 - smooth((b - 0.863) / 0.117))
            * smooth((z - 0.193) / 0.069)
            * (1 - smooth((z - 0.367) / 0.063))
        )
        # A shallow stamped recess beneath the ellipse, with a continuous
        # rolled perimeter just outside the gasket.
        u = (b - 0.732) / 0.178
        v = (z - 0.582 - 0.018 * u) / 0.091
        r = math.hypot(u - 0.115 * v, v)
        l -= 0.023 * (1 - smooth((r - 0.78) / 0.31))
        power = 3.74
    else:
        l = curve(
            [
                (0.169, 0.199),
                (0.224, 0.286),
                (0.303, 0.316),
                (0.342, 0.308),
                (0.366, 0.335),
                (0.491, 0.338),
                (0.584, 0.326),
                (0.639, 0.307),
                (0.705, 0.308),
                (0.769, 0.324),
                (0.804, 0.311),
                (0.879, 0.217),
            ],
            z,
        )
        l -= (
            0.063
            * (1 - smooth((b - 0.322 - 0.031 * (z - 0.413) / 0.1) / 0.076))
            * smooth((z - 0.321) / 0.04)
            * (1 - smooth((z - 0.486) / 0.036))
        )
        power = 4.62
    turn = math.sqrt(max(0, 1 - b**power))
    # The outer edge rolls into the wing, tangent to the longitudinal contour.
    slope = (width(x, z) - width(x - k * 0.003, z)) / 0.003
    bend = min(0.015, max(-0.239, slope)) * turn * l * b**6
    return Vector((x + k * (l * turn + d * (0.204 + 0.796 * turn)), q * (width(x, z) + bend + d * b * b), z))


def deck(k, t, q):
    x = lerp(COWL if k > 0 else DECK, FRONT if k > 0 else BACK, t)
    end = cap(k, q, crown(k, q))
    mid = 1 - q * q
    if k > 0:
        # Keep the luggage lid low between two rising lamp nacelles.
        dip = curve([(0, 0.016), (0.296, -0.047), (0.593, -0.107), (0.85, -0.155), (1, -0.154)], t)
        ridge = 0.024 * math.exp(-(((abs(q) - 0.81) / 0.207) ** 2)) * (1 - q**10)
        h = belt(x) + dip * mid + ridge * smooth(t / 0.462)
        h -= 0.023 * math.sin(math.pi * t) * (1 - smooth((abs(q) - 0.493) / 0.188))
    else:
        h = belt(x) + 0.016 * mid + 0.012 * math.sin(math.pi * t) ** 2 * (1 - q**4)
        h += 0.033 * smooth((t - 0.495) / 0.443) * (1 - smooth((t - 0.94) / 0.06)) * (1 - q**6)
    edge = FRONT if k > 0 else BACK
    correction = end.y - q * width(edge, belt(edge))
    return Vector(
        (
            x + lerp(k * 0.111 * mid, end.x - (FRONT if k > 0 else BACK), t),
            q * width(x, belt(x)) + correction * t**3,
            h,
        )
    )


def roof(t, q):
    x = lerp(0.071, -0.766, t)
    w = curve([(0, 0.538), (0.221, 0.589), (0.528, 0.61), (0.806, 0.599), (1, 0.555)], t)
    z = curve([(0, 1.139), (0.184, 1.186), (0.483, 1.216), (0.68, 1.21), (0.874, 1.184), (1, 1.147)], t)
    return Vector(
        (
            x + (0.132 * (1 - t) ** 3 - 0.101 * t**3) * (1 - q * q),
            q * w,
            z + 0.025 * (1 - q**8) + 0.018 * (1 - q * q),
        )
    )


def screen(k, q, v):
    a = deck(k, 0, q)
    p = a.lerp(roof(0 if k > 0 else 1, q), v)
    return p + Vector((k * 0.029 * (1 - q * q), q * 0.022, 0.029 if k > 0 else 0.037)) * math.sin(math.pi * v)


def cabin(body, doors):
    body.patch("Paint", 16, 20, lambda t, u: roof(t, 2 * u - 1), (0, 0, 1))
    body.patch("Seat", 8, 7, lambda t, u: roof(t, 2 * u - 1) - Vector((0, 0, 0.033)), (0, 0, -1))
    for k in (-1, 1):
        glazing(
            body,
            lambda u, v: screen(k, 2 * u - 1, v),
            (0.064, 0.064, 0.057 if k > 0 else 0.277, 0.068),
            (k, 0, 2.117 if k > 0 else 3.125),
            ("Paint",) * 4,
            "Window" if k > 0 else "RearWindow",
            22,
        )
    for a, b in [(0.772, -0.061), (-0.126, -0.804)]:
        body.tube(
            "Trim",
            [screen(1, lerp(a, b, t), 0.114 + 0.049 * t) + Vector((0.003, 0, 0.004)) for t in steps(11)],
            0.008,
            5,
        )
    body.patch(
        "GlassSeal",
        4,
        2,
        lambda u, v: screen(1, (u - 0.5) * 0.177, 0.806 + 0.109 * v) - Vector((0, 0, 0.009)),
        (1, 0, 2),
    )

    # Vented panel between the trailing edge of the rear glass and the lip.
    def cover(u, v, d):
        return screen(-1, 0.692 * u, 0.019 + 0.211 * v) + Vector((-0.006 * d, 0, 0.011 * d))

    body.patch("Trim", 22, 6, lambda u, v: cover(2 * u - 1, v, 0.389), (-0.22, 0, 1))
    for i in range(-10, 11):
        body.grid(
            "RubStrip",
            [-1, 0, 1],
            steps(5),
            lambda u, v: cover(0.093 * i + 0.021 * u, 0.039 + 0.921 * v, 1.54 - 0.37 * abs(u)),
            (-0.22, 0, 1),
        )
    body.patch(
        "RedLens",
        10,
        2,
        lambda u, v: screen(-1, 0.538 * (u - 0.5), 0.227 + 0.031 * v) + Vector((0, 0, 0.009)),
        (-0.22, 0, 1),
    )
    for s in (-1, 1):
        door = doors[1 + (s < 0)]

        def waist(x):
            return Vector((x, s * width(x, belt(x)), belt(x)))

        def pillar(u, v):
            x = lerp(COWL, HINGE, u)
            p = waist(x).lerp(roof(0.049 * u, s), v)
            return p + Vector((0, s * 0.022, 0.029)) * math.sin(math.pi * v)

        body.patch("Paint", 4, 10, pillar, (0, s, 0.58))

        def glass(u, v):
            x = lerp(HINGE, LATCH, u)
            pp = waist(x).lerp(roof(lerp(0.049, 0.745, u), s), v)
            return pp + Vector((0, s * 0.022, 0.029)) * math.sin(math.pi * v)

        glazing(
            door,
            glass,
            (0.042, 0.037, 0.04, 0.067),
            (0, s, 0.562),
            ("GlassSeal", "Paint", "Paint", "GlassSeal"),
            "Window",
            16,
        )
        door.tube("Trim", [glass(t, 0.033) + Vector((0, s * 0.004, 0)) for t in steps(14)], 0.006, 5)
        body.tube("DoorTrim", [glass(1, t) - Vector((0, s * 0.046, 0.016)) for t in steps(7)], 0.033, 7)

        # A long teardrop quarter light sits within the painted rear sail.
        def sail(u, v):
            p = glass(1, v).lerp(screen(-1, s, v), u)
            p += (waist(lerp(LATCH, DECK, u)) - glass(1, 0).lerp(screen(-1, s, 0), u)) * (1 - v)
            p += (roof(lerp(0.745, 1, u), s) - glass(1, 1).lerp(screen(-1, s, 1), u)) * v
            return p + Vector((0, s * 0.023, 0.018)) * math.sin(math.pi * u) * math.sin(math.pi * v)

        def quarter(u, v):
            return sail(u * (0.646 - 0.338 * v**1.41), v)

        glazing(
            body,
            quarter,
            (0.039, 0.168, 0.061, 0.163),
            (0, s, 0.572),
            ("GlassSeal", "Paint", "GlassSeal", "Paint"),
            "RearWindow",
            10,
            True,
        )
        body.patch("Paint", 12, 11, lambda u, v: sail(lerp(0.646 - 0.338 * v**1.41, 1, u), v), (0, s, 0.562))
        body.tube("DoorSeam", [glass(1, v) + Vector((0, s * 0.002, 0)) for v in steps(9)], 0.0035, 5)
        mirror(door, s, (0.562, 0.931, 0.921))
        body.box("DoorTrim", (-0.634, s * 0.741, 0.608), (0.067, 0.093, 0.611))


def make():
    body, ends = Skin(), Skin()
    doors = {1: Skin(), 2: Skin()}
    for s in (-1, 1):
        door = doors[1 + (s < 0)]
        for a, b, m in [(BACK, LATCH, body), (LATCH, HINGE, door), (HINGE, FRONT, body)]:
            side(
                m,
                s,
                a,
                b,
                m is door,
                axles=AXLES,
                arch=ARCH,
                belt=belt,
                foot=sill,
                width=width,
                lining=0.746,
                radius=RADIUS,
                lift=-0.073,
            )
        body.box("Seat", (0.02, s * 0.724, 0.215), (1.553, 0.059, 0.165))
        body.grid(
            "RubStrip",
            [lerp(-0.817, 0.888, t) for t in steps(14)],
            [0, 0.31, 1],
            lambda x, v: (
                x,
                s * (width(x, 0.143 + 0.073 * v) + 0.006 + 0.01 * math.sin(math.pi * v)),
                0.143 + 0.073 * v,
            ),
            (0, s, 0),
        )
        body.tube(
            "DoorSeam",
            [deck(1, 0.967 * t, s * lerp(0.787, 0.49, smooth(t))) + Vector((0, 0, 0.003)) for t in steps(24)],
            0.0036,
            5,
        )
        body.tube("DoorSeam", [deck(-1, t, s * 0.747) + Vector((0, 0, 0.003)) for t in steps(12)], 0.003, 5)
        for k, x, axle, z in [(1, FRONT, AXLES[0], 0.469), (-1, BACK, AXLES[1], 0.599)]:
            path = []
            for t in steps(8):
                h = z - 0.051 * t
                span = math.sqrt(max(0, (ARCH + 0.03) ** 2 - (h - RADIUS) ** 2))
                a = lerp(x, axle + k * span, t)
                path.append((a, s * (width(a, h) + 0.004), h))
            body.tube("DoorSeam", path, 0.003, 5)
        for axle in AXLES:
            for d in (-1, 1):

                def apron(u, v):
                    x = axle + d * (ARCH + 0.019 * (1 - v) + 0.006 * u)
                    z = lerp(sill(x), RADIUS + 0.011, v)
                    return (x, s * (width(x, z) - 0.009 - 0.151 * u), z)

                body.patch("Trim", 1, 4, apron, (-d, 0, 0))
    for k in (-1, 1):
        ts = steps(17) if k > 0 else [0, 0.12, 0.27, 0.39, 0.5, 0.61, 0.72, 0.84, 0.906, 0.94, 0.972, 1]
        body.grid(
            "Paint",
            ts,
            [math.sin((t - 0.5) * math.pi) for t in steps(48)],
            lambda t, q: deck(k, t, q),
            (0, 0, 1),
        )
    body.tube(
        "DoorSeam", [deck(1, 0.967, 0.98 * (u - 0.5)) + Vector((0, 0, 0.004)) for u in steps(19)], 0.0035, 5
    )
    body.tube(
        "DoorSeam",
        [
            (x, -width(x, z) - 0.004, z)
            for x, z in [
                (1.029 + 0.079 * math.cos(t * math.tau), 0.747 + 0.066 * math.sin(t * math.tau))
                for t in steps(24)
            ]
        ],
        0.0035,
        5,
    )
    cabin(body, doors)
    body.box("Seat", (-0.34, 0, 0.179), (2.295, 1.382, 0.039))
    for x in [0.817, -1.459]:
        body.box("DoorTrim", (x, 0, 0.52), (0.047, 1.321, 0.682))
    body.box("Seat", (-1.323, 0, 0.833), (0.633, 1.342, 0.059))

    # The coupe has its own pan, tapering around all four wheel tubs.
    def pan(x, q):
        gap = min(abs(x - a) for a in AXLES)
        return (
            x,
            q * (0.575 + 0.234 * smooth((gap - 0.372) / 0.099)),
            0.108 + 0.042 * smooth((abs(x) - 1.382) / 0.447),
        )

    body.grid("Trim", [lerp(BACK, FRONT, t) for t in steps(40)], [-1, 0, 1], pan, (0, 0, -1))
    mount = fascia(body, ends, cap, crown, deck, FRONT, BACK)
    return finish("coupe", body, ends, doors, mount, [(HINGE, 0.91010237)])
