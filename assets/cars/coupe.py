"""Kronberg Silhouette. Build the close body with blender -b -P assets/cars/coupe.py.
The fleet build calls coupe() with fewer sections for the overhead body.
"""

import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NOSE, TAIL = 2.24, -2.24
COWL, DECK = 0.88, -1.67
HINGE, LATCH = 0.78, -0.64
AXLES = (1.29, -1.22)
RADIUS = 0.352


def samples(a, b, count):
    return [a + (b - a) * i / count for i in range(count + 1)]


def blend(x, a, b):
    t = min(1, max(0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def width(x):
    return (
        0.891
        + 0.042 * math.exp(-(((x - 1.3) / 0.59) ** 2))
        + 0.082 * math.exp(-(((x + 1.24) / 0.62) ** 2))
        - 0.126 * blend(x, 1.77, NOSE)
        - 0.050 * blend(x, -1.80, TAIL)
    )


def end_x(x, u):
    # The bumper sweeps back round the corners while the plate stays nearly flat.
    return x - 0.35 * abs(u) ** 2.65 * blend(x, 1.65, NOSE) + 0.24 * abs(u) ** 3.2 * blend(x, -1.68, TAIL)


def belt(x):
    return 0.891 + 0.087 * blend(x, 0.65, -1.12)


def lamp_station(y):
    return 2.045 - 0.15 * (abs(y) - 0.51)


def deck_z(x, y):
    u = abs(y) / width(x)
    center = belt(x) - 0.434 * blend(x, COWL, NOSE) - 0.202 * blend(x, DECK, TAIL)
    wing = 0.143 * math.exp(-(((x - 1.52) / 0.64) ** 2)) + 0.065 * math.exp(-(((x + 1.30) / 0.65) ** 2))
    deck = center + wing * math.exp(-(((u - 0.79) / 0.22) ** 2)) - 0.056 * u**8
    # A continuous shoulder rolls into the lamp face, then levels at the
    # bumper. Round the two changes in slope so highlights run down the wing.
    d = x - lamp_station(y)

    def roll(t):
        return math.log1p(math.exp(18 * t)) / 18

    shoulder = (
        0.73
        - 0.10 * (d + 0.32)
        - 0.95 * roll(d + 0.11)
        + 0.89 * roll(d - 0.083)
        - 0.054 * (1 - blend(abs(y), 0, 0.63))
        - 0.060 * u**8
    )
    return deck + (shoulder - deck) * blend(x, 1.28, 1.85)


def canopy(x):
    # Roof crest and half widths at its shoulder and sill, in metres.
    # A long rear buttress, a short, almost level roof, then the raked screen.
    # The end slopes are shallow where each pane blends into the steel deck.
    profile = [
        (DECK, belt(DECK), 0.10),
        (-1.26, 1.083, 0.34),
        (-0.76, 1.213, 0.11),
        (-0.42, 1.233, 0.016),
        (-0.08, 1.231, -0.034),
        (0.13, 1.204, -0.24),
        (0.63, 0.974, -0.41),
        (COWL, belt(COWL), -0.22),
    ]
    for (a, za, ma), (b, zb, mb) in zip(profile, profile[1:]):
        if x <= b:
            t = (x - a) / (b - a)
            z = (1 - t) ** 2 * ((1 + 2 * t) * za + t * (b - a) * ma) + t * t * (
                (3 - 2 * t) * zb + (t - 1) * (b - a) * mb
            )
            break
    bottom = 0.748 - 0.055 * blend(x, -0.80, DECK)
    return z, bottom - 0.44 * (z - belt(x)), bottom


def coupe(Car, close=False):
    from mathutils import Vector
    from mathutils.geometry import delaunay_2d_cdt

    c, trim = Car(), Car()
    steps = 44 if close else 17
    radius = RADIUS + 0.021
    xs = {round(x, 7) for x in [*samples(TAIL, NOSE, steps), DECK, COWL, HINGE, LATCH, -0.71, 0.12, -0.85, 0.22]}
    xs.update(samples(1.79, 2.22, 16 if close else 9))
    for axle in AXLES:
        xs.update(round(axle + radius * math.cos(a), 7) for a in samples(0, math.pi, 16 if close else 8))
        xs.update([axle - radius - 0.012, axle + radius + 0.012])
    xs = sorted(xs)

    def quad(points, mat, door=0, mesh=c):
        face = mesh.face([mesh.v(*p) for p in points], mat)
        face[mesh.door] = door

    def arch(x):
        dx = min(abs(x - a) for a in AXLES)
        return RADIUS + math.sqrt(max(0, radius**2 - dx**2)) if dx <= radius + 0.000001 else 0.149

    def bumper_inset(x, level):
        # The bumper projects beneath the lamps and tucks back under the car.
        return (0.122, 0.058, -0.014, -0.031, -0.025, -0.012, 0)[level] * (
            blend(x, 1.86, NOSE) - blend(x, -1.92, TAIL)
        )

    def ring(x, side):
        w = width(x)
        base = arch(x)
        shoulder = deck_z(x, 0.85 * w)
        # Roll the outer skin into the crown; draw the lower facets up to the
        # wheel arch without flattening the painted shoulder above the tyre.
        # Behind the front arch the door skin pulls in below a crisp shoulder.
        # It flares outward again at the rocker and over the driven rear wheels.
        waist = blend(x, -1.03, -0.68) * (1 - blend(x, 0.76, 1.02))
        return [
            (end_x(x, u) - bumper_inset(x, i), side * u * w, z)
            for i, (u, z) in enumerate(
                [
                    (0.914, base),
                    (0.975 + 0.022 * waist, base + (shoulder - base) * 0.115),
                    (0.993 - 0.065 * waist, base + (shoulder - base) * 0.32),
                    (1 - 0.026 * waist, base + (shoulder - base) * 0.62),
                    (0.986 + 0.014 * waist, base + (shoulder - base) * 0.82),
                    (0.949, base + (shoulder - base) * 0.94),
                    (0.85, shoulder),
                ]
            )
        ]

    def deck(x, u):
        return end_x(x, u), width(x) * u, deck_z(x, width(x) * u)

    # Use the same perimeter for the hole in the steel, the return into the
    # lamp well and the clear outer lens. Coordinates are across/up the unit.
    angles = samples(0, math.tau, 40 if close else 20)

    def housing(a, scale):
        u, v = math.cos(a), math.sin(a)
        across = 0.200 * math.copysign(abs(u) ** 0.58, u)
        up = 0.078 * math.copysign(abs(v) ** 0.62, v) * (1 + 0.15 * u) + 0.075 * across
        return across * scale, up * scale

    def lamp_xy(across, up):
        y = 0.504 + across
        return lamp_station(y) - up / 1.1, y

    def lens(side, across, up, depth):
        x, y = lamp_xy(across, up)
        return end_x(x, y / width(x)) + depth * 0.74, side * y, deck_z(x, y) + depth * 0.67

    # Triangulate the nose panel around the aperture in plan, then lift those
    # triangles onto the continuous fender. The optics sit below the body skin.
    nose_grid = [x for x in xs if x >= 1.79]
    divisions = 12 if close else 6
    stride = divisions + 1
    verts = [Vector((x, y)) for x in nose_grid for y in samples(0, 0.85 * width(x), divisions)]
    perimeter = [i * stride for i in range(len(nose_grid))]
    perimeter.extend(range(perimeter[-1] + 1, len(verts)))
    perimeter.extend(i * stride + divisions for i in reversed(range(len(nose_grid) - 1)))
    perimeter.extend(reversed(range(1, divisions)))
    cut = list(range(len(verts), len(verts) + len(angles) - 1))
    verts.extend(Vector(lamp_xy(*housing(a, 1))) for a in angles[:-1])
    points, _, triangles, _, _, faces = delaunay_2d_cdt(verts, [], [perimeter, cut], 1, 1e-7)
    for face, sources in zip(triangles, faces):
        if 0 in sources and 1 not in sources:
            for side in [-1, 1]:
                quad([deck(x, side * y / width(x)) for x, y in (points[i] for i in face)], "Paint")

    for x, nxt in zip(xs, xs[1:]):
        mid = (x + nxt) / 2
        door = LATCH < mid < HINGE
        for side in [1, -1]:
            slot = 1 if side > 0 else 2
            first, last = ring(x, side), ring(nxt, side)
            for j in range(len(first) - 1):
                quad(
                    [first[j], last[j], last[j + 1], first[j + 1]],
                    "Trim" if j == 0 else "Paint",
                    slot if door and j else 0,
                )

            # Keep the cabin open below the glass. Between the hips and the
            # rear quarter windows a painted ledge shows the width of the rear wings.
            def top_row(at):
                outer = 0.85 * width(at)
                inner = canopy(at)[2] if DECK < mid < COWL else 0
                return [deck(at, side * y / width(at)) for y in samples(outer, inner, 12 if close else 6)]

            if x < nose_grid[0]:
                a, b = top_row(x), top_row(nxt)
                for j in range(len(a) - 1):
                    quad([a[j], a[j + 1], b[j + 1], b[j]], "Paint", slot if door else 0)

            # Narrow belly pan between the wheel tubs, spreading to the sills
            # between the axles. The ends follow the curved bumper in plan.
            def belly(at):
                out = ring(at, side)[0]
                return (
                    (end_x(at, 0) - bumper_inset(at, 0), 0, 0.158),
                    (end_x(at, 0.64) - bumper_inset(at, 0), side * 0.64 * width(at), 0.158),
                    out,
                )

            a, b = belly(x), belly(nxt)
            for j in range(2):
                quad([a[j], b[j], b[j + 1], a[j + 1]], "Trim")

    def cap_point(x, j, y):
        outer = ring(x, 1)
        u = y / outer[j][1]
        top_y = u * outer[-1][1]
        height = outer[j][2] + (deck_z(x, top_y) - outer[-1][2]) * j / (len(outer) - 1)
        return end_x(x, y / width(x)) - bumper_inset(x, j), y, height

    for x in [TAIL, NOSE]:
        for side in [-1, 1]:
            outer = ring(x, side)
            us = samples(0, 1, 12 if close else 6)
            # Openings in the bumper skin. The painted diagonal between the two
            # ducts narrows towards the lip and flares out beneath the headlamp.
            ducts = [(0.0, 0.49, 3), (0.62, 0.95, 4)] if x == NOSE else []
            if close and x == TAIL:
                # The exhausts and diffuser sit inside one opening below the plate.
                ducts = [(0, 0.92, 2)]
            us = sorted(set(us) | {u for lo, hi, _ in ducts for u in (lo, hi)})

            def cap(k, u):
                if x == NOSE:
                    u += (0, -.067, -.018, .040, .078, .026, 0)[k] * math.sin(math.pi * u) ** 2
                return cap_point(x, k, outer[k][1] * u)

            def throat(k, u, duct):
                lo, hi, top = duct
                middle = (lo + hi) / 2 if lo else 0
                xx, y, z = cap(k, u + 0.13 * (middle - u))
                cz = (cap(1, u)[2] + cap(top, u)[2]) / 2
                return xx - math.copysign(0.105, x), y, cz + 0.76 * (z - cz)

            for u, v in zip(us, us[1:]):
                for k in range(6):
                    corners = [(k, u), (k, v), (k + 1, v), (k + 1, u)]
                    duct = next((d for d in ducts if d[0] <= u and v <= d[1] and 1 <= k < d[2]), None)
                    if duct is None:
                        quad([cap(j, t) for j, t in corners], "Trim" if k == 0 else "Paint")
                        continue
                    lo, hi, top = duct
                    rim = [cap(j, t) for j, t in corners]
                    back = [throat(j, t, duct) for j, t in corners]
                    quad(back, "Trim")
                    for i, edge in enumerate([k == 1, v == hi, k + 1 == top, u == lo and lo > 0]):
                        if edge:
                            n = (i + 1) % 4
                            quad([rim[i], rim[n], back[n], back[i]], "Paint" if i in (1, 3) else "RubStrip")
                    if close and x == NOSE:
                        # The recessed vanes stop short of the painted mouth.
                        a, b = back[:2]
                        quad(
                            [
                                (px + 0.038, py, pz + 0.023 + dz)
                                for px, py, pz, dz in [(*a, 0), (*b, 0), (*b, 0.009), (*a, 0.009)]
                            ],
                            "DarkChrome",
                        )
                if x == NOSE:

                    def lip(t, proud, dz):
                        xx, y, z = cap(0, t)
                        return xx + proud * (1 - 0.5 * t * t), y, z + dz

                    quad([lip(u, 0, 0.014), lip(v, 0, 0.014), lip(v, 0.090, 0), lip(u, 0.090, 0)], "RubStrip")
                    quad(
                        [lip(u, 0.090, 0), lip(v, 0.090, 0), lip(v, 0.084, -0.022), lip(u, 0.084, -0.022)], "Trim"
                    )

    # One curved windscreen and backlight between the narrow painted pillars.
    # The glass and roof follow the same arc and meet along bowed header rails.
    cx = sorted(
        {
            *samples(DECK, COWL, 30 if close else 12),
            DECK + 0.07,
            -1.27,
            -1.06,
            COWL - 0.06,
            -0.91,
            -0.85,
            0.105,
            0.16,
            LATCH - 0.053,
            LATCH,
            HINGE,
        }
    )
    us = [-1, -0.94, -0.88, -0.65, -0.32, 0, 0.32, 0.65, 0.88, 0.94, 1]

    def roofpoint(x, u):
        z, wr, _ = canopy(x)
        a = (x - DECK) / (COWL - DECK)
        edge_blend = 1 - min(blend(x, DECK, DECK + 0.22), blend(x, COWL, COWL - 0.22))
        return (
            x + 0.073 * (1 - u * u) * math.sin(2 * math.pi * (a - 0.5)),
            u * wr,
            z + 0.022 * (1 - u * u) * math.sin(math.pi * a) + edge_blend * (deck_z(x, u * wr) - belt(x)),
        )

    for x, nxt in zip(cx, cx[1:]):
        mid = (x + nxt) / 2
        glazed = DECK + 0.07 < mid < -0.91 or 0.16 < mid < COWL - 0.06
        for u, v in zip(us, us[1:]):
            mat = (
                "Window"
                if glazed and abs((u + v) / 2) < 0.88
                else "GlassSeal"
                if glazed and abs((u + v) / 2) < 0.94
                else "Paint"
            )
            quad([roofpoint(x, u), roofpoint(nxt, u), roofpoint(nxt, v), roofpoint(x, v)], mat)
        for side in [1, -1]:

            def side_glass(at, h):
                z, wr, wb = canopy(at)
                low = deck_z(at, wb)
                return (
                    at,
                    side * (wb + (wr - wb) * h + 0.016 * math.sin(math.pi * h)),
                    low + (roofpoint(at, side)[2] - low) * h,
                )

            # Sweep the rear quarter-light to a point in a body-colour C-pillar.
            def quarter(at, h):
                x0, y, z = side_glass(at, h)
                sweep = 0.21 * h * blend(at, DECK, -1.27) * (1 - blend(at, -1.27, LATCH - 0.06))
                if not sweep:
                    return x0, y, z
                return side_glass(x0 + sweep, h)

            hs = [0, 0.055, 0.93, 1]
            for h, k in zip(hs, hs[1:]):
                pillar = mid < -1.27 or mid > HINGE or LATCH - 0.053 < mid < LATCH
                mat = (
                    "Paint"
                    if mid < -1.27 or mid > HINGE
                    else "GlassSeal"
                    if pillar or h == 0 or k == 1
                    else "Window"
                )
                quad(
                    [quarter(x, h), quarter(nxt, h), quarter(nxt, k), quarter(x, k)],
                    mat,
                    (1 if side > 0 else 2) if LATCH < mid < HINGE else 0,
                )

    if close:
        # Park the wipers on the curved windscreen. Coordinates here are
        # distance along the car and fraction of the glazed panel's width.
        for start, tip in [(0.74, 0.09), (0.015, -0.73)]:
            blade = [(0.74, start), (0.67, tip), (0.685, tip), (0.755, start)]
            points = [roofpoint(x, u) for x, u in blade]
            quad([(x, y, z + 0.009) for x, y, z in points], "Trim")

    c.interior(
        0.79,
        -1.50,
        0.69,
        0.196,
        0.88,
        1.18,
        -0.03,
        -0.64,
        0.53,
        [(-0.05, 0.405, 0.49), (-0.05, -0.405, 0.49), (-0.81, 0, 0.99)],
    )
    c.mirrors(0.57, width(0.57) - 0.035, 0.932, stalk=True)
    if not close:
        for axle in AXLES:
            c.wheels([axle], width(axle), RADIUS, 0.285 if axle < 0 else 0.245)

    lamps = trim if close else c

    def lens_rings(side, outline, rings, materials):
        rows = [[lens(side, *outline(a, scale), depth) for a in angles] for scale, depth in rings]
        for outer, inner, (inner_scale, _), mat in zip(rows, rows[1:], rings[1:], materials):
            for i in range(len(angles) - 1):
                face = [outer[i], outer[i + 1], inner[i + 1]]
                if inner_scale:
                    face.append(inner[i])
                quad(face, mat, mesh=lamps)

    for side in [-1, 1]:
        lens_rings(
            side,
            housing,
            [(1, 0), (0.972, -0.004), (0.89, -0.034), (0.82, -0.047), (0, -0.048)],
            ["GlassSeal", "LampHousing", "Trim", "LampHousing"],
        )

        # One projector is set into a black collar. The inner high-beam
        # reflector is a wide, faceted cup with a small source at its focus.
        def projector(a, scale):
            return 0.053 + 0.057 * scale * math.cos(a), 0.001 + 0.067 * scale * math.sin(a)

        lens_rings(
            side,
            projector,
            [(1, -0.030), (0.93, -0.018), (0.79, -0.019), (0.64, -0.028), (0.56, -0.023), (0, -0.014)],
            ["LampHousing", "DarkChrome", "Trim", "Lamp", "ProjectorGlass"],
        )

        def reflector(a, scale):
            u, v = math.cos(a), math.sin(a)
            return -0.081 + 0.060 * scale * math.copysign(abs(u) ** 0.72, u), 0.050 * scale * math.copysign(
                abs(v) ** 0.65, v
            )

        lens_rings(
            side,
            reflector,
            [(1, -0.034), (0.90, -0.022), (0.67, -0.033), (0.27, -0.044), (0, -0.038)],
            ["Trim", "DarkChrome", "LensBed", "Lamp"],
        )
        if close:
            for i in range(5):
                across = -0.128 + i * 0.022
                quad(
                    [
                        lens(side, across + dy, up, depth)
                        for dy, up, depth in [
                            (0, -0.031, -0.029),
                            (0.003, -0.032, -0.029),
                            (0.006, -0.010, -0.039),
                            (0.003, -0.010, -0.039),
                        ]
                    ],
                    "Metal",
                    mesh=lamps,
                )
            # Only the cover catches one continuous reflection across both chambers.
            lens_rings(
                side, housing, [(0.982, 0.001), (0.74, 0.006), (0.42, 0.009), (0, 0.010)], ["LensCover"] * 3
            )

    # Cross-car tail lamp and twin exhaust outlets. Apply
    # the same end curvature as the bumper so the fittings turn the corners.
    def fascia_point(end, y, z, offset):
        levels = [cap_point(end, k, y) for k in range(7)]
        for low, high in zip(levels, levels[1:]):
            if low[2] <= z <= high[2]:
                t = (z - low[2]) / (high[2] - low[2])
                return low[0] + (high[0] - low[0]) * t + (offset if end > 0 else -offset), y, z
        return levels[-1][0] + (offset if end > 0 else -offset), y, z

    def fascia(end, outline, mat, offset=0.009):
        quad([fascia_point(end, y, z, offset) for y, z in outline], mat, mesh=lamps)

    def ribbon(end, low, high, z0, z1, mat, offset):
        # Divide curved inserts into narrow quads so they clear the bumper
        # between their vertices as well as at the outside corners.
        ys = samples(low, high, 9 if close else 5)
        for a, b in zip(ys, ys[1:]):
            fascia(end, [(a, z0(a)), (b, z0(b)), (b, z1(b)), (a, z1(a))], mat, offset)

    for side in [1, -1]:
        if close:
            # A narrow light guide crosses the deck while the outer pods deepen
            # into the haunches. A dark gasket separates the lens from the steel.
            def tail_top(y):
                return 0.642 + 0.047 * (abs(y) / 0.775) ** 2

            def tail_base(y):
                return tail_top(y) - 0.030 - 0.060 * blend(abs(y), 0.35, 0.68)

            ribbon(TAIL, 0, side * 0.780, lambda y: tail_base(y) - .008, lambda y: tail_top(y) + .008, "LampHousing", .010)
            ribbon(TAIL, 0, side * 0.775, tail_base, tail_top, "RedLens", .019)
            ribbon(TAIL, 0, side * 0.768, lambda y: tail_top(y) - .021, lambda y: tail_top(y) - .008, "Tail", .023)
            for i in range(5):
                y = .472 + i * .058
                fascia(TAIL, [(side * v, tail_top(v) - h) for v, h in
                              [(y, .030), (y + .044, .030), (y + .034, .065), (y, .063)]], "Tail", .025)
            ribbon(TAIL, side * .418, side * .543, lambda y: tail_base(y) + .005,
                   lambda y: tail_base(y) + .015, "Optic", .023)

            # Rolled stainless tips: the inner wall runs back into the opening.
            def outlet(angle, scale, depth):
                y = side * (.553 + .095 * scale * math.cos(angle))
                z = .268 + .043 * scale * math.sin(angle)
                return fascia_point(TAIL, y, z, depth)

            angles = samples(0, math.tau, 22)
            rings = [(1.0, -.048), (1.0, .020), (.93, .024), (.86, .018), (.81, -.078)]
            for (r, d), (rr, dd), metal in zip(rings, rings[1:], ["DarkChrome", "Chrome", "Metal", "RubStrip"]):
                for a, b in zip(angles, angles[1:]):
                    quad([outlet(a,r,d), outlet(b,r,d), outlet(b,rr,dd), outlet(a,rr,dd)], metal, mesh=lamps)
            quad([outlet(a,.81,-.078) for a in angles[:-1]], "Trim", mesh=lamps)
            # Short fins bridge the floor of the recess and its lower lip.
            for y in (.16, .327):
                profile = [(-.079,.224), (-.064,.296), (.012,.272), (.018,.207)]
                for sign in (-1, 1):
                    quad([fascia_point(TAIL, side * y + sign * .007, z, d) for d,z in profile], "RubStrip", mesh=lamps)
                for (d,z),(dd,zz) in zip(profile,profile[1:] + profile[:1]):
                    quad([fascia_point(TAIL, side*y + width_offset, height, depth)
                          for width_offset,height,depth in [(-.007,z,d),(.007,z,d),(.007,zz,dd),(-.007,zz,dd)]], "Trim", mesh=lamps)
            continue
        ribbon(TAIL, 0, side * 0.75, lambda y: 0.190, lambda y: 0.283 + 0.032 * abs(y), "Trim", 0.014)
        for a, b in zip(samples(0, 0.767, 9), samples(0, 0.767, 9)[1:]):

            def tail_z(y):
                return 0.615 + 0.035 * (y / 0.767) ** 2

            fascia(
                TAIL,
                [(side * y, tail_z(y) + h) for y, h in [(a, -0.036), (b, -0.036), (b, 0.05), (a, 0.05)]],
                "RedLens",
            )
            fascia(
                TAIL,
                [(side * y, tail_z(y) + h) for y, h in [(a, 0.008), (b, 0.008), (b, 0.031), (a, 0.031)]],
                "Tail",
                0.015,
            )
        for scale, offset, mat in [(1, 0.033, "DarkChrome"), (0.75, 0.037, "Trim")]:
            fascia(
                TAIL,
                [
                    (side * (0.56 + 0.102 * scale * math.cos(a)), 0.244 + 0.063 * scale * math.sin(a))
                    for a in samples(0, math.tau, 19)[:-1]
                ],
                mat,
                offset,
            )
    for end, z in [(NOSE, 0.400), (TAIL, 0.431)]:
        plate_x = cap_point(end, 3, 0)[0] + math.copysign(0.016, end)
        lamps.block((plate_x, 0, z), (0.020, 0.505, 0.106), "PanelGap")
        face_x = plate_x + math.copysign(0.013, end)
        quad(
            [
                (face_x, y, h)
                for y, h in [(-0.245, z - 0.05), (0.245, z - 0.05), (0.245, z + 0.05), (-0.245, z + 0.05)]
            ],
            "Plate",
            mesh=lamps,
        )
    # Low rear lip cast into the deck. It fades into the haunches at both ends.
    for y, ny in zip(samples(-0.82, 0.82, 18), samples(-0.82, 0.82, 18)[1:]):

        def lip(v, row):
            span = max(0, 1 - (abs(v) / 0.82) ** 4)
            x = [-2.025, -2.126, -2.193, -2.162][row] + 0.07 * (1 - span)
            return end_x(x, v / width(x)), v, deck_z(x, v) + [0.005, 0.046, 0.085, 0.008][row] * span + 0.004

        for j in range(3):
            quad([lip(y, j), lip(ny, j), lip(ny, j + 1), lip(y, j + 1)], "DarkChrome" if j == 2 else "Paint")
    for side in [-1, 1]:
        # A slim sill blade connects the two wheel openings below the door.
        for x, nx in zip(samples(-0.84, 0.90, 8), samples(-0.84, 0.90, 8)[1:]):

            def sill(at, row):
                taper = 0.4 + 0.6 * math.sin(math.pi * (at + 0.84) / 1.74)
                return (
                    at,
                    side * (width(at) * 0.977 + [0, 0.031, 0.028, -0.026][row] * taper),
                    [0.215, 0.18, 0.148, 0.145][row],
                )

            for j in range(3):
                quad([sill(x, j), sill(nx, j), sill(nx, j + 1), sill(x, j + 1)], "Paint" if j == 0 else "Trim")
    # Recessed engine cover between the rear wings.
    c.decal([(-2.005, -0.40), (-1.733, -0.37), (-1.733, 0.37), (-2.005, 0.40)], "Trim", deck_z, 0.008)
    for y in samples(-0.365, 0.365, 15 if close else 9):
        c.decal(
            [(-1.999, y - 0.010), (-1.738, y - 0.010), (-1.738, y + 0.010), (-1.999, y + 0.010)],
            "DarkChrome",
            deck_z,
            0.014,
        )
    for side in [-1, 1]:
        # The luggage lid seam traces the valley between the raised lamps.
        points = [(0.88, 0.63), (1.20, 0.58), (1.51, 0.51), (1.81, 0.46), (1.97, 0.40), (2.025, 0.32)]
        for (x, y), (nx, ny) in zip(points, points[1:]):
            outline = [(x, side * y), (nx, side * ny), (nx, side * (ny + 0.009)), (x, side * (y + 0.009))]
            quad([(end_x(a, b / width(a)), b, deck_z(a, b) + 0.009) for a, b in outline], "PanelGap")
    seam_y = samples(-0.32, 0.32, 10)
    for a, b in zip(seam_y, seam_y[1:]):
        quad(
            [
                (end_x(x, y / width(x)), y, deck_z(x, y) + 0.006)
                for x, y in [(2.025, a), (2.025, b), (2.034, b), (2.034, a)]
            ],
            "PanelGap",
        )
    c.decal([(2.015, 0), (1.95, -0.032), (1.932, 0), (1.95, 0.032)], "Metal", deck_z, 0.014)

    root = c.finish("coupe")
    if close:
        optics = trim.finish("coupe_street_trim")
        optics["headlamp"] = list(lens(1, 0.053, 0.001, -0.014))
    return root


if __name__ == "__main__":
    import bpy

    sys.path.insert(0, str(HERE))
    from build import Car

    bpy.ops.wm.read_factory_settings(use_empty=True)
    coupe(Car, close=True)
    bpy.ops.export_scene.gltf(
        filepath=str(HERE.parents[1] / "public" / "coupe-street.glb"),
        export_format="GLB",
        export_texcoords=False,
        export_normals=True,
        export_extras=True,
        export_meshopt_compression_enable=True,
        export_meshopt_extension="EXT_meshopt_compression",
        export_animations=False,
        export_cameras=False,
        export_lights=False,
    )
