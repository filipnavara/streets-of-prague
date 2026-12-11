"""Five-door Czech crossover. Metres, X forward, Y left, Z up.
blender -b --factory-startup --python-exit-code 1 -P assets/cars/torra.py
"""

import math
import sys
from pathlib import Path
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from coachwork import Skin, export, finish, mirror, screens, side, side_windows, spoiler, steps
from sedan_surfaces import curve, lerp, smooth
from torra_ends import fascia

AXLES = (1.395, -1.395)
RADIUS, ARCH, CLADDING = 0.36, 0.409, 0.061
FRONT, BACK = 1.927, -1.991
COWL, HINGE, POST, LATCH = 1.114, 0.975, -0.125, -1.205


def belt(x):
    return curve(
        [
            (BACK, 1.17),
            (-1.73, 1.173),
            (-1.25, 1.151),
            (-0.42, 1.121),
            (0.35, 1.097),
            (COWL, 1.077),
            (1.54, 1.041),
            (1.78, 1.006),
            (FRONT, 0.965),
        ],
        x,
    )


def foot(x):
    return 0.235 + 0.045 * smooth((abs(x) - 1.51) / 0.403)


def width(x, z):
    # The upper fold is continuous from lamp to lamp. A second, concave
    # stamping sweeps up the lower doors and vanishes into the rear arch.
    w = curve(
        [
            (BACK, 0.885),
            (-1.74, 0.912),
            (-1.35, 0.923),
            (-0.82, 0.91),
            (-0.1, 0.91),
            (0.81, 0.912),
            (1.38, 0.924),
            (1.66, 0.917),
            (FRONT, 0.884),
        ],
        x,
    )
    h = (z - foot(x)) / (belt(x) - foot(x))
    w -= 0.047 * (1 - smooth(h / 0.187)) + 0.086 * smooth((h - 0.803) / 0.197) ** 1.51
    w += 0.011 * math.exp(-(((h - 0.81) / 0.042) ** 2)) - 0.018 * math.exp(-(((h - 0.506) / 0.23) ** 2))
    inner = smooth((x + 0.984) / 0.27) * smooth((0.984 - x) / 0.25)
    w -= 0.028 * inner * smooth((h - 0.12) / 0.111) * (1 - smooth((h - 0.283 + 0.052 * x) / 0.157))
    arc = min(math.hypot(x - a, z - RADIUS) for a in AXLES)
    return w + 0.022 * math.exp(-(((arc - ARCH - 0.041) / 0.095) ** 2))


def crown(k, q):
    return belt(FRONT if k > 0 else BACK) + (-0.058 if k > 0 else -0.019) * (1 - q * q)


def cap(k, q, z, d=0):
    """Press each bumper around the end of the wings and into its lamp recesses."""
    x = FRONT if k > 0 else BACK
    b = abs(q)
    if k > 0:
        l = curve(
            [
                (0.23, 0.27),
                (0.28, 0.321),
                (0.334, 0.367),
                (0.398, 0.342),
                (0.466, 0.339),
                (0.525, 0.384),
                (0.586, 0.39),
                (0.641, 0.369),
                (0.712, 0.35),
                (0.796, 0.34),
                (0.876, 0.32),
                (0.918, 0.276),
                (0.975, 0.203),
            ],
            z,
        )
        l -= (
            0.044
            * (1 - smooth((b - 0.498) / 0.107))
            * smooth((z - 0.584) / 0.079)
            * (1 - smooth((z - 0.844) / 0.058))
        )
        l -= (
            0.035
            * smooth((b - 0.602) / 0.128)
            * (1 - smooth((b - 0.899) / 0.092))
            * smooth((z - 0.346) / 0.048)
            * (1 - smooth((z - 0.509) / 0.083))
        )
    else:
        l = curve(
            [
                (0.225, 0.196),
                (0.28, 0.26),
                (0.366, 0.302),
                (0.433, 0.314),
                (0.53, 0.329),
                (0.606, 0.307),
                (0.658, 0.264),
                (0.72, 0.241),
                (0.863, 0.237),
                (0.954, 0.267),
                (1.016, 0.26),
                (1.095, 0.212),
                (1.172, 0.142),
            ],
            z,
        )
        # Recess the rear plate under a painted upper brow.
        pocket = smooth((z - 0.694) / 0.074) * (1 - smooth((z - 0.86) / 0.085))
        l -= 0.062 * pocket * (1 - smooth((b - 0.36) / 0.205))
        l += 0.013 * math.exp(-(((z - 0.93) / 0.056) ** 2)) * smooth((b - 0.51) / 0.13)
    turn = math.sqrt(max(0, 1 - b**4))
    slope = (width(x, z) - width(x - k * 0.003, z)) / 0.003
    bend = (0.332 if k > 0 else 0.259) * max(-0.167, min(0.06, slope)) * turn * b**7
    return Vector((x + k * (l * turn + d * (0.18 + 0.82 * turn)), q * (width(x, z) + bend + d * b * b), z))


def bonnet(t, q):
    x = lerp(COWL, FRONT, t)
    outer = cap(1, q, crown(1, q))
    middle = 1 - q * q
    ridge = math.exp(-(((abs(q) - lerp(0.715, 0.487, t)) / 0.109) ** 2))
    z = belt(x) + lerp(0.043, -0.058, t * t) * middle
    z += math.sin(math.pi * t) * (0.032 * ridge + 0.016 * middle * (1 - smooth((abs(q) - 0.21) / 0.102)))
    return Vector((x + lerp(0.128 * middle, outer.x - FRONT, t), lerp(q * width(x, belt(x)), outer.y, t**4), z))


def roof(t, q):
    x = lerp(0.316, -1.682, t)
    w = curve([(0, 0.652), (0.195, 0.711), (0.451, 0.722), (0.81, 0.698), (1, 0.648)], t)
    z = curve([(0, 1.498), (0.168, 1.552), (0.34, 1.575), (0.64, 1.571), (0.864, 1.536), (1, 1.493)], t)
    return Vector(
        (
            x + (0.129 * (1 - t) ** 4 - 0.072 * t**4) * (1 - q * q),
            q * w,
            z + 0.036 * (1 - q**8) + 0.017 * (1 - q * q),
        )
    )


def screen(k, q, v):
    a = bonnet(0, q) if k > 0 else cap(-1, q, crown(-1, q))
    return a.lerp(roof(0 if k > 0 else 1, q), v) + Vector((0.032 * k * (1 - q * q), q * 0.018, 0)) * math.sin(
        math.pi * v
    )


def cabin(body, doors):
    screens(body, screen, rake=(1.42, 0.966))
    spans = [
        (COWL, HINGE, 0, 0.026),
        (HINGE, POST, 0.026, 0.267),
        (POST, LATCH, 0.267, 0.710),
        (LATCH, BACK, 0.710, 1),
    ]
    for s in (-1, 1):
        side_windows(body, doors, s, spans, belt, width, roof, bow=0.018)
    # The two pieces of the panoramic roof actually replace the sheet metal.
    # A narrow transverse beam divides the sliding and fixed glazing.
    ts = [
        0,
        0.057,
        0.086,
        0.102,
        0.127,
        0.211,
        0.309,
        0.398,
        0.462,
        0.477,
        0.548,
        0.657,
        0.731,
        0.76,
        0.778,
        0.82,
        0.87,
        0.94,
        1,
    ]
    qs = [
        -1,
        -0.98,
        -0.944,
        -0.887,
        -0.792,
        -0.737,
        -0.702,
        -0.56,
        -0.39,
        -0.2,
        0,
        0.2,
        0.39,
        0.56,
        0.702,
        0.737,
        0.792,
        0.887,
        0.944,
        0.98,
        1,
    ]
    for a, b, material in [
        (0, 0.086, "Paint"),
        (0.086, 0.102, "GlassSeal"),
        (0.102, 0.462, "RearWindow"),
        (0.462, 0.477, "Trim"),
        (0.477, 0.76, "RearWindow"),
        (0.76, 0.778, "GlassSeal"),
        (0.778, 1, "Paint"),
    ]:
        along = [t for t in ts if a <= t <= b]
        if material == "Paint":
            body.grid(material, along, qs, roof, (0, 0, 1))
        else:
            body.grid(material, along, [q for q in qs if abs(q) <= 0.702], roof, (0, 0, 1))
            for s in (-1, 1):
                body.grid("GlassSeal", along, [s * 0.702, s * 0.737], roof, (0, 0, 1))
                body.grid("Paint", along, [s * q for q in qs if q >= 0.737], roof, (0, 0, 1))
    # Headliner wraps the aperture, leaving the interior open to the glass.
    for a, b, c, d in [(0, 0.102, -1, 1), (0.76, 1, -1, 1), (0.102, 0.76, -1, -0.695), (0.102, 0.76, 0.695, 1)]:
        body.patch(
            "Seat", 7, 5, lambda t, q: roof(lerp(a, b, t), lerp(c, d, q)) - Vector((0, 0, 0.032)), (0, 0, -1)
        )
    for s in (-1, 1):
        body.box("DoorTrim", (POST, s * 0.773, 0.696), (0.096, 0.065, 0.824))
        # Raised satin rails stand on rubber feet that taper into the roof.
        for mat, w, z in [("Trim", 0.022, 0.013), ("Chrome", 0.019, 0.026)]:

            def bar(t, a):
                p = roof(lerp(0.048, 0.951, t), s * 0.844)
                rise = 0.028 * smooth(t / 0.105) * smooth((1 - t) / 0.12)
                return p + Vector((0, w * math.cos(a), rise + z + 0.012 * math.sin(a)))

            body.grid(
                mat,
                steps(20),
                [math.tau * t for t in steps(6)],
                bar,
                lambda t, v: (0, math.cos(math.tau * v), math.sin(math.tau * v)),
            )
        for t in [0.086, 0.52, 0.907]:
            body.box("Trim", roof(t, s * 0.844) + Vector((0, 0, 0.016)), (0.095, 0.045, 0.041))
    spoiler(body, roof, depth=0.17)
    body.ellipsoid("Trim", roof(0.873, 0), (0.09, 0.027, 0.049), 12, 5)


def skirt(mesh, s, start, end):
    # Each moulding ends at its own door edge. The bright insert is recessed
    # into the upper edge of the textured plastic.
    def point(x, v, depth):
        h = foot(x) + v + 0.012 * (x - 0.35) ** 2
        return (x, s * (width(x, h) + depth), h)

    xs = [lerp(start, end, t) for t in steps(max(2, round((end - start) / 0.1)))]
    for mat, h0, h1, d0, d1 in [
        ("Trim", -0.01, 0.023, 0.005, 0.012),
        ("RubStrip", 0.023, 0.095, 0.012, 0.008),
        ("DarkChrome", 0.095, 0.11, 0.008, 0.009),
        ("Trim", 0.11, 0.12, 0.009, 0.001),
    ]:
        mesh.grid(mat, xs, [0, 1], lambda x, v: point(x, lerp(h0, h1, v), lerp(d0, d1, v)), (0, s, 0))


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
                lining=0.804,
                radius=RADIUS,
                cladding=CLADDING,
                lift=0.123,
            )
            a, b = max(start, AXLES[1] + ARCH), min(end, AXLES[0] - ARCH)
            if a < b - 0.012:
                skirt(mesh, s, a + 0.004, b - 0.004)
        mirror(doors[1 + (s < 0)], s, (0.759, 0.996, 1.168))
        body.box("Trim", (0, s * 0.83, 0.253), (1.975, 0.107, 0.068))
        body.box("Seat", (0, s * 0.781, 0.34), (1.969, 0.069, 0.174))
        for axle in AXLES:
            for d in (-1, 1):
                x = axle + d * (ARCH + 0.029)
                body.box("Trim", (x, s * 0.791, 0.325), (0.044, 0.167, 0.165))

                def extension(u, v):
                    x0 = axle + d * (ARCH + CLADDING * u)
                    z = lerp(foot(x0), RADIUS, v)
                    return (x0, s * (width(x0, z) + 0.004 + 0.005 * math.sin(math.pi * u)), z)

                body.patch("RubStrip", 4, 4, extension, (0, s, 0))
        for x, axle, z in [(FRONT, AXLES[0], 0.736), (BACK, AXLES[1], 0.795)]:
            seam = []
            for t in steps(8):
                height = z - 0.101 * t
                span = math.sqrt(max(0, (ARCH + CLADDING - 0.005) ** 2 - (height - RADIUS) ** 2))
                station = lerp(x, axle + math.copysign(span, x), t)
                seam.append((station, s * (width(station, height) + 0.003), height))
            body.tube("DoorSeam", seam, 0.003, 5)
        body.tube(
            "DoorSeam",
            [bonnet(t, s * (0.864 - 0.211 * smooth(t))) + Vector((0, 0, 0.003)) for t in steps(19)],
            0.0035,
            5,
        )
    body.grid("Paint", steps(14), [math.sin(math.pi * (t - 0.5)) for t in steps(32)], bonnet, (0, 0, 1))
    body.tube(
        "DoorSeam", [bonnet(0.959, 0.654 * (2 * t - 1)) + Vector((0, 0, 0.003)) for t in steps(21)], 0.0035, 5
    )
    flap = []
    for t in steps(22):

        def corner(a):
            return math.copysign(abs(a) ** 0.46, a)

        x, z = -1.674 + 0.087 * corner(math.cos(t * math.tau)), 0.895 + 0.069 * corner(math.sin(t * math.tau))
        flap.append((x, -width(x, z) - 0.003, z))
    body.tube("DoorSeam", flap, 0.003, 5)
    cabin(body, doors)
    body.box("Seat", (-0.484, 0, 0.424), (2.93, 1.568, 0.049))
    body.box("DoorTrim", (-1.658, 0, 0.933), (0.71, 1.465, 0.041))
    for x in [0.931, -1.967]:
        body.box("Seat", (x, 0, 0.748), (0.044, 1.509, 0.65))
    mount = fascia(body, ends, cap, crown, width)
    return finish("suv", body, ends, doors, mount, [(HINGE, 0.93699318), (POST, 0.935256)])


if __name__ == "__main__":
    export("suv", make)
