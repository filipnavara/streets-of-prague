"""The fronts and backs of the street-level car bodies: lamps, grilles and bumper details.

Each kind of car names a design for its front and one for its back (`face` and `tail` in
street_shapes.STYLE). A design is drawn on the body's own skin: every part is placed by
how far across the car it is and how far up the bumper, and found on the actual surface
by build_trim's `shell`, so the same design fits a hatchback's nose and a van's.

No design copies a real car's face, and none carries a badge.
"""
import math

from mathutils import Vector
from compact_forms import period_bumper


def lerp(a, b, t):
    return a + (b - a) * t


class Face:
    """One end of a car.

    across: 0 in the middle, 1 where the corner has turned into the side (negative on
    the right-hand side of the car). up: 0 at the bottom of the bumper, 1 at the edge of
    the bonnet or the boot. proud: how far a part stands off the body, in metres.
    """

    def __init__(self, panels, shell, shape, car, end):
        self.panels, self.shell, self.shape, self.car, self.end = panels, shell, shape, car, end
        a, b = shape.nose if end > 0 else shape.tail
        edge = shape.half(end * shape.nb)
        self.span = edge + math.pi * (a + b) / 4  # metres from the middle round to the side
        self.straight = edge / self.span
        self.low = shape.stations[0 if end > 0 else -1][3] + 0.006
        self.top = car.belt(end * shape.nb)
        self.height = self.top - self.low
        # The body stops at the wheel arch: nothing below its top goes further round.
        arch = max((end * x for x in car.arch_ends), default=0) + 0.02
        turn = math.acos(max(0.0, min(1.0, 1 - (shape.nb - arch) / a)))
        self.reach = self.straight + (1 - self.straight) * turn / (math.pi / 2)

    def up(self, z):
        """A height in metres as a share of the way up the bumper."""
        return (z - self.low) / self.height

    def station(self, across):
        """How far along the car the body is, this far round the corner."""
        a = (self.shape.nose if self.end > 0 else self.shape.tail)[0]
        angle = max(0.0, (abs(across) - self.straight) / (1 - self.straight)) * math.pi / 2
        return self.end * (self.shape.nb - a * (1 - math.cos(angle)))

    def at(self, across, up, proud):
        # Nothing stands above the body's own edge: round the corners the wings are
        # lower or higher than the middle, and a part drawn past the edge has no skin to lie on.
        z = min(self.low + up * self.height, self.car.belt(self.station(across)) - 0.012)
        return self.shell(self.end, 1 if across >= 0 else -1, abs(across), z, proud)

    def wing_seam(self, across, up):
        """Where a bumper ends and the wing begins: a line from the corner of a lamp
        (across, up) down to the wheel arch, or to the end of the corner above it."""
        car, x = self.car, self.station(1)
        axle = max(car.axles) if self.end > 0 else min(car.axles)
        reach = car.arch ** 2 - (x - axle) ** 2
        z = car.radius + math.sqrt(reach) + 0.02 if reach > 0 else self.low + 0.5 * self.height
        for s in (1, -1):
            self.line("PanelGap", [(s * across, up), (s * 1.0, min(up, self.up(z)))], 0.007, 0.003)

    def outward(self, across):
        return Vector((self.end, 0 if abs(across) < 0.05 else math.copysign(0.8, across), 0.12))

    def patch(self, mat, cols, rows, point, across, smooth=True):
        self.panels.patch(mat, cols, rows, point, self.outward(across), smooth)

    def quad(self, mat, corners, proud, rows=2, smooth=True):
        """corners: (across, up) at the inner bottom, outer bottom, outer top, inner top."""
        (u0, t0), (u1, t1), (u2, t2), (u3, t3) = corners

        def point(a, b):
            return self.at(lerp(lerp(u0, u1, a), lerp(u3, u2, a), b), lerp(lerp(t0, t1, a), lerp(t3, t2, a), b), proud)

        # (Close enough together to follow the body round its corners and over its
        # curve: a long flat facet would dip under the paint.)
        cols = max(2, round(abs(u1 - u0) * self.span / 0.035))
        rows = max(rows, round(max(abs(t3 - t0), abs(t2 - t1)) * self.height / 0.035))
        self.patch(mat, cols, rows, point, (u0 + u1 + u2 + u3) / 4, smooth)

    def pair(self, mat, corners, proud, rows=2):
        for s in (1, -1):
            self.quad(mat, [(s * u, t) for u, t in corners], proud, rows)

    def band(self, mat, lo, hi, t0, t1, proud, rows=2):
        """A level band across the car."""
        self.quad(mat, [(lo, t0), (hi, t0), (hi, t1), (lo, t1)], proud, rows)

    def line(self, mat, points, width, proud):
        """A thin line (a seam, a bright strip) through (across, up) points, `width` metres wide."""
        w = width / self.height
        for (u0, t0), (u1, t1) in zip(points, points[1:]):
            steps = max(1, round(math.hypot((u1 - u0) * self.span, (t1 - t0) * self.height) / 0.05))
            # (The line is as wide measured across it, whichever way it runs.)
            du, dt = (u1 - u0) * self.span, (t1 - t0) * self.height
            length = math.hypot(du, dt) or 1
            nu, nt = -dt / length * width / self.span / 2, du / length * w / 2

            def point(a, b):
                u, t = lerp(u0, u1, a), lerp(t0, t1, a)
                return self.at(u + nu * (2 * b - 1), t + nt * (2 * b - 1), proud)

            self.patch(mat, steps, 1, point, (u0 + u1) / 2)

    def opening(self, lo, hi, t0, t1, taper=0.0, frame="DarkChrome", slats=2, uprights=0, mesh="Trim", lift=0.05,
                bar="DarkChrome", depth=0.018, rim=0.006):
        """A grille or an air intake, set back in a frame: from lo to hi across and t0 to
        t1 up. taper: how much narrower the bottom is than the top at each end (negative:
        the top narrower); lift: how far the ends sweep upwards; slats, uprights: bars
        across it and up it; rim: how wide the frame's own face is."""
        widest = max(abs(lo), abs(hi))
        width = abs(hi - lo) * self.span
        cols = max(4, round(width / 0.035))
        edge_u, edge_t = 0.022 / width, 0.022 / ((t1 - t0) * self.height)

        def point(u, v, inset, proud):
            u, v = lerp(inset * edge_u, 1 - inset * edge_u, u), lerp(inset * edge_t, 1 - inset * edge_t, v)
            trim = taper * (1 - v) ** 2 if taper > 0 else -taper * v**2
            reach = lerp(lo + trim, hi - trim, u)
            return Vector(self.at(reach, lerp(t0, t1, v) + lift * (abs(reach) / widest) ** 3, proud))

        mid = (lo + hi) / 2
        back, front = 0.009, 0.009 + depth
        self.patch(mesh, cols, 4, lambda u, v: point(u, v, 1, back), mid)
        for edge, n in [(lambda t: (t, 0), cols), (lambda t: (t, 1), cols), (lambda t: (0, t), 4), (lambda t: (1, t), 4)]:

            def wall(t, v, edge=edge):
                return point(*edge(t), 0, front).lerp(point(*edge(t), 1, back), v)

            def lip(t, v, edge=edge):
                return point(*edge(t), -rim / 0.022 * (1 - v), front + 0.001)

            self.patch(mesh, n, 1, wall, mid)
            if frame:
                self.patch(frame, n, 1, lip, mid)
        for i in range(slats):
            y = (i + 1) / (slats + 1)
            self.patch(bar, cols, 1, lambda u, v: point(u, y + 0.5 * edge_t * (2 * v - 1), 1, back + 0.7 * depth), mid)
        for i in range(uprights):
            x = (i + 1) / (uprights + 1)
            self.patch(bar, 1, 4, lambda u, v: point(x + 0.25 * edge_u * (2 * u - 1), v, 1, back + 0.7 * depth), mid)


class Unit:
    """A lamp: a four-cornered piece of the body, with its own coordinates for what is
    inside it (a: 0 at its inner end, 1 at its outer; b: 0 at the bottom, 1 at the top)."""

    def __init__(self, face, side, corners):
        self.face, self.side, self.corners = face, side, corners

    def place(self, a, b):
        (u0, t0), (u1, t1), (u2, t2), (u3, t3) = self.corners
        return self.side * lerp(lerp(u0, u1, a), lerp(u3, u2, a), b), lerp(lerp(t0, t1, a), lerp(t3, t2, a), b)

    def rect(self, mat, a0, a1, b0, b1, proud, rows=1, smooth=True):
        (u0, t0), (u1, _), _, (_, t3) = self.corners
        cols = max(1, round(abs(u1 - u0) * (a1 - a0) * self.face.span / 0.03))
        rows = max(rows, round(abs(t3 - t0) * (b1 - b0) * self.face.height / 0.03))
        self.face.patch(mat, cols, rows, lambda p, q: self.face.at(*self.place(lerp(a0, a1, p), lerp(b0, b1, q)), proud),
                        self.place((a0 + a1) / 2, 0.5)[0], smooth)

    def body(self, housing="LampHousing", proud=0.006, rim="RubStrip"):
        """The unit's dark inside, and the seal round it."""
        self.rect(rim, 0, 1, 0, 1, proud - 0.002, 2)
        self.rect(housing, 0.025, 0.975, 0.07, 0.93, proud, 2)

    def disc(self, mat, a, b, radius, proud, inner=0.0, n=14, smooth=True):
        """A round lens or a ring, `radius` metres across the body's surface."""
        face = self.face
        u, t = self.place(a, b)

        def point(p, q):
            r, angle = radius * lerp(inner, 1, q), math.tau * p
            return face.at(u + r * math.cos(angle) / face.span, t + r * math.sin(angle) / face.height, proud)

        face.patch(mat, n, 1, point, u, smooth)

    def projector(self, a, b, radius, proud):
        """A lens in a bright ring, standing in a dark collar."""
        self.disc("RubStrip", a, b, radius * 1.22, proud, 0.8)
        self.disc("Optic", a, b, radius, proud + 0.002, 0.70)
        self.disc("ProjectorGlass", a, b, radius * 0.70, proud + 0.004)
        self.disc("Lamp", a, b, radius * 0.30, proud + 0.005)
        return list(self.face.at(*self.place(a, b), proud + 0.005))


# ---- What every car has ----------------------------------------------------------------


def valance(face, height=0.071, mat="Trim", proud=0.012):
    """The dark lower edge of a bumper, as far round as the wheel arch."""
    t = height / face.height
    for s in (1, -1):
        face.quad(mat, [(0, 0), (s * face.reach, 0), (s * face.reach, t), (0, t)], proud)


def plate(face, z, plinth=0.044):
    """The number plate on a flat plinth clear of the curved bumper (the game writes the
    registration on a flat face), with the blue strip at its left-hand end."""
    end, panels = face.end, face.panels
    nb = face.shape.nb + plinth
    if face.car.kind in ("estate", "police", "taxi", "police_city", "suv", "mpv"):
        # The flat registration and its glyphs sit in the stamped recess. Sample the
        # width and height of the plinth so its corners also clear the bowed bumper.
        skin = max(end * face.at(y / face.span, face.up(z + dz), 0).x
                   for y in (0, 0.13, 0.265) for dz in (-0.061, 0, 0.061))
        nb = skin - 0.030
    panels.patch("Trim", 8, 3, lambda u, v: (end * (nb + 0.036 * v), (0.536 - 0.012 * v) * (u - 0.5), z - 0.061),
                 Vector((0, 0, -1)))
    for half, high, offset, mat in ((0.265, 0.064, 0.037, "RubStrip"), (0.254, 0.055, 0.041, "Plate")):
        panels.patch(mat, 1, 1, lambda u, v: (end * (nb + offset), (2 * u - 1) * half, z + (2 * v - 1) * high),
                     Vector((end, 0, 0)))
    panels.patch("EUBlue", 1, 1, lambda u, v: (end * (nb + 0.045), -end * (0.215 + 0.038 * u), z - 0.05 + 0.10 * v),
                 Vector((end, 0, 0)))


def tailpipe(face, across=-0.36):
    shape = face.shape
    pipe = Vector((-shape.nb + 0.15, across * shape.w, face.low - 0.022))
    for k in range(10):
        a0, a1 = math.tau * k / 10, math.tau * (k + 1) / 10

        def ring(u, v, r=0.024):
            a = a0 + (a1 - a0) * u
            return pipe + Vector((-0.125 * v, r * math.cos(a), r * math.sin(a)))

        mid = (a0 + a1) / 2
        face.panels.patch("DarkChrome", 1, 1, ring, Vector((0, math.cos(mid), math.sin(mid))))
        face.panels.patch("Trim", 1, 1, lambda u, v: ring(u, 1, 0.024 * (1 - v)) + Vector((0.012 * v, 0, 0)),
                          Vector((-1, 0, 0)))


def reflectors(face, lo=0.56, hi=0.73, up=0.19):
    """A red reflector low in each corner of the back bumper."""
    for s in (1, -1):
        face.quad("RedLens", [(s * lo, up), (s * hi, up), (s * hi, up + 0.045), (s * lo, up + 0.045)], 0.004, 1)


def boot_lines(face, lamp_up, sill_up, across=0.84):
    """The outline of the boot lid or the tailgate, down each side and along its sill."""
    for s in (1, -1):
        face.line("PanelGap", [(s * across, lamp_up), (s * (across - 0.14), sill_up)], 0.008, 0.004)
    face.line("PanelGap", [(-(across - 0.14), sill_up), (across - 0.14, sill_up)], 0.008, 0.004)


def lid_handle(face, z_up, half=0.24):
    """The strip over the number plate that carries its lamps and the lid's release."""
    w = half / face.span
    face.band("DarkChrome", -w, w, z_up, z_up + 0.03 / face.height, 0.012, 1)
    face.band("RubStrip", -w * 0.33, w * 0.33, z_up + 0.004 / face.height, z_up + 0.024 / face.height, 0.014, 1)


# ---- Fronts ------------------------------------------------------------------------------
# Each returns where the main beam starts on the left-hand lamp.


class StampedLamp(Unit):
    """Lamp outline across a pressed wing, sampled along its upper and lower edges."""
    def __init__(self, face, side, outline):
        self.outline = outline
        a, b = outline[0], outline[-1]
        super().__init__(face, side, [(a[0], a[1]), (b[0], b[1]), (b[0], b[2]), (a[0], a[2])])

    def place(self, a, b):
        across = lerp(self.outline[0][0], self.outline[-1][0], a)
        for start, end in zip(self.outline, self.outline[1:]):
            if across <= end[0] + 1e-8:
                t = (across - start[0]) / (end[0] - start[0])
                return self.side * across, lerp(lerp(start[1], end[1], t), lerp(start[2], end[2], t), b)
        return self.side * across, lerp(self.outline[-1][1], self.outline[-1][2], b)

    def bowl(self, a, b, rx, ry):
        # A pressed reflector. Alternating flutes around a set-back bulb show from
        # several metres away without turning the entire lamp into a white rectangle.
        for i in range(12):
            def flute(u, v):
                angle = math.tau * (i + u) / 12
                r = 0.18 + 0.82 * v
                return self.face.at(*self.place(a + rx*r*math.cos(angle), b + ry*r*math.sin(angle)),
                                    0.015 + 0.015*v*v)
            self.face.patch(("Optic", "LensBed", "Chrome")[i % 3], 2, 2, flute, self.side, False)
        across, up = self.place(a, b)
        self.disc("Lamp", a, b, 0.018, 0.020, n=10)
        return list(self.face.at(across, up, 0.020))


def front_hatch(face):
    """Low, creased bonnet; angular upper grille, swept lamps and separate corner intakes."""
    face.opening(-0.385, 0.385, 0.58, 0.895, taper=0.075, slats=0, uprights=11, lift=0.03,
                 rim=0.010, depth=0.024)
    face.opening(-0.50, 0.50, 0.078, 0.30, taper=-0.08, frame="RubStrip", slats=2, lift=0.0, bar="RubStrip")
    for s in (1, -1):
        lamp = StampedLamp(face, s, [(0.376, 0.81, 0.875), (0.45, 0.75, 0.925), (0.66, 0.775, 0.99),
                                     (0.81, 0.82, 1.055), (0.932, 1.035, 1.10)])
        lamp.body("LampHousing", 0.011)
        mount = lamp.projector(0.275, 0.52, 0.036, 0.016)
        lamp.bowl(0.58, 0.54, 0.115, 0.28)
        lamp.rect("Lamp", 0.09, 0.85, 0.14, 0.245, 0.032)
        lamp.rect("Indicator", 0.77, 0.88, 0.42, 0.66, 0.030)
        if s > 0:
            head = mount
        face.quad("RubStrip", [(s*0.52, 0.12), (s*0.835, 0.14), (s*0.79, 0.355), (s*0.60, 0.26)], 0.016)
        face.line("DarkChrome", [(s*0.60, 0.22), (s*0.76, 0.27)], 0.018, 0.022)
    face.wing_seam(0.91, 0.94)
    return head, 0.41


class FamilyLamp(Unit):
    """A stamped lamp aperture with a shaped lower edge and an angled cap on the wing."""

    def __init__(self, face, side, sections):
        self.face, self.side, self.sections = face, side, sections
        inner, low, high = sections[0]
        outer, bottom, top = sections[-1]
        self.corners = [(inner, low), (outer, bottom), (outer, top), (inner, high)]

    def place(self, a, b):
        reach = lerp(self.sections[0][0], self.sections[-1][0], a)
        for start, finish in zip(self.sections, self.sections[1:]):
            if reach <= finish[0] + 1e-8:
                t = (reach - start[0]) / (finish[0] - start[0])
                lo, hi = lerp(start[1], finish[1], t), lerp(start[2], finish[2], t)
                return self.side * reach, lerp(lo, hi, b)
        return self.side * reach, lerp(self.sections[-1][1], self.sections[-1][2], b)

    def reflector(self, a, span, centre=0.53, height=0.35):
        """Facets fold back into a pressed reflector bowl around the light source."""
        for i in range(10):
            def at(u, v):
                angle = math.tau * (i + u) / 10
                r = 0.24 + 0.76 * v
                return self.face.at(*self.place(a + span*r*math.cos(angle), centre + height*r*math.sin(angle)),
                                    0.012 + 0.012 * v * v)

            self.face.patch(("Optic", "LensBed", "Chrome", "DarkChrome", "Optic")[i % 5], 2, 1, at,
                            self.place(a, centre)[0], False)
        self.rect("Lamp", a - 0.032, a + 0.032, centre - 0.075, centre + 0.075, 0.014)

    def head(self, radius, projector=0.36):
        self.body("LensBed", proud=0.009)
        self.rect("LampHousing", 0.035, 0.95, 0.12, 0.83, 0.010)
        self.reflector(0.70, 0.20)
        self.rect("Optic", 0.08, 0.87, 0.80, 0.87, 0.018)
        self.rect("Indicator", 0.86, 0.95, 0.19, 0.55, 0.022)
        return self.projector(projector, 0.51, radius, 0.017)


def front_family(face, estate=False):
    """The estate has an unbroken swept optic. The liftback has a separate inner lamp."""
    face.opening(-0.355, 0.355, 0.55, 0.94, taper=0.073, slats=0, uprights=13 if estate else 11,
                 lift=0.020, depth=0.026, rim=0.010)
    face.opening(-0.485, 0.485, 0.075, 0.30, taper=-0.052, frame="RubStrip", slats=2, lift=0.005, bar="DarkChrome")
    for s in (1, -1):
        if estate:
            lamp = FamilyLamp(face, s, [(0.364, 0.72, 0.92), (0.47, 0.65, 0.94), (0.74, 0.75, 1.065),
                                        (0.92, 0.97, 1.12)])
            mount = lamp.head(0.036, 0.29)
            lamp.rect("Lamp", 0.08, 0.79, 0.17, 0.26, 0.024)
        else:
            inner = FamilyLamp(face, s, [(0.369, 0.64, 0.92), (0.455, 0.66, 0.95), (0.535, 0.75, 0.97)])
            inner.body("LensBed", proud=0.009)
            inner.reflector(0.53, 0.38, height=0.36)
            lamp = FamilyLamp(face, s, [(0.552, 0.72, 0.98), (0.71, 0.745, 1.04), (0.86, 0.84, 1.10),
                                        (0.93, 1.00, 1.125)])
            mount = lamp.head(0.038, 0.34)
            lamp.rect("Lamp", 0.07, 0.85, 0.13, 0.22, 0.023)
        a, b = sorted((s * 0.536, s * 0.83))
        face.opening(a, b, 0.13, 0.33, taper=-0.032, frame=None, slats=1, lift=0.05, depth=0.025)
        face.line("Optic", [(s * 0.566, 0.246), (s * 0.77, 0.293)], 0.021, 0.034)
        if s > 0:
            head = mount
    face.wing_seam(0.90, 0.88)
    return head, 0.455


def front_suv(face):
    """High swept headlights, a narrow fog lamp below and a deep corner intake."""
    face.opening(-0.365, 0.365, 0.56, 0.94, taper=0.075, slats=0, uprights=11, lift=0.01,
                 depth=0.028, rim=0.014)
    for s in (1, -1):
        face.quad("RubStrip", [(0, 0), (s * face.reach, 0), (s * face.reach, 0.22), (0, 0.16)], 0.011)
        a, b = sorted((s * 0.51, s * 0.84))
        face.opening(a, b, 0.11, 0.345, taper=-0.058, frame=None, slats=1, lift=0.05, depth=0.026)
        lamp = FamilyLamp(face, s, [(0.380, 0.76, 0.94), (0.50, 0.68, 0.956), (0.762, 0.76, 1.05),
                                    (0.91, 0.94, 1.09)])
        mount = lamp.head(0.040, 0.33)
        lamp.rect("Lamp", 0.055, 0.77, 0.15, 0.25, 0.023)
        fog = FamilyLamp(face, s, [(0.46, 0.51, 0.62), (0.56, 0.475, 0.63), (0.76, 0.54, 0.685)])
        fog.body("LensBed", proud=0.008)
        fog.rect("Optic", 0.10, 0.71, 0.37, 0.64, 0.015)
        if s > 0:
            head = mount
    face.opening(-0.46, 0.46, 0.065, 0.235, taper=0.032, frame=None, slats=2, lift=0.005, depth=0.020)
    face.quad("DarkChrome", [(-0.46, 0.008), (0.46, 0.008), (0.39, 0.070), (-0.39, 0.070)], 0.026)
    face.wing_seam(0.90, 0.84)
    return head, 0.40


def utility_bumper(face, contour, coat="RubStrip", depth=0.024, step=0):
    """A moulded bumper with a rolled upper edge and a return under the sill."""
    for side in (-1, 1):
        for (u0, h0), (u1, h1) in zip(contour, contour[1:]):
            def surface(u, v, tread=1):
                across = lerp(u0, u1, u) * face.reach
                height = lerp(h0, h1, u)
                # The grille and plate bolt to the flat central face. The corners
                # project to protect the wings when a van brushes a loading bay.
                corner = max(0, min(1, (across - 0.56) / 0.24))
                bulge = math.sin(math.pi * v) * corner
                step_depth = step * min(1, across / 0.43) * v * tread
                return face.at(side * across, lerp(0.012, height, v), 0.004 + depth * bulge + step_depth)

            cols = max(3, round((u1 - u0) * face.span / .045))
            across = side * (u0 + u1) / 2
            face.patch(coat, cols, 5, surface, across)
            if step:
                face.panels.patch(coat, cols, 1, lambda u, v: surface(u, 1, v), Vector((0, 0, 1)))


def front_van(face):
    """Short high bonnet, swept corner lamps and a deep commercial lower grille."""
    utility_bumper(face, [(0, 0.49), (0.44, 0.49), (0.58, 0.59), (0.80, 0.52), (1, 0.48)], depth=0.019)
    face.opening(-0.38, 0.38, 0.77, 0.915, taper=0.055, slats=1, frame="DarkChrome", lift=0.018, rim=0.010)
    face.opening(-0.46, 0.46, 0.115, 0.59, taper=-0.11, frame="RubStrip", slats=4, uprights=3,
                 lift=0.0, bar="DarkChrome", depth=0.032, rim=0.016)
    for s in (1, -1):
        lamp = Unit(face, s, [(0.41, 0.67), (0.90, 0.82), (0.94, 1.11), (0.37, 0.93)])
        lamp.body()
        lamp.rect("LensBed", 0.05, 0.93, 0.22, 0.84, 0.009)
        mount = lamp.projector(0.31, 0.52, 0.047, 0.013)
        lamp.disc("Optic", 0.64, 0.54, 0.038, 0.014, 0.40)
        lamp.rect("Optic", 0.14, 0.84, 0.78, 0.85, 0.014)
        lamp.rect("Indicator", 0.83, 0.95, 0.32, 0.71, 0.014)
        if s > 0:
            head = mount
        pocket = Unit(face, s, [(0.54, 0.20), (0.82, 0.23), (0.78, 0.39), (0.51, 0.37)])
        pocket.rect("Trim", 0, 1, 0, 1, 0.023)
        pocket.rect("DarkChrome", 0.15, 0.90, 0.39, 0.48, 0.026)
    face.wing_seam(0.89, 0.78)
    return head, 0.29


def front_truck(face):
    """Two heavy grille bars meet the stacked reflectors in a deep full-width nose."""
    utility_bumper(face, [(0, 0.36), (0.32, 0.36), (0.48, 0.44), (0.80, 0.38), (1, 0.34)],
                   coat="DarkChrome", depth=0.033)
    face.opening(-0.53, 0.53, 0.40, 0.935, taper=0.075, slats=5, uprights=8, lift=0.022,
                 bar="RubStrip", depth=0.025, rim=0.026)
    for z in (0.52, 0.73):
        face.quad("DarkChrome", [(-0.48,z), (0.48,z), (0.49,z+0.049), (-0.49,z+0.049)], 0.038)
    for s in (1, -1):
        lamp = Unit(face, s, [(0.58, 0.44), (0.91, 0.47), (0.94, 0.99), (0.52, 0.96)])
        lamp.body()
        for low, high in ((0.15, 0.41), (0.53, 0.87)):
            lamp.rect("LensBed", 0.09, 0.81, low, high, 0.010)
        mount = lamp.projector(0.44, 0.70, 0.044, 0.014)
        lamp.disc("Optic", 0.45, 0.30, 0.038, 0.014, 0.30)
        lamp.rect("Lamp", 0.06, 0.76, 0.87, 0.93, 0.015)
        lamp.rect("Optic", 0.78, 0.90, 0.12, 0.93, 0.015)
        lamp.rect("Indicator", 0.10, 0.85, 0.43, 0.51, 0.016)
        if s > 0:
            head = mount
        face.quad("Trim", [(s*0.49, 0.10), (s*0.80, 0.11), (s*0.82, 0.27), (s*0.53, 0.25)], 0.038)
        face.band("Optic", *sorted((s*0.60, s*0.75)), 0.17, 0.20, 0.040)
    face.band("Trim", -0.34, 0.34, 0.05, 0.29, 0.036)
    face.wing_seam(0.91, 0.47)
    return head, 0.165


def front_city(face):
    """Short rolled nose with generous teardrop reflectors and one wide lower slot."""
    face.opening(-0.32, 0.32, 0.57, 0.83, taper=0.083, slats=0, uprights=7, lift=0.06, rim=0.007)
    face.opening(-0.70, 0.70, 0.10, 0.285, taper=0.072, frame="RubStrip", slats=1, lift=0.024, bar="DarkChrome")
    for s in (1, -1):
        lamp = StampedLamp(face, s, [(0.314, 0.79, 0.845), (0.42, 0.705, 0.93), (0.61, 0.74, 1.04),
                                     (0.76, 0.85, 1.13), (0.84, 0.966, 1.135), (0.885, 1.04, 1.09)])
        lamp.body("LensBed", 0.012)
        mount = lamp.bowl(0.47, 0.53, 0.275, 0.39)
        lamp.rect("Optic", 0.10, 0.22, 0.28, 0.66, 0.021)
        lamp.rect("Indicator", 0.79, 0.89, 0.26, 0.74, 0.023)
        if s > 0:
            head = mount
    face.wing_seam(0.85, 0.98)
    return head, 0.45


def front_mpv(face):
    """Deep clear reflector units and a simple two-bar grille across the short bonnet."""
    face.opening(-0.365, 0.365, 0.68, 0.895, taper=0.015, slats=1, lift=0.008,
                 frame="DarkChrome", bar="Chrome", rim=0.007)
    face.opening(-0.64, 0.64, 0.085, 0.354, taper=0.08, frame="DarkChrome", slats=2, uprights=5,
                 lift=0.016, bar="RubStrip", depth=0.027)
    for s in (1, -1):
        lamp = FamilyLamp(face, s, [(0.38, 0.68, 0.90), (0.53, 0.62, 0.965), (0.76, 0.68, 1.12),
                                    (0.905, 0.92, 1.16)])
        lamp.body("LensBed", proud=0.008)
        lamp.reflector(0.32, 0.23, height=0.39)
        lamp.reflector(0.66, 0.15)
        lamp.rect("Optic", 0.08, 0.90, 0.80, 0.87, 0.025)
        lamp.rect("Indicator", 0.79, 0.94, 0.17, 0.47, 0.023)
        if s > 0:
            head = list(face.at(*lamp.place(0.32, 0.53), 0.014))
        face.line("DarkChrome", [(s*0.49, 0.08), (s*0.75, 0.13)], 0.015, 0.015)
    face.wing_seam(0.89, 0.88)
    return head, 0.505


def front_smallvan(face):
    """A car-height bonnet. The upper grille extends into horizontal headlamp units,
    and the broad textured bumper rolls under a narrow lower intake."""
    utility_bumper(face, [(0, 0.66), (0.52, 0.67), (0.74, 0.62), (1, 0.56)], depth=0.023)
    face.opening(-0.43, 0.43, 0.67, 0.89, taper=0.035, frame="RubStrip", slats=2, lift=0.022, rim=0.009)
    for s in (1, -1):
        lamp = Unit(face, s, [(0.42, 0.65), (0.89, 0.74), (0.92, 1.11), (0.46, 0.91)])
        lamp.body()
        lamp.rect("LensBed", 0.04, 0.95, 0.15, 0.85, 0.008)
        mount = lamp.projector(0.55, 0.54, 0.042, 0.012)
        lamp.disc("Optic", 0.24, 0.48, 0.038, 0.013, 0.32)
        lamp.rect("Indicator", 0.76, 0.94, 0.16, 0.37, 0.012)
        if s > 0:
            head = mount
        face.quad("Trim", [(s*0.54, 0.16), (s*0.78, 0.17), (s*0.80, 0.33), (s*0.57, 0.31)], 0.028)
    face.opening(-0.48, 0.48, 0.085, 0.26, taper=0.055, frame="Trim", slats=2, lift=0.01,
                 bar="DarkChrome", depth=0.033, rim=0.010)
    face.wing_seam(0.90, 0.74)
    return head, 0.48


def front_retro(face):
    """Two rectangular glass lamps in a continuous black panel, with amber corner lights."""
    face.band("Trim", -0.83, 0.83, 0.53, 0.95, 0.013, 3)
    for i in range(5):
        h = 0.57 + 0.070 * i
        face.band("DarkChrome", -0.416, 0.416, h, h + 0.020, 0.019)
    for s in (-1, 1):
        lamp = StampedLamp(face, s, [(0.425, 0.59, 0.89), (0.45, 0.565, 0.92),
                                     (0.73, 0.57, 0.92), (0.76, 0.60, 0.89)])
        lamp.body("LensBed", 0.019, "DarkChrome")
        mount = lamp.bowl(0.50, 0.50, 0.435, 0.40)
        # A coarse vertical flute in the pressed glass over the reflector.
        for i in (0.16, 0.32, 0.68, 0.83):
            lamp.rect("Optic", i, i+0.013, 0.19, 0.81, 0.032)
        if s > 0:
            head = mount
        corner = Unit(face, s, [(0.775, 0.53), (0.948, 0.56), (0.945, 0.94), (0.775, 0.95)])
        corner.body("Indicator", 0.018)
    period_bumper(face)
    return head, 0.33


# ---- Backs -------------------------------------------------------------------------------


def tail_lamp(face, s, corners, lit, reverse=None, amber=None, proud=0.022):
    """A rear lamp: a red lens with brighter parts that light (`lit`: a0, a1, b0, b1 each),
    a clear reversing lamp and an amber indicator where given."""
    lamp = Unit(face, s, corners)
    lamp.rect("RubStrip", 0, 1, 0, 1, proud, 2)
    lamp.rect("RedLens", 0.02, 0.98, 0.05, 0.95, proud + 0.006, 2)
    for a0, a1, b0, b1 in lit:
        lamp.rect("Tail", a0, a1, b0, b1, proud + 0.010)
    if reverse:
        lamp.rect("Optic", *reverse, proud + 0.010)
    if amber:
        lamp.rect("Indicator", *amber, proud + 0.010)
    return lamp


def back_bumper(face, insert=0.62, height=0.17, mat="Trim"):
    """The dark panel let into the bottom of a painted back bumper."""
    face.quad(mat, [(-insert, 0.0), (insert, 0.0), (insert - 0.04, height), (-insert + 0.04, height)], 0.014)


def tail_hatch(face, lamp_up):
    """Two-piece cut-crystal lamps cross the gate shut line under a broad glazed hatch."""
    for s in (1, -1):
        for outline in (
            [(0.32, 0.80, 0.835), (0.44, 0.735, 0.875), (0.64, 0.716, 0.91)],
            [(0.654, 0.714, 0.91), (0.76, 0.64, 0.935), (0.87, 0.69, 0.956), (0.982, 0.86, 0.93)],
        ):
            lamp = StampedLamp(face, s, outline)
            lamp.body("RedLens", 0.020)
            lamp.rect("Tail", 0.05, 0.95, 0.66, 0.82, 0.025)
            lamp.rect("Optic" if outline[0][0] < 0.5 else "Indicator", 0.20, 0.79, 0.35, 0.49, 0.025)
        face.line("PanelGap", [(s*0.645, 0.92), (s*0.645, 0.65), (s*0.568, 0.40), (s*0.52, 0.37)], 0.008, 0.005)
    face.band("PanelGap", -0.52, 0.52, 0.365, 0.378, 0.006)
    back_bumper(face, 0.76, 0.195)
    reflectors(face, 0.61, 0.83, 0.22)
    return 0.60


def folded_tail(face, s, sections, amber=False):
    """Wrap a red lens around a bright horseshoe, with a deeper clear reflector inside."""
    lamp = FamilyLamp(face, s, sections)
    lamp.body("RedLens", proud=0.010)
    lamp.rect("Tail", 0.06, 0.93, 0.74, 0.89, 0.016)
    lamp.rect("Tail", 0.78, 0.91, 0.17, 0.76, 0.017)
    lamp.rect("Tail", 0.19, 0.82, 0.12, 0.27, 0.016)
    lamp.rect("LensBed", 0.06, 0.71, 0.32, 0.67, 0.014)
    lamp.rect("Indicator" if amber else "Optic", 0.10, 0.66, 0.40, 0.57, 0.016)
    return lamp


def tail_estate(face, lamp_up):
    """Corner-mounted combination lamps leave room for a wide, low load opening."""
    for s in (1, -1):
        folded_tail(face, s, [(0.525, lamp_up-0.18, lamp_up+0.12), (0.65, lamp_up-0.23, lamp_up+0.14),
                              (0.83, lamp_up-0.19, lamp_up+0.15), (0.965, lamp_up-0.15, lamp_up+0.055)])
        face.line("PanelGap", [(s*0.52, lamp_up+0.12), (s*0.505, lamp_up-0.18), (s*0.49, 0.40),
                               (s*0.435, 0.326), (0, 0.319)], 0.008, 0.004)
        face.line("RedLens", [(s*0.57, 0.244), (s*0.82, 0.261)], 0.023, 0.009)
    back_bumper(face, 0.58, 0.11)
    return 0.63


def tail_liftback(face, lamp_up):
    """The short deck folds into the boot above broad, clipped-corner C lights."""
    for s in (1, -1):
        folded_tail(face, s, [(0.45, lamp_up-0.18, lamp_up+0.08), (0.54, lamp_up-0.22, lamp_up+0.115),
                              (0.79, lamp_up-0.17, lamp_up+0.145), (0.955, lamp_up-0.05, lamp_up+0.13)])
        face.line("PanelGap", [(s*0.432, lamp_up+0.11), (s*0.444, lamp_up-0.16),
                               (s*0.396, 0.425), (s*0.327, 0.392), (0, 0.389)], 0.008, 0.004)
        face.line("RedLens", [(s*0.53, 0.189), (s*0.80, 0.238)], 0.022, 0.006)
    back_bumper(face, 0.64, 0.105)
    return 0.63


def tail_suv(face, lamp_up):
    """Slim tailgate lights flare into deeper corner pieces above a high black bumper."""
    for s in (1, -1):
        # The tailgate lamp is a narrow wedge. The thicker section belongs to the wing.
        inner = FamilyLamp(face, s, [(0.273, lamp_up+0.016, lamp_up+0.043),
                                     (0.37, lamp_up+0.024, lamp_up+0.099),
                                     (0.585, lamp_up-0.030, lamp_up+0.117)])
        inner.body("RedLens", proud=0.012)
        inner.rect("Tail", 0.04, 0.96, 0.58, 0.82, 0.018)
        folded_tail(face, s, [(0.596, lamp_up-0.03, lamp_up+0.12), (0.744, lamp_up-0.13, lamp_up+0.125),
                              (0.82, lamp_up-0.155, lamp_up+0.12), (0.96, lamp_up+0.028, lamp_up+0.091)])
        face.line("PanelGap", [(s*0.59, lamp_up+0.11), (s*0.59, lamp_up-0.07),
                               (s*0.52, 0.47), (s*0.42, 0.405), (0, 0.398)], 0.009, 0.004)
        face.quad("RubStrip", [(0, 0), (s*face.reach, 0), (s*face.reach, 0.29), (0, 0.345)], 0.014, 4)
        face.line("RedLens", [(s*0.50, 0.278), (s*0.81, 0.295)], 0.025, 0.023)
        face.line("DarkChrome", [(s*0.35, 0.058), (s*0.53, 0.13), (s*0.78, 0.15)], 0.021, 0.020)
    return 0.65


def tail_utility(face, lamp_up, van=True):
    compact = face.car.kind == "smallvan"
    if van:
        utility_bumper(face, [(0, 0.26), (0.64, 0.26), (0.78, 0.31), (1, 0.38)], depth=0.033)
        # The compact van has low square units below the glazing. The high van's
        # lower clusters grow into narrow strip lamps beside its upper door hinges.
        corners = ([(0.76, 0.45), (0.95, 0.46), (0.96, 0.97), (0.76, 0.97)] if compact else
                   [(0.79, 0.43), (0.93, 0.43), (0.94, 0.99), (0.79, 0.99)])
        for s in (-1, 1):
            tail_lamp(face, s, corners, [(0.10,0.90,0.66,0.92), (0.10,0.90,0.08,0.24)],
                      reverse=(0.11,0.89,0.30,0.45), amber=(0.11,0.89,0.49,0.59))
            if not compact:
                for mat, inner, outer, lo, hi, depth in (
                    ("RubStrip",0.882,0.994,0.0,0.79,0.006), ("RedLens",0.889,0.988,0.0,0.77,0.010),
                    ("Tail",0.943,0.966,0.075,0.73,0.013),
                ):
                    def upper(u, v):
                        high = lerp(lo, hi, v)
                        # The inner edge curves towards the outside as the lamp narrows.
                        q = lerp(inner + 0.053 * high, outer, u)
                        return face.car.cargo_back(0.5 + s * 0.5 * q, high, depth)
                    face.patch(mat, 4, 12, upper, s)
        # Continue the joint between the leaves from the waist down to the load sill.
        split = -0.38 * face.car.side_width(-face.shape.nb+0.02, face.top) / face.span if compact else 0
        face.line("DoorSeam", [(split, 0.99), (split, 0.275)], 0.011, 0.008)
        face.line("PanelGap", [(-0.74, 0.31), (-0.67, 0.28), (0.67, 0.28), (0.74, 0.31)], 0.010, 0.006)
        if not compact:
            face.band("RubStrip", 0.045, 0.235, 0.77, 0.812, 0.020)
            face.pair("RedLens", [(0.64,0.12), (0.79,0.13), (0.79,0.17), (0.64,0.16)], 0.038)
        return 0.65 if compact else 0.15

    # A separate tailgate between the two rear corner posts, above a broad step bumper.
    utility_bumper(face, [(0, 0.31), (0.31, 0.31), (0.43, 0.38), (0.84, 0.38), (1, 0.30)],
                   depth=0.036, step=0.068)
    for side in (-1, 1):
        tail_lamp(face, side, [(0.70,0.40), (0.97,0.44), (0.98,0.98), (0.69,0.965)],
                  [(0.10,0.89,0.70,0.91), (0.71,0.91,0.16,0.70), (0.18,0.80,0.08,0.19)],
                  reverse=(0.15,0.61,0.26,0.40), amber=(0.15,0.61,0.49,0.61))
        face.line("DoorSeam", [(side*0.68,0.98), (side*0.68,0.45), (side*0.58,0.38), (0,0.38)], 0.014, 0.011)
    # A broad shoulder and a second raised line stamped across the width of the gate.
    for low, tall, amount in ((0.78,0.15,0.028), (0.46,0.055,0.018)):
        def pressing(u, v):
            q = 2*u-1
            shape = min(1, (1-abs(q)) / 0.16)
            return face.at(q*0.65, low + 0.024*q*q + tall*v, 0.003 + amount*shape*math.sin(math.pi*v))
        face.patch("Paint", 24, 5, pressing, 0)
    face.band("RubStrip", -0.145, 0.145, 0.78, 0.87, 0.041)
    face.band("DarkChrome", -0.11, 0.11, 0.825, 0.851, 0.046)
    return 0.17


def tail_city(face, lamp_up):
    """An upright gate between slim vertical corner lamps, above a body-colour bumper shelf."""
    for s in (-1, 1):
        lamp = StampedLamp(face, s, [(0.60, 0.54, 0.80), (0.64, 0.50, 0.925), (0.73, 0.52, 0.98),
                                     (0.80, 0.57, 0.99), (0.84, 0.66, 0.93)])
        lamp.body("RedLens", 0.020)
        lamp.rect("Tail", 0.19, 0.85, 0.12, 0.23, 0.025)
        lamp.rect("Tail", 0.69, 0.85, 0.23, 0.82, 0.025)
        lamp.rect("Optic", 0.20, 0.60, 0.27, 0.65, 0.026)
        lamp.rect("Indicator", 0.20, 0.59, 0.67, 0.82, 0.026)
        face.line("PanelGap", [(s*0.61, 0.93), (s*0.595, 0.55), (s*0.53, 0.49)], 0.008, 0.005)
    face.band("PanelGap", -0.53, 0.53, 0.484, 0.496, 0.005)
    back_bumper(face, 0.55, 0.09)
    return 0.285


def tail_mpv(face, lamp_up):
    """Deep wraparound lamps split at the square liftgate over a low loading lip."""
    for s in (1, -1):
        inner = FamilyLamp(face, s, [(0.39, lamp_up-0.18, lamp_up-0.012), (0.46, lamp_up-0.16, lamp_up+0.097),
                                     (0.61, lamp_up-0.15, lamp_up+0.13)])
        inner.body("RedLens", proud=0.011)
        inner.rect("Tail", 0.12, 0.94, 0.57, 0.78, 0.017)
        inner.rect("Optic", 0.10, 0.82, 0.16, 0.29, 0.017)
        folded_tail(face, s, [(0.627, lamp_up-0.15, lamp_up+0.135), (0.79, lamp_up-0.14, lamp_up+0.12),
                              (0.94, lamp_up-0.10, lamp_up+0.028)], amber=True)
        face.line("PanelGap", [(s*0.62, lamp_up+0.135), (s*0.62, lamp_up-0.17), (s*0.60, 0.35),
                               (s*0.53, 0.28), (0, 0.274)], 0.009, 0.005)
        face.line("RedLens", [(s*0.55, 0.147), (s*0.78, 0.165)], 0.025, 0.008)
    return 0.54


def tail_retro(face, lamp_up):
    """Square combination lights with ribbed red and amber cells below the engine lid."""
    for s in (-1, 1):
        lamp = Unit(face, s, [(0.36, 0.505), (0.91, 0.52), (0.90, 0.87), (0.36, 0.87)])
        lamp.body("RedLens", 0.019)
        lamp.rect("Tail", 0.045, 0.955, 0.54, 0.88, 0.024)
        lamp.rect("Optic", 0.05, 0.29, 0.13, 0.46, 0.023)
        lamp.rect("Indicator", 0.56, 0.95, 0.13, 0.46, 0.023)
        lamp.rect("Trim", 0.032, 0.96, 0.475, 0.53, 0.025)
    face.band("RubStrip", -0.77, 0.77, 0.938, 0.975, 0.017)
    period_bumper(face)
    return 0.68


FRONTS = {
    "hatch": front_hatch,
    "estate": lambda face: front_family(face, estate=True),
    "liftback": front_family,
    "suv": front_suv,
    "van": front_van,
    "truck": front_truck,
    "city": front_city,
    "mpv": front_mpv,
    "smallvan": front_smallvan,
    "retro": front_retro,
}
TAILS = {
    "hatch": tail_hatch,
    "estate": tail_estate,
    "liftback": tail_liftback,
    "suv": tail_suv,
    "van": tail_utility,
    "truck": lambda face, lamp_up: tail_utility(face, lamp_up, van=False),
    "city": tail_city,
    "mpv": tail_mpv,
    "retro": tail_retro,
}


def fit_faces(panels, shell, shape, car, tail_z):
    """Both ends of a street-level body. Returns where the left headlamp's beam starts."""
    style = car.style
    front, back = Face(panels, shell, shape, car, 1), Face(panels, shell, shape, car, -1)
    if style["face"] not in ("van", "truck", "suv", "smallvan"):
        valance(front)
    head, plate_up = FRONTS[style["face"]](front)
    plate(front, front.low + plate_up * front.height)
    if style["tail"] not in ("van", "truck", "suv"):
        valance(back)
    plate_up = TAILS[style["tail"]](back, back.up(tail_z))
    plate_z = back.low + plate_up * back.height
    plate(back, plate_z)
    if style["tail"] != "retro":
        lid_handle(back, back.up(plate_z + 0.075))
    tailpipe(back)
    return head
