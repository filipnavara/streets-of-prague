"""Small five-door city car. X points forward, Y left, Z up.
blender -b --factory-startup --python-exit-code 1 -P assets/cars/pico.py
"""

import math
import sys
from pathlib import Path
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from coachwork import Skin, export, finish, glazing, mirror, screens, side, spoiler, steps
from sedan_surfaces import curve, lerp, smooth
from pico_ends import fascia

AXLES = (1.1, -1.22)
RADIUS, ARCH = 0.295, 0.329
FRONT, BACK = 1.495, -1.587
COWL, HINGE, POST, LATCH = 0.913, 0.72, -0.3, -1.17


def belt(x):
    return curve(
        [
            (BACK, 1.027),
            (-1.311, 1.035),
            (-0.95, 1.023),
            (-0.354, 0.994),
            (0.396, 0.955),
            (COWL, 0.936),
            (1.144, 0.896),
            (1.325, 0.842),
            (FRONT, 0.776),
        ],
        x,
    )


def foot(x):
    return 0.169 + 0.048 * smooth((abs(x) - 1.192) / 0.307)


def width(x, z):
    # The shoulder swells over each wheel. A wide, shallow draw on the
    # lower doors leaves one clean light line from sill to sill.
    w = curve(
        [
            (BACK, 0.765),
            (-1.397, 0.798),
            (-1.126, 0.809),
            (-0.603, 0.804),
            (0.195, 0.801),
            (0.994, 0.81),
            (1.279, 0.793),
            (FRONT, 0.744),
        ],
        x,
    )
    h = (z - foot(x)) / (belt(x) - foot(x))
    w -= 0.059 * (1 - smooth(h / 0.211)) + 0.065 * smooth((h - 0.783) / 0.217) ** 1.39
    w += 0.006 * math.exp(-(((h - 0.803) / 0.065) ** 2)) - 0.009 * math.exp(-(((h - 0.472) / 0.281) ** 2))
    draw = smooth((x + 0.86) / 0.218) * smooth((0.782 - x) / 0.194)
    w -= draw * 0.021 * smooth((h - 0.141) / 0.079) * (1 - smooth((h - 0.25 + 0.053 * x) / 0.207))
    gap = min(math.hypot(x - a, z - RADIUS) for a in AXLES)
    return w + 0.015 * math.exp(-(((gap - ARCH - 0.028) / 0.084) ** 2))


def crown(k, q):
    return belt(FRONT if k > 0 else BACK) + (-0.062 if k > 0 else -0.019) * (1 - q * q)


def cap(k, q, z, d=0):
    x = FRONT if k > 0 else BACK
    b = abs(q)
    if k > 0:
        l = curve(
            [
                (0.187, 0.238),
                (0.22, 0.263),
                (0.278, 0.252),
                (0.342, 0.273),
                (0.418, 0.304),
                (0.509, 0.302),
                (0.584, 0.28),
                (0.647, 0.252),
                (0.698, 0.21),
                (0.746, 0.176),
                (0.79, 0.114),
            ],
            z,
        )
        l -= (
            0.018
            * (1 - smooth((b - 0.367) / 0.117))
            * smooth((z - 0.547) / 0.051)
            * (1 - smooth((z - 0.653) / 0.066))
        )
        l -= (
            0.024
            * smooth((b - 0.473) / 0.182)
            * (1 - smooth((b - 0.898) / 0.082))
            * smooth((z - 0.242) / 0.059)
            * (1 - smooth((z - 0.332) / 0.061))
        )
    else:
        l = curve(
            [
                (0.184, 0.138),
                (0.248, 0.187),
                (0.32, 0.204),
                (0.397, 0.21),
                (0.526, 0.206),
                (0.589, 0.211),
                (0.61, 0.207),
                (0.632, 0.159),
                (0.652, 0.157),
                (0.73, 0.151),
                (0.881, 0.147),
                (1.036, 0.112),
            ],
            z,
        )
        # The number plate sits low in the bumper. The hatch above it is
        # broad and gently bowed, with the latch just below the glass.
        l -= (
            0.047
            * (1 - smooth((b - 0.362) / 0.153))
            * smooth((z - 0.305) / 0.059)
            * (1 - smooth((z - 0.487) / 0.053))
        )
        handle = smooth((z - 0.667) / 0.028) * (1 - smooth((z - 0.709) / 0.024))
        l -= 0.027 * handle * (1 - smooth((b - 0.074) / 0.078))
    turn = math.sqrt(max(0, 1 - b**3.8))
    slope = (width(x, z) - width(x - k * 0.003, z)) / 0.003
    bend = (0.232 if k > 0 else 0.166) * max(-0.218, min(0.04, slope)) * turn * b**6
    return Vector((x + k * (l * turn + d * (0.22 + 0.78 * turn)), q * (width(x, z) + bend + d * b * b), z))


def bonnet(t, q):
    x = lerp(COWL, FRONT, t)
    outer = cap(1, q, crown(1, q))
    mid = 1 - q * q
    ridge = math.exp(-(((abs(q) - lerp(0.729, 0.418, t)) / 0.138) ** 2))
    z = belt(x) + mid * lerp(0.036, -0.062, t**2) + 0.016 * math.sin(math.pi * t) * ridge
    return Vector((x + lerp(0.098 * mid, outer.x - FRONT, t), lerp(q * width(x, belt(x)), outer.y, t**4), z))


def roof(t, q):
    x = lerp(0.104, -1.326, t)
    w = curve([(0, 0.582), (0.228, 0.639), (0.48, 0.65), (0.829, 0.636), (1, 0.596)], t)
    z = curve([(0, 1.356), (0.156, 1.399), (0.348, 1.423), (0.684, 1.425), (0.851, 1.418), (1, 1.392)], t)
    return Vector(
        (
            x + (0.129 * (1 - t) ** 4 - 0.042 * t**4) * (1 - q * q),
            q * w,
            z + 0.028 * (1 - q**8) + 0.018 * (1 - q * q),
        )
    )


def screen(k, q, v):
    a = bonnet(0, q) if k > 0 else cap(-1, q, crown(-1, q))
    return a.lerp(roof(0 if k > 0 else 1, q), v) + Vector((0.039 * k * (1 - q * q), q * 0.022, 0)) * math.sin(
        math.pi * v
    )


def cabin(body, doors):
    screens(body, screen, rake=(1.56, 0.711))
    body.patch("Paint", 17, 16, lambda t, u: roof(t, 2 * u - 1), (0, 0, 1))
    body.patch("Seat", 8, 6, lambda t, u: roof(t, 2 * u - 1) - Vector((0, 0, 0.03)), (0, 0, -1))
    # The rear opening is almost square and the short fixed sail wraps
    # round to the corners of the tall tailgate.
    spans = [
        (COWL, HINGE, 0, 0.037),
        (HINGE, POST, 0.037, 0.319),
        (POST, LATCH, 0.319, 0.823),
        (LATCH, BACK, 0.823, 1),
    ]
    for s in (-1, 1):
        for j, (a, b, ta, tb) in enumerate(spans):

            def pane(u, v):
                x = lerp(a, b, u)
                p = Vector((x, s * width(x, belt(x)), belt(x))).lerp(roof(lerp(ta, tb, u), s), v)
                p.y += s * 0.022 * math.sin(math.pi * v)
                # Round the trailing corner above the latch, carrying the
                # same curve into the adjoining painted pillar.
                if j >= 2:
                    p.x -= 0.036 * math.sin(math.pi * v) * (u if j == 2 else 1 - u) ** 2
                return p

            out = (0, s, 0.289)
            if j in (0, 3):
                body.patch("Paint", 4 if j == 0 else 8, 9, pane, out)
                continue
            door = doors[2 * j - 1 + (s < 0)]
            mats = (
                "GlassSeal",
                "Paint",
                "Paint" if j == 1 else "GlassSeal",
                "Paint" if j == 2 else "GlassSeal",
            )
            glazing(
                door,
                pane,
                (0.061, 0.047, 0.045, 0.069) if j == 1 else (0.059, 0.071, 0.044, 0.068),
                out,
                mats,
                "Window" if j == 1 else "RearWindow",
                10,
            )
            door.tube("GlassSeal", [pane(t, 0.039) + Vector((0, s * 0.005, 0)) for t in steps(11)], 0.006, 5)
            if j == 1:
                door.patch(
                    "GlassSeal",
                    4,
                    3,
                    lambda u, v: (
                        pane(0.061 + 0.183 * u * (1 - v), 0.047 + 0.433 * v) + Vector((0, s * 0.004, 0))
                    ),
                    out,
                )
                body.tube(
                    "DoorTrim", [pane(1, t) - Vector((0, s * 0.047, 0.031 * t**3)) for t in steps(6)], 0.038, 7
                )
            else:
                door.ellipsoid(
                    "GlassSeal",
                    Vector(pane(0.855, 0.259)) + Vector((0, s * 0.003, 0)),
                    (0.019, 0.007, 0.019),
                    9,
                    4,
                )
        body.box("DoorTrim", (POST, s * 0.675, 0.619), (0.079, 0.063, 0.742))
        body.tube("RubStrip", [roof(t, s * 0.925) + Vector((0, 0, 0.003)) for t in steps(16)], 0.005, 5)
    spoiler(body, roof, depth=0.084)
    antenna = roof(0.819, 0)
    body.ellipsoid("Trim", antenna, (0.051, 0.032, 0.024), 12, 4)
    body.tube("Trim", [antenna, antenna + Vector((-0.093, 0, 0.125))], 0.005, 6)


def make():
    body, ends = Skin(), Skin()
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
                lining=0.694,
                radius=RADIUS,
                lift=0.021,
            )
        mirror(doors[1 + (s < 0)], s, (0.533, 0.863, 1.019))
        body.box("Trim", (-0.06, s * 0.719, 0.183), (1.67, 0.074, 0.05))
        body.box("Seat", (-0.06, s * 0.671, 0.268), (1.658, 0.065, 0.178))
        body.tube(
            "DoorSeam",
            [bonnet(t, s * (0.862 - 0.373 * smooth(t))) + Vector((0, 0, 0.003)) for t in steps(17)],
            0.0035,
            5,
        )
        for axle in AXLES:
            for d in (-1, 1):
                # Continue the arch return down to the actual edge of the sill.
                def liner(u, v):
                    x = axle + d * (ARCH + 0.019 * (1 - v) + 0.009 * u)
                    z = lerp(foot(x), RADIUS + 0.012, v)
                    return (x, s * (width(x, z) - 0.009 - 0.137 * u), z)

                body.patch("Trim", 1, 4, liner, (-d, 0, 0))
        for end, axle, z in [(FRONT, AXLES[0], 0.557), (BACK, AXLES[1], 0.639)]:
            guide = []
            for t in steps(6):
                h = z - 0.061 * t
                span = math.sqrt(max(0, (ARCH + 0.028) ** 2 - (h - RADIUS) ** 2))
                x = lerp(end, axle + math.copysign(span, end), t)
                guide.append((x, s * (width(x, h) + 0.004), h))
            body.tube("DoorSeam", guide, 0.003, 5)
    body.grid("Paint", steps(14), [math.sin(math.pi * (t - 0.5)) for t in steps(32)], bonnet, (0, 0, 1))
    body.tube(
        "DoorSeam", [bonnet(0.959, 0.491 * (2 * t - 1)) + Vector((0, 0, 0.003)) for t in steps(21)], 0.0035, 5
    )

    def flap(t):
        x, z = -1.32 + 0.067 * math.cos(math.tau * t), 0.765 + 0.067 * math.sin(math.tau * t)
        return x, -width(x, z) - 0.003, z

    body.tube("DoorSeam", [flap(t) for t in steps(20)], 0.003, 5)
    cabin(body, doors)
    body.box("Seat", (-0.399, 0, 0.346), (2.12, 1.357, 0.046))
    body.box("DoorTrim", (-1.416, 0, 0.886), (0.338, 1.286, 0.046))
    for x in [0.711, -1.526]:
        body.box("Seat", (x, 0, 0.627), (0.049, 1.309, 0.557))
    head = fascia(body, ends, cap, crown)
    return finish("mini", body, ends, doors, head, [(HINGE, 0.82260734), (POST, 0.82137346)])


if __name__ == "__main__":
    export("mini", make)
