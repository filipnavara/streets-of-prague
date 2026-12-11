"""A long-roof Czech family estate. Metres, X forward, Y left, Z up.
blender -b --factory-startup --python-exit-code 1 -P assets/cars/avanta.py
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sedan_surfaces import FINISHES, PatchMesh, bake_occlusion, curve, lerp, smooth

# The game shares its axles, door pivots and seat positions with the overhead model.
AXLES = (1.46, -1.29)
R = 0.345
FRONT, BACK = 1.96, -2.046
COWL, HINGE, POST, LATCH = 1.108, 1.0, -0.10, -1.18
FINISHES.update(
    {
        "DoorPaint": "#ffffff",
        "DoorMirror": "#516772",
        "DoorBright": "#bbc0bc",
        "Trim": "#1f2022",
        "GlassSeal": "#24292b",
        "RubStrip": "#313638",
        "DoorTrim": "#282d2e",
        "DoorSeam": "#303637",
        "Seat": "#3a393b",
        "Chrome": "#aeb5b7",
        "DarkChrome": "#666e71",
        "LampHousing": "#222323",
        "Optic": "#c2cccf",
        "Indicator": "#dfa154",
        "RedLens": "#91232d",
        "ProjectorGlass": "#304654",
        "LensBed": "#697478",
    }
)


def steps(n):
    return [i / n for i in range(n + 1)]


class Skin(PatchMesh):
    def grid(self, mat, us, vs, point, out, shading=None):
        # Non-uniform samples cluster on the hard folds and the ends of the arches.
        nu, nv = len(us) - 1, len(vs) - 1
        self.patch(mat, nu, nv, lambda u, v: point(us[round(u * nu)], vs[round(v * nv)]), out, shading)

    def ribbon(self, mat, path, width, out):
        # A strip on an already curved surface. 'width' is a displacement vector.
        self.grid(mat, path, [0, 1], lambda p, v: Vector(p) + Vector(width) * v, out)


def belt(x):
    return curve(
        [
            (BACK, 0.992),
            (-1.78, 1.005),
            (-1.3, 0.984),
            (-0.4, 0.956),
            (0.58, 0.933),
            (COWL, 0.922),
            (1.54, 0.887),
            (1.82, 0.846),
            (FRONT, 0.802),
        ],
        x,
    )


def foot(x):
    return 0.168 + 0.043 * smooth((abs(x) - 1.65) / 0.38)


def width(x, z):
    # The reflected horizon runs along a narrow shoulder. Beneath it the skin
    # rolls gently in, then folds out into the rocker and the two wheel arches.
    w = curve(
        [
            (BACK, 0.862),
            (-1.83, 0.891),
            (-1.38, 0.906),
            (-0.83, 0.897),
            (-0.22, 0.892),
            (0.54, 0.892),
            (1.36, 0.903),
            (1.68, 0.892),
            (FRONT, 0.863),
        ],
        x,
    )
    h = (z - foot(x)) / (belt(x) - foot(x))
    w -= 0.066 * (1 - smooth(h / 0.19)) + 0.078 * smooth((h - 0.804) / 0.196) ** 1.55
    w -= 0.016 * math.exp(-(((h - 0.396) / 0.25) ** 2))
    w += 0.009 * math.exp(-(((h - 0.81) / 0.042) ** 2))
    between = smooth((x + 0.93) / 0.30) * smooth((1.1 - x) / 0.32)
    w -= between * 0.020 * smooth((h - 0.135) / 0.084) * (1 - smooth((h - 0.245 + 0.038 * x) / 0.163))
    distance = min(math.hypot(x - a, z - 0.31) for a in AXLES)
    return w + 0.017 * math.exp(-(((distance - R - 0.028) / 0.069) ** 2))


def bottom(x):
    d = min(abs(x - a) for a in AXLES)
    if d <= R:
        return 0.31 + math.sqrt(max(0, R * R - d * d))
    return lerp(0.31, foot(x), smooth((d - R) / 0.019))


def side(mesh, s, start, end, door=False):
    cuts = {start, start + 0.012, end - 0.012, end}
    # Above a wheel the arch already supplies a finer grid than the doors need.
    for t in steps(math.ceil((end - start) / 0.113)):
        x = lerp(start, end, t)
        if min(abs(x - a) for a in AXLES) > R + 0.085:
            cuts.add(x)
    for a in AXLES:
        cuts.update(a + R * math.cos(math.pi * t) for t in steps(24))
        cuts.update(a + k * (R + gap) for gap in (0.019, 0.042, 0.084) for k in (-1, 1))
    xs = sorted({round(x, 6) for x in cuts if start <= x <= end})
    levels = [
        0,
        0.072,
        0.144,
        0.186,
        0.221,
        0.275,
        0.36,
        0.48,
        0.64,
        0.751,
        0.79,
        0.812,
        0.84,
        0.88,
        0.918,
        0.952,
        0.98,
        1,
    ]

    def skin(x, h):
        z = max(lerp(foot(x), belt(x), h), lerp(bottom(x), belt(x), h * 0.51))
        return Vector((x, s * width(x, z), z))

    def normal(p):
        d = 0.0003
        return Vector(
            (width(p.x - d, p.z) - width(p.x + d, p.z), s * 2 * d, width(p.x, p.z - d) - width(p.x, p.z + d))
        ).normalized()

    mesh.grid("Paint", xs, levels, skin, (0, s, 0), normal)
    # The return rolls under the wheel arch and closes the bottom of the door.
    mesh.grid("Trim", xs, [0, 1], lambda x, t: skin(x, 0) + Vector((0, -s * 0.105 * t, 0.006 * t)), (0, 0, -1))
    for axle in AXLES:
        if end > axle - R and start < axle + R:

            def arc(t, v):
                r = R + 0.031 * v
                x = min(end, max(start, axle + r * math.cos(t)))
                z = 0.31 + math.sqrt(max(0, r * r - (x - axle) ** 2))
                return (x, s * (width(x, z) + 0.002 + 0.005 * math.sin(math.pi * v)), z)

            lo = math.acos(min(1, max(-1, (end - axle) / R)))
            hi = math.acos(min(1, max(-1, (start - axle) / R)))
            if hi > lo:
                mesh.grid(
                    "Paint",
                    [lerp(lo, hi, t) for t in steps(math.ceil((hi - lo) * 11))],
                    [0, 0.22, 0.78, 1],
                    arc,
                    (0, s, 0.1),
                )
    if not door:
        return

    # A shallow inner card follows the wheel cut. The edges are shut, even
    # with both doors open, and the window ledge returns towards the seats.
    def card(x, h):
        p = skin(x, h)
        return (x, s * (0.787 - 0.013 * math.sin(h * math.pi)), p.z)

    mesh.grid("Seat", xs, [0, 0.35, 0.68, 1], card, (0, -s, 0))
    mesh.grid("DoorTrim", xs, [0, 1], lambda x, t: skin(x, 1).lerp(Vector(card(x, 1)), t), (0, 0, 1))
    for x, k in [(start, -1), (end, 1)]:
        mesh.grid("DoorTrim", levels, [0, 1], lambda h, t: skin(x, h).lerp(Vector(card(x, h)), t), (k, 0, 0))
        mesh.grid(
            "DoorSeam",
            levels,
            [0, 1],
            lambda h, t: skin(x, h) + Vector((-k * 0.004 * t, s * 0.002, 0)),
            (0, s, 0),
        )
    mid = (start + end) / 2
    mesh.ellipsoid("DoorTrim", (mid, s * 0.762, 0.62), (0.265, 0.051, 0.041), 14, 5)
    mesh.ellipsoid("DoorBright", (end - 0.234, s * 0.768, 0.794), (0.062, 0.014, 0.013), 10, 4)
    mesh.ribbon(
        "DarkChrome", [(x, s * 0.772, 0.731) for x in (start + 0.035, end - 0.035)], (0, 0, 0.013), (0, -s, 0)
    )
    # A painted pull with a rolled upper edge, over an oval finger recess.
    x0 = start + 0.164
    z0 = belt(x0) - 0.138

    def grip(t, v):
        x, z = x0 + 0.067 * math.cos(t) * v, z0 + 0.031 * math.sin(t) * v
        return (x, s * (width(x, z) + 0.002), z)

    mesh.grid("DarkChrome", [math.tau * t for t in steps(16)], [0.01, 1], grip, (0, s, 0))

    def pull(t, a):
        x = x0 + 0.187 * (t - 0.5)
        z = z0 + 0.006 + 0.016 * math.sin(a)
        return (x, s * (width(x, z) + 0.004 + 0.028 * math.sin(math.pi * t) ** 0.55 + 0.011 * math.cos(a)), z)

    mesh.grid(
        "DoorPaint",
        [0, 0.065, 0.19, 0.52, 0.85, 0.96, 1],
        [math.tau * t for t in steps(8)],
        pull,
        lambda u, v: (0, s * math.cos(math.tau * v), math.sin(math.tau * v)),
    )


def cap_top(k, q):
    # Low bonnet nose and a separate, relatively high loading edge at the tail.
    return belt(FRONT if k > 0 else BACK) + (-0.069 if k > 0 else -0.025) * (1 - q * q)


def cap(k, q, z, offset=0):
    """Wrap the bumper through 90 degrees into the side panel at q = +/-1."""
    x = FRONT if k > 0 else BACK
    b = abs(q)
    if k > 0:
        length = curve(
            [
                (0.17, 0.30),
                (0.226, 0.359),
                (0.27, 0.341),
                (0.335, 0.322),
                (0.399, 0.366),
                (0.465, 0.383),
                (0.52, 0.367),
                (0.612, 0.336),
                (0.695, 0.323),
                (0.77, 0.274),
                (0.82, 0.208),
            ],
            z,
        )
        # Recesses for grille, lower air intake and the outboard air curtains.
        length -= (
            0.046
            * smooth((z - 0.461) / 0.06)
            * (1 - smooth((z - 0.68) / 0.058))
            * (1 - smooth((b - 0.43) / 0.16))
        )
        length -= (
            0.024
            * smooth((b - 0.625) / 0.14)
            * (1 - smooth((b - 0.87) / 0.086))
            * smooth((z - 0.21) / 0.1)
            * (1 - smooth((z - 0.44) / 0.10))
        )
    else:
        length = curve(
            [
                (0.18, 0.192),
                (0.26, 0.256),
                (0.334, 0.289),
                (0.421, 0.301),
                (0.50, 0.285),
                (0.548, 0.234),
                (0.595, 0.213),
                (0.744, 0.193),
                (0.827, 0.229),
                (0.90, 0.199),
                (0.975, 0.152),
            ],
            z,
        )
        length -= (
            0.056
            * (1 - smooth((b - 0.327) / 0.22))
            * smooth((z - 0.54) / 0.073)
            * (1 - smooth((z - 0.719) / 0.074))
        )
    a = math.sqrt(max(0, 1 - b**4))
    # Continue the tangent of the wing through the corner. Keep the profile
    # independent of the grille pressing so the edge doesn't scallop in plan.
    slope = (width(x, z) - width(x - k * 0.004, z)) / 0.004
    extension = max(-0.18, min(0.04, slope)) * (0.31 if k > 0 else 0.237) * a * b**7
    return Vector(
        (x + k * (length * a + offset * (0.18 + 0.82 * a)), q * (width(x, z) + extension + offset * b * b), z)
    )


def bonnet(t, q):
    x = lerp(COWL, FRONT, t)
    end = cap(1, q, cap_top(1, q))
    middle = 1 - q * q
    ridge = math.exp(-(((abs(q) - lerp(0.72, 0.49, t)) / 0.086) ** 2))
    h = belt(x) + lerp(0.035, -0.069, t * t) * middle + 0.026 * math.sin(math.pi * t) * ridge
    h += 0.012 * math.sin(math.pi * t) * middle * (1 - smooth((abs(q) - 0.17) / 0.09))
    return Vector((x + lerp(0.128 * middle, end.x - FRONT, t), lerp(q * width(x, belt(x)), end.y, t**4), h))


def rail(t):
    x = lerp(0.222, -1.689, t)
    w = curve([(0, 0.623), (0.17, 0.681), (0.48, 0.699), (0.78, 0.678), (1, 0.631)], t)
    z = curve([(0, 1.327), (0.15, 1.382), (0.35, 1.404), (0.68, 1.398), (0.88, 1.378), (1, 1.347)], t)
    return x, w, z


def roof(t, q):
    x, w, z = rail(t)
    return Vector(
        (
            x + (0.148 * (1 - t) ** 4 - 0.085 * t**4) * (1 - q * q),
            q * w,
            z + 0.029 * (1 - q**8) + 0.018 * (1 - q * q),
        )
    )


def screen(k, q, v):
    a = bonnet(0, q) if k > 0 else cap(-1, q, cap_top(-1, q))
    b = roof(0 if k > 0 else 1, q)
    return a.lerp(b, v) + Vector((k * 0.027 * (1 - q * q), 0.016 * q, 0)) * math.sin(math.pi * v)


def glazing(mesh, surface, margins, out, materials, glass="Window", columns=14, rear=False):
    # All four borders share the pane's rounded corners, down to the last sample.
    l, r, b, t = margins
    us = steps(columns)
    vs = [0, 0.02, 0.055, 0.11, 0.26, 0.48, 0.7, 0.84, 0.913, 0.957, 0.985, 1]
    normal = Vector(out).normalized()

    def pane(u, v, d):
        low, high = max(0, 1 - v / 0.11), max(0, 1 - (1 - v) / 0.16)
        inset = 0.022 * (1 - math.sqrt(max(0, 1 - low**2))) + 0.063 * (1 - math.sqrt(max(0, 1 - high**2)))
        uu = lerp(l + inset + d, 1 - r - inset - d, u)
        if rear:
            uu -= 0.167 * v**2 * u
        return Vector(surface(uu, lerp(b + d, 1 - t - d, v))) - normal * (0.002 + 0.48 * d)

    # Carry the header right across the pillars. Pulling the rubbed-black
    # post all the way up to a single roof vertex leaves a pointed tooth.
    lower, upper = b - 0.015, 1 - t + 0.015
    for h, outer, mat in [(lower, 0, materials[0]), (upper, 1, materials[1])]:
        mesh.grid(mat, us, [outer, h], surface, out)
    for along, edge, mat in zip(
        (us, us, vs, vs), (lambda u: (u, 0), lambda u: (u, 1), lambda v: (0, v), lambda v: (1, v)), materials
    ):

        def rim(q, d):
            u, v = edge(q)
            return Vector(surface(u, lerp(lower, upper, v))) if d < 0 else pane(u, v, d)

        mesh.grid(mat, along, [-1, 0], rim, out)
        mesh.grid("GlassSeal", along, [0, 0.012], rim, out)
    mesh.grid(glass, us, vs, lambda u, v: pane(u, v, 0.012), out)


def greenhouse(body, doors):
    for k in (1, -1):
        direction = (k, 0, 1.52 if k > 0 else 0.87)
        surf = lambda u, v: screen(k, 2 * u - 1, v)
        glazing(
            body,
            surf,
            (0.048, 0.048, 0.045, 0.045),
            direction,
            ("GlassSeal", "GlassSeal", "Paint", "Paint"),
            "Window" if k > 0 else "RearWindow",
            18,
        )

        def on(q, v, lift=0.001):
            return screen(k, q, v) + Vector(direction).normalized() * lift

        for start, end in [(0.772, -0.038), (-0.104, -0.813)] if k > 0 else [(0.03, 0.61)]:
            body.tube("Trim", [on(lerp(start, end, t), 0.107 + 0.043 * t) for t in steps(9)], 0.009, 5)
            body.tube(
                "RubStrip",
                [on(lerp(start, (start + end) / 2, t), 0.041 + 0.089 * t, 0.012) for t in steps(5)],
                0.009,
                5,
            )
        if k > 0:
            body.patch(
                "GlassSeal",
                6,
                2,
                lambda u, v: on((u - 0.5) * (0.12 + 0.14 * v), 0.80 + 0.156 * v, -0.014),
                direction,
            )
    body.patch("Paint", 20, 18, lambda t, v: roof(t, 2 * v - 1), (0, 0, 1))
    body.patch("Seat", 12, 6, lambda t, v: roof(t, 2 * v - 1) - Vector((0, 0, 0.033)), (0, 0, -1))
    # Separate lower and upper station lists give slim, raked B and C posts.
    spans = [
        (COWL, HINGE, 0, 0.018),
        (HINGE, POST, 0.018, 0.209),
        (POST, LATCH, 0.209, 0.676),
        (LATCH, BACK, 0.676, 1),
    ]
    for s in (-1, 1):
        for i, (front, back, a, b) in enumerate(spans):
            m = doors[1 + (s < 0)] if i == 1 else doors[3 + (s < 0)] if i == 2 else body

            def sidepane(u, v):
                x = lerp(front, back, u)
                p = Vector((x, s * width(x, belt(x)), belt(x)))
                q = roof(lerp(a, b, u), s)
                return p.lerp(q, v) + Vector((0, s * 0.016 * math.sin(v * math.pi), 0))

            out = (0, s, 0.36)
            if i == 0:
                m.patch("Paint", 3, 10, sidepane, out)
                continue
            margins = [
                None,
                (0.057, 0.05, 0.035, 0.078),
                (0.044, 0.045, 0.034, 0.078),
                (0.051, 0.131, 0.035, 0.078),
            ][i]
            mats = (
                "GlassSeal",
                "Paint",
                "Paint" if i == 1 else "GlassSeal",
                "Paint" if i == 3 else "GlassSeal",
            )
            glazing(m, sidepane, margins, out, mats, "Window" if i == 1 else "RearWindow", 10, i == 3)
            for h in [0, 1]:
                m.tube(
                    "Chrome",
                    [
                        sidepane(t, 0.035 if not h else 0.922) + Vector((0, s * 0.005, 0))
                        for t in steps(16)
                        if i != 3 or t < (0.85 if not h else 0.69)
                    ],
                    0.005,
                    5,
                )
            if i == 1:
                m.patch(
                    "GlassSeal",
                    4,
                    3,
                    lambda u, v: (
                        sidepane(0.059 + 0.151 * u * (1 - v), 0.04 + 0.385 * v) + Vector((0, s * 0.004, 0))
                    ),
                    out,
                )
            if i in (1, 2):
                body.tube("Trim", [sidepane(1, t) - Vector((0, s * 0.062, 0)) for t in steps(5)], 0.043, 8)
        body.box("DoorTrim", (POST, s * 0.757, 0.626), (0.094, 0.068, 0.758))
        # Flush brushed roof rails; both the rubber foot and the top follow the roof.
        for mat, w, z in [("Trim", 0.022, 0.008), ("Chrome", 0.016, 0.021)]:

            def bar(t, a):
                p = roof(lerp(0.058, 0.956, t), s * 0.835)
                f = 0.24 + 0.76 * smooth(t / 0.079) * smooth((1 - t) / 0.079)
                return p + Vector((0, w * math.cos(a), f * (z + 0.010 * math.sin(a))))

            body.grid(
                mat,
                steps(16),
                [math.tau * t for t in steps(6)],
                bar,
                lambda t, v: (0, math.cos(v * math.tau), math.sin(v * math.tau)),
            )

    # A thin hollow spoiler over a black underside and a separate high stop light.
    def lip(q, v):
        return roof(1, q) + Vector((-0.155 * v * (1 - 0.65 * q**4), 0, -0.013 * v * v))

    body.grid("Paint", [2 * t - 1 for t in steps(22)], steps(3), lip, (0, 0, 1))
    body.grid(
        "Trim",
        [2 * t - 1 for t in steps(22)],
        [0, 1],
        lambda q, v: lip(q, v) - Vector((0, 0, 0.024)),
        (0, 0, -1),
    )
    body.grid(
        "Trim",
        [2 * t - 1 for t in steps(22)],
        [0, 1],
        lambda q, v: lip(q, 1) - Vector((0, 0, 0.024 * v)),
        (-1, 0, 0),
    )
    body.patch(
        "RedLens",
        8,
        1,
        lambda u, v: lip((u - 0.5) * 0.57, 1) - Vector((0.003, 0, 0.004 + 0.015 * v)),
        (-1, 0, 0),
    )
    body.ellipsoid("Trim", roof(0.828, 0), (0.09, 0.029, 0.041), 12, 5)


def mirror(m, s):
    centre = Vector((0.786, s * 0.966, 1.008))
    m.tube("Trim", [(0.855, s * 0.822, 0.926), (0.839, s * 0.87, 0.961), (0.797, s * 0.938, 0.993)], 0.027, 8)
    rows = [
        (0.085, 0.012, 0.014),
        (0.075, 0.067, 0.039),
        (0.047, 0.101, 0.054),
        (0.006, 0.112, 0.062),
        (-0.035, 0.112, 0.061),
        (-0.058, 0.103, 0.057),
        (-0.067, 0.096, 0.050),
        (-0.062, 0.087, 0.043),
    ]

    def shape(x):
        return math.copysign(abs(x) ** 0.75, x)

    def ring(i, a):
        x, w, h = rows[i]
        y = w * shape(math.cos(a))
        return centre + Vector((x - 0.22 * y, s * y, h * shape(math.sin(a)) + 0.053 * y))

    for j in range(2):
        angles = [math.pi * (j + t) for t in steps(10)]
        m.grid(
            "Trim" if j else "Paint",
            list(range(6)),
            angles,
            ring,
            lambda u, v: (0.6 - u, s * math.cos(math.pi * (j + v)), math.sin(math.pi * (j + v))),
        )
        m.grid("GlassSeal", [5, 6, 7], angles, ring, (-1, 0, 0))
    m.patch(
        "DoorMirror",
        20,
        1,
        lambda u, v: (centre + Vector((-0.069, 0, 0))).lerp(ring(7, u * math.tau), v),
        (-1, 0, 0),
    )
    m.tube("Optic", [ring(2, t * 1.14) + Vector((0.003, 0.002 * s, 0)) for t in steps(7)], 0.005, 5)


def make():
    from avanta_ends import finish_ends

    body, ends = Skin(), Skin()
    doors = {i: Skin() for i in range(1, 5)}
    for s in (-1, 1):
        for start, end, i in [(BACK, LATCH, 0), (LATCH, POST, 3), (POST, HINGE, 1), (HINGE, FRONT, 0)]:
            side(doors[i + (s < 0)] if i else body, s, start, end, bool(i))
        mirror(doors[1 + (s < 0)], s)
        # Recessed rocker, fixed door seals and the inner edge of the opening.
        body.box("Trim", (0.09, s * 0.794, 0.188), (1.96, 0.102, 0.056))
        body.box("Seat", (0.09, s * 0.755, 0.267), (1.96, 0.061, 0.17))
        body.ribbon(
            "DarkChrome",
            [(x, s * (width(x, 0.241) + 0.003), 0.241) for x in [-0.859, -0.714, -0.38, 0.38, 0.84, 1.034]],
            (0, 0, 0.012),
            (0, s, 0),
        )
        body.tube(
            "DoorSeam",
            [bonnet(t, s * (0.88 - 0.173 * smooth(t))) + Vector((0, 0, 0.002)) for t in steps(21)],
            0.0035,
            5,
        )
    body.grid("Paint", steps(14), [math.sin(math.pi * (t - 0.5)) for t in steps(32)], bonnet, (0, 0, 1))
    body.tube(
        "DoorSeam", [bonnet(0.954, 0.707 * (2 * t - 1)) + Vector((0, 0, 0.002)) for t in steps(22)], 0.003, 5
    )
    # Filler door centred on the passenger-side rear wing.
    flap = []
    for t in steps(22):

        def corner(a):
            return math.copysign(abs(a) ** 0.43, a)

        x = -1.613 + 0.080 * corner(math.cos(t * math.tau))
        z = 0.799 + 0.067 * corner(math.sin(t * math.tau))
        flap.append((x, -width(x, z) - 0.003, z))
    body.tube("DoorSeam", flap, 0.003, 5)
    greenhouse(body, doors)
    body.box("Seat", (-0.48, 0, 0.359), (2.95, 1.53, 0.042))
    # Tuck the undertray into the valances. Keep it well inside the swept
    # volume of the front tyres at full steering lock.
    for k in (-1, 1):
        body.grid(
            "Trim",
            [math.sin(math.pi * (t - 0.5)) for t in steps(26)],
            [0, 1],
            lambda q, v: (cap(k, q, 0.211) + Vector((-k * 0.058, 0, -0.038))).lerp(
                Vector((k * 1.72, 0.71 * q, 0.255)), v
            ),
            (0, 0, -1),
        )
    for axle in AXLES:
        for s in (-1, 1):
            for dx in [-1, 1]:
                body.box("Trim", (axle + dx * (R + 0.03), s * 0.77, 0.259), (0.033, 0.164, 0.143))
    body.box("DoorTrim", (-1.663, 0, 0.841), (0.78, 1.448, 0.046))
    for x in [0.951, -1.996]:
        body.box("Seat", (x, 0, 0.627), (0.049, 1.492, 0.562))
    mount = finish_ends(body, ends, cap, cap_top, steps)
    root = body.build("estate")
    trim = ends.build("estate_street_trim")
    trim["headlamp"] = mount
    for i, mesh in doors.items():
        pivot = (HINGE if i < 3 else POST, (1 if i % 2 else -1) * (0.9070043 if i < 3 else 0.905373), 0)
        door = mesh.build("estate_door" + str(i), pivot)
        door.parent = root
    bpy.context.view_layer.update()
    objects = [root, *root.children, trim]
    bake_occlusion(objects)
    for obj in objects:
        # A door jamb can shade the last sample on the outside of a door.
        # Keep the seam narrow: the broad paint should carry the sky across it.
        mesh = obj.data
        shade = mesh.attributes["_CAVITY"].data
        painted = {
            i
            for face in mesh.polygons
            if mesh.materials[face.material_index].name == "Paint"
            for i in face.vertices
        }
        for i in painted:
            shade[i].value = max(0.92, shade[i].value)
    # Store the surface response in the portable asset, too. The game uses
    # the material names to select its existing car finishes.
    for mat in bpy.data.materials:
        if not mat.node_tree:
            continue
        p = mat.node_tree.nodes.get("Principled BSDF")
        if mat.name in ("Paint", "DoorPaint"):
            p.inputs["Roughness"].default_value = 0.31
            p.inputs["Metallic"].default_value = 0.28
        elif mat.name in ("Chrome", "DarkChrome", "DoorMirror", "DoorBright"):
            p.inputs["Metallic"].default_value = 0.72
            p.inputs["Roughness"].default_value = 0.26
        elif mat.name in ("Window", "RearWindow", "LensCover"):
            p.inputs["Roughness"].default_value = 0.16
            p.inputs["Alpha"].default_value = {"Window": 0.46, "RearWindow": 0.69, "LensCover": 0.1}[mat.name]
            mat.surface_render_method = "BLENDED"
        elif mat.name in ("RedLens", "Tail", "Lamp", "Optic", "ProjectorGlass"):
            p.inputs["Roughness"].default_value = 0.19
    return root


def export():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    make()
    out = HERE.parents[1] / "public" / "estate-street.glb"
    bpy.ops.export_scene.gltf(
        filepath=str(out),
        export_format="GLB",
        export_texcoords=False,
        export_normals=True,
        export_meshopt_compression_enable=True,
        export_meshopt_extension="EXT_meshopt_compression",
        export_attributes=True,
        export_extras=True,
        export_yup=True,
        export_animations=False,
        export_cameras=False,
        export_lights=False,
    )
    print(out, out.stat().st_size)


if __name__ == "__main__":
    export()
