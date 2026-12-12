"""Five-door city hatch. X forward, Y left, Z up. Dimensions in metres.
blender -b --factory-startup --python-exit-code 1 -P assets/cars/vima.py
"""

import math
import sys
from pathlib import Path
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from coachwork import Skin, export, finish, glazing, mirror, side, steps
from sedan_surfaces import curve, lerp, smooth
from vima_ends import ends

AXLES = (1.15, -1.27)
ARCH = 0.346
FRONT, BACK = 1.558, -1.682
COWL, HINGE, POST, LATCH = 0.798, 0.67, -0.43, -1.22


def belt(x):
    return curve(
        [
            (BACK, 1.027),
            (-1.43, 1.022),
            (-0.98, 0.993),
            (POST, 0.966),
            (0.36, 0.937),
            (COWL, 0.925),
            (1.24, 0.879),
            (1.434, 0.824),
            (FRONT, 0.779),
        ],
        x,
    )


def foot(x):
    return 0.183 + 0.033 * smooth((abs(x) - 1.27) / 0.28)


def width(x, z):
    # A shallow straight-sided pressing with a hard, rising crease below the handles.
    # The outer stamping swells over each wheel before the shoulder turns into the glass.
    w = curve(
        [
            (BACK, 0.825),
            (-1.42, 0.854),
            (-1.17, 0.862),
            (-0.58, 0.85),
            (0.42, 0.851),
            (1.115, 0.86),
            (1.365, 0.853),
            (FRONT, 0.815),
        ],
        x,
    )
    h = (z - foot(x)) / (belt(x) - foot(x))
    w -= 0.057 * (1 - smooth(h / 0.193)) + 0.068 * smooth((h - 0.812) / 0.188) ** 1.39
    w += 0.011 * math.exp(-(((h - 0.789) / 0.045) ** 2)) - 0.009 * math.exp(-(((h - 0.477) / 0.198) ** 2))
    draw = smooth((x + 0.93) / 0.22) * smooth((0.825 - x) / 0.26)
    w -= draw * (0.018 * smooth((h - 0.112) / 0.078) * (1 - smooth((h - 0.255 + 0.051 * x) / 0.164)))
    gap = min(math.hypot(x - a, z - 0.31) for a in AXLES)
    return w + 0.015 * math.exp(-(((gap - ARCH - 0.028) / 0.067) ** 2))


def crown(k, q):
    # A very short rear deck rolls into the top of the tailgate.
    return belt(FRONT if k > 0 else BACK) + (-0.054 if k > 0 else 0.015) * (1 - q * q)


def cap(k, q, z, d=0):
    x = FRONT if k > 0 else BACK
    b = abs(q)
    if k > 0:
        l = curve(
            [
                (0.173, 0.337),
                (0.219, 0.365),
                (0.287, 0.32),
                (0.337, 0.335),
                (0.384, 0.381),
                (0.46, 0.392),
                (0.525, 0.377),
                (0.604, 0.34),
                (0.68, 0.311),
                (0.728, 0.26),
                (0.79, 0.194),
            ],
            z,
        )
        l -= (
            0.029
            * (1 - smooth((b - 0.402) / 0.15))
            * smooth((z - 0.504) / 0.05)
            * (1 - smooth((z - 0.656) / 0.045))
        )
        l -= (
            0.031
            * smooth((b - 0.47) / 0.19)
            * (1 - smooth((b - 0.878) / 0.085))
            * smooth((z - 0.22) / 0.055)
            * (1 - smooth((z - 0.32) / 0.069))
        )
    else:
        l = curve(
            [
                (0.186, 0.154),
                (0.25, 0.213),
                (0.318, 0.226),
                (0.399, 0.232),
                (0.478, 0.233),
                (0.531, 0.239),
                (0.549, 0.237),
                (0.565, 0.194),
                (0.575, 0.19),
                (0.63, 0.183),
                (0.77, 0.179),
                (0.861, 0.189),
                (0.924, 0.19),
                (1.047, 0.139),
            ],
            z,
        )
        recess = smooth((z - 0.625) / 0.064) * (1 - smooth((z - 0.791) / 0.059))
        l -= 0.044 * recess * (1 - smooth((b - 0.35) / 0.194))
        l += 0.012 * math.exp(-(((z - 0.895) / 0.029) ** 2)) * (1 - b**6)
    turn = math.sqrt(max(0, 1 - b**4))
    tangent = (width(x, z) - width(x - k * 0.003, z)) / 0.003
    extend = (0.305 if k > 0 else 0.24) * max(-0.19, min(0.03, tangent)) * turn * b**7
    return Vector((x + k * (l * turn + d * (0.22 + 0.78 * turn)), q * (width(x, z) + extend + d * b * b), z))


def bonnet(t, q):
    x = lerp(COWL, FRONT, t)
    outer = cap(1, q, crown(1, q))
    # Two crisp ridges fan out from the nose, leaving a broad clear centre.
    mid = 1 - q * q
    crease = math.exp(-(((abs(q) - lerp(0.706, 0.327, t)) / 0.095) ** 2))
    h = belt(x) + mid * lerp(0.034, -0.054, t**1.85)
    h += math.sin(math.pi * t) * (0.025 * crease + 0.010 * mid * (1 - smooth((abs(q) - 0.21) / 0.1)))
    return Vector((x + lerp(0.107 * mid, outer.x - FRONT, t), lerp(q * width(x, belt(x)), outer.y, t**4), h))


def roof(t, q):
    x = lerp(-0.006, -1.31, t)
    w = curve([(0, 0.607), (0.23, 0.66), (0.51, 0.68), (0.84, 0.655), (1, 0.622)], t)
    z = curve([(0, 1.318), (0.18, 1.374), (0.37, 1.394), (0.62, 1.393), (0.85, 1.378), (1, 1.355)], t)
    return Vector(
        (
            x + (0.131 * (1 - t) ** 4 - 0.042 * t**4) * (1 - q * q),
            q * w,
            z + 0.033 * (1 - q**8) + 0.018 * (1 - q * q),
        )
    )


def screen(k, q, v):
    a = bonnet(0, q) if k > 0 else cap(-1, q, crown(-1, q))
    end = roof(0 if k > 0 else 1, q)
    return a.lerp(end, v) + Vector((0.032 * k * (1 - q * q), 0.019 * q, 0)) * math.sin(math.pi * v)


def cabin(body, doors):
    body.patch("Paint", 17, 16, lambda t, u: roof(t, 2 * u - 1), (0, 0, 1))
    body.patch("Seat", 9, 7, lambda t, u: roof(t, 2 * u - 1) - Vector((0, 0, 0.032)), (0, 0, -1))
    for k in (-1, 1):
        normal = (k, 0, 1.58 if k > 0 else 0.9)
        glazing(
            body,
            lambda u, v: screen(k, 2 * u - 1, v),
            (0.044, 0.044, 0.068, 0.07) if k > 0 else (0.069, 0.069, 0.061, 0.071),
            normal,
            ("GlassSeal", "GlassSeal", "Paint", "Paint"),
            "Window" if k > 0 else "RearWindow",
            18,
        )

        def on(q, v, lift=0.002):
            return screen(k, q, v) + Vector(normal).normalized() * lift

        for a, b in [(0.755, -0.033), (-0.096, -0.825)] if k > 0 else [(0.017, 0.564)]:
            body.tube("Trim", [on(lerp(a, b, u), 0.113 + 0.038 * u) for u in steps(9)], 0.009, 5)
            body.tube(
                "RubStrip", [on(lerp(a, (a + b) / 2, u), 0.05 + 0.084 * u, 0.011) for u in steps(5)], 0.008, 5
            )
        if k < 0:
            body.ellipsoid("Trim", on(0.03, 0.065, 0.014), (0.021, 0.027, 0.02), 10, 5)

    # A deep body-coloured C pillar with an inset quarter-light in the rear
    # door, unlike the long, separate luggage-compartment window on the estate.
    spans = [
        (COWL, HINGE, 0, 0.025),
        (HINGE, POST, 0.025, 0.366),
        (POST, LATCH, 0.366, 0.846),
        (LATCH, BACK, 0.846, 1),
    ]
    for s in (-1, 1):
        for j, (front, back, a, b) in enumerate(spans):
            m = doors[2 * j - 1 + (s < 0)] if j in (1, 2) else body

            def pane(u, v):
                x = lerp(front, back, u)
                p = Vector((x, s * width(x, belt(x)), belt(x)))
                return p.lerp(roof(lerp(a, b, u), s), v) + Vector((0, s * 0.019 * math.sin(math.pi * v), 0))

            out = (0, s, 0.37)
            if j in (0, 3):
                m.patch("Paint", 4 if j == 0 else 8, 9, pane, out)
                continue
            frame = (
                "GlassSeal",
                "Paint",
                "Paint" if j == 1 else "GlassSeal",
                "Paint" if j == 2 else "GlassSeal",
            )
            glazing(
                m,
                pane,
                (0.061, 0.051, 0.041, 0.065) if j == 1 else (0.059, 0.062, 0.041, 0.064),
                out,
                frame,
                "Window" if j == 1 else "RearWindow",
                11,
            )
            m.tube("DarkChrome", [pane(t, 0.037) + Vector((0, s * 0.006, 0)) for t in steps(12)], 0.006, 5)
            if j == 1:
                m.patch(
                    "GlassSeal",
                    4,
                    3,
                    lambda u, v: (
                        pane(0.061 + 0.208 * u * (1 - v), 0.04 + 0.392 * v) + Vector((0, s * 0.004, 0))
                    ),
                    out,
                )
                body.tube("DoorTrim", [pane(1, t) - Vector((0, s * 0.05, 0)) for t in steps(6)], 0.043, 8)
            else:
                m.patch(
                    "GlassSeal",
                    1,
                    7,
                    lambda u, v: (
                        pane(0.756 + 0.042 * u + 0.04 * v, lerp(0.043, 0.934, v)) + Vector((0, s * 0.002, 0))
                    ),
                    out,
                )
        body.box("DoorTrim", (POST, s * 0.729, 0.595), (0.084, 0.066, 0.769))
        # Rain channel follows the curve of the roof under a narrow rubber strip.
        body.tube("RubStrip", [roof(t, s * 0.897) + Vector((0, 0, 0.002)) for t in steps(18)], 0.006, 5)

    def lip(q, v):
        return roof(1, q) + Vector((-0.131 * (1 - 0.59 * q**4) * v, 0, -0.013 * v * v))

    qs = [2 * t - 1 for t in steps(18)]
    body.grid("Paint", qs, [0, 0.55, 1], lip, (0, 0, 1))
    body.grid("Trim", qs, [0, 1], lambda q, v: lip(q, v) - Vector((0, 0, 0.024)), (0, 0, -1))
    for s in (-1, 1):
        body.patch("Trim", 1, 1, lambda u, v: lip(s, u) - Vector((0, 0, 0.024 * v)), (0, s, 0))
    body.grid("Paint", qs, [0, 1], lambda q, v: lip(q, 1) - Vector((0, 0, 0.024 * v)), (-1, 0, 0))
    body.patch(
        "RedLens",
        8,
        1,
        lambda u, v: lip(0.606 * (u - 0.5), 1) - Vector((0.004, 0, 0.004 + 0.015 * v)),
        (-1, 0, 0),
    )
    antenna = roof(0.827, 0)
    body.ellipsoid("Trim", antenna, (0.051, 0.032, 0.024), 12, 4)
    body.tube("Trim", [antenna, antenna + Vector((-0.124, 0, 0.113))], 0.005, 6)


def make():
    body, trim = Skin(), Skin()
    doors = {i: Skin() for i in range(1, 5)}
    for s in (-1, 1):
        for a, b, i in [(BACK, LATCH, 0), (LATCH, POST, 3), (POST, HINGE, 1), (HINGE, FRONT, 0)]:
            side(
                doors[i + (s < 0)] if i else body,
                s,
                a,
                b,
                bool(i),
                axles=AXLES,
                arch=ARCH,
                belt=belt,
                foot=foot,
                width=width,
                lining=0.747,
            )
        mirror(doors[1 + (s < 0)], s, (0.495, 0.92, 0.996))
        body.box("Trim", (-0.06, s * 0.755, 0.195), (1.646, 0.093, 0.05))
        body.box("Seat", (-0.06, s * 0.721, 0.26), (1.666, 0.072, 0.172))
        body.tube(
            "DoorSeam",
            [bonnet(t, s * (0.855 - 0.252 * smooth(t))) + Vector((0, 0, 0.003)) for t in steps(18)],
            0.0035,
            5,
        )
        for axle in AXLES:
            # Return the metal to the tub, including the bottom corners.
            # The fixed inner face stays behind the tyre when the door opens.
            for dx in [-1, 1]:
                x = axle + dx * (ARCH + 0.018)
                body.box("Trim", (x, s * 0.716, 0.257), (0.023, 0.141, 0.129))
                body.patch(
                    "Trim",
                    1,
                    2,
                    lambda u, v: (
                        x - dx * 0.008,
                        s * lerp(0.625, width(x, lerp(0.20, 0.312, v)) - 0.014, u),
                        lerp(0.20, 0.312, v),
                    ),
                    (-dx, 0, 0),
                )
        # The bumper shut lines continue along the wing to the arch trim.
        for end, axle, z in [(FRONT, AXLES[0], 0.539), (BACK, AXLES[1], 0.603)]:
            guide = []
            for t in steps(6):
                h = z - 0.055 * t
                span = math.sqrt(max(0, (ARCH + 0.028) ** 2 - (h - 0.31) ** 2))
                x = lerp(end, axle + math.copysign(span, end), t)
                guide.append((x, s * (width(x, h) + 0.003), h))
            body.tube("DoorSeam", guide, 0.003, 5)
    body.grid("Paint", steps(14), [math.sin(math.pi * (t - 0.5)) for t in steps(32)], bonnet, (0, 0, 1))
    body.tube(
        "DoorSeam", [bonnet(0.954, 0.604 * (2 * t - 1)) + Vector((0, 0, 0.003)) for t in steps(20)], 0.003, 5
    )

    # Filler flap centred just behind the right rear arch.
    def point(a):
        x, z = -1.426 + 0.069 * math.cos(a), 0.8 + 0.069 * math.sin(a)
        return (x, -width(x, z) - 0.003, z)

    body.tube("DoorSeam", [point(math.tau * t) for t in steps(20)], 0.003, 5)
    cabin(body, doors)
    body.box("Seat", (-0.444, 0, 0.352), (2.09, 1.46, 0.042))
    body.box("DoorTrim", (-1.402, 0, 0.86), (0.484, 1.404, 0.048))
    for x in [0.653, -1.623]:
        body.box("Seat", (x, 0, 0.629), (0.043, 1.434, 0.571))
    mount = ends(body, trim, cap, crown)
    return finish("hatch", body, trim, doors, mount, [(HINGE, 0.87311953), (POST, 0.87107545)])


if __name__ == "__main__":
    export("hatch", make)
