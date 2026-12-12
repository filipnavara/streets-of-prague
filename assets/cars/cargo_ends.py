"""Moulded bumpers, split load doors and lamps fitted to both cargo shells."""

import math
from mathutils import Vector
from sedan_surfaces import curve, lerp, smooth
from coachwork import glazing, side_lamps, steps


def plate(mesh, k, x, y, z):
    mesh.box("Trim", (k * (x - 0.024), y, z), (0.036, 0.533, 0.124))
    mesh.patch("Plate", 1, 1, lambda u, v: (k * x, y + (u - 0.5) * 0.514, z + 0.108 * (v - 0.5)), (k, 0, 0))
    mesh.patch(
        "EUBlue",
        1,
        1,
        lambda u, v: (k * (x + 0.002), y - k * (0.219 + 0.036 * u), z + 0.104 * (v - 0.5)),
        (k, 0, 0),
    )


GRILLE_ROWS = [0, 0.045, 0.17, 0.32, 0.42, 0.56, 0.71, 0.86, 0.954, 1]
NOSE_STEPS = 38


def radiator(u, v):
    half = curve([
        (0, 0.364), (0.045, 0.423), (0.42, 0.526), (0.56, 0.537),
        (0.71, 0.514), (0.954, 0.432), (1, 0.383),
    ], v)
    return half * u, 0.642 + 0.342 * v - 0.009 * u * u * (2 * v - 1)


def surround(van, body, seam, qs):
    # The painted shell ends at the radiator. Match its perimeter exactly,
    # then fan the two cheeks out to the corners and back to the wheel arches.
    n = NOSE_STEPS // 2
    for s in (-1, 1):
        def row(i, v):
            if i <= 7:
                return radiator(s * i / 7, v)
            q, z = radiator(s, v)
            t = (i - 7) / (n - 7)
            return lerp(q, s, 1 - (1 - t) ** 1.65), z + 0.035 * t

        def skin(q, z):
            fade = max(0, 1 - (z - seam(q)) / 0.16)
            return van.cap(1, q, z) + Vector((0, 0.01 * q**13 * fade**2, 0))

        body.grid("Paint", range(7, n + 1), GRILLE_ROWS, lambda i, v: skin(*row(i, v)), (1, 0, 0))
        for edge in (0, 1):
            def bridge(i, t):
                q, z = row(i, edge)
                end = qs[n + s * i]
                height = van.crown(1, end) if edge else seam(end)
                return skin(lerp(q, end, t), lerp(z, height, t))

            body.grid("Paint", range(n + 1), [0, 0.4, 0.74, 1], bridge, (1, 0, 0))


def bumper(van, body, m, k):
    nose = k > 0
    tall = nose and van.large
    x = van.front if nose else van.back
    lo = van.sill(x)
    top = van.belt(x)
    h = top - lo
    qs = [math.sin((t - 0.5) * math.pi) for t in steps(NOSE_STEPS if tall else 46)]

    def seam(q):
        if nose:
            if van.large:
                return curve([(0, 0.58), (0.45, 0.565), (0.593, 0.598), (0.765, 0.636), (1, 0.604)], abs(q))
            return lo + h * (0.624 + 0.09 * q * q)
        return lo + 0.224 * h

    def guard(q, t):
        z = lerp(lo, seam(q), t)
        if tall:
            # Continue the black wrap outside the steel wing at the side joint.
            # The inset under the two lamps and the air duct gives their rims depth.
            mid = abs(q)
            duct = smooth((z - 0.321) / 0.052) * (1 - smooth((z - 0.453) / 0.072))
            pocket = smooth((z - 0.347) / 0.058) * (1 - smooth((z - 0.537) / 0.063))
            depth = -0.035 * duct * (1 - smooth((mid - 0.424) / 0.135))
            depth -= 0.044 * pocket * smooth((mid - 0.558) / 0.086) * (1 - smooth((mid - 0.893) / 0.088))
            return van.cap(k, q, z, depth) + Vector((0, 0.01 * q**13, 0))
        return van.cap(k, q, z)

    m.grid("RubStrip", qs, steps(10 if nose else 5), guard, (k, 0, 0))

    def lip(q, v):
        return guard(q, 0) + Vector((-k * 0.046 * v, -0.014 * q * v, -0.035 * v))

    body.grid("Trim", qs, [0, 1], lip, (k, 0, -1))
    body.grid(
        "Trim", qs, [0, 1], lambda q, v: lip(q, 1).lerp(Vector((x - k * 0.192, 0.72 * q, 0.278)), v), (0, 0, -1)
    )

    def panel(q, t):
        z = lerp(seam(q), van.crown(k, q), t)
        return van.cap(k, q, z)

    if tall:
        surround(van, body, seam, qs)
    else:
        body.grid("Paint", qs, steps(10 if nose else 14), panel, (k, 0, 0))
    # Carry the unpainted corners round to the wheel arch. The moulding
    # follows the wing and tapers away at the lip of the arch.
    for s in (-1, 1):
        axle = van.axles[0 if nose else 1]

        def cheek(t, v):
            z = lerp(lo, seam(s), v)
            dx = math.sqrt(max(0, (van.arch + 0.02) ** 2 - max(0, z - van.r) ** 2))
            station = lerp(x, axle + k * dx, t)
            z += t * (van.sill(station) - lo) * (1 - v)
            offset = 0.01 + 0.001 * t if tall else 0.011 * min(1, t * 8)
            return (station, s * (van.width(station, z) + offset), z)

        m.patch("RubStrip", 9, 10, cheek, (0, s, 0))
        if tall:
            m.patch("RubStrip", 8, 1, lambda u, v: Vector(cheek(u, 1)) - Vector((0, s * 0.02 * v, 0)),
                    (0, 0, 1))
        m.patch("Trim", 1, 10, lambda u, v: Vector(cheek(1, v)) - Vector((0, s * 0.039 * u, 0)), (-k, 0, 0))
        body.tube("DoorSeam", [cheek(t, 1) for t in steps(9)], 0.004, 5)
    return lo, top


def high_roof_front(m, at):
    # A folded hexagonal radiator above a separate bumper beam. The leading
    # edge of each blade sits behind the rolled frame, even at the corners.
    def mouth(u, v, d):
        return at(*radiator(u, v), d)

    def air_intake(u, v, d):
        half = 0.543 - 0.087 * v - 0.042 * (1 - v) ** 8
        return at(u * half, 0.357 + 0.132 * v, d)

    for shape, layers, rows in [
        (mouth, 4, GRILLE_ROWS),
        (air_intake, 2, [0, 0.13, 0.42, 0.77, 1]),
    ]:
        grille = shape is mouth

        def recessed(u, v, depth):
            if grille:
                # The black backing and the slats sit behind a rolled metal
                # edge. Inset the entire range, including the ends of the slats.
                return shape(u * 0.955, 0.055 + 0.89 * v, depth - 0.045)
            return shape(u, v, depth - 0.025 * (1 - u**6) * (1 - (2 * v - 1)**4))

        m.grid("Trim", steps(14), rows, lambda u, v: recessed(2 * u - 1, v, 0.01), (1, 0, 0))
        for s in (-1, 1):
            border = ([(s * t, 0) for t in steps(7)] + [(s, v) for v in rows[1:]]
                      + [(s * (1 - t), 1) for t in steps(7)[1:]])

            def rim(i, shrink, depth):
                u, v = border[i]
                return shape(u * (1 - 0.045 * shrink), v + (0.5 - v) * 0.11 * shrink, depth)

            profile = [
                ("RubStrip", 0, 0.32, 0, 0.006),
                ("DarkChrome", 0.32, 0.57, 0.006, 0.004),
                ("Trim", 0.57, 1, 0.004, -0.035),
            ] if grille else [
                ("RubStrip", -0.87, -0.25, -0.013, 0.013),
                ("Trim", -0.25, 0, 0.013, 0.01),
            ]
            for mat, w0, w1, a, b in profile:
                m.grid(mat, range(len(border)), [0, 1], lambda i, t: rim(i, lerp(w0, w1, t), lerp(a, b, t)),
                       (1, 0, 0))
        for i in range(layers):
            h = (i + 0.53) / layers
            for mat, a, b, d0, d1 in [
                ("RubStrip", -0.046, 0.019, 0.016, 0.026), ("DarkChrome", 0.019, 0.036, 0.026, 0.021)
            ]:
                m.patch(mat, 14, 1, lambda u, v: recessed(1.929 * (u - 0.5), h + lerp(a, b, v),
                                                          lerp(d0, d1, v)), (1, 0, 0))
        for x in (-0.68, -0.32, 0.32, 0.68):
            m.grid("DoorTrim", [0, 1], rows, lambda u, v: recessed(x + 0.022 * u, v, 0.014), (1, 0, 0))

    # Mount the badge inside the radiator and keep the plate on the solid beam.
    for mat, rx, rz, d in [("Chrome", 0.098, 0.059, -0.008), ("Trim", 0.089, 0.05, -0.003)]:
        m.patch(mat, 20, 2, lambda u, v: at(rx * v * math.cos(u * math.tau),
                                          0.857 + rz * v * math.sin(u * math.tau), d), (1, 0, 0))
    m.tube("Chrome", [at(-0.049, 0.877, 0.003), at(0, 0.838, 0.003), at(0.049, 0.877, 0.003)], 0.006, 5)
    plate(m, 1, at(0, 0.574, 0.026).x, 0, 0.564)

    for s in (-1, 1):
        # The upper and lower edges turn at different rates as the glass
        # wraps round the wing. Leave a strip of painted steel at the grille.
        unit = side_lamps(
            m, at, s,
            [(0.577, 0.885, 0.919), (0.663, 0.789, 0.958), (0.729, 0.778, 0.985),
             (0.876, 0.798, 1.028), (0.976, 0.835, 1.049), (0.999, 0.922, 1.063)],
            [
                ("LampHousing", 0, 1, 0, 1, 0.014),
                ("LensBed", 0.028, 0.972, 0.072, 0.915, 0.018),
                ("ProjectorGlass", 0.059, 0.957, 0.126, 0.807, 0.021),
                ("Lamp", 0.104, 0.854, 0.097, 0.164, 0.027),
                ("Indicator", 0.835, 0.946, 0.381, 0.594, 0.027),
            ], True,
        )

        # Wide, faceted high-beam reflector, with a thin chromed brow.
        for mat, left, right, base, high, d in [
            ("Chrome", 0.087, 0.478, 0.216, 0.753, 0.026),
            ("LensBed", 0.112, 0.463, 0.283, 0.732, 0.03),
            ("LampHousing", 0.149, 0.441, 0.357, 0.712, 0.032),
            ("Optic", 0.185, 0.426, 0.381, 0.458, 0.035),
            ("Lamp", 0.216, 0.389, 0.479, 0.539, 0.036),
        ]:
            m.patch(mat, 5, 2, lambda u, v: unit(lerp(left, right, u) + 0.046 * v,
                                                 lerp(base, high, v) - 0.046 * u, d), (1, s * 0.26, 0))

        # One outboard projector behind the common glass. Compensate for
        # the ascending top edge so the lens stands upright.
        def bowl(a, r, d):
            x, y = math.cos(a * math.tau), math.sin(a * math.tau)
            return unit(0.652 + 0.118 * r * x, 0.492 + 0.306 * r * y - 0.058 * r * x, d)

        for mat, r0, r1, d0, d1 in [
            ("Chrome", 1, 0.87, 0.026, 0.033), ("LensBed", 0.87, 0.67, 0.033, 0.025),
            ("ProjectorGlass", 0.67, 0, 0.025, 0.036),
        ]:
            m.patch(mat, 14, 1, lambda u, v: bowl(u, lerp(r0, r1, v), lerp(d0, d1, v)), (1, s * 0.47, 0))
        m.patch("Lamp", 12, 1, lambda u, v: bowl(u, 0.23 * v, 0.038), (1, s * 0.49, 0))
        m.patch("LensCover", 15, 5, lambda u, v: unit(u, v, 0.018 + 0.03 * math.sin(v * math.pi) ** 0.5),
                (1, s * 0.42, 0))
        if s > 0:
            mount = list(unit(0.652, 0.5, 0.05))

        # A continuous moulded return around the fog lamp. The rings share
        # vertices along their edges so the liner cannot pierce the lens.
        def fog(a, size, depth):
            x, y = math.cos(a), math.sin(a)
            v = size * math.copysign(abs(y) ** 0.49, y)
            u = size * math.copysign(abs(x) ** 0.49, x)
            q = 0.798 + u * 0.168 - 0.041 * v
            return at(s * q, 0.492 + 0.092 * v + 0.021 * u, depth)

        rings = [
            ("RubStrip", 1, 0.86, -0.003, 0.009), ("Trim", 0.86, 0.68, 0.009, -0.016),
            ("DoorTrim", 0.68, 0.49, -0.016, -0.019), ("LensBed", 0.49, 0.37, -0.019, -0.006),
            ("ProjectorGlass", 0.37, 0.22, -0.006, -0.009), ("Optic", 0.22, 0, -0.009, -0.003),
        ]
        for mat, outer, inner, a, b in rings:
            m.patch(mat, 16, 1, lambda u, v: fog(u * math.tau, lerp(outer, inner, v), lerp(a, b, v)),
                    (1, s * 0.44, 0))
    return mount


def front_fittings(van, body, m):
    lo, _ = bumper(van, body, m, 1)

    def at(q, z, d=0):
        return van.cap(1, q, z, d)

    def band(mat, left, right, base, high, depth, cols=12, rows=1):
        m.patch(mat, cols, rows, lambda u, v: at(lerp(left, right, u), lerp(base, high, v), depth), (1, 0, 0))

    if van.large:
        return high_roof_front(m, at)

    # A low radiator panel just below the bonnet and a wide lower
    # intake for the compact van, with a solid bumper beam between them.
    band("Trim", -0.494, 0.494, 0.618, 0.733, 0.013, 24, 5)
    for z in [0.633, 0.675, 0.712]:
        band("RubStrip", -0.484, 0.484, z, z + 0.012, 0.022, 22)
    band("DarkChrome", -0.497, 0.497, 0.718, 0.731, 0.026, 22)

    def vent(u, v, d):
        return at((2 * u - 1) * (0.751 - 0.077 * v), 0.292 + 0.157 * v, d)

    m.patch("Trim", 29, 6, lambda u, v: vent(u, v, 0.011), (1, 0, 0))
    for edge in (0, 1):
        m.patch("RubStrip", 24, 1, lambda u, t: vent(u, edge, 0.01 + 0.019 * t), (0, 0, 1 - 2 * edge))
        m.patch("RubStrip", 1, 6, lambda t, v: vent(edge, v, 0.01 + 0.019 * t), (0, 1 - 2 * edge, 0))
    m.tube("DarkChrome", [vent(t, 0, 0.03) for t in steps(22)], 0.006, 5)
    for z in [0.311, 0.348, 0.387, 0.423]:
        band("RubStrip", -0.682, 0.682, z, z + 0.014, 0.024, 23)
    for j in range(-9, 10):
        band("DoorTrim", j * 0.071 - 0.005, j * 0.071 + 0.005, 0.299, 0.435, 0.022, 1, 5)
    badge_z = 0.682
    plate_z = 0.513
    outline = [
        (0.424, 0.643, 0.713),
        (0.543, 0.607, 0.757),
        (0.701, 0.624, 0.789),
        (0.875, 0.659, 0.809),
        (0.983, 0.734, 0.821),
    ]
    for s in (-1, 1):
        unit = side_lamps(
            m,
            at,
            s,
            outline,
            [
                ("LampHousing", 0, 1, 0, 1, 0.014),
                ("LensBed", 0.025, 0.98, 0.088, 0.912, 0.019),
                ("ProjectorGlass", 0.056, 0.94, 0.181, 0.819, 0.023),
                ("Lamp", 0.044, 0.908, 0.119, 0.212, 0.027),
                ("Indicator", 0.799, 0.934, 0.37, 0.721, 0.028),
            ],
            True,
        )
        for centre in (0.273, 0.574):
            for mat, x0, x1, y0, y1, d in [
                ("Chrome", -0.131, 0.136, 0.244, 0.811, 0.027),
                ("LampHousing", -0.11, 0.113, 0.298, 0.766, 0.03),
                ("LensBed", -0.094, 0.092, 0.331, 0.733, 0.033),
                ("ProjectorGlass", -0.075, 0.081, 0.397, 0.682, 0.036),
                ("Lamp", -0.063, 0.059, 0.461, 0.558, 0.04),
            ]:
                m.patch(
                    mat,
                    4,
                    2,
                    lambda u, v: unit(
                        centre + lerp(x0, x1, u) + 0.038 * v, lerp(y0, y1, v), d + 0.003 * math.sin(u * math.pi)
                    ),
                    (1, s * 0.31, 0),
                )
        m.patch(
            "LensCover", 14, 4, lambda u, v: unit(u, v, 0.047 + 0.004 * math.sin(math.pi * v)), (1, s * 0.4, 0)
        )
        if s > 0:
            mount = list(unit(0.59, 0.51, 0.054))

        def vent(t, v, d):
            q = lerp(0.697 + 0.028 * v, 0.93 - 0.011 * v, t)
            return at(s * q, lo + 0.064 + 0.132 * v + 0.013 * t, d)

        m.patch("Trim", 9, 4, lambda t, v: vent(t, v, 0.018), (1, s * 0.5, 0))
        for mat, left, right, base, high, d in [
            ("LensBed", 0.17, 0.836, 0.238, 0.744, 0.022),
            ("ProjectorGlass", 0.218, 0.786, 0.293, 0.693, 0.027),
            ("Optic", 0.274, 0.729, 0.398, 0.58, 0.032),
        ]:
            m.patch(
                mat, 5, 2, lambda u, v: vent(lerp(left, right, u), lerp(base, high, v), d), (1, s * 0.44, 0)
            )
    x = max(at(q, plate_z + dz).x for q in (0, 0.156, 0.318) for dz in (-0.058, 0.0, 0.058)) + 0.032
    plate(m, 1, x, 0, plate_z)
    for mat, r, d in [("Chrome", 0.067, 0.035), ("Trim", 0.056, 0.041)]:
        m.patch(
            mat,
            16,
            2,
            lambda u, v: at(
                r * v * math.cos(u * math.tau), badge_z + 0.844 * r * v * math.sin(u * math.tau), d
            ),
            (1, 0, 0),
        )
    m.tube(
        "Chrome",
        [at(-0.031, badge_z + 0.016, 0.048), at(0, badge_z - 0.014, 0.048), at(0.031, badge_z + 0.016, 0.048)],
        0.004,
        5,
    )
    return mount


def back_fittings(van, body, m):
    lo, top = bumper(van, body, m, -1)

    def at(q, z, d=0):
        return van.cap(-1, q, z, d)

    def up(q, v, d=0):
        return van.rear(q, v, d)

    # The upper and lower portions of the door share a vertical split.
    # The larger leaf on the small van carries the wiper.
    split = van.split
    low = lo + (top - lo) * 0.268
    for s in (-1, 1):

        def panel(u, v):
            return up(lerp(split, s * 0.871, u), v)

        if van.large:

            def pressed(u, v):
                p = panel(u, v)
                x = max(0, abs(2 * u - 1) - 0.656)
                z = max(0, abs(2 * v - 1) - 0.539)
                p.x += 0.028 * (1 - smooth((math.hypot(x, z) - 0.132) / 0.108))
                return p

            samples = [
                0,
                0.031,
                0.062,
                0.088,
                0.133,
                0.169,
                0.205,
                0.41,
                0.62,
                0.795,
                0.832,
                0.878,
                0.916,
                0.942,
                0.979,
                1,
            ]
            body.grid("Paint", samples, samples, pressed, (-1, 0, 0.1))
        else:
            glazing(
                body,
                panel,
                (0.055, 0.046, 0.069, 0.113),
                (-1, 0, 0.121),
                ("Paint", "Paint", "Paint", "Paint"),
                "RearWindow",
                11,
            )
        body.patch("Paint", 5, 9, lambda u, v: up(s * lerp(0.871, 1, u), v), (-1, s * 0.55, 0.16))
        m.tube("DoorSeam", [up(s * 0.867, t, 0.005) for t in steps(11)], 0.004, 5)
        m.tube(
            "DoorSeam", [at(s * lerp(0.76, 0.867, t), lerp(low, top, t), 0.006) for t in steps(12)], 0.004, 5
        )
        # A pillar lamp wraps the quarter. The long lens continues up to
        # the roof on the taller model, with the reversing optic below.
        for mat, a, b, c, d, offset in [
            ("Trim", 0.797, 0.997, 0, 0.943, 0.014),
            ("RedLens", 0.817, 0.978, 0, 0.917, 0.019),
            ("Tail", 0.842, 0.885, 0.061, 0.903, 0.023),
            ("Tail", 0.916, 0.947, 0.093, 0.891, 0.024),
        ]:
            extent = 0.921 if van.large else 0.86
            m.patch(
                mat,
                5,
                8,
                lambda u, v: (
                    up(s * lerp(a, b, u), lerp(c, d, v) * extent, offset) - Vector((0, 0, 0.007 * (1 - v) ** 8))
                ),
                (-1, s * 0.53, 0.05),
            )
        for z in [0.064, 0.138, 0.212, 0.286, 0.36, 0.434, 0.508, 0.582, 0.656, 0.73]:
            m.patch(
                "RedLens",
                4,
                1,
                lambda u, v: up(s * (0.827 + 0.144 * u), z + 0.008 * v, 0.027),
                (-1, s * 0.55, 0.05),
            )
        bottom = low + 0.037
        for mat, a, b, c, d, offset in [
            ("Trim", 0.781, 0.999, 0, 1, 0.014),
            ("RedLens", 0.803, 0.984, 0.039, 1, 0.019),
            ("Tail", 0.824, 0.957, 0.073, 0.237, 0.024),
            ("LampHousing", 0.818, 0.964, 0.282, 0.662, 0.023),
            ("LensBed", 0.828, 0.951, 0.318, 0.633, 0.026),
            ("Optic", 0.845, 0.941, 0.352, 0.433, 0.031),
            ("Indicator", 0.845, 0.941, 0.52, 0.608, 0.031),
            ("Tail", 0.824, 0.957, 0.704, 0.945, 0.025),
        ]:

            def lens(u, v):
                rim = 0.064 * (max(0, 1 - 6 * v) ** 2 + max(0, 6 * v - 5) ** 2)
                return at(s * lerp(a, b, lerp(rim, 1 - rim, u)), lerp(bottom, top, lerp(c, d, v)), offset)

            m.grid(
                mat,
                steps(6),
                [0, 0.04, 0.16, 0.5, 0.84, 0.96, 1] if b - a > 0.16 else [0, 0.16, 0.84, 1],
                lens,
                (-1, s * 0.61, 0),
            )

        def cover(u, v):
            edge = 0.011 * max(0, 1 - 7 * min(v, 1 - v)) ** 2
            return at(
                s * lerp(0.787 + edge, 0.995 - edge, u),
                lerp(bottom, top, v),
                0.036 + 0.009 * math.sin(math.pi * u),
            )

        m.grid(
            "LensCover", steps(8), [0, 0.05, 0.17, 0.29, 0.49, 0.67, 0.85, 0.96, 1], cover, (-1, s * 0.42, 0)
        )
        for z in (low + 0.152, top - 0.073):
            p = at(s * 0.752, z, 0.019)
            m.box("RubStrip", p, (0.036, 0.093, 0.04))
            m.tube("DarkChrome", [p + Vector((-0.015, s * 0.009, h)) for h in [-0.031, 0.031]], 0.013, 7)
            m.ellipsoid("DarkChrome", p + Vector((-0.02, -s * 0.027, 0)), (0.005, 0.007, 0.007), 7, 3)
        if van.large:
            m.box("RubStrip", up(s * 0.835, 0.677, 0.021), (0.036, 0.084, 0.049))
        m.patch(
            "RedLens",
            7,
            1,
            lambda u, v: at(s * (0.55 + 0.217 * u), lo + 0.079 + 0.026 * v, 0.014),
            (-1, s * 0.37, 0),
        )
        for q in (0.322, 0.77):
            m.patch(
                "Trim",
                9,
                1,
                lambda u, v: at(
                    s * q + (0.012 + 0.003 * v) * math.cos(math.tau * u),
                    lo + 0.052 + (0.01 + 0.003 * v) * math.sin(math.tau * u),
                    0.011,
                ),
                (-1, s * 0.33, 0),
            )
    m.tube(
        "DoorSeam",
        [at(split, lerp(low, top, t), 0.006) for t in steps(12)] + [up(split, v, 0.006) for v in steps(14)[1:]],
        0.005,
        5,
    )
    m.tube("DoorSeam", [at(0.76 * (2 * t - 1), low, 0.008) for t in steps(24)], 0.005, 5)
    # Tread pad over the bumper with rear-facing ribs on the step.
    m.patch(
        "Trim",
        28,
        3,
        lambda u, v: at(1.43 * (u - 0.5), lo + (top - lo) * (0.208 + 0.036 * v), 0.014),
        (-1, 0, 1),
    )
    for i in range(-8, 9):
        m.patch(
            "RubStrip",
            1,
            2,
            lambda u, v: at(0.077 * i + 0.015 * u, lo + (top - lo) * (0.207 + 0.037 * v), 0.019),
            (-1, 0, 1),
        )
    m.patch("RedLens", 8, 1, lambda u, v: up((u - 0.5) * 0.372, 0.928 + 0.042 * v, 0.009), (-1, 0, 0.08))
    if not van.large:
        m.tube("Trim", [up(0.266 + 0.375 * t, 0.138 + 0.025 * t, 0.007) for t in steps(8)], 0.009, 5)
        m.tube("RubStrip", [up(0.302 + 0.15 * t, 0.063 + 0.088 * t, 0.014) for t in steps(5)], 0.01, 5)
    # Registration glyphs are centred on the vehicle, never across a door seam.
    z = lo + 0.089 if van.large else lo + 0.101
    x = max(-at(q, z + dz).x for q in (0, 0.152, 0.324) for dz in (-0.061, 0, 0.061)) + 0.016
    plate(m, -1, x, 0, z)
    m.ellipsoid("Trim", at(split + 0.144, top - 0.165, 0.008), (0.023, 0.132, 0.052), 16, 6)
    m.box("RubStrip", at(split + 0.144, top - 0.152, 0.033), (0.025, 0.183, 0.041))
    m.box("DarkChrome", at(split + 0.144, top - 0.145, 0.047), (0.009, 0.147, 0.013))
