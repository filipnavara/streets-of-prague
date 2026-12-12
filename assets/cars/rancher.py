"""Prairie Rancher. Crew cab, separate short bed and the game's 3.80 m axle spacing.
blender -b --factory-startup --python-exit-code 1 -P assets/cars/rancher.py
"""

import math
import sys
from pathlib import Path
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from coachwork import Skin, export, finish, glazing, side, side_windows, steps
from sedan_surfaces import curve, lerp, smooth
from rancher_ends import fascia

AXLES = (1.9, -1.9)
RADIUS, ARCH = 0.42, 0.481
FRONT, BACK = 2.634, -2.778
COWL, HINGE, POST, LATCH, CAB, BED = 1.542, 1.45, 0.30, -0.875, -0.992, -1.026
RAIL, FLOOR = 1.389, 0.847


def belt(x):
    return curve(
        [
            (BACK, RAIL),
            (BED, RAIL),
            (CAB, 1.384),
            (-0.54, 1.374),
            (0.33, 1.357),
            (0.664, 1.351),
            (0.963, 1.294),
            (1.392, 1.291),
            (COWL, 1.318),
            (2.12, 1.302),
            (2.485, 1.274),
            (FRONT, 1.239),
        ],
        x,
    )


def sill(x):
    return 0.377 + 0.082 * smooth((abs(x) - 2.17) / 0.398)


def width(x, z):
    # The long belt rib runs through both doors. A shallow pressed waist
    # sits between it and the rolled sill. Both ends flare over the tyres.
    h = (z - sill(x)) / (belt(x) - sill(x))
    w = curve(
        [
            (BACK, 0.962),
            (-2.436, 0.994),
            (-1.85, 0.999),
            (BED, 0.977),
            (CAB, 0.968),
            (-0.38, 0.974),
            (1.01, 0.977),
            (1.92, 0.999),
            (2.403, 0.982),
            (FRONT, 0.94),
        ],
        x,
    )
    w -= 0.062 * (1 - smooth(h / 0.161)) + 0.046 * smooth((h - 0.834) / 0.166) ** 1.56
    w += 0.011 * math.exp(-(((h - 0.806) / 0.045) ** 2)) - 0.009 * math.exp(-(((h - 0.482) / 0.262) ** 2))
    gap = min(math.hypot(x - a, z - RADIUS) for a in AXLES)
    w += 0.023 * math.exp(-(((gap - ARCH - 0.052) / 0.121) ** 2))
    w -= (
        0.013
        * smooth((x + 0.984) / 0.167)
        * smooth((1.423 - x) / 0.163)
        * smooth((h - 0.138) / 0.067)
        * (1 - smooth((h - 0.26) / 0.095))
    )
    return w


def cap(k, q, z, d=0):
    x = FRONT if k > 0 else BACK
    b = abs(q)
    if k > 0:
        l = curve(
            [
                (0.459, 0.194),
                (0.499, 0.238),
                (0.56, 0.299),
                (0.627, 0.316),
                (0.722, 0.309),
                (0.778, 0.271),
                (0.824, 0.246),
                (1.06, 0.237),
                (1.18, 0.225),
                (1.239, 0.181),
                (1.278, 0.145),
            ],
            z,
        )
        l -= (
            0.049
            * (1 - smooth((b - 0.527) / 0.112))
            * smooth((z - 0.743) / 0.064)
            * (1 - smooth((z - 1.144) / 0.082))
        )
        l -= (
            0.027
            * (1 - smooth((b - 0.521) / 0.102))
            * smooth((z - 0.479) / 0.062)
            * (1 - smooth((z - 0.588) / 0.084))
        )
    else:
        l = curve(
            [
                (0.459, 0.127),
                (0.524, 0.165),
                (0.614, 0.179),
                (0.691, 0.178),
                (0.732, 0.159),
                (0.752, 0.094),
                (0.816, 0.089),
                (0.924, 0.106),
                (1.073, 0.099),
                (1.247, 0.114),
                (1.329, 0.117),
                (RAIL, 0.093),
            ],
            z,
        )
        l -= (
            0.068
            * (1 - smooth((b - 0.286) / 0.114))
            * smooth((z - 0.442) / 0.089)
            * (1 - smooth((z - 0.689) / 0.059))
        )
        l -= (
            0.044
            * (1 - smooth((b - 0.635 + 0.052 * ((z - 1.026) / 0.152) ** 4) / 0.094))
            * smooth((z - 0.879) / 0.043)
            * (1 - smooth((z - 1.127) / 0.044))
        )
        # A small land in the pressing carries the badge.
        l += 0.019 * (1 - smooth((math.hypot(b, (z - 1.08) * 1.76) - 0.086) / 0.048))
        l -= (
            0.032
            * (1 - smooth((b - 0.127) / 0.068))
            * smooth((z - 1.173) / 0.046)
            * (1 - smooth((z - 1.258) / 0.052))
        )
    turn = math.sqrt(max(0, 1 - b**6))
    return Vector((x + k * (l * turn + d * (0.18 + 0.82 * turn)), q * (width(x, z) + d * b * b), z))


def bonnet(t, q):
    mid = 1 - q * q
    x = lerp(COWL, FRONT, t)
    ridge = math.exp(-(((abs(q) - lerp(0.734, 0.592, t)) / 0.067) ** 2))
    raised = 1 - smooth((abs(q) - lerp(0.608, 0.467, t)) / 0.103)
    z = belt(x) + (0.036 + 0.013 * math.sin(math.pi * t)) * mid
    z += (0.038 * raised + 0.022 * ridge) * math.sin(math.pi * t) ** 0.66
    end = cap(1, q, belt(FRONT) + 0.036 * mid)
    return Vector((x + lerp(0.089 * mid, end.x - FRONT, t), lerp(q * width(x, belt(x)), end.y, t**4), z))


def roof(t, q):
    x = lerp(0.812, -0.874, t)
    w = curve([(0, 0.751), (0.146, 0.801), (0.43, 0.829), (0.78, 0.821), (1, 0.774)], t)
    z = curve([(0, 1.822), (0.139, 1.87), (0.383, 1.891), (0.75, 1.894), (0.934, 1.872), (1, 1.836)], t)
    return Vector(
        (
            x + (0.091 * (1 - t) ** 4 - 0.044 * t**4) * (1 - q * q),
            q * w,
            z + 0.041 * (1 - q**10) + 0.014 * (1 - q * q),
        )
    )


def screen(k, q, v):
    a = bonnet(0, q) if k > 0 else Vector((CAB, q * width(CAB, belt(CAB)), belt(CAB)))
    return a.lerp(roof(0 if k > 0 else 1, q), v) + Vector((0.026 * k * (1 - q * q), 0.014 * q, 0)) * math.sin(
        math.pi * v
    )


def mirrors(door, s):
    p = Vector((1.265, 1.115 * s, 1.422))
    door.tube(
        "Trim", [(1.323, 0.927 * s, 1.267), (1.288, 1.028 * s, 1.31), (1.276, 1.083 * s, 1.391)], 0.034, 8
    )

    def ring(a, i):
        def soft(k):
            return math.copysign(abs(k) ** 0.48, k)

        x, w, h = [
            (0.084, 0.061, 0.039),
            (0.06, 0.12, 0.079),
            (0.015, 0.14, 0.094),
            (-0.058, 0.139, 0.092),
            (-0.078, 0.127, 0.083),
            (-0.069, 0.114, 0.072),
        ][i]
        y = w * soft(math.cos(a))
        return p + Vector((x - 0.195 * y, s * y, h * soft(math.sin(a))))

    angles = [math.tau * t for t in steps(16)]
    for mat, start, end in [("DoorPaint", 0, 2), ("Trim", 2, 4), ("RubStrip", 4, 5)]:
        door.grid(
            mat,
            angles,
            list(range(start, end + 1)),
            ring,
            lambda u, v: (0.35 if not start else -0.32, s * math.cos(u * math.tau), math.sin(u * math.tau)),
        )
    for i, mat, dx in [(0, "DoorPaint", 0.088), (5, "DoorMirror", -0.073)]:
        door.grid(
            mat,
            angles,
            [0.001, 1],
            lambda a, v: (p + Vector((dx, 0, 0))).lerp(ring(a, i), v),
            (1 if i == 0 else -1, 0, 0),
        )
    door.tube("Optic", [ring(-0.14 + t * 0.723, 1) + Vector((0.006, 0, 0)) for t in steps(6)], 0.007, 5)


def cab(body, doors):
    body.patch("Paint", 17, 20, lambda t, v: roof(t, 2 * v - 1), (0, 0, 1))
    body.patch("Seat", 8, 8, lambda t, v: roof(t, 2 * v - 1) - Vector((0, 0, 0.032)), (0, 0, -1))
    for k in (-1, 1):
        glazing(
            body,
            lambda u, v: screen(k, 2 * u - 1, v),
            (0.064, 0.064, 0.071, 0.089) if k > 0 else (0.089, 0.089, 0.073, 0.131),
            (k, 0, 1.17 if k > 0 else 0.19),
            ("GlassSeal", "Paint", "Paint", "Paint"),
            "Window" if k > 0 else "RearWindow",
            18,
        )
    for a, b in [(0.794, -0.047), (-0.113, -0.819)]:
        body.tube(
            "Trim",
            [screen(1, lerp(a, b, t), 0.126 + 0.039 * t) + Vector((0.005, 0, 0.004)) for t in steps(10)],
            0.011,
            5,
        )
    body.patch(
        "GlassSeal",
        4,
        2,
        lambda u, v: screen(1, (u - 0.5) * 0.216, 0.79 + 0.128 * v) - Vector((0.014, 0, 0)),
        (1, 0, 1),
    )
    # A sliding centre pane, with a combined high stop and bed light above.
    for s in (-1, 1):
        body.tube("GlassSeal", [screen(-1, 0.287 * s, 0.076 + 0.795 * v) for v in steps(5)], 0.014, 6)
    for mat, a, b in [("RedLens", -0.205, 0.205), ("Optic", -0.288, -0.211), ("Optic", 0.211, 0.288)]:
        body.patch(
            mat,
            8,
            2,
            lambda u, v: screen(-1, lerp(a, b, u), 0.893 + 0.073 * v) - Vector((0.009, 0, 0)),
            (-1, 0, 0),
        )
    for s in (-1, 1):
        spans = [(COWL, HINGE, 0, 0.019), (HINGE, POST, 0.019, 0.324), (POST, LATCH, 0.324, 0.941)]
        side_windows(body, doors, s, spans, belt, width, roof, bow=0.014)

        def pillar(u, v):
            x = lerp(LATCH, CAB, u)
            p = Vector((x, s * width(x, belt(x)), belt(x))).lerp(roof(lerp(0.941, 1, u), s), v)
            return p + Vector((0, s * 0.014 * math.sin(math.pi * v), 0))

        body.patch("Paint", 4, 9, pillar, (0, s, 0.19))
        body.tube("DoorSeam", [pillar(0, t) + Vector((0, 0.003 * s, 0)) for t in steps(7)], 0.004, 5)
        body.tube("Trim", [roof(t, 0.93 * s) + Vector((0, 0, 0.004)) for t in steps(16)], 0.009, 5)
        body.box("DoorTrim", (POST, 0.864 * s, 0.879), (0.09, 0.077, 0.968))
        mirrors(doors[1 + (s < 0)], s)
    # Back of the cab is separate from the forward wall of the bed.
    body.patch(
        "Paint",
        10,
        8,
        lambda u, v: (
            CAB,
            (2 * u - 1) * width(CAB, lerp(sill(CAB), belt(CAB), v)),
            lerp(sill(CAB), belt(CAB), v),
        ),
        (-1, 0, 0),
    )
    body.box("Seat", (0.188, 0, 0.743), (2.396, 1.788, 0.042))
    body.box("Seat", (1.424, 0, 1.041), (0.05, 1.773, 0.556))


def box(body):
    # A sprayed liner, pressed longitudinal ribs and two full wheel tubs.
    front, rear = -1.108, -2.776
    body.box("DoorTrim", ((front + rear) / 2, 0, FLOOR - 0.029), (front - rear, 1.731, 0.058))
    for i in range(-7, 8):
        y = i * 0.106
        body.grid(
            "RubStrip",
            [rear + 0.035, rear + 0.085, front - 0.085, front - 0.035],
            [(-0.031, 0), (-0.023, 0.019), (0.023, 0.019), (0.031, 0)],
            lambda x, p: (x, y + p[0], FLOOR + (0.001 if x < rear + 0.052 or x > front - 0.052 else p[1])),
            (0, 0, 1),
        )
    for end, sign in [(front, -1), (rear, 1)]:
        body.box("DoorTrim", (end - 0.014 * sign, 0, (RAIL + FLOOR) / 2), (0.028, 1.696, RAIL - FLOOR))
    body.box("Trim", (-1.069, 0, RAIL), (0.088, 1.786, 0.027))
    for s in (-1, 1):
        body.box("DoorTrim", (-1.914, s * 0.874, (RAIL + FLOOR) / 2), (1.747, 0.066, RAIL - FLOOR))
        body.box("Trim", (-1.906, s * 0.893, RAIL + 0.004), (1.755, 0.131, 0.028))
        # Fold the outer wall back to the liner along the black rail cap.
        body.patch(
            "RubStrip",
            18,
            2,
            lambda u, v: (
                lerp(BED, BACK, u),
                s * lerp(0.836, width(lerp(BED, BACK, u), RAIL), v),
                RAIL + 0.013 - 0.011 * v,
            ),
            (0, 0, 1),
        )
        for x in [-1.226, -2.663]:
            body.box("DoorTrim", (x, s * 0.903, RAIL + 0.019), (0.092, 0.048, 0.007))
            body.box("Trim", (x, s * 0.903, RAIL + 0.023), (0.061, 0.026, 0.004))

        def tub(t, v):
            x = AXLES[1] + 0.478 * (2 * t - 1)
            z = FLOOR + 0.205 * (1 - (2 * t - 1) ** 2) ** 1.21
            return (x, s * lerp(0.637, 0.857, v), z - 0.045 * (1 - v) ** 6)

        body.patch("RubStrip", 16, 4, tub, (0, 0, 1))
        body.patch(
            "DoorTrim", 16, 1, lambda u, v: (tub(u, 0)[0], s * 0.637, lerp(FLOOR, tub(u, 0)[2], v)), (0, -s, 0)
        )
        for x in [-1.209, -2.706]:
            body.tube(
                "DarkChrome",
                [
                    (x + 0.037 * math.cos(t * math.pi), s * 0.831, 0.937 + 0.053 * math.sin(t * math.pi))
                    for t in steps(8)
                ],
                0.007,
                5,
            )
    body.patch(
        "Paint",
        8,
        8,
        lambda u, v: (BED, (2 * u - 1) * width(BED, lerp(sill(BED), RAIL, v)), lerp(sill(BED), RAIL, v)),
        (1, 0, 0),
    )
    body.box("DoorTrim", (-1.923, 0, 0.776), (1.723, 1.697, 0.115))


def make():
    body, ends = Skin(), Skin()
    doors = {j: Skin() for j in range(1, 5)}
    for s in (-1, 1):
        for a, b, n in [(BACK, BED, 0), (CAB, LATCH, 0), (LATCH, POST, 3), (POST, HINGE, 1), (HINGE, FRONT, 0)]:
            m = doors[n + (s < 0)] if n else body
            side(
                m,
                s,
                a,
                b,
                bool(n),
                axles=AXLES,
                arch=ARCH,
                belt=belt,
                foot=sill,
                width=width,
                lining=0.891,
                radius=RADIUS,
                cladding=0.064,
                lift=0.427,
            )
            if n:
                m.box("DoorTrim", ((a + b) / 2, s * 0.878, 1.239), (b - a - 0.029, 0.045, 0.072))
                m.box("RubStrip", ((a + b) / 2, s * 0.868, 0.706), (b - a - 0.162, 0.082, 0.135))
                m.box("Trim", ((a + b) / 2, s * 0.856, 0.771), (b - a - 0.24, 0.058, 0.018))
        body.tube(
            "DoorSeam",
            [bonnet(t, s * (0.841 - 0.106 * t)) + Vector((0, 0, 0.003)) for t in steps(18)],
            0.004,
            5,
        )
        # Extruded running boards with individual tread pads and three brackets.
        body.box("Trim", (0.195, s * 0.991, 0.332), (2.569, 0.192, 0.064))
        body.box("DarkChrome", (0.195, s * 1.086, 0.329), (2.523, 0.018, 0.036))
        for x in [-0.336, 0.897]:
            body.box("RubStrip", (x, s * 0.999, 0.365), (0.968, 0.155, 0.018))
            for i in (-1, 0, 1):
                body.box("Trim", (x, s * (0.999 + 0.041 * i), 0.374), (0.89, 0.014, 0.006))
        for x in [-0.808, 0.18, 1.164]:
            body.box("Trim", (x, s * 0.892, 0.302), (0.083, 0.267, 0.062))
        body.box("Trim", (0.163, s * 0.878, 0.43), (2.494, 0.136, 0.115))
        body.box("Trim", (0, s * 0.636, 0.461), (4.961, 0.117, 0.218))
        for axle in AXLES:
            body.box("Trim", (axle, s * 0.476, 0.427), (0.165, 0.615, 0.134))
            for d in (-1, 1):
                x = axle + d * (ARCH + 0.022)
                body.patch(
                    "Trim",
                    1,
                    3,
                    lambda u, v: (
                        x,
                        s * lerp(0.667, width(x, lerp(sill(x), 0.461, v)) - 0.004, u),
                        lerp(sill(x), 0.461, v),
                    ),
                    (-d, 0, 0),
                )
    body.patch("Paint", 16, 34, lambda u, v: bonnet(u, 2 * v - 1), (0, 0, 1))
    body.tube(
        "DoorSeam", [bonnet(0.959, 0.735 * (2 * t - 1)) + Vector((0, 0, 0.002)) for t in steps(22)], 0.004, 5
    )
    body.tube(
        "DoorSeam",
        [
            (x, -width(x, z) - 0.003, z)
            for x, z in [
                (-1.217 + 0.087 * math.cos(t * math.tau), 1.118 + 0.087 * math.sin(t * math.tau))
                for t in steps(24)
            ]
        ],
        0.004,
        5,
    )
    cab(body, doors)
    box(body)
    mount = fascia(body, ends, cap, belt, width, sill, FRONT, BACK)
    return finish("pickup", body, ends, doors, mount, [(HINGE, 1.01004016), (POST, 0.812)])


if __name__ == "__main__":
    export("pickup", make)
