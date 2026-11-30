"""The fronts and backs of the street-level car bodies: lamps, grilles and bumper details.

Each kind of car names a design for its front and one for its back (`face` and `tail` in
street_shapes.STYLE). A design is drawn on the body's own skin: every part is placed by
how far across the car it is and how far up the bumper, and found on the actual surface
by build_trim's `shell`, so the same design fits a hatchback's nose and a van's.

No design copies a real car's face, and none carries a badge.
"""
import math

from mathutils import Vector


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
    end, panels, nb = face.end, face.panels, face.shape.nb + plinth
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


def front_hatch(face):
    """A small car: a slim grille joining swept-up lamps, a broad intake below."""
    face.opening(-0.355, 0.355, 0.675, 0.80, taper=0.025, slats=1, lift=0.03)
    face.opening(-0.47, 0.47, 0.085, 0.285, taper=-0.06, frame="RubStrip", slats=2, lift=0.0, bar="RubStrip")
    for s in (1, -1):
        lamp = Unit(face, s, [(0.385, 0.665), (0.90, 0.80), (0.90, 1.06), (0.385, 0.845)])
        lamp.body()
        mount = lamp.projector(0.30, 0.52, 0.038, 0.010)
        lamp.projector(0.60, 0.52, 0.032, 0.010)
        lamp.rect("Lamp", 0.05, 0.80, 0.10, 0.20, 0.011)  # the daytime strip along the bottom
        lamp.rect("Indicator", 0.82, 0.96, 0.25, 0.80, 0.011)
        if s > 0:
            head = mount
        # The fog lamp's pocket in the corner of the bumper.
        a, b = sorted((s * 0.58, s * 0.86))
        face.opening(a, b, 0.10, 0.285, taper=0.03, frame=None, slats=0, lift=0.0)
        pocket = Unit(face, s, [(0.58, 0.10), (0.86, 0.10), (0.86, 0.285), (0.58, 0.285)])
        pocket.disc("Optic", 0.5, 0.52, 0.030, 0.016, 0.55)
        pocket.disc("LensBed", 0.5, 0.52, 0.0165, 0.017)
    face.wing_seam(0.90, 0.80)
    return head, 0.465


def front_family(face, bars="uprights", low_slats=1):
    """The family look of the estates and liftbacks: an upright grille standing between
    the lamps, with a bright frame, and a shallow intake the width of the car below."""
    grille = dict(uprights=9, slats=0) if bars == "uprights" else dict(slats=3)
    face.opening(-0.31, 0.31, 0.60, 0.925, taper=0.05, lift=0.0, rim=0.012, **grille)
    face.opening(-0.60, 0.60, 0.085, 0.235, taper=0.05, frame="RubStrip", slats=low_slats, lift=0.045, bar="RubStrip")
    for s in (1, -1):
        lamp = Unit(face, s, [(0.345, 0.70), (0.88, 0.815), (0.88, 1.045), (0.345, 0.905)])
        lamp.body()
        mount = lamp.projector(0.27, 0.50, 0.036, 0.010)
        lamp.projector(0.53, 0.52, 0.036, 0.010)
        # The daytime light: a strip under the lenses that turns up at the outer end.
        lamp.rect("Lamp", 0.05, 0.74, 0.09, 0.17, 0.011)
        lamp.rect("Lamp", 0.72, 0.78, 0.09, 0.62, 0.011)
        lamp.rect("Indicator", 0.82, 0.965, 0.30, 0.82, 0.011)
        if s > 0:
            head = mount
        # A bright strip joins the corners of the lower intake.
        face.line("DarkChrome", [(s * 0.63, 0.28), (s * 0.86, 0.34)], 0.014, 0.012)
    face.wing_seam(0.88, 0.815)
    return head, 0.44


def front_suv(face):
    """A tall, upright face: a deep six-sided grille, slim lamps high up, the main lamps
    in pockets below them and a black bumper with a bright skid plate."""
    face.opening(-0.335, 0.335, 0.50, 0.90, taper=0.07, slats=4, lift=0.0, rim=0.016)
    # Unpainted plastic across the bottom, deeper in the middle.
    for s in (1, -1):
        face.quad("RubStrip", [(0, 0), (s * face.reach, 0), (s * face.reach, 0.20), (0, 0.26)], 0.014)
    face.opening(-0.40, 0.40, 0.055, 0.215, taper=-0.04, frame=None, slats=1, lift=0.0, bar="RubStrip", depth=0.012)
    face.quad("Metal", [(-0.30, 0.0), (0.30, 0.0), (0.26, 0.075), (-0.26, 0.075)], 0.030, 1)
    for s in (1, -1):
        lamp = Unit(face, s, [(0.365, 0.80), (0.88, 0.865), (0.88, 1.03), (0.365, 0.93)])
        lamp.body()
        lamp.rect("Lamp", 0.04, 0.90, 0.58, 0.80, 0.011)  # the daytime strip, along the top
        lamp.rect("Optic", 0.06, 0.52, 0.16, 0.46, 0.010)
        lamp.rect("Indicator", 0.56, 0.94, 0.16, 0.46, 0.011)
        # The main lamps sit lower, in the corners of the bumper.
        pod = Unit(face, s, [(0.50, 0.40), (0.83, 0.42), (0.83, 0.65), (0.50, 0.63)])
        pod.body()
        for a in (0.10, 0.40, 0.70):
            pod.rect("Optic", a, a + 0.22, 0.20, 0.80, 0.009)
            pod.rect("ProjectorGlass", a + 0.035, a + 0.185, 0.30, 0.70, 0.011)
        pod.rect("Lamp", 0.165, 0.265, 0.42, 0.58, 0.012)
        if s > 0:
            head = list(face.at(*pod.place(0.21, 0.5), 0.012))
    face.wing_seam(0.88, 0.80)
    return head, 0.37


def front_van(face):
    """A working van: tall lamps up the corners, a broad barred grille between them and
    an unpainted bumper right across."""
    face.opening(-0.44, 0.44, 0.60, 0.90, taper=0.04, frame="RubStrip", slats=3, lift=0.0, bar="RubStrip", rim=0.014)
    face.line("DarkChrome", [(-0.40, 0.905), (0.40, 0.905)], 0.016, 0.03)
    for s in (1, -1):
        # The bumper: unpainted, round to the arch, with a step in its top.
        face.quad("RubStrip", [(0, 0.0), (s * face.reach, 0.0), (s * face.reach, 0.40), (0, 0.40)], 0.022, 3)
        lamp = Unit(face, s, [(0.49, 0.58), (0.92, 0.64), (0.92, 1.04), (0.49, 0.93)])
        lamp.body()
        mount = lamp.projector(0.36, 0.60, 0.050, 0.010)
        lamp.disc("Optic", 0.36, 0.24, 0.040, 0.010, 0.25)
        lamp.rect("Indicator", 0.66, 0.92, 0.12, 0.86, 0.011)
        if s > 0:
            head = mount
    face.opening(-0.42, 0.42, 0.07, 0.20, taper=0.03, frame=None, slats=2, lift=0.0, bar="RubStrip", depth=0.012)
    for s in (1, -1):
        pocket = Unit(face, s, [(0.55, 0.09), (0.80, 0.09), (0.80, 0.24), (0.55, 0.24)])
        pocket.disc("Optic", 0.5, 0.5, 0.034, 0.028, 0.5)
        pocket.disc("LensBed", 0.5, 0.5, 0.017, 0.029)
    return head, 0.29


def front_truck(face):
    """A full-size pickup: a grille as big as a door, square lamps stacked beside it and
    a steel bumper."""
    face.opening(-0.47, 0.47, 0.40, 0.955, taper=0.03, slats=4, uprights=1, lift=0.0, rim=0.03)
    for s in (1, -1):
        face.quad("DarkChrome", [(0, 0.03), (s * face.reach, 0.03), (s * face.reach, 0.30), (0, 0.30)], 0.035, 3)
        lamp = Unit(face, s, [(0.52, 0.56), (0.86, 0.58), (0.86, 0.98), (0.52, 0.955)])
        lamp.body()
        lamp.rect("Optic", 0.08, 0.92, 0.56, 0.92, 0.009)
        mount = lamp.projector(0.36, 0.74, 0.042, 0.011)
        lamp.projector(0.72, 0.74, 0.034, 0.011)
        lamp.rect("Lamp", 0.08, 0.92, 0.42, 0.50, 0.011)
        lamp.rect("Indicator", 0.08, 0.92, 0.10, 0.34, 0.011)
        if s > 0:
            head = mount
        pocket = Unit(face, s, [(0.56, 0.08), (0.78, 0.08), (0.78, 0.25), (0.56, 0.25)])
        pocket.rect("Trim", 0, 1, 0, 1, 0.037)
        pocket.disc("Optic", 0.5, 0.5, 0.030, 0.039, 0.5)
    face.band("Trim", -0.36, 0.36, 0.06, 0.27, 0.037, 1)
    return head, 0.165


def front_city(face):
    """A city car: big lamps high on the corners, a narrow slot between them and one
    broad intake that takes up most of the bumper."""
    face.opening(-0.30, 0.30, 0.74, 0.83, taper=0.02, frame=None, slats=0, lift=0.02)
    face.opening(-0.43, 0.43, 0.10, 0.40, taper=0.09, frame="RubStrip", slats=2, lift=0.0, bar="RubStrip")
    for s in (1, -1):
        lamp = Unit(face, s, [(0.44, 0.66), (0.88, 0.76), (0.88, 1.07), (0.40, 0.92)])
        lamp.body()
        mount = lamp.projector(0.38, 0.52, 0.050, 0.010)
        lamp.disc("Lamp", 0.38, 0.52, 0.072, 0.011, 0.86, n=18)  # a ring of daytime light round the lens
        lamp.rect("Indicator", 0.70, 0.94, 0.30, 0.76, 0.011)
        if s > 0:
            head = mount
        pocket = Unit(face, s, [(0.58, 0.14), (0.82, 0.14), (0.82, 0.34), (0.58, 0.34)])
        pocket.disc("RubStrip", 0.5, 0.5, 0.046, 0.008)
        pocket.disc("Optic", 0.5, 0.5, 0.032, 0.010, 0.5)
        pocket.disc("LensBed", 0.5, 0.5, 0.016, 0.011)
    face.wing_seam(0.88, 0.76)
    return head, 0.52


def front_mpv(face):
    """A people carrier: lamps that sweep up and back along the wings, a shallow grille
    with two bright bars and a wide intake under the bumper."""
    face.opening(-0.36, 0.36, 0.66, 0.86, taper=0.05, slats=2, lift=0.03, rim=0.010)
    face.opening(-0.52, 0.52, 0.085, 0.27, taper=0.06, frame="RubStrip", slats=2, lift=0.03, bar="RubStrip")
    for s in (1, -1):
        lamp = Unit(face, s, [(0.40, 0.70), (0.90, 0.86), (0.90, 1.10), (0.40, 0.90)])
        lamp.body()
        mount = lamp.projector(0.24, 0.50, 0.040, 0.010)
        lamp.rect("Optic", 0.40, 0.66, 0.26, 0.74, 0.009)
        lamp.rect("LensBed", 0.43, 0.63, 0.36, 0.64, 0.011)
        lamp.rect("Lamp", 0.05, 0.92, 0.82, 0.91, 0.011)  # the daytime strip, along the top edge
        lamp.rect("Indicator", 0.72, 0.94, 0.24, 0.72, 0.011)
        if s > 0:
            head = mount
        a, b = sorted((s * 0.62, s * 0.86))
        face.opening(a, b, 0.10, 0.27, taper=0.03, frame=None, slats=1, lift=0.0, bar="RubStrip")
    face.wing_seam(0.90, 0.86)
    return head, 0.44


def front_smallvan(face):
    """A small van: the car it is built on from the windscreen forward, with a plain
    black grille and an unpainted bumper."""
    face.opening(-0.36, 0.36, 0.66, 0.85, taper=0.04, frame="RubStrip", slats=2, lift=0.02, bar="RubStrip")
    for s in (1, -1):
        face.quad("RubStrip", [(0, 0.0), (s * face.reach, 0.0), (s * face.reach, 0.36), (0, 0.36)], 0.020, 3)
        lamp = Unit(face, s, [(0.40, 0.66), (0.90, 0.78), (0.90, 1.10), (0.40, 0.90)])
        lamp.body()
        mount = lamp.projector(0.30, 0.50, 0.046, 0.010)
        lamp.disc("Optic", 0.60, 0.50, 0.040, 0.010, 0.3)
        lamp.rect("Indicator", 0.78, 0.95, 0.20, 0.80, 0.011)
        if s > 0:
            head = mount
    face.opening(-0.40, 0.40, 0.07, 0.19, taper=0.03, frame=None, slats=1, lift=0.0, bar="RubStrip", depth=0.012)
    return head, 0.27


def front_retro(face):
    """An old saloon: a flat black grille between rectangular lamps in bright frames,
    and a bright bumper bar with rubber ends."""
    face.band("Trim", -0.50, 0.50, 0.58, 0.93, 0.008, 3)
    for i in range(6):
        t = 0.615 + i * 0.052
        face.band("RubStrip", -0.49, 0.49, t, t + 0.022, 0.014, 1)
    face.band("Chrome", -0.50, 0.50, 0.925, 0.955, 0.016, 1)
    for s in (1, -1):
        lamp = Unit(face, s, [(0.50, 0.57), (0.90, 0.57), (0.90, 0.95), (0.50, 0.95)])
        lamp.rect("Chrome", 0, 1, 0, 1, 0.010, 2)
        lamp.rect("LensBed", 0.05, 0.70, 0.10, 0.90, 0.014, 2)
        lamp.rect("Optic", 0.10, 0.65, 0.18, 0.82, 0.016, 2)
        lamp.rect("Lamp", 0.28, 0.47, 0.38, 0.62, 0.018)
        lamp.rect("Indicator", 0.72, 0.95, 0.10, 0.90, 0.014, 2)
        if s > 0:
            head = list(face.at(*lamp.place(0.375, 0.5), 0.018))
        # The bumper: a bright bar round the corner, capped in rubber.
        face.quad("Chrome", [(0, 0.27), (s * 0.93, 0.27), (s * 0.93, 0.43), (0, 0.43)], 0.045, 2)
        face.quad("RubStrip", [(s * 0.86, 0.25), (s * face.reach, 0.25), (s * face.reach, 0.45), (s * 0.86, 0.45)], 0.050, 2)
        face.quad("RubStrip", [(0, 0.335), (s * 0.86, 0.335), (s * 0.86, 0.365), (0, 0.365)], 0.049, 1)
    return head, 0.35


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
    """A small hatchback: tall lamps in the corners, beside the tailgate."""
    for s in (1, -1):
        tail_lamp(face, s, [(0.68, lamp_up - 0.25), (0.99, lamp_up - 0.20), (0.99, lamp_up + 0.16), (0.62, lamp_up + 0.11)],
                  [(0.10, 0.90, 0.60, 0.88), (0.66, 0.90, 0.12, 0.60)], reverse=(0.14, 0.56, 0.14, 0.27),
                  amber=(0.14, 0.56, 0.36, 0.49))
    boot_lines(face, lamp_up - 0.26, 0.42, 0.66)
    back_bumper(face)
    reflectors(face, 0.66, 0.84, 0.21)
    return lamp_up - 0.30


def tail_estate(face, lamp_up):
    """An estate: lamps that run from the wing onto the tailgate, split where it opens."""
    for s in (1, -1):
        tail_lamp(face, s, [(0.685, lamp_up - 0.15), (0.985, lamp_up - 0.11), (0.985, lamp_up + 0.13), (0.685, lamp_up + 0.10)],
                  [(0.08, 0.92, 0.58, 0.84), (0.60, 0.92, 0.14, 0.58)], amber=(0.08, 0.52, 0.16, 0.44))
        tail_lamp(face, s, [(0.36, lamp_up - 0.13), (0.665, lamp_up - 0.15), (0.665, lamp_up + 0.10), (0.40, lamp_up + 0.06)],
                  [(0.06, 0.94, 0.60, 0.86)], reverse=(0.30, 0.92, 0.16, 0.46))
    boot_lines(face, lamp_up - 0.16, 0.40, 0.675)
    back_bumper(face)
    reflectors(face)
    return lamp_up - 0.29


def tail_liftback(face, lamp_up):
    """A liftback: broad, shallow lamps across the corners with a C-shaped light."""
    for s in (1, -1):
        tail_lamp(face, s, [(0.33, lamp_up - 0.11), (0.975, lamp_up - 0.04), (0.975, lamp_up + 0.15), (0.33, lamp_up + 0.07)],
                  [(0.05, 0.95, 0.70, 0.90), (0.86, 0.95, 0.12, 0.70), (0.30, 0.95, 0.10, 0.28)],
                  reverse=(0.06, 0.26, 0.14, 0.50), amber=(0.34, 0.80, 0.38, 0.58))
    boot_lines(face, lamp_up - 0.12, 0.40, 0.84)
    back_bumper(face)
    reflectors(face)
    return lamp_up - 0.27


def tail_suv(face, lamp_up):
    """A crossover: lamps high in the corners, and a black bumper with a bright plate."""
    for s in (1, -1):
        tail_lamp(face, s, [(0.50, lamp_up - 0.06), (0.985, lamp_up - 0.03), (0.985, lamp_up + 0.15), (0.56, lamp_up + 0.10)],
                  [(0.05, 0.95, 0.66, 0.90), (0.78, 0.95, 0.12, 0.66)], reverse=(0.10, 0.40, 0.16, 0.50),
                  amber=(0.44, 0.74, 0.16, 0.50))
        face.quad("RubStrip", [(0, 0), (s * face.reach, 0), (s * face.reach, 0.24), (0, 0.30)], 0.016, 3)
    face.quad("Metal", [(-0.34, 0.0), (0.34, 0.0), (0.30, 0.10), (-0.30, 0.10)], 0.030, 1)
    boot_lines(face, lamp_up - 0.07, 0.44, 0.50)
    reflectors(face, 0.60, 0.80, 0.14)
    return lamp_up - 0.24


def tail_utility(face, lamp_up, van=True):
    """Tall lamps either side of a van's doors or a pickup's tailgate."""
    span = 0.48 / face.height
    for s in (1, -1):
        tail_lamp(face, s, [(0.53, lamp_up - 0.22 / face.height), (0.76, lamp_up - 0.22 / face.height),
                            (0.76, lamp_up - 0.22 / face.height + span), (0.53, lamp_up - 0.22 / face.height + span)],
                  [(0.12, 0.88, 0.69, 0.92), (0.12, 0.88, 0.08, 0.26)], reverse=(0.12, 0.88, 0.46, 0.60),
                  amber=(0.12, 0.88, 0.30, 0.42), proud=0.024)
        if van:
            face.quad("RubStrip", [(0, 0.0), (s * face.reach, 0.0), (s * face.reach, 0.21), (0, 0.21)], 0.020, 2)
        else:
            face.quad("DarkChrome", [(0, 0.03), (s * face.reach, 0.03), (s * face.reach, 0.27), (0, 0.27)], 0.032, 2)
    if not van:
        face.band("Trim", -0.36, 0.36, 0.20, 0.27, 0.034, 1)
    return lamp_up - 0.18 / face.height


def tail_city(face, lamp_up):
    """A city car: small lamps high in the corners, beside the glass's lower edge."""
    for s in (1, -1):
        tail_lamp(face, s, [(0.72, lamp_up - 0.12), (0.99, lamp_up - 0.09), (0.99, lamp_up + 0.20), (0.70, lamp_up + 0.16)],
                  [(0.12, 0.88, 0.50, 0.88)], reverse=(0.14, 0.50, 0.12, 0.36), amber=(0.54, 0.88, 0.12, 0.36))
    boot_lines(face, lamp_up - 0.13, 0.46, 0.70)
    back_bumper(face, 0.58, 0.20)
    reflectors(face, 0.66, 0.84, 0.26)
    return lamp_up - 0.22


def tail_mpv(face, lamp_up):
    """A people carrier: tall lamps up the corners, as far as the waist."""
    for s in (1, -1):
        tail_lamp(face, s, [(0.76, lamp_up - 0.34), (0.995, lamp_up - 0.30), (0.995, lamp_up + 0.17), (0.72, lamp_up + 0.13)],
                  [(0.14, 0.86, 0.56, 0.92), (0.56, 0.86, 0.10, 0.50)], reverse=(0.14, 0.50, 0.10, 0.26),
                  amber=(0.14, 0.50, 0.32, 0.48))
    boot_lines(face, lamp_up - 0.34, 0.40, 0.74)
    back_bumper(face)
    reflectors(face, 0.66, 0.84, 0.20)
    return lamp_up - 0.28


def tail_retro(face, lamp_up):
    """An old saloon: square clusters in bright frames and a bright bumper bar."""
    for s in (1, -1):
        lamp = Unit(face, s, [(0.44, 0.56), (0.93, 0.56), (0.93, 0.86), (0.44, 0.86)])
        lamp.rect("Chrome", 0, 1, 0, 1, 0.010, 2)
        lamp.rect("RedLens", 0.03, 0.97, 0.07, 0.93, 0.014, 2)
        lamp.rect("Tail", 0.40, 0.70, 0.14, 0.86, 0.016, 2)
        lamp.rect("Indicator", 0.72, 0.95, 0.14, 0.86, 0.016, 2)
        lamp.rect("Optic", 0.06, 0.20, 0.14, 0.86, 0.016, 2)
        face.quad("Chrome", [(0, 0.24), (s * 0.93, 0.24), (s * 0.93, 0.40), (0, 0.40)], 0.045, 2)
        face.quad("RubStrip", [(s * 0.86, 0.22), (s * face.reach, 0.22), (s * face.reach, 0.42), (s * 0.86, 0.42)], 0.050, 2)
        face.quad("RubStrip", [(0, 0.305), (s * 0.86, 0.305), (s * 0.86, 0.335), (0, 0.335)], 0.049, 1)
    return 0.71


FRONTS = {
    "hatch": front_hatch,
    "estate": lambda face: front_family(face, "slats", 2),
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
    if style["box"]:
        # The gap between a van's back doors carries on down to the bumper.
        panels.patch("PanelGap", 1, 6, lambda u, v: (-shape.nb - 0.004, 0.003 * (2 * u - 1),
                                                     back.low + 0.16 + (tail_z + 0.2 - back.low) * v), Vector((-1, 0, 0)))
    return head
