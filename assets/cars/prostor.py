"""A compact seven-seat family MPV, built around the standard MPV hinges and axles.
blender -b --factory-startup --python-exit-code 1 -P assets/cars/prostor.py
"""

import math
import sys
from pathlib import Path
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from coachwork import (
    lid_point,
    Skin,
    export,
    finish,
    mirror,
    panorama,
    screens,
    side,
    side_windows,
    spoiler,
    steps,
)
from sedan_surfaces import curve, lerp, smooth
from prostor_ends import fascia

AXLES = (1.35, -1.39)
RADIUS, ARCH = 0.33, 0.374
FRONT, BACK = 1.872, -1.988
COWL, HINGE, POST, LATCH = 1.252, 1.11, 0.01, -1.07


def belt(x):
    return curve(
        [
            (BACK, 1.096),
            (-1.697, 1.103),
            (-1.228, 1.086),
            (-0.504, 1.062),
            (0.265, 1.039),
            (0.939, 1.015),
            (COWL, 0.996),
            (1.54, 0.944),
            (1.731, 0.886),
            (FRONT, 0.817),
        ],
        x,
    )


def foot(x):
    return 0.18 + 0.048 * smooth((abs(x) - 1.5) / 0.37)


def width(x, z):
    # A level crease under the side glass and a tight lower fold which
    # falls away at the ends. Flat centres keep the doors visually tall.
    w = curve(
        [
            (BACK, 0.849),
            (-1.71, 0.884),
            (-1.33, 0.897),
            (-0.772, 0.89),
            (0.19, 0.89),
            (1.287, 0.897),
            (1.61, 0.881),
            (FRONT, 0.832),
        ],
        x,
    )
    h = (z - foot(x)) / (belt(x) - foot(x))
    w -= 0.048 * (1 - smooth(h / 0.161)) + 0.074 * smooth((h - 0.82) / 0.18) ** 1.39
    w += 0.009 * math.exp(-(((h - 0.811) / 0.038) ** 2)) - 0.009 * math.exp(-(((h - 0.524) / 0.31) ** 2))
    draw = smooth((x + 1.019) / 0.192) * smooth((0.99 - x) / 0.267)
    w -= draw * 0.022 * smooth((h - 0.117) / 0.092) * (1 - smooth((h - 0.221 + 0.033 * x) / 0.16))
    gap = min(math.hypot(x - a, z - RADIUS) for a in AXLES)
    return w + 0.015 * math.exp(-(((gap - ARCH - 0.028) / 0.089) ** 2))


def crown(k, q):
    return belt(FRONT if k > 0 else BACK) + (-0.062 if k > 0 else 0.012) * (1 - q * q)


def cap(k, q, z, d=0):
    x = FRONT if k > 0 else BACK
    b = abs(q)
    if k > 0:
        l = curve(
            [
                (0.193, 0.307),
                (0.251, 0.344),
                (0.289, 0.317),
                (0.352, 0.336),
                (0.426, 0.37),
                (0.49, 0.374),
                (0.551, 0.357),
                (0.621, 0.338),
                (0.706, 0.299),
                (0.769, 0.247),
                (0.827, 0.17),
            ],
            z,
        )
        l -= (
            0.027
            * (1 - smooth((b - 0.42) / 0.10))
            * smooth((z - 0.539) / 0.053)
            * (1 - smooth((z - 0.683) / 0.048))
        )
        l -= (
            0.027
            * smooth((b - 0.51) / 0.124)
            * (1 - smooth((b - 0.861) / 0.12))
            * smooth((z - 0.251) / 0.046)
            * (1 - smooth((z - 0.344) / 0.067))
        )
    else:
        l = curve(
            [
                (0.215, 0.154),
                (0.262, 0.212),
                (0.337, 0.222),
                (0.404, 0.226),
                (0.477, 0.232),
                (0.498, 0.232),
                (0.518, 0.184),
                (0.553, 0.18),
                (0.619, 0.149),
                (0.707, 0.145),
                (0.795, 0.169),
                (0.924, 0.172),
                (1.013, 0.145),
                (1.108, 0.104),
            ],
            z,
        )
        l -= (
            0.049
            * (1 - smooth((b - 0.359) / 0.211))
            * smooth((z - 0.54) / 0.073)
            * (1 - smooth((z - 0.695) / 0.089))
        )
        l += 0.014 * math.exp(-(((z - 0.94) / 0.063) ** 2)) * (1 - b**8)
    turn = math.sqrt(max(0, 1 - b**4))
    slope = (width(x, z) - width(x - k * 0.003, z)) / 0.003
    bend = (0.289 if k > 0 else 0.19) * max(-0.185, min(0.04, slope)) * turn * b**7
    return Vector((x + k * (l * turn + d * (0.22 + 0.78 * turn)), q * (width(x, z) + bend + d * b * b), z))


def bonnet(t, q):
    x = lerp(COWL, FRONT, t)
    outer = cap(1, q, crown(1, q))
    mid = 1 - q * q
    crease = math.exp(-(((abs(q) - lerp(0.755, 0.467, t)) / 0.096) ** 2))
    h = belt(x) + mid * lerp(0.033, -0.062, t**1.84) + 0.019 * math.sin(math.pi * t) * crease
    return lid_point(t, q, x, h, 0.107, FRONT, outer, belt, width)


def roof(t, q):
    # A forward header and a broad, long roof keep room over the third row.
    x = lerp(0.372, -1.772, t)
    w = curve([(0, 0.638), (0.195, 0.701), (0.521, 0.722), (0.822, 0.706), (1, 0.667)], t)
    # Keep both folded visors below the leading edge, including the outboard
    # corners where the roof falls away to the front pillars.
    z = curve(
        [(0, 1.533), (0.119, 1.57), (0.284, 1.589), (0.489, 1.598), (0.721, 1.587), (0.884, 1.556), (1, 1.517)],
        t,
    )
    return Vector(
        (
            x + (0.133 * (1 - t) ** 4 - 0.042 * t**4) * (1 - q * q),
            q * w,
            z + 0.029 * (1 - q**8) + 0.016 * (1 - q * q),
        )
    )


def screen(k, q, v):
    a = bonnet(0, q) if k > 0 else cap(-1, q, crown(-1, q))
    return a.lerp(roof(0 if k > 0 else 1, q), v) + Vector((0.037 * k * (1 - q * q), q * 0.017, 0)) * math.sin(
        math.pi * v
    )


def cabin(body, doors):
    screens(body, screen, rake=(1.7, 0.67))
    spans = [
        (COWL, HINGE, 0, 0.026),
        (HINGE, POST, 0.026, 0.188),
        (POST, LATCH, 0.188, 0.625),
        (LATCH, BACK, 0.625, 1),
    ]
    for s in (-1, 1):
        side_windows(body, doors, s, spans, belt, width, roof, bow=0.017, quarter=True)
        body.box("DoorTrim", (POST, s * 0.746, 0.654), (0.105, 0.066, 0.769))

        # Two individual folding seats behind the standard centre row. Only the
        # top of the backrest and the head restraint show above the luggage floor.
        def backrest(a, v):
            def rounded(t):
                return math.copysign(abs(t) ** 0.38, t)

            dy = rounded(math.sin(a)) * (0.301 - 0.024 * v - 0.026 * v**6)
            return (-1.651 - 0.061 * v + 0.079 * rounded(math.cos(a)), s * 0.336 + dy, 0.583 + 0.552 * v)

        body.grid(
            "Seat",
            [t * math.tau for t in steps(16)],
            [0, 0.69, 0.932, 1],
            backrest,
            lambda t, v: (math.cos(math.tau * t), math.sin(math.tau * t), 0.088),
        )
        body.patch(
            "Seat",
            16,
            1,
            lambda u, v: Vector((-1.712, s * 0.336, 1.135)).lerp(Vector(backrest(math.tau * u, 1)), v),
            (0, 0, 1),
        )
        body.ellipsoid("DoorTrim", (-1.683, s * 0.336, 1.227), (0.081, 0.151, 0.112), 14, 6)
        body.box("Seat", (-1.509, s * 0.737, 1.016), (0.817, 0.129, 0.124))
        for offset in (-0.066, 0.066):
            body.box("DarkChrome", (-1.68, s * 0.336 + offset, 1.157), (0.011, 0.011, 0.097))
        for mat, w, z in [("Trim", 0.022, 0.01), ("DarkChrome", 0.019, 0.025)]:

            def bar(t, a):
                p = roof(lerp(0.041, 0.952, t), s * 0.844)
                rise = 0.023 * smooth(t / 0.12) * smooth((1 - t) / 0.117)
                return p + Vector((0, w * math.cos(a), rise + z + 0.012 * math.sin(a)))

            body.grid(
                mat,
                steps(18),
                [math.tau * t for t in steps(6)],
                bar,
                lambda t, v: (0, math.cos(math.tau * v), math.sin(math.tau * v)),
            )
        for t in [0.078, 0.507, 0.913]:
            body.box("Trim", roof(t, s * 0.844) + Vector((0, 0, 0.017)), (0.082, 0.043, 0.039))
    panorama(body, roof)
    spoiler(body, roof, depth=0.121)
    body.ellipsoid("Trim", roof(0.856, 0), (0.076, 0.03, 0.044), 12, 5)


def make():
    body, ends = Skin(), Skin()
    doors = {i: Skin() for i in range(1, 5)}
    for s in (-1, 1):
        for start, end, i in [(BACK, LATCH, 0), (LATCH, POST, 3), (POST, HINGE, 1), (HINGE, FRONT, 0)]:
            mesh = doors[i + (s < 0)] if i else body
            side(
                mesh,
                s,
                start,
                end,
                bool(i),
                axles=AXLES,
                arch=ARCH,
                belt=belt,
                foot=foot,
                width=width,
                lining=0.775,
                radius=RADIUS,
                lift=0.067,
            )
            # Narrow brushed insert in the lower door fold, divided at the jamb.
            if i:
                # Padded belt rail travels with each opening door.
                mesh.grid(
                    "DoorTrim",
                    [lerp(start + 0.017, end - 0.017, t) for t in steps(8)],
                    [(0, 0.058), (0.039, 0.032), (0.041, 0.007), (0.003, 0.002)],
                    lambda x, p: (x, s * (0.776 - p[0]), belt(x) - p[1]),
                    (0, -s, 1),
                )
                a, b = max(start + 0.013, -0.931), min(end - 0.013, 0.906)

                def insert(x, t):
                    z = 0.343 - 0.024 * x + 0.014 * t
                    return (x, s * (width(x, z) + 0.004), z)

                mesh.grid("DarkChrome", [lerp(a, b, t) for t in steps(11)], [0, 1], insert, (0, s, 0))
        mirror(doors[1 + (s < 0)], s, (0.803, 0.953, 1.109))
        body.box("Trim", (-0.02, s * 0.796, 0.193), (1.974, 0.081, 0.052))
        body.box("Seat", (-0.02, s * 0.752, 0.282), (1.947, 0.064, 0.175))
        for axle in AXLES:
            for d in (-1, 1):
                body.box("Trim", (axle + d * (ARCH + 0.025), s * 0.751, 0.27), (0.034, 0.148, 0.135))
                x = axle + d * (ARCH + 0.012)
                body.patch(
                    "Trim",
                    1,
                    3,
                    lambda u, v: (
                        x,
                        s * lerp(0.679, width(x, lerp(foot(x), RADIUS, v)) - 0.008, u),
                        lerp(foot(x), RADIUS, v),
                    ),
                    (-d, 0, 0),
                )
        body.tube(
            "DoorSeam",
            [bonnet(t, s * (0.859 - 0.341 * smooth(t))) + Vector((0, 0, 0.003)) for t in steps(19)],
            0.0035,
            5,
        )
        for end, axle, z in [(FRONT, AXLES[0], 0.614), (BACK, AXLES[1], 0.717)]:
            guide = []
            for t in steps(7):
                h = z - 0.093 * t
                span = math.sqrt(max(0, (ARCH + 0.025) ** 2 - (h - RADIUS) ** 2))
                x = lerp(end, axle + math.copysign(span, end), t)
                guide.append((x, s * (width(x, h) + 0.004), h))
            body.tube("DoorSeam", guide, 0.003, 5)
    body.grid("Paint", steps(14), [math.sin(math.pi * (t - 0.5)) for t in steps(34)], bonnet, (0, 0, 1))
    body.tube(
        "DoorSeam", [bonnet(0.959, 0.521 * (2 * t - 1)) + Vector((0, 0, 0.003)) for t in steps(21)], 0.0035, 5
    )

    def flap(t):
        x, z = -1.574 + 0.077 * math.cos(math.tau * t), 0.856 + 0.077 * math.sin(math.tau * t)
        return x, -width(x, z) - 0.003, z

    body.tube("DoorSeam", [flap(t) for t in steps(20)], 0.003, 5)
    cabin(body, doors)
    body.box("Seat", (-0.393, 0, 0.378), (2.896, 1.514, 0.046))
    body.box("Seat", (-1.529, 0, 0.576), (0.776, 1.418, 0.062))
    for x in [1.052, -1.932]:
        body.box("Seat", (x, 0, 0.651), (0.035, 1.478, 0.549))
    head = fascia(body, ends, cap, crown)
    return finish("mpv", body, ends, doors, head, [(HINGE, 0.90599042), (POST, 0.90487367)])


if __name__ == "__main__":
    export("mpv", make)
