"""Small glazed panel van and long high-roof van, in metres with X forward, Y left.
blender -b --factory-startup --python-exit-code 1 -P assets/cars/cargo.py [-- smallvan|van]
"""

import math
import sys
from pathlib import Path
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from coachwork import lid_point, Skin, export, finish, glazing, side, steps
from sedan_surfaces import curve, lerp, smooth
from cargo_ends import NOSE_STEPS, front_fittings, back_fittings


class Van:
    def __init__(self, large):
        self.large = large
        self.name = "van" if large else "smallvan"
        self.axles = (1.6, -1.6) if large else (1.37, -1.45)
        self.r = 0.34 if large else 0.31
        self.arch = self.r + 0.05
        self.half = 0.985 if large else 0.887
        self.front, self.back = (2.18, -2.433) if large else (1.903, -2.095)
        self.cowl, self.hinge, self.post = (1.761, 1.18, 0.13) if large else (1.338, 0.98, -0.07)
        self.header, self.high = (0.947, 1.91) if large else (0.524, 1.714)
        self.waist = 1.226 if large else 1.074
        self.nose = 1.074 if large else 0.855
        self.threshold = 0.265 if large else 0.217
        self.slide = -1.074 if large else -0.99
        self.split = 0 if large else -0.178

    def belt(self, x):
        a, b = self.cowl, self.front
        return curve(
            [
                (self.back, self.waist + 0.031),
                (self.post, self.waist + 0.018),
                (self.hinge, self.waist),
                (a, self.waist - 0.027),
                (lerp(a, b, 0.55), lerp(self.waist, self.nose, 0.425)),
                (b, self.nose),
            ],
            x,
        )

    def sill(self, x):
        return self.threshold + 0.046 * smooth((abs(x) - self.front + 0.421) / 0.42)

    def width(self, x, z):
        h = (z - self.sill(x)) / (self.belt(x) - self.sill(x))
        cab = smooth((x - self.post + 0.27) / 0.84)
        w = (
            self.half
            - 0.061 * smooth((x - self.front + 0.497) / 0.604)
            - 0.034 * (1 - smooth((x - self.back) / 0.294))
        )
        w -= 0.047 * (1 - smooth(h / 0.177)) + (0.021 + 0.037 * cab) * smooth((h - 0.812) / 0.188) ** 1.39
        w += 0.006 * math.exp(-(((h - 0.801) / 0.053) ** 2)) - 0.009 * math.exp(-(((h - 0.416) / 0.209) ** 2))
        w -= 0.011 * smooth((h - 0.144) / 0.077) * (1 - smooth((h - 0.213) / 0.124))
        gap = min(math.hypot(x - a, z - self.r) for a in self.axles)
        if self.large and x > self.cowl:
            # Above the arch the shoulder rolls into the lamp. The sliding
            # door's horizontal crease would kink the outboard lens here.
            wing = self.half - 0.049 * smooth((x - self.cowl) / 0.52)
            wing -= 0.046 * smooth((h - 0.714) / 0.297) + 0.042 * (1 - smooth(h / 0.168))
            w = lerp(w, wing, smooth((x - self.cowl) / (self.front - self.cowl)))
        return w + 0.017 * math.exp(-(((gap - self.arch - 0.025) / 0.081) ** 2))

    def crown(self, k, q):
        if k > 0 and self.large:
            return self.nose - 0.048 * (1 - q * q)
        return self.belt(self.front if k > 0 else self.back) + (-0.058 if k > 0 else 0.006) * (1 - q * q)

    def cap(self, k, q, z, d=0):
        """End station, wrapped round the corner to meet the cab or load box."""
        x = self.front if k > 0 else self.back
        h = (z - self.sill(x)) / (self.belt(x) - self.sill(x))
        if k > 0 and self.large:
            # Separate the projecting bumper beam from the upright radiator
            # and the rolled upper edge of the bonnet.
            l = curve(
                [
                    (0.311, 0.314), (0.348, 0.369), (0.382, 0.367),
                    (0.463, 0.36), (0.521, 0.391), (0.581, 0.399),
                    (0.637, 0.379), (0.728, 0.365), (0.891, 0.347),
                    (0.978, 0.32), (1.023, 0.272), (1.074, 0.182),
                ], z,
            )
            # A rising shoulder below each lamp and the fold across the bumper.
            mid = abs(q)
            shoulder = 0.701 + 0.089 * smooth((mid - 0.53) / 0.49)
            l += smooth((mid - 0.47) / 0.33) * (
                0.011 * math.exp(-((z - shoulder) / 0.054) ** 2)
                - 0.005 * math.exp(-((z - shoulder + 0.061) / 0.072) ** 2)
            )
        elif k > 0:
            l = curve(
                [
                    (0, 0.817),
                    (0.086, 0.905),
                    (0.19, 0.872),
                    (0.31, 0.951),
                    (0.412, 1),
                    (0.58, 0.963),
                    (0.712, 0.907),
                    (0.812, 0.893),
                    (0.918, 0.757),
                    (1, 0.57),
                ],
                h,
            )
            l *= 0.342
            # Set the radiator behind the bumper beam, leaving a return
            # on all four sides of the intake.
            throat = smooth((z - 0.263) / 0.055) * (1 - smooth((z - 0.42) / 0.048))
            l -= 0.037 * throat * (1 - smooth((abs(q) - 0.637) / 0.115))
            l -= (
                0.036
                * (1 - smooth((abs(q) - 0.42) / 0.168))
                * smooth((h - 0.201) / 0.19)
                * (1 - smooth((h - 0.737) / 0.162))
            )
        else:
            l = curve(
                [
                    (0, 0.105),
                    (0.081, 0.148),
                    (0.181, 0.157),
                    (0.224, 0.137),
                    (0.259, 0.079),
                    (0.484, 0.075),
                    (0.812, 0.066),
                    (1, 0.059),
                ],
                h,
            )
            # Keep the seam between the rear leaves straight. Only the handle
            # gets a local pocket; the number plate lives in the bumper.
            l -= (
                0.019
                * (1 - smooth((abs(q - self.split - 0.149) - 0.092) / 0.061))
                * (1 - smooth((abs(z - self.belt(x) + 0.165) - 0.031) / 0.044))
            )
        bend = math.sqrt(max(0, 1 - abs(q) ** (5 if k > 0 else 8)))
        slope = (self.width(x, z) - self.width(x - k * 0.003, z)) / 0.003
        turn = max(-0.145, min(0.04, slope)) * l * bend * abs(q) ** 6
        return Vector(
            (x + k * (l * bend + d * (0.18 + 0.82 * bend)), q * (self.width(x, z) + turn + d * q * q), z)
        )

    def bonnet(self, t, q):
        x = lerp(self.cowl, self.front, t)
        end = self.cap(1, q, self.crown(1, q))
        mid = 1 - q * q
        if self.large:
            crease = abs(q) - lerp(0.753, 0.421, t)
            fold = 0.027 * math.exp(-(crease / 0.084) ** 2) - 0.011 * math.exp(-((crease + 0.102) / 0.098) ** 2)
            z = self.belt(x) + mid * lerp(0.039, -0.048, t**2.5) + fold * math.sin(math.pi * t) * (1 - q**12)
        else:
            ridge = math.exp(-(((abs(q) - lerp(0.721, 0.462, t)) / 0.118) ** 2))
            z = self.belt(x) + mid * lerp(0.039, -0.058, t * t) + 0.019 * math.sin(math.pi * t) * ridge
        return lid_point(t, q, x, z, 0.098, self.front, end, self.belt, self.width)

    def rail(self, t):
        x = lerp(self.header, self.back + 0.097, t)
        rise = 0.072 if self.large else 0.069
        w = self.half - 0.113 - 0.061 * (1 - smooth(t / 0.173)) - 0.026 * smooth((t - 0.895) / 0.105)
        z = self.high + rise * smooth(t / 0.23) - 0.021 * smooth((t - 0.749) / 0.251)
        return x, w, z

    def header_point(self, t, q):
        x, w, z = self.rail(t)
        return Vector(
            (
                x + (0.127 * (1 - t) ** 4 - 0.054 * t**4) * (1 - q * q),
                q * w,
                z + 0.041 * (1 - q**8) + 0.012 * (1 - q * q),
            )
        )

    def screen(self, q, v):
        a = self.bonnet(0, q)
        return a.lerp(self.header_point(0, q), v) + Vector((0.037 * (1 - q * q), 0.018 * q, 0)) * math.sin(
            math.pi * v
        )

    def upper(self, x, t, s, v):
        p = Vector((x, s * self.width(x, self.belt(x)), self.belt(x)))
        return p.lerp(self.header_point(t, s), v) + Vector((0, s * 0.018 * math.sin(v * math.pi), 0))

    def rear(self, q, v, d=0):
        p = self.cap(-1, q, self.crown(-1, q)).lerp(self.header_point(1, q), v)
        p += Vector((-0.029 * (1 - q * q), 0.018 * q, 0)) * math.sin(math.pi * v)
        p.x -= d
        return p

    def roof(self, body):
        # The high roof grows out of a separate pressed shoulder above the
        # windscreen. The compact van rolls straight into a shallow crown.
        def point(t, q):
            p = self.header_point(t, q)
            if self.large:
                rise = smooth(t / 0.218) ** 0.61
                p.z += rise * (0.261 - 0.012 * q * q)
                p.y -= 0.021 * q * rise
                p.x += 0.026 * math.sin(math.pi * min(1, t / 0.218))
            return p

        ts = [
            0,
            0.012,
            0.029,
            0.052,
            0.082,
            0.115,
            0.15,
            0.175,
            0.21,
            0.24,
            0.31,
            0.405,
            0.505,
            0.609,
            0.709,
            0.805,
            0.881,
            0.944,
            1,
        ]
        qs = [math.sin(math.pi * (t - 0.5)) for t in steps(16)]
        body.grid("Paint", ts, qs, point, (0, 0, 1))
        if self.large:

            def return_edge(t, q, v):
                p = self.header_point(t, q)
                return p.lerp(point(t, q), v) + Vector((-0.007 * t**5, 0.009 * q, 0.005)) * math.sin(
                    math.pi * v
                )

            for s in (-1, 1):
                body.grid("Paint", ts, steps(5), lambda t, v: return_edge(t, s, v), (0, s, 0.1))
                body.tube(
                    "DoorSeam", [self.header_point(t, s) + Vector((0, 0.004 * s, 0)) for t in ts], 0.006, 5
                )
                body.tube(
                    "Paint", [self.header_point(t, s) + Vector((0, 0.007 * s, 0.011)) for t in ts[1:]], 0.008, 6
                )
                body.tube(
                    "DoorSeam",
                    [return_edge(1, s * 0.867, t) + Vector((-0.006, 0, 0)) for t in steps(4)],
                    0.004,
                    5,
                )
            body.grid("Paint", qs, steps(5), lambda q, v: return_edge(1, q, v), (-1, 0, 0.2))
            body.tube("DoorSeam", [self.header_point(1, q) + Vector((-0.003, 0, 0)) for q in qs], 0.004, 5)
        for s in (-1, 1):
            body.tube("Trim", [point(t, s * 0.861) + Vector((0, 0, 0.004)) for t in ts], 0.009, 6)
        for i in range(-2, 3):

            def rib(t, v):
                p = point(lerp(0.261, 0.955, t), 0.283 * i + (v - 0.5) * 0.084)
                p.z += 0.003 + 0.013 * math.sin(math.pi * v) * smooth(t / 0.063) * smooth((1 - t) / 0.063)
                return p

            body.grid(
                "Paint",
                [0, 0.061, 0.14, 0.29, 0.45, 0.61, 0.786, 0.936, 1],
                [0, 0.255, 0.745, 1],
                rib,
                (0, 0, 1),
            )
        body.patch(
            "Seat",
            8,
            6,
            lambda u, v: self.header_point(0.364 * u, 2 * v - 1) - Vector((0, 0, 0.026)),
            (0, 0, -1),
        )

    def cab(self, body, doors):
        normal = (1, 0, 1.1 if self.large else 1.21)
        glazing(
            body,
            lambda u, v: self.screen(2 * u - 1, v),
            (0.057, 0.057, 0.071, 0.061),
            normal,
            ("GlassSeal", "GlassSeal", "Paint", "Paint"),
            "Window",
            18,
        )

        def on(q, v, d=0.003):
            return self.screen(q, v) + Vector(normal).normalized() * d

        for a, b in [(0.802, -0.07), (-0.114, -0.817)]:
            body.tube("Trim", [on(lerp(a, b, t), 0.117 + 0.043 * t) for t in steps(9)], 0.012, 5)
            body.tube(
                "RubStrip", [on(lerp(a, (a + b) / 2, t), 0.04 + 0.095 * t, 0.016) for t in steps(5)], 0.01, 5
            )
        body.patch(
            "GlassSeal",
            5,
            2,
            lambda u, v: on((u - 0.5) * (0.11 + 0.161 * v), 0.811 + 0.126 * v, -0.019),
            normal,
        )
        for s in (-1, 1):
            door = doors[1 + (s < 0)]
            top = (self.header - self.post) / (self.header - self.back - 0.097)
            for fixed in [True, False]:
                a, b, lo, hi = (
                    (self.cowl, self.hinge, 0, 0.045) if fixed else (self.hinge, self.post, 0.045, top)
                )

                def pane(u, v):
                    return self.upper(lerp(a, b, u), lerp(lo, hi, u), s, v)

                out = (0, s, 0.26)
                if fixed:
                    glazing(
                        body,
                        pane,
                        (0.189, 0.079, 0.075, 0.168),
                        out,
                        ("Paint", "Paint", "Paint", "GlassSeal"),
                        "Window",
                        5,
                    )
                else:
                    glazing(
                        door,
                        pane,
                        (0.041, 0.079, 0.062, 0.105),
                        out,
                        ("GlassSeal", "Paint", "GlassSeal", "Paint"),
                        "Window",
                        11,
                    )
                    door.tube("Trim", [pane(t, 0.061) + Vector((0, s * 0.005, 0)) for t in steps(12)], 0.009, 6)
                    door.patch(
                        "GlassSeal",
                        3,
                        2,
                        lambda u, v: (
                            pane(0.043 + 0.159 * u * (1 - v), 0.06 + 0.364 * v) + Vector((0, s * 0.005, 0))
                        ),
                        out,
                    )
            self.mirror(door, s)
            self.door_trim(door, s)

    def door_trim(self, door, s):
        x = self.post
        y = self.half - 0.116
        z = self.waist
        # A stepped moulding under the glass and a painted return at the latch.
        door.box(
            "DoorTrim",
            ((self.hinge + x) / 2, s * (y - 0.007), z - 0.031),
            (self.hinge - x - 0.024, 0.029, 0.067),
        )

        def jamb(v, t):
            h = lerp(self.sill(x) + 0.016, self.belt(x) - 0.019, v)
            return (x - 0.002, s * lerp(y + 0.014, self.width(x, h) - 0.009, t), h)

        door.patch("Paint", 12, 1, jamb, (-1, 0, 0))
        door.box("Trim", (x - 0.005, s * (y + 0.047), z - 0.194), (0.009, 0.048, 0.061))
        door.box("DoorBright", (x - 0.011, s * (y + 0.047), z - 0.194), (0.005, 0.021, 0.015))
        # Armrest with a storage pocket below it and a speaker at the front.
        door.box("RubStrip", (x + 0.478, s * (y - 0.043), z - 0.311), (0.625, 0.088, 0.058))
        door.box("Trim", (x + 0.493, s * (y - 0.064), z - 0.279), (0.194, 0.041, 0.008))

        def pocket(a, v):
            return (
                x + 0.348 + (0.249 + 0.054 * v) * math.cos(a),
                s * (y - 0.015 - 0.074 * math.sin(a)),
                z - 0.653 + 0.201 * v,
            )

        angles = [math.pi * t for t in steps(12)]
        door.grid("DoorTrim", angles, [0, 0.21, 1], pocket, (0, -s, 0))
        door.tube("RubStrip", [pocket(a, 1) for a in angles], 0.009, 5)
        door.patch(
            "Trim",
            8,
            1,
            lambda u, v: Vector(pocket(math.pi * u, 0)).lerp(
                Vector((x + 0.348, s * (y - 0.015), z - 0.653)), v
            ),
            (0, 0, 1),
        )
        for mat, inner, outer, depth in [("DarkChrome", 0.091, 0.102, 0.016), ("Trim", 0.001, 0.092, 0.019)]:
            door.patch(
                mat,
                16,
                1,
                lambda u, v: (
                    x + 0.814 + lerp(inner, outer, v) * math.cos(math.tau * u),
                    s * (y - depth),
                    z - 0.534 + lerp(inner, outer, v) * math.sin(math.tau * u),
                ),
                (0, -s, 0),
            )

    def mirror(self, door, s):
        x = self.hinge - 0.131
        z = self.waist + 0.092
        centre = Vector((x, s * (self.half + 0.099), z))
        door.tube(
            "Trim",
            [
                (x + 0.044, s * (self.half - 0.029), self.waist - 0.037),
                (x + 0.034, s * (self.half + 0.019), z - 0.054),
                (x, s * (self.half + 0.074), z - 0.034),
            ],
            0.034,
            8,
        )
        height = 0.131 if self.large else 0.087

        def ring(t, i):
            def shape(f):
                return math.copysign(abs(f) ** 0.61, f)

            d, w, h = [
                (0.068, 0.032, 0.46),
                (0.055, 0.082, 0.839),
                (0.016, 0.117, 1),
                (-0.041, 0.116, 0.991),
                (-0.063, 0.107, 0.95),
                (-0.058, 0.096, 0.859),
            ][i]
            y = w * shape(math.cos(t))
            return centre + Vector((d - 0.215 * y, s * y, height * h * shape(math.sin(t))))

        angles = [math.tau * t for t in steps(16)]
        door.grid(
            "Trim",
            angles,
            [0, 1, 2, 3, 4],
            ring,
            lambda u, v: (0.6 - v, s * math.cos(u * math.tau), math.sin(u * math.tau)),
        )
        door.grid("RubStrip", angles, [4, 5], ring, (-1, 0, 0))
        for i, mat, dx in [(0, "Trim", 0.072), (5, "DoorMirror", -0.063)]:
            door.grid(
                mat,
                angles,
                [0, 1],
                lambda t, v: (centre + Vector((dx, 0, 0))).lerp(ring(t, i), v),
                (1 if i == 0 else -1, 0, 0),
            )
        if self.large:
            door.tube(
                "Trim",
                [centre + Vector((-0.066 - 0.018 * t, s * 0.087 * t, -0.055)) for t in (-1, 1)],
                0.005,
                5,
            )
        door.tube("Optic", [ring(-0.19 + t * 0.593, 1) + Vector((0.006, 0, 0)) for t in steps(5)], 0.005, 5)

    def load_box(self, body, doors):
        top = (self.header - self.post) / (self.header - self.back - 0.097)

        def panel(x, s, v):
            t = lerp(top, 1, (self.post - x) / (self.post - self.back))
            return self.upper(x, t, s, v)

        for s in (-1, 1):
            # Two indented pressings with their own returns. The short forward
            # one belongs to the loading door and the other to the rear quarter.
            for a, b in [(self.post, self.slide), (self.slide, self.back)]:
                us = [
                    0,
                    0.03,
                    0.063,
                    0.081,
                    0.11,
                    0.14,
                    0.22,
                    0.38,
                    0.53,
                    0.73,
                    0.856,
                    0.893,
                    0.919,
                    0.94,
                    0.972,
                    1,
                ]
                vs = [
                    0,
                    0.067,
                    0.112,
                    0.147,
                    0.179,
                    0.221,
                    0.36,
                    0.605,
                    0.765,
                    0.802,
                    0.847,
                    0.881,
                    0.914,
                    0.968,
                    1,
                ]

                def pressing(u, v):
                    p = panel(lerp(a, b, u), s, v)
                    x = max(0, abs(2 * u - 1) - 0.693)
                    z = max(0, abs(2 * v - 1) - 0.461)
                    r = math.hypot(x, z * 0.675)
                    inset = 1 - smooth((r - 0.112) / 0.062)
                    # Preserve a flat panel within the narrow stamped shoulder.
                    flat = lerp(self.half - 0.039, self.half - 0.100, v)
                    p.y = lerp(p.y, s * flat, inset)
                    return p

                body.grid("Paint", us, vs, pressing, (0, s, 0.11))

            # Guide rail follows the side wall to the last pillar.
            def track(t, v, d):
                x = lerp(self.slide - 0.015, self.back + 0.118, t)
                p = panel(x, s, 0.044 + 0.059 * v)
                return p + Vector((0, s * d, 0))

            body.patch("Trim", 11, 2, lambda u, v: track(u, v, 0.006), (0, s, 0))
            body.patch(
                "DarkChrome", 10, 1, lambda u, v: track(0.029 + 0.936 * u, 0.39 + 0.184 * v, 0.011), (0, s, 0)
            )
            for t in (0, 1):
                body.box("DoorTrim", track(t, 0.5, 0.005), (0.038, 0.019, 0.064))
            # The fixed rear quarter meets the sliding door over the wheel.
            # The seam and the rail describe the mechanism; the cab doors open.
            for x in (self.post, self.slide):
                body.tube(
                    "DoorSeam",
                    [panel(x, s, 0.929 * t) + Vector((0, s * 0.004, 0)) for t in steps(12)],
                    0.004,
                    5,
                )
            body.tube(
                "DoorSeam",
                [
                    panel(lerp(self.post, self.slide, t), s, 0.929) + Vector((0, s * 0.004, 0))
                    for t in steps(12)
                ],
                0.004,
                5,
            )
            gap = abs(self.slide - self.axles[1])
            stop = self.r + math.sqrt(self.arch**2 - gap**2) if gap < self.arch else self.sill(self.slide)

            def flank(x, z, offset=0.003):
                return Vector((x, s * (self.width(x, z) + offset), z))

            body.tube(
                "DoorSeam",
                [flank(self.slide, lerp(stop, self.belt(self.slide), v)) for v in steps(12)],
                0.004,
                5,
            )
            # Pull handle on the sliding door. One strip of protective moulding
            # stops at each door break and turns down before the wheel arch.
            x, z = self.post - 0.167, self.waist - 0.131
            body.ellipsoid("DoorTrim", flank(x, z), (0.102, 0.013, 0.037), 13, 5)

            def slider(t, a):
                return flank(
                    x + 0.188 * (t - 0.5),
                    z + 0.009 + 0.016 * math.sin(a),
                    0.005 + 0.028 * math.sin(math.pi * t) ** 0.52 + 0.009 * math.cos(a),
                )

            body.grid(
                "RubStrip",
                [0, 0.072, 0.191, 0.52, 0.849, 0.941, 1],
                [math.tau * t for t in steps(8)],
                slider,
                lambda u, v: (0, s * math.cos(math.tau * v), math.sin(math.tau * v)),
            )
            for mesh, a, b in [
                (body, self.axles[1] + self.arch + 0.043, self.post - 0.008),
                (
                    doors[1 + (s < 0)],
                    self.post + 0.01,
                    min(self.hinge - 0.02, self.axles[0] - self.arch - 0.045),
                ),
            ]:
                height = 0.674 if self.large else 0.553
                length = 0.084 if self.large else 0.048

                def guard(t, v):
                    x = lerp(a, b, t)
                    z = height + length * (v - 0.5) + 0.01 * t
                    return flank(x, z, 0.004 + 0.012 * math.sin(math.pi * v))

                mesh.grid("RubStrip", steps(10), [0, 0.168, 0.825, 1], guard, (0, s, 0))
                for t in [0, 1]:
                    mesh.patch(
                        "Trim",
                        1,
                        3,
                        lambda u, v: guard(t, v) - Vector((0, s * 0.014 * u, 0)),
                        (t * 2 - 1, 0, 0),
                    )
            for axle in self.axles:
                for dx in (-1, 1):
                    x = axle + dx * (self.arch + 0.023)
                    body.box("Trim", (x, s * (self.half - 0.146), self.r - 0.021), (0.03, 0.176, 0.129))
            body.box(
                "Seat",
                ((self.axles[0] + self.axles[1]) / 2, s * (self.half - 0.11), self.threshold + 0.076),
                (self.axles[0] - self.axles[1] - 2 * self.arch, 0.084, 0.144),
            )
        # A solid partition isolates the front seats and avoids see-through
        # bodywork when the rear windows reveal the floor of the smaller van.
        x = self.post - 0.086
        body.box("DoorTrim", (x, 0, 0.653), (0.036, 2 * self.half - 0.197, 0.552))
        body.patch(
            "DoorTrim",
            10,
            2,
            lambda u, v: (
                x,
                (2 * u - 1) * lerp(self.half - 0.045, self.half - 0.112, v),
                lerp(0.842, self.high + 0.036, v),
            ),
            (1, 0, 0),
        )
        for i in range(-3, 4):
            body.box("RubStrip", (x - 0.011, i * 0.188, 1.176), (0.025, 0.049, 0.561))
        body.box(
            "Seat",
            ((self.cowl + self.back) / 2, 0, self.threshold + 0.16),
            (self.cowl - self.back, 2 * self.half - 0.315, 0.051),
        )
        body.box("Seat", (self.cowl - 0.053, 0, self.waist - 0.321), (0.043, 2 * self.half - 0.318, 0.63))
        if not self.large:
            body.box("RubStrip", ((self.back + x) / 2, 0, 0.58), (x - self.back, 1.455, 0.041))
            for y in range(-4, 5):
                body.box(
                    "DoorTrim", ((self.back + x) / 2, y * 0.146, 0.613), (x - self.back - 0.127, 0.031, 0.019)
                )

    def undertray(self, body):
        # Meet the bumper returns and stay between the tyres at each axle.
        # A full-length rectangular floor reaches out through the fog lamps.
        sections = [
            (self.back + 0.192, 0.72, 0.278), (-2.03, 0.72, 0.249),
            (-1.19, 0.72, 0.239), (-1.15, 0.895, 0.239),
            (1.15, 0.895, 0.239), (1.19, 0.72, 0.239),
            (self.front - 0.192, 0.72, 0.278),
        ]

        def point(i, side, top):
            x, half, z = sections[i]
            return (x, side * half, z + 0.06 * top)

        for side in (-1, 1):
            body.grid("Trim", range(len(sections)), [0, 1], lambda i, v: point(i, side, v), (0, side, 0))
            body.grid("Trim", [-1, 1], [0, 1], lambda s, v: point(0 if side < 0 else -1, s, v), (side, 0, 0))
        for top in (0, 1):
            body.grid("Trim", range(len(sections)), [-1, 1], lambda i, s: point(i, s, top), (0, 0, 2 * top - 1))

    def make(self):
        body, trim = Skin(), Skin()
        doors = {1: Skin(), 2: Skin()}
        for s in (-1, 1):
            for start, end, cab in [
                (self.back, self.post, False),
                (self.post, self.hinge, True),
                (self.hinge, self.front, False),
            ]:
                side(
                    doors[1 + (s < 0)] if cab else body,
                    s,
                    start,
                    end,
                    cab,
                    axles=self.axles,
                    arch=self.arch,
                    belt=self.belt,
                    foot=self.sill,
                    width=self.width,
                    lining=self.half - 0.116,
                    radius=self.r,
                    lift=self.waist - 0.939,
                )

            def shut(t):
                q = 0.825 - 0.269 * smooth(t) if self.large else 0.862 - 0.218 * smooth(t)
                return self.bonnet(t, s * q) + Vector((0, 0, 0.003))

            body.tube("DoorSeam", [shut(t) for t in steps(17)], 0.0035, 5)
        qs = [math.sin(math.pi * (t - 0.5)) for t in steps(NOSE_STEPS if self.large else 32)]
        body.grid("Paint", steps(14), qs, self.bonnet, (0, 0, 1))
        end, span = (1, 0.556) if self.large else (0.937, 0.647)
        body.tube(
            "DoorSeam",
            [self.bonnet(end, span * (2 * t - 1)) + Vector((0, 0, 0.003)) for t in steps(20)],
            0.003,
            5,
        )
        self.roof(body)
        self.cab(body, doors)
        self.load_box(body, doors)
        if self.large:
            self.undertray(body)
        mount = front_fittings(self, body, trim)
        back_fittings(self, body, trim)
        root = finish(
            self.name, body, trim, doors, mount, [(self.hinge, 0.99492162 if self.large else 0.8964073)]
        )
        root["cabHeader"] = [self.header - 0.022, self.high + 0.016]
        if self.large:
            root["undertray"] = True
        return root


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    for model in (Van(False), Van(True)):
        if not args or model.name in args:
            export(model.name, model.make)
