"""Prague taxi on the low-roof Avanta platform. X forward, Y left, Z up.
blender -b --factory-startup --python-exit-code 1 -P assets/cars/liftback.py
"""

import math
import sys
from pathlib import Path
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import avanta
from avanta_ends import finish_ends
from coachwork import Skin, export, finish, glazing, mirror, screens, side, steps
from sedan_surfaces import FINISHES, curve, lerp, smooth

AXLES = (1.406, -1.222)
RADIUS, ARCH = 0.325, 0.36
FRONT, BACK = 1.91, -1.996
COWL, HINGE, POST, LATCH = 1.058, 0.95, -0.165, -1.245
DECK = -1.829
FINISHES["Sign"] = "#fff4c2"


def station(x):
    # The liftback and estate share the front and rear pressings.
    # Take the 100 mm difference out between the axles.
    return x + 0.05 * (2 * smooth((x + 0.86) / 1.62) - 1)


def foot(x):
    return avanta.foot(station(x))


def belt(x):
    return avanta.belt(station(x))


def width(x, z):
    return avanta.width(station(x), z, axles=(AXLES[0] + 0.05, AXLES[1] - 0.05), radius=RADIUS, arch=ARCH)


def cap(k, q, z, d=0):
    return avanta.cap(k, q, z, d) - Vector((k * 0.05, 0, 0))


def bonnet(t, q):
    return avanta.bonnet(t, q) - Vector((0.05, 0, 0))


def roof(t, q):
    # The crown starts to descend behind the B pillar. The last station
    # already leans into the rear glass instead of ending in a square header.
    x = lerp(0.171, -1.085, t)
    w = curve([(0, 0.615), (0.23, 0.671), (0.49, 0.686), (0.8, 0.653), (1, 0.603)], t)
    z = curve([(0, 1.329), (0.209, 1.37), (0.461, 1.396), (0.694, 1.382), (0.867, 1.34), (1, 1.296)], t)
    return Vector(
        (
            x + (0.129 * (1 - t) ** 4 - 0.07 * t**4) * (1 - q * q),
            q * w,
            z + 0.029 * (1 - q**8) + 0.019 * (1 - q * q),
        )
    )


def boot(t, q):
    # Sweep back under the glass to a short horizontal ledge with a pressed lip.
    start = Vector((DECK - 0.102 * (1 - q * q), q * width(DECK, belt(DECK)), belt(DECK) + 0.019 * (1 - q * q)))
    end = cap(-1, q, avanta.cap_top(-1, q))
    point = start.lerp(end, t)
    point.z += 0.021 * math.sin(math.pi * t) ** 2 * (1 - q**4)
    return point


def screen(k, q, v):
    a = bonnet(0, q) if k > 0 else boot(0, q)
    b = roof(0 if k > 0 else 1, q)
    p = a.lerp(b, v)
    p += Vector((k * 0.025 * (1 - q * q), q * 0.018, 0.034 if k < 0 else 0)) * math.sin(math.pi * v)
    return p


def taxi_letters(mesh, project, out):
    """Flat vinyl, drawn on the housing or the door. Unit width, centred."""

    def quad(a, b, c, d):
        mesh.patch(
            "Trim",
            1,
            1,
            lambda u, v: project(
                lerp(lerp(a[0], b[0], u), lerp(d[0], c[0], u), v),
                lerp(lerp(a[1], b[1], u), lerp(d[1], c[1], u), v),
            ),
            out,
        )

    def stroke(a, b, c, d, lo=-0.155, hi=0.155):
        quad((a, lo), (b, lo), (c, hi), (d, hi))

    stroke(-0.5, -0.255, -0.255, -0.5, 0.091, 0.155)
    stroke(-0.414, -0.342, -0.342, -0.414, -0.155, 0.094)
    stroke(-0.28, -0.203, -0.106, -0.179)
    stroke(-0.068, 0.011, -0.094, -0.173)
    stroke(-0.206, -0.068, -0.068, -0.206, -0.097, -0.04)
    stroke(0.027, 0.113, 0.311, 0.226)
    stroke(0.221, 0.309, 0.116, 0.032)
    stroke(0.389, 0.464, 0.464, 0.389)


def taxi_board(body):
    # A thin rubber saddle follows the crown underneath the sign.
    x, _, z = roof(0.49, 0)
    z -= 0.017
    rings = [
        (0.024, 0.115, 0.271),
        (0.044, 0.12, 0.276),
        (0.055, 0.117, 0.274),
        (0.151, 0.079, 0.244),
        (0.168, 0.056, 0.223),
        (0.173, 0.025, 0.201),
    ]

    def corner(angle):
        def power(t):
            return math.copysign(abs(t) ** 0.32, t)

        return power(math.cos(angle)), power(math.sin(angle))

    def point(i, a):
        h, dx, dy = rings[i]
        u, v = corner(a)
        if i == 0:
            h = roof(0.49 - 0.094 * u, 0.401 * v).z - z - 0.001
        return Vector((x + dx * u, dy * v, z + h))

    angles = [math.tau * t for t in steps(32)]
    for i, mat in enumerate(["Trim", "RubStrip", "Sign", "Sign", "Sign"]):
        body.grid(
            mat,
            angles,
            [i, i + 1],
            lambda a, j: point(j, a),
            lambda u, v: (math.cos(u * math.tau), math.sin(u * math.tau), 0.2),
        )
    body.patch("Sign", 32, 1, lambda u, v: Vector((x, 0, z + 0.173)).lerp(point(5, u * math.tau), v), (0, 0, 1))
    body.patch(
        "Trim", 32, 1, lambda u, v: Vector((x, 0, z + 0.024)).lerp(point(0, u * math.tau), v), (0, 0, -1)
    )
    for k in (-1, 1):
        # The black letters lie on the two raked faces, reading left to right
        # both in front and behind. Stay inside the rounded ends of the board.
        def face(u, v):
            h = 0.103 + v * 0.266
            slope = (h - 0.055) / 0.096
            return (x + k * (lerp(0.117, 0.079, slope) + 0.005), k * u * 0.266, z + h)

        taxi_letters(body, face, (k, 0, 0.4))


def door_marking(mesh, s):
    # Two lines of lettering on the front door, away from
    # the handle and shut lines. They must move with that door.
    def mark(u, v):
        x = 0.385 - s * u * 0.327
        z = 0.593 + v * 0.327
        return (x, s * (width(x, z) + 0.006), z)

    taxi_letters(mesh, mark, (0, s, 0))
    # Spaced city name beneath the wordmark. No real operator or phone number.
    glyphs = {
        "P": [(0, 0, 0, 1), (0, 1, 0.65, 1), (0.65, 1, 0.65, 0.5), (0, 0.5, 0.65, 0.5)],
        "R": [(0, 0, 0, 1), (0, 1, 0.65, 1), (0.65, 1, 0.65, 0.5), (0, 0.5, 0.65, 0.5), (0.27, 0.5, 0.7, 0)],
        "A": [(0, 0, 0.37, 1), (0.37, 1, 0.75, 0), (0.14, 0.37, 0.61, 0.37)],
        "H": [(0, 0, 0, 1), (0.65, 0, 0.65, 1), (0, 0.5, 0.65, 0.5)],
    }
    for i, letter in enumerate("PRAHA"):
        for x0, y0, x1, y1 in glyphs[letter]:

            def stroke(u, v):
                dx, dy = x1 - x0, y1 - y0
                t = (v - 0.5) * 0.167 / math.hypot(dx, dy)
                return mark(
                    -0.451 + 0.198 * i + 0.107 * (lerp(x0, x1, u) - dy * t),
                    -0.327 + 0.109 * (lerp(y0, y1, u) + dx * t),
                )

            mesh.patch("Trim", 1, 1, stroke, (0, s, 0))


def cabin(body, doors):
    screens(body, screen, rake=(1.48, 2.1))
    body.patch("Paint", 17, 16, lambda t, u: roof(t, 2 * u - 1), (0, 0, 1))
    body.patch("Seat", 10, 7, lambda t, u: roof(t, 2 * u - 1) - Vector((0, 0, 0.031)), (0, 0, -1))
    for s in (-1, 1):
        # The glass in the back door ends in an upswept point before
        # the painted sail. The sail and rear screen share the same bow.
        def back_edge(v):
            x = lerp(LATCH, roof(0.927, s).x, v) - 0.065 * math.sin(math.pi * v)
            p = Vector((LATCH, s * width(LATCH, belt(LATCH)), belt(LATCH))).lerp(roof(0.927, s), v)
            p.x = x
            p.y += s * 0.018 * math.sin(math.pi * v)
            return p

        for j, (a, b, ta, tb) in enumerate(
            [(COWL, HINGE, 0, 0.028), (HINGE, POST, 0.028, 0.341), (POST, LATCH, 0.341, 0.927)]
        ):

            def pane(u, v):
                x = lerp(a, b, u)
                p = Vector((x, s * width(x, belt(x)), belt(x))).lerp(roof(lerp(ta, tb, u), s), v)
                p.y += s * 0.018 * math.sin(math.pi * v)
                if j == 2:
                    p.x += u**3 * (back_edge(v).x - lerp(LATCH, roof(0.927, s).x, v))
                return p

            out = (0, s, 0.37)
            if j == 0:
                body.patch("Paint", 3, 8, pane, out)
                continue
            door = doors[2 * j - 1 + (s < 0)]
            mats = (
                "GlassSeal",
                "Paint",
                "Paint" if j == 1 else "GlassSeal",
                "GlassSeal" if j == 1 else "Paint",
            )
            glazing(
                door,
                pane,
                (0.061, 0.049, 0.034, 0.068) if j == 1 else (0.047, 0.055, 0.034, 0.077),
                out,
                mats,
                "Window" if j == 1 else "RearWindow",
                12,
            )
            for h in (0.034, 0.927):
                door.tube("Chrome", [pane(t, h) + Vector((0, s * 0.005, 0)) for t in steps(13)], 0.005, 5)
            if j == 1:
                door.patch(
                    "GlassSeal",
                    4,
                    3,
                    lambda u, v: (
                        pane(0.061 + 0.173 * u * (1 - v), 0.04 + 0.403 * v) + Vector((0, s * 0.004, 0))
                    ),
                    out,
                )
                body.tube(
                    "DoorTrim", [pane(1, t) - Vector((0, s * 0.06, 0.035 * t**3)) for t in steps(6)], 0.042, 8
                )
            else:
                door.patch(
                    "GlassSeal",
                    1,
                    7,
                    lambda u, v: (
                        pane(0.806 + 0.03 * u + 0.021 * v, lerp(0.039, 0.922, v)) + Vector((0, s * 0.003, 0))
                    ),
                    out,
                )
        body.box("DoorTrim", (POST, s * 0.753, 0.618), (0.089, 0.062, 0.741))

        def sail(u, v):
            p = back_edge(v).lerp(screen(-1, s, v), u)
            # Meet both curved panel edges exactly instead of spanning their chords.
            x = lerp(LATCH, DECK, u)
            waist = Vector((x, s * width(x, belt(x)), belt(x)))
            p += (waist - back_edge(0).lerp(screen(-1, s, 0), u)) * (1 - v)
            p += (roof(lerp(0.927, 1, u), s) - back_edge(1).lerp(screen(-1, s, 1), u)) * v
            p.y += s * 0.013 * math.sin(math.pi * u) * math.sin(math.pi * v)
            return p

        body.patch("Paint", 9, 11, sail, (0, s, 0.45))
        body.tube("DoorSeam", [back_edge(t) + Vector((0, s * 0.002, 0)) for t in steps(9)], 0.003, 5)
        body.tube("RubStrip", [roof(t, s * 0.915) + Vector((0, 0, 0.003)) for t in steps(16)], 0.005, 5)
        body.tube("DoorSeam", [boot(t, s * 0.65) + Vector((0, 0, 0.002)) for t in steps(10)], 0.0035, 5)
    body.grid("Paint", steps(10), [math.sin(math.pi * (t - 0.5)) for t in steps(34)], boot, (0, 0, 1))
    body.patch(
        "RedLens",
        8,
        1,
        lambda u, v: screen(-1, 0.494 * (u - 0.5), 0.101 + 0.035 * v) - Vector((0, 0, 0.015)),
        (-1, 0, 1),
    )
    body.ellipsoid("Trim", roof(0.873, 0), (0.083, 0.027, 0.039), 12, 5)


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
                lining=0.787,
                radius=RADIUS,
            )
        front = doors[1 + (s < 0)]
        avanta.rear_cut(doors[3 + (s < 0)], s, LATCH, AXLES[1], RADIUS, ARCH, foot, belt, width)
        mirror(front, s, (0.736, 0.966, 1.008))
        door_marking(front, s)
        body.box("Trim", (0.09, s * 0.79, 0.191), (1.88, 0.101, 0.056))
        body.box("Seat", (0.09, s * 0.751, 0.268), (1.884, 0.06, 0.17))
        body.tube(
            "DoorSeam",
            [bonnet(t, s * (0.88 - 0.173 * smooth(t))) + Vector((0, 0, 0.002)) for t in steps(19)],
            0.0035,
            5,
        )
        for axle in AXLES:
            for d in (-1, 1):
                body.box("Trim", (axle + d * (ARCH + 0.025), s * 0.763, 0.263), (0.028, 0.158, 0.147))
        for end, axle, z in [(FRONT, AXLES[0], 0.54), (BACK, AXLES[1], 0.59)]:
            seam = []
            for t in steps(8):
                h = z - 0.045 * t
                span = math.sqrt(max(0, (ARCH + 0.028) ** 2 - (h - RADIUS) ** 2))
                x = lerp(end, axle + math.copysign(span, end), t)
                seam.append((x, s * (width(x, h) + 0.003), h))
            body.tube("DoorSeam", seam, 0.003, 5)
    body.grid("Paint", steps(14), [math.sin(math.pi * (t - 0.5)) for t in steps(32)], bonnet, (0, 0, 1))
    body.tube(
        "DoorSeam", [bonnet(0.954, 0.707 * (2 * t - 1)) + Vector((0, 0, 0.003)) for t in steps(21)], 0.003, 5
    )

    def filler(t):
        x, z = -1.559 + 0.076 * math.cos(math.tau * t), 0.799 + 0.066 * math.sin(math.tau * t)
        return x, -width(x, z) - 0.003, z

    body.tube("DoorSeam", [filler(t) for t in steps(22)], 0.003, 5)
    cabin(body, doors)
    taxi_board(body)
    body.box("Seat", (-0.49, 0, 0.353), (2.87, 1.518, 0.045))
    body.box("DoorTrim", (-1.593, 0, 0.854), (0.748, 1.435, 0.046))
    for x in [0.906, -1.94]:
        body.box("Seat", (x, 0, 0.616), (0.053, 1.476, 0.544))
    for k in (-1, 1):
        body.grid(
            "Trim",
            [math.sin(math.pi * (t - 0.5)) for t in steps(24)],
            [0, 1],
            lambda q, v: (cap(k, q, 0.211) + Vector((-k * 0.058, 0, -0.038))).lerp(
                Vector((k * 1.666, 0.715 * q, 0.257)), v
            ),
            (0, 0, -1),
        )
    head = finish_ends(body, ends, cap, avanta.cap_top, steps)
    return finish("taxi", body, ends, doors, head, [(HINGE, 0.90717453), (POST, 0.9054057)])


if __name__ == "__main__":
    export("taxi", make)
