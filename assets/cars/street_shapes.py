"""Sculpt the street fleet on the standard door, axle and cabin layouts.

blender -b --factory-startup --python-exit-code 1 -P assets/cars/street_shapes.py
Coordinates are metres, +X forward, +Y left, Z up.
"""

import math
import sys
from bisect import bisect_right
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build import Car, build
from compact_forms import CompactBody
from family_forms import FamilyBody
from sedan_surfaces import lerp, smooth
from utility_forms import cargo_doors, cargo_sides, pickup_step, pickup_width

# What sets one kind of car apart from another at street level. Every kind starts from
# BASE and changes what it needs.
BASE = dict(
    rise=0.050,  # how far the waist climbs from the front door to the tail
    roll=0.070,  # the roll of the roof's shoulder
    setback=0.02,  # how much further back the roof ends than the overhead body's
    flare=0.010,  # how far the wings stand out round the wheels
    lead=0.065,  # the windscreen's base, ahead of the front door
    screen=0.62,  # where the windscreen meets the roof, behind the front door's leading edge
    cladding=False,  # black plastic round the arches and along the sills
    tall=False,  # an upright cabin: an SUV, a van, a pickup
    long_roof=False,  # the roof carries on level to a tailgate
    tailgate=False,  # a wiper on the back glass, a lip over it and a high brake light
    spoiler=0.055,  # how far that lip stands out over the glass
    utility=False,  # a van's or a pickup's cab on a chassis
    box=False,  # a van's upright sides, and its doors at the back
    quarter=True,  # glass behind the rear doors (painted steel without)
    bed=False,  # an open load bed behind the cab
    rubbing=False,  # a black rubbing strip along the doors
    scallop=0.009,  # the hollow pressed along the bottom of the doors
    lean=-0.050,  # how much narrower (or wider) the roof is than the overhead body's
    nose_roll=0.062,  # how far the top of the nose and tail rolls back into the bonnet and boot
    chin=0.045,  # how far the bottom of the bumpers tucks under
    bow=0.036,  # how far the middle of each bumper stands ahead of its corners
    face="liftback",  # the lamps, grille and bumper at the front (street_faces.py)
    tail="liftback",  # and the lamps and bumper at the back
)
STYLE = {
    "hatch": dict(rise=0.067, roll=0.057, setback=0.08, lead=0.29, screen=0.62, tailgate=True, quarter=False,
                  spoiler=0.115, lean=-0.018, flare=0.020, scallop=0.026, nose_roll=0.085, tail_roll=0.040,
                  face="hatch", tail="hatch"),
    "estate": dict(rise=0.036, roll=0.059, setback=0.045, lead=0.22, screen=0.56, long_roof=True, tailgate=True,
                   lean=-0.018, spoiler=0.085, nose_roll=0.080, chin=0.072, face="estate", tail="estate"),
    "suv": dict(rise=0.080, roll=0.080, setback=0.26, flare=0.039, lead=0.17, screen=0.54, cladding=True, tall=True,
                long_roof=True, tailgate=True, lean=0.0, spoiler=0.16, chin=0.095, face="suv", tail="suv"),
    "taxi": dict(setback=-0.065, lead=0.24, screen=0.55, rise=0.064, roll=0.062,
                 lean=-0.032, chin=0.064, nose_roll=0.083, face="liftback", tail="liftback"),
    "police": dict(rise=0.036, roll=0.059, setback=0.045, lead=0.22, screen=0.56, long_roof=True, tailgate=True,
                   lean=-0.018, spoiler=0.085, nose_roll=0.080, chin=0.072, scallop=0, face="estate", tail="estate"),
    "police_city": dict(setback=-0.26, lead=0.24, screen=0.55, rise=0.064, roll=0.062,
                        lean=-0.032, chin=0.064, nose_roll=0.083, scallop=0, face="liftback", tail="liftback"),
    "van": dict(rise=0.012, roll=0.083, setback=0.03, flare=0.012, tall=True, utility=True, box=True, scallop=0.014,
                lean=-0.008, nose_roll=0.038, face="van", tail="van"),
    "pickup": dict(rise=0.018, roll=0.076, setback=0.06, flare=0.030, cladding=True, tall=True, utility=True,
                   bed=True, scallop=0.024, lean=0.040, nose_roll=0.038, face="truck", tail="truck"),
    "sedan": dict(),
    # A city car: short and upright, a wheel at each corner.
    "mini": dict(rise=0.007, roll=0.078, setback=-0.09, lead=0.335, screen=0.39, lean=0.014,
                 tall=True, long_roof=True, tailgate=True, quarter=False, spoiler=0.075, scallop=0.013,
                 nose_roll=0.105, tail_roll=0.028, bow=0.027, chin=0.073, face="city", tail="city"),
    # A people carrier: the windscreen runs on from the bonnet, with a quarter light beside it.
    "mpv": dict(rise=-0.018, roll=0.078, setback=-0.06, lead=0.52, screen=0.30, tall=True, long_roof=True,
                tailgate=True, spoiler=0.067, lean=0.046, rubbing=True, nose_roll=0.089, chin=0.070,
                face="mpv", tail="mpv"),
    # A small van on a car's floor.
    "smallvan": dict(rise=0.022, roll=0.103, setback=0.07, flare=0.012, tall=True, utility=True, box=True, scallop=0.014,
                     lean=-0.055, face="smallvan", tail="van"),
    # A three-box saloon of the 1980s: flat panels, thin pillars, bright bumpers.
    "classic": dict(rise=0.0, roll=0.028, lead=0.045, screen=0.30, lean=0.013, nose_roll=0.019,
                    chin=0.020, bow=0.012, scallop=0, flare=0.002, rubbing=True, quarter=False,
                    face="retro", tail="retro"),
}
# (build.py asks which kinds have a street body.)
FORMS = STYLE
# The hollow along the doors: where it begins and where its upper edge is, as shares of
# the side's height from the sill to the waist. PAINT_ROWS: the heights of the side's rows.
SCALLOP = (0.10, 0.355)
PAINT_ROWS = [0.11, 0.14, 0.17, 0.21, 0.27, 0.32, 0.355, 0.375, 0.395, 0.44, 0.50, 0.57, 0.64, 0.71, 0.78,
              0.83, 0.87, 0.895, 0.92, 0.945, 0.965, 0.985, 1.0]


class StreetCar(Car):
    def __init__(self, name):
        super().__init__(name)
        self.kind = name
        self.style = {**BASE, **STYLE[name]}
        self.rise, self.roll, self.setback, self.flare = (self.style[k] for k in ("rise", "roll", "setback", "flare"))
        self.utility = self.style["utility"]

    def patch(self, mat, us, vs, point, outward, door=0):
        rows = [[self.v(*point(u, v)) for u in us] for v in vs]
        for a, b in zip(rows, rows[1:]):
            for i in range(len(a) - 1):
                verts = [a[i], a[i + 1], b[i + 1], b[i]]
                if (verts[2].co - verts[0].co).cross(verts[3].co - verts[1].co).dot(outward) < 0:
                    verts.reverse()
                f = self.face(verts, mat)
                f[self.door] = door
                f.smooth = True

    def station(self, x):
        i = max(0, min(len(self.xs) - 2, bisect_right(self.xs, x) - 1))
        a, b = self.stations[i : i + 2]
        t = max(0, min(1, (x - a[0]) / (b[0] - a[0])))
        return tuple(lerp(p, q, t) for p, q in zip(a[1:], b[1:]))

    def top_line(self, x):
        """The top of the body's side along the car. The stations give it as straight
        runs between a few heights, which showed as kinks along the bonnet and the boot:
        here it is the same line with those corners rounded off (over some 20 cm)."""
        t = (x - self.xs[0]) / self.top_step
        i = max(0, min(len(self.tops) - 2, int(t)))
        return lerp(self.tops[i], self.tops[i + 1], max(0, min(1, t - i)))

    def belt(self, x):
        # The waist climbs steadily from the front door to the rear wheel and stays
        # there: the tail lamps and the plate are fitted that much higher (build.py).
        return self.top_line(x) + self.rise * smooth((self.front_door - x) / 1.6)

    def side_width(self, x, z):
        width, _, sill = self.station(x)
        h = max(0, min(1, (z - sill) / (self.belt(x) - sill)))
        arches = min(math.hypot(x - axle, z - self.radius) for axle in self.axles)
        arch = math.exp(-(((arches - self.arch - 0.035) / 0.105) ** 2))
        # A hollow along the bottom of the doors, between the wheels: its upper edge is a
        # crisp line that catches the light, as the pressing on a real door does.
        hollow = (
            self.style["scallop"]
            * smooth((h - SCALLOP[0]) / 0.07)
            * (1 - smooth((h - SCALLOP[1]) / 0.035))
            * smooth((x - self.axles[1] - self.arch - 0.06) / 0.30)
            * smooth((self.axles[0] - self.arch - 0.06 - x) / 0.30)
        )
        # A real car's side is close to flat from the sill to the shoulder, then steps
        # in under the glass in a few centimetres: that crease is what the eye follows.
        # (Measured on a real liftback: within 1 cm from 0.25 m up to 0.85 m, then 8 cm in.)
        return (
            width
            - 0.030 * (1 - smooth(h / 0.20))
            # (a van's box stands straight up from its waist, without a car's shoulder)
            - (0.035 if self.style["box"] else 0.085) * smooth((h - 0.87) / 0.13)
            - 0.006 * math.sin(math.pi * h) ** 2
            - hollow
            - 0.008 * math.exp(-((min(abs(x - e) for e in self.shut_lines) / 0.011) ** 2)) * smooth(h / 0.15)
            + self.flare * arch
            + (pickup_width(self, x, h) if self.style["bed"] else 0)
        )

    def deck_height(self, x, y):
        belt = self.belt(x)
        q = min(1, abs(y) / self.side_width(x, belt))
        hood = smooth((x - self.cowl) / 0.36)
        ridge = (
            0.024
            * smooth((self.end - x) / 0.34)
            * math.exp(-(((q - (0.73 - 0.16 * smooth((x - self.front_door) / 1.15))) / 0.14) ** 2))
        )
        return belt + (1 - q * q) * (0.018 + 0.026 * hood) + hood * ridge * (1 - q**6)

    def body(
        self,
        stations,
        wheels=(),
        r=0.31,
        stripe=None,
        bonnet_band=None,
        doors=(),
        cabin=None,
        livery=None,
        crown=None,
    ):
        self.stations = sorted(stations)
        self.xs = [p[0] for p in self.stations]
        self.end, self.front_door = self.xs[-1], doors[0][0]
        # The top line, rounded: each height the average of those within some 10 cm.
        self.top_step = 0.01
        count = int((self.xs[-1] - self.xs[0]) / self.top_step) + 2
        kernel = [(k * 0.02, math.exp(-((k * 0.02 / 0.085) ** 2))) for k in range(-9, 10)]
        raw = [self.station(self.xs[0] + i * self.top_step)[1] for i in range(count)]

        def rounded(i):
            total = weight = 0.0
            for d, w in kernel:
                j = max(0, min(count - 1, i + round(d / self.top_step)))
                total, weight = total + w * raw[j], weight + w
            return total / weight

        self.tops = [rounded(i) for i in range(count)]
        self.shut_lines = sorted({edge for a, b, _ in doors for edge in (a, b)})
        # A raked window can extend past the latch post. Place fittings from
        # the actual metal panel, independently of the shape of the glass.
        self.door_panels = {k + i: (back, front) for front, back, k in doors for i in (0, 1)}
        self.door_profiles = {k: [] for k in self.door_panels}
        self.door_metal = self.bm.faces.layers.int.new("door_metal")
        # (A van's windscreen begins well ahead of its doors: `cabin` says where.)
        self.cowl = max(self.front_door, cabin[0] if self.utility else self.front_door) + self.style["lead"]
        self.axles, self.radius, self.arch = wheels, r, r + 0.045
        self.arch_ends = [a + s * self.arch for a in wheels for s in [-1, 1]]
        if self.style["bed"]:
            self.bed_joint = cabin[1] - 0.105
        xs = {self.cowl} | set(self.xs) | set(cabin) | {e for a, b, _ in doors for e in (a, b)}
        if self.style["bed"]:
            xs.update(self.bed_joint + off for off in (-0.044, -0.022, -0.005, 0, 0.005, 0.022, 0.044))
        xs.update(edge + off for edge in self.shut_lines for off in (-0.016, -0.004, 0.004, 0.016))
        xs.update(-self.end + 2 * self.end * i / 56 for i in range(1, 56))
        for a in wheels:
            xs.update(a + self.arch * math.cos(math.pi * j / 24) for j in range(25))
            xs.update(a + s * (self.arch + 0.018) for s in (-1, 1))
        xs = sorted(xs)
        # Remove coincident stations without moving a door cut onto the neighbouring panel.
        xs = [v for i, v in enumerate(xs) if not i or v - xs[i - 1] > 0.00002]
        stripes = stripe or []

        def lower(x):
            low = self.station(x)[2]
            for a in wheels:
                d = abs(x - a)
                if d <= self.arch:
                    return r + math.sqrt(max(0, self.arch**2 - d * d))
                if d < self.arch + 0.018:
                    return lerp(r, low, smooth((d - self.arch) / 0.018))
            return low

        # The same ordinate count at every station keeps continuous quads across the arches.
        levels = [(0, "Trim"), (0.072, "Paint")]
        for z, mat in stripes:
            levels.append((z, mat))
        levels.append((1, "Paint"))

        # The side's rows are closer together where it turns: at the hollow along the
        # doors and over the shoulder under the glass. (Cladding: a taller black sill.)
        sill_band = 0.150 if self.style["cladding"] else 0.072
        self.sill_band = sill_band
        paint_rows = [sill_band] + [h for h in PAINT_ROWS if h > sill_band + 0.02]

        def section(x):
            hi, lo = self.belt(x), lower(x)
            if not stripes:
                # (Measured from the sill, not from the top of an arch: the rows
                # run level along the car and only bunch up over the wheels.)
                base = self.station(x)[2]
                row = [(lo, "RubStrip" if self.style["cladding"] else "Trim")]
                for h in paint_rows[:-1]:
                    row.append((max(lerp(base, hi, h), lerp(lo, hi, h * 0.6)), "Paint"))
                return row + [(hi, "Paint")]
            cuts = [lo, lerp(lo, hi, 0.072)]
            for z, _ in stripes:
                cuts.append(min(hi - 0.012, max(cuts[-1] + 0.001, z)))
            cuts.append(hi)
            row = []
            for j, (bottom, top) in enumerate(zip(cuts, cuts[1:])):
                count = 1 if j == 0 else 6
                for k in range(count):
                    row.append((lerp(bottom, top, k / count), levels[j][1]))
            return row + [(hi, "Paint")]

        chin, nose_roll, bow = (self.style[k] for k in ("chin", "nose_roll", "bow"))
        tail_roll = self.style.get("tail_roll", nose_roll)
        pressing = getattr(self, "fascia_pressing", None)

        def cutback(x, z):
            # Roll the top and valance back into the nose and tail. Keep the
            # plate and the slats on the centre band at their existing mount.
            e = smooth((abs(x) - self.end + 0.45) / 0.45)
            h = (z - self.station(x)[2]) / (self.belt(x) - self.station(x)[2])
            roll = nose_roll if x > 0 else tail_roll
            return x - math.copysign(e * (chin * (1 - smooth(h / 0.30)) + roll * smooth((h - 0.73) / 0.27)), x)

        def face_x(x, z, q):
            # The centre of each bumper bows beyond the ends of the wings.
            reach = smooth((abs(x) - self.end + 0.42) / 0.42)
            depth = bow * (1 - q * q)
            if pressing:
                depth += pressing(x, z, q)
            return cutback(x, z) + (depth if x > 0 else -depth) * reach

        if "tail_roll" in self.style:
            self.hatch_deck_x = face_x

        rows = [section(x) for x in xs]
        for side in [-1, 1]:
            grid = [
                [self.v(cutback(x, z), side * self.side_width(x, z), z) for z, _ in row]
                for x, row in zip(xs, rows)
            ]
            for k, (a, b) in enumerate(zip(grid, grid[1:])):
                mid = (xs[k] + xs[k + 1]) / 2
                door = next((d + (side < 0) for front, back, d in doors if back < mid < front), 0)
                if door:
                    profiles = self.door_profiles[door]
                    if not profiles:
                        profiles.append([v.co.copy() for v in a[1:]])
                    profiles.append([v.co.copy() for v in b[1:]])
                for i, (_, mat) in enumerate(rows[k][:-1]):
                    vs = [a[i], b[i], b[i + 1], a[i + 1]]
                    finish = livery(mid, mat) if livery else mat
                    if i and min(abs(mid - edge) for edge in self.shut_lines) < 0.004:
                        finish = "DoorSeam"
                    if self.style["bed"] and abs(mid - self.bed_joint) < 0.005:
                        finish = "DoorSeam"
                    f = self.face(vs if side < 0 else vs[::-1], finish)
                    f.smooth = True
                    if i:
                        f[self.door] = door
                        f[self.door_metal] = door
            # Roll the fixed sill under the arch and into the wheel well.
            for k, (x0, x1) in enumerate(zip(xs, xs[1:])):
                mid = (x0 + x1) / 2
                if min(abs(mid - a) for a in wheels) > self.arch + 0.02:
                    continue
                p, q = grid[k][0].co, grid[k + 1][0].co
                f = self.face(
                    [
                        grid[k][0],
                        grid[k + 1][0],
                        self.v(q.x, q.y - side * 0.045, q.z + 0.007),
                        self.v(p.x, p.y - side * 0.045, p.z + 0.007),
                    ],
                    "Trim",
                )
                f.smooth = True
            for axle in wheels:
                # The lip has a rolled outer edge and a flat return. Split at the
                # same door cuts so the rear portion swings clear with the door.
                trim = self.style["cladding"]
                reach = 0.060 if trim else 0.029
                radius = self.arch + reach * 0.5
                angles = {math.pi * i / 32 for i in range(33)}
                angles.update(
                    math.acos((edge - axle) / radius) for edge in self.shut_lines if abs(edge - axle) < radius
                )
                angles = sorted(angles)

                def archlip(angle, t):
                    r = self.arch + t * reach
                    x, z = axle + r * math.cos(angle), self.radius + r * math.sin(angle)
                    y = self.side_width(x, z) + 0.0025 + 0.011 * math.sin(math.pi * t)
                    return (x, side * y, z)

                for a, b in zip(angles, angles[1:]):
                    mid = axle + radius * math.cos((a + b) / 2)
                    k = next((n + (side < 0) for front, back, n in doors if back < mid < front), 0)
                    self.patch(
                        "RubStrip" if trim else "Paint",
                        [a, b],
                        [0, 0.22, 0.74, 1],
                        archlip,
                        Vector((0, side, 0.15)),
                        k,
                    )
        for end, x, row in [(-1, xs[0], rows[0]), (1, xs[-1], rows[-1])]:

            def fascia(u, z):
                q = 2 * u - 1
                top = self.belt(x)
                y = q * self.side_width(x, z)
                blend = smooth((z - top + 0.13) / 0.13)
                return (face_x(x, z, q), y, z + blend * (self.deck_height(x, y) - top))

            self.patch("Paint", steps(24 if isinstance(self, FamilyBody) else 14), [z for z, _ in row], fascia, Vector((end, 0, 0)))
        for a, b in zip(xs, xs[1:]):
            mid = (a + b) / 2
            if cabin[1] < mid < self.cowl or (self.style["bed"] and mid < cabin[1]):
                continue

            def deck(x, u):
                z = self.belt(x)
                y = (2 * u - 1) * self.side_width(x, z)
                return (face_x(x, z, 2 * u - 1), y, self.deck_height(x, y))

            self.patch("Paint", [a, b], steps(14), deck, Vector((0, 0, 1)))

        def on_deck(x, q, lift=0.0035):
            z = self.belt(x)
            y = q * self.side_width(x, z)
            return (face_x(x, z, q), y, self.deck_height(x, y) + lift)

        # The bonnet's shut lines: back along each wing from the lamps to the windscreen,
        # and across the nose above the grille.
        start, front = self.cowl + 0.03, self.end - 0.085
        for side in (-1, 1):
            self.patch(
                "PanelGap",
                steps(26),
                [0, 1],
                lambda t, v: on_deck(lerp(start, front, t), side * (0.84 - 0.12 * smooth((t - 0.45) / 0.55) + 0.011 * v)),
                Vector((0, 0, 1)),
            )
        self.patch("PanelGap", [0, 1], steps(16), lambda v, t: on_deck(front + 0.009 * v, lerp(-0.72, 0.72, t)), Vector((0, 0, 1)))
        if self.style["rubbing"]:
            # A rubbing strip along the doors, between the wheels, in a length for each panel.
            edges = [self.axles[1] + self.arch + 0.05, *self.shut_lines[::-1][::-1], self.axles[0] - self.arch - 0.05]
            edges = sorted(set(edges))
            for side in (-1, 1):
                for a, b in zip(edges, edges[1:]):
                    mid = (a + b) / 2
                    k = next((d + (side < 0) for front_edge, back_edge, d in doors if back_edge < mid < front_edge), 0)

                    def strip(t, v):
                        x = lerp(a + 0.012, b - 0.012, t)
                        sill = self.station(x)[2]
                        z = lerp(sill, self.belt(x), 0.50) + 0.036 * (v - 0.5)
                        return (x, side * (self.side_width(x, z) + 0.006 + 0.006 * math.sin(math.pi * v)), z)

                    self.patch("RubStrip", steps(max(2, round((b - a) / 0.12))), steps(3), strip, Vector((0, side, 0)), k)
        self.side_fittings()

    def side_fittings(self):
        """An amber repeater on each front wing and, on a car, the fuel flap's outline."""

        def on_side(x, z, side, proud):
            return (x, side * (self.side_width(x, z) + proud), z)

        front = max(self.axles) - self.arch - min(0.07, (max(self.axles) - self.arch - self.front_door) / 2)
        height = self.belt(front) - 0.17
        for side in (-1, 1):
            for mat, size, proud in (("RubStrip", 1.25, 0.002), ("Indicator", 1.0, 0.005)):
                self.patch(
                    mat,
                    steps(10),
                    [0, 0.6, 1],
                    lambda t, r: on_side(
                        front + size * 0.040 * r * math.cos(math.tau * t),
                        height + size * 0.014 * r * math.sin(math.tau * t),
                        side,
                        proud * (1 - 0.5 * r * r),
                    ),
                    Vector((0, side, 0)),
                )
        if self.utility:
            return
        # On the right, behind the back wheel: a rounded square let into the wing.
        x0 = min(self.axles) - 0.30
        z0 = self.belt(x0) - 0.20

        def rim(t, r):
            c, q = math.cos(math.tau * t), math.sin(math.tau * t)
            reach = 1 + 0.07 * r
            return on_side(
                x0 + reach * 0.078 * math.copysign(abs(c) ** 0.45, c),
                z0 + reach * 0.066 * math.copysign(abs(q) ** 0.45, q),
                -1,
                0.0015,
            )

        self.patch("PanelGap", steps(32), [0, 1], rim, Vector((0, -1, 0)))

    def cabin(
        self,
        belt,
        xa,
        xb,
        xm,
        xc,
        xd,
        wb,
        wr,
        top,
        glass_rear=True,
        glass_back_side=True,
        xm_top=None,
        rear_doors=True,
        xq=None,
        edge=None,
        **kwargs,
    ):
        style = self.style
        tall = style["tall"]
        # The front header leads the roof into the screen, while the rear
        # header falls away towards the hatch instead of ending at a right angle.
        xa = self.cowl
        # (The windscreen reaches the roof half a metre behind the front door's leading edge, at its middle.)
        xb = xb + 0.06 + 0.70 * style["lead"] if self.utility else self.front_door - style["screen"]
        xc += self.setback

        long_roof = style["long_roof"]
        fall_front = 0.045 if tall else 0.06
        fall_back = 0.04 if self.utility else 0.03 if long_roof else 0.07

        def rail(t):
            x = lerp(xb, xc, t)
            # Widest over the front seats, drawn in evenly to the windscreen and the
            # tail: a pinch near either end shows as a notch above the pillar.
            # The side glass leans in some 25 degrees: the roof is two thirds of the body's width.
            gain = style["lean"]
            w = wr + gain - 0.045 * (1 - t / 0.42) ** 2 if t < 0.42 else wr + gain - 0.035 * ((t - 0.42) / 0.58) ** 2
            z = top - (0.04 if self.utility else 0.085) - fall_front * (1 - smooth(t / 0.38)) - fall_back * smooth((t - 0.55) / 0.45)
            return x, w, z

        def roof(t, q):
            x, w, z = rail(t)
            # Tight transverse radii along the drip rails blend into a broad crown.
            return (
                x + (0.125 * (1 - t) ** 4 - (0.02 if self.utility else 0.103) * t**4) * (1 - q * q),
                q * w,
                z + self.roll * (1 - q**8) + 0.027 * (1 - q * q),
            )

        self.roof_point = roof

        sail = max(1e-3, (xa - self.front_door) / (xa - xd))
        hatch_deck_x = getattr(self, "hatch_deck_x", None)

        def sidepane(low, high, v, s):
            # From `low` of the way along the belt up to `high` of the way along the
            # roof, in a straight line: that keeps every pillar straight.
            x = lerp(xa, xd, low)
            xx, ww, zz = rail(high)
            z = self.belt(x) - 0.006
            # The glass bows out a little, but not where it meets the windscreen or the
            # rear window: their edges are straight, and a bow there left a slit
            # up the pillar that one could see through.
            bow = 0.020 * math.sin(math.pi * v) * smooth(low / sail) * smooth((1 - low) / 0.08)
            # The glass and the foot of the C-pillar meet the rolled hatch metal
            # at the physical station, a few centimetres ahead of the loft station.
            bottom_x = hatch_deck_x(x, z, s) if hatch_deck_x else x
            return (
                lerp(bottom_x, xx, v),
                s * (lerp(self.side_width(x, z), ww, v) + bow),
                lerp(z, zz, v),
            )

        def screen(t, u, v):
            x = xa if t == 0 else xd
            q = u * 2 - 1
            z = self.belt(x)
            y = q * self.side_width(x, z)
            bottom_x = hatch_deck_x(x, z, q) if hatch_deck_x else x
            a = Vector((bottom_x, y, self.deck_height(x, y) - 0.006))
            b = Vector(roof(t, q))
            return a.lerp(b, v) + Vector(
                ((1 if t == 0 else -1) * 0.062 * (1 - q * q) * math.sin(math.pi * v), 0, 0)
            )

        # A planar windscreen reads as a slab even if the paint is smooth.
        for t in [0, 1]:
            direction = Vector((1 if t == 0 else -1, 0, 0.3))
            surf = lambda u, v: screen(t, u, v)
            if t == 1 and style["box"]:
                cargo_doors(self, surf, direction)
            elif t == 1 and not glass_rear:
                self.patch("Paint", steps(12), steps(7), surf, direction)
            elif t == 0:
                # The black ceramic band at the bottom conceals the bond to
                # the body. The pillars themselves stay in the car's paint.
                self.window(surf, direction, 0, (0.052, 0.066, 0.070), 18, 9,
                            ("GlassSeal", "Paint", "Paint", "Paint"))
                self.windscreen_fittings(surf)
            else:
                self.window(surf, direction, 0, (0.052, 0.066, 0.070), 18, 9)
        self.patch("Paint", steps(22), [2 * u - 1 for u in steps(16)], roof, Vector((0, 0, 1)))
        back = Vector((-1, 0, 0.3))

        def on_back(u, v, proud):
            return screen(1, u, v) + back.normalized() * proud

        tailgate = glass_rear and style["tailgate"]
        spoiler = style["spoiler"]
        if tailgate:
            # The rear wiper, parked along the bottom of the glass, and its arm.
            self.patch("RubStrip", steps(8), [0, 1], lambda u, v: on_back(0.47 + 0.27 * u, 0.125 + 0.022 * v, 0.006), back)
            self.patch("RubStrip", steps(4), [0, 1], lambda u, v: on_back(0.50 + 0.10 * u, 0.072 + 0.058 * u + 0.016 * v, 0.011), back)
            self.patch(
                "RubStrip",
                steps(8),
                [0, 1],
                lambda t, r: on_back(0.50 + 0.022 * r * math.cos(math.tau * t), 0.070 + 0.040 * r * math.sin(math.tau * t), 0.014),
                back,
            )
            if spoiler < 0.09:
                # The high brake light, behind the top of the glass.
                self.patch("RedLens", steps(6), [0, 1], lambda u, v: on_back(0.39 + 0.22 * u, 0.895 + 0.024 * v, 0.001), back)
        if style["box"]:
            self.cargo_back = on_back
        self.patch(
            "Seat",
            steps(12),
            steps(6),
            lambda t, q: (roof(t, 2 * q - 1)[0], roof(t, 2 * q - 1)[1], roof(t, 2 * q - 1)[2] - 0.025),
            Vector((0, 0, -1)),
        )
        b = (xa - xm) / (xa - xd)
        rear_cut = (xa - xq) / (xa - xd) if xq is not None else 1
        # Meet the same lower door cut, while the B and C pillars lean back
        # only slightly at the header (the roof is much shorter than the belt).
        top_b = min(0.83, max(0.16, (xb - (xm - (0.07 if tall else 0.10))) / (xb - xc)))
        top_q = min(0.92, max(top_b + 0.08, (xb - (xq + 0.04)) / (xb - xc))) if xq is not None else 1
        spans = [
            (0, sail, 0, 0.018, 0),
            (sail, b, 0.018, top_b, 1),
            (b, rear_cut, top_b, top_q, 3 if rear_doors else 0),
        ]
        if xq is not None:
            spans.append((rear_cut, 1, top_q, 1, 0))
        for s in [-1, 1]:
            normal = Vector((0, s, 0.24))
            if rear_doors and 3 in self.door_panels:
                # The fixed B-pillar stays behind when both doors swing out.
                # Follow the same rake as the post between the side windows.
                base = Vector(sidepane(b, top_b, 0, s))
                header = Vector(sidepane(b, top_b, 1, s))
                foot = Vector((xm, s * (self.station(xm)[0] - .14), self.station(xm)[2] + .04))
                base.y -= s * .068
                header.y -= s * .043
                for start, finish, w0, w1 in [(foot, base, .066, .053), (base, header, .053, .038)]:
                    def post(t, v):
                        p = start.lerp(finish, v)
                        return p + Vector((lerp(w0, w1, v) * math.cos(t), .032 * math.sin(t), 0))

                    for j in range(8):
                        a = (j + .5) * math.tau / 8
                        self.patch("DoorTrim", [j * math.tau / 8, (j+1) * math.tau / 8], [0, 1],
                                   post, Vector((math.cos(a), math.sin(a), 0)))
            for lo, hi, lid0, lid1, door in spans:

                def panel(u, v):
                    return sidepane(lerp(lo, hi, u), lerp(lid0, lid1, u), v, s)

                k = door + (s < 0) if door else 0
                if hi == sail and xa - self.front_door > 0.35:
                    # A van's quarter light, between the windscreen and the door.
                    self.window(panel, normal, 0, (0.13, 0.06, 0.34), 6, 7, ("Paint", "Paint", "Paint", "GlassSeal"))
                elif hi == sail:
                    # The front pillar, between the windscreen and the door's glass: paint,
                    # as the body is (in black it read as a sliver of glass).
                    self.patch("Paint", steps(3), steps(7), panel, normal)
                elif lo >= rear_cut and xq is not None and not style["quarter"]:
                    # A broad painted pillar behind the rear door, as a small hatchback has.
                    self.patch("Paint", steps(6), steps(7), panel, normal)
                    if self.kind == "classic":
                        CompactBody.pillar_vent(self, panel, normal)
                elif not glass_back_side and lo >= b:
                    cargo_sides(self, panel, s, normal)
                else:
                    frames = (
                        "DarkChrome",
                        "Paint",
                        "GlassSeal" if lo >= b else "Paint",
                        "GlassSeal" if hi <= rear_cut else "Paint",
                    )
                    self.window(panel, normal, k, (0.050 if k else 0.095, 0.046, 0.075), 12, 7, frames)
                    if door == 1:
                        # The black corner the mirror stands on, at the front of the door's glass.
                        def mount(u, v, k=k, panel=panel):
                            p = Vector(panel(0.045 + 0.19 * u * (1 - v), 0.04 + 0.50 * v))
                            return p + Vector((0, s * 0.004, 0))

                        self.patch("GlassSeal", steps(4), steps(4), mount, normal, k)
        if tailgate:
            # The tailgate glass tucks under a lip (a spoiler, when it stands well out).
            # Both surfaces of the overhang are present when it is seen from underneath.
            def lip(u, v):
                q = u * 2 - 1
                x, y, z = roof(1, q)
                return (x - v * spoiler * (1 - 0.8 * q**4), y, z - 0.004 - (0.022 if spoiler < 0.09 else 0.012) * v * v)

            self.patch("Paint", steps(16), steps(3), lip, Vector((0, 0, 1)))
            self.patch(
                "Trim",
                steps(16),
                [0, 1],
                lambda u, v: Vector(lip(u, v)) - Vector((0, 0, 0.015 * v + (0.012 if spoiler >= 0.09 else 0))),
                Vector((0, 0, -1)),
            )
            if spoiler >= 0.09:
                # Its trailing edge, with the high brake light let into the middle.
                def edge(u, v):
                    return Vector(lip(u, 1)) - Vector((0.001, 0, 0.027 * v))

                self.patch("Paint", steps(16), [0, 1], edge, back)
                self.patch("RedLens", steps(6), [0, 1], lambda u, v: edge(0.38 + 0.24 * u, 0.2 + 0.6 * v) - Vector((0.002, 0, 0)), back)
        self.roof_range = (xb, xc)

    def windscreen_fittings(self, screen):
        """Park both wipers on the curved screen, just clear of its rubber seal."""
        up = (screen(.5, 1) - screen(.5, 0)).normalized()
        normal = Vector((up.z, 0, -up.x))
        height = (screen(.5, 1) - screen(.5, 0)).length

        def surface(u, v, lift):
            return screen(u, v) + normal * lift

        # A tapered pad behind the mirror on modern passenger cars.
        if self.kind not in ("classic", "van", "pickup", "smallvan"):
            self.patch("GlassSeal", steps(4), [0, 1],
                       lambda u, v: surface(.5 + (u-.5)*lerp(.068, .135, v), .807+.121*v, -.012),
                       normal)

        for pivot, toe, tip in ((.855, .878, .475), (.452, .462, .098)):
            # The rubber lip follows the bow of the pane. A low ridge along
            # its spine stands proud of the glass, highest under the clip.
            def blade(t, v):
                u = lerp(toe, tip, t)
                h = .103 + .041*t + .009*math.sin(math.pi*t)
                return surface(u, h + (v-.5)*.021/height, .001 + .011*(1-abs(2*v-1)))

            self.patch("Trim", steps(8), [0, .45, 1], blade, normal)

            def arm(t, v):
                u = lerp(pivot, lerp(toe, tip, .5), t)
                h = lerp(.031, .132, t) - .027*math.sin(math.pi*t)
                return surface(u, h + (v-.5)*lerp(.023, .013, t)/height, .016 + .005*t)

            self.patch("RubStrip", steps(5), [0, 1], arm, normal)
            self.patch("Trim", [0, 1], [0, 1],
                       lambda u, v: surface(pivot + .023*(u-.5), .012+.044*v, .013), normal)
            self.patch("DarkChrome", [0, 1], [0, 1],
                       lambda u, v: surface(lerp(toe, tip, .5) + .027*(u-.5),
                                            .132 + (v-.5)*.026/height, .022), normal)

    def window(self, surf, normal, door, margins, cols, rows, frames=("Paint",) * 4):
        side, base, header = margins

        def uv(u, v, seal):
            # Round the corners in panel space, the upper ones more than the lower, as
            # a door's glass is; the larger trailing pillars on the quarter lights are
            # made from the same surface as their glass.
            low, high = max(0, 1 - v / 0.07), max(0, 1 - (1 - v) / 0.16)
            inset = 0.020 * (1 - math.sqrt(max(0, 1 - low * low))) + 0.058 * (1 - math.sqrt(max(0, 1 - high * high)))
            x = lerp(side + inset + seal, 1 - side - inset - seal, u)
            y = lerp(base + seal, 1 - header - seal, v)
            return Vector(surf(x, y)) - normal * (0.003 + seal * 0.55)

        def glass(u, v):
            return uv(u, v, 0.010)

        # The frame, the seal and the glass share their divisions along every edge, and
        # the uprights have more of them where the corners turn: with different counts the
        # corners opened into slits one could see the street through.
        across = steps(cols)
        up = sorted({0, 0.012, 0.03, 0.05, 0.07, 0.84, 0.88, 0.92, 0.95, 0.975, 0.99, 1}
                    | {0.07 + 0.77 * i / max(1, rows - 4) for i in range(max(1, rows - 4) + 1)})
        edges = [(lambda t: (t, 0), across), (lambda t: (t, 1), across), (lambda t: (0, t), up), (lambda t: (1, t), up)]
        for (edge, along), finish in zip(edges, frames):
            for inside, mat in [(False, finish), (True, "GlassSeal")]:

                def strip(t, v):
                    u, q = edge(t)
                    a, b = (uv(u, q, 0), glass(u, q)) if inside else (Vector(surf(u, q)), uv(u, q, 0))
                    return a.lerp(b, v)

                self.patch(mat, along, [0, 1], strip, normal, door)
        self.patch("Window", across, up, glass, normal, door)

    def bed(self, shape, front, rail):
        rear = -self.end + 0.095
        width = self.station((rear + front) / 2)[0] - 0.13
        z = self.belt(front)
        floor = z - 0.54  # (a full-size bed is about half a metre deep)
        super().block(((front + rear) / 2, 0, floor), (front - rear, 2 * width, 0.080), "Trim")
        for side in [-1, 1]:
            super().block(
                ((front + rear) / 2, side * width, (z + floor - 0.03) / 2), (front - rear, 0.055, z - floor + 0.03), "Trim"
            )
            # A moulded cap closes the top of the quarter panel and folds over both edges.
            start = self.bed_joint - 0.012
            for y0, h0, y1, h1 in ((0, -0.030, 0, 0.012), (0, 0.012, 0.10, 0.028),
                                   (0.10, 0.028, 0.88, 0.034), (0.88, 0.034, 1, 0.022),
                                   (1, 0.022, 1.02, -0.014)):
                def cap(u, v):
                    x = lerp(rear, start, u)
                    outer = self.side_width(x, self.belt(x) - 0.022) + 0.005
                    y = lerp(width - 0.028, outer, lerp(y0, y1, v))
                    return (x, side * y, self.belt(x) + lerp(h0, h1, v))
                self.patch("RubStrip", steps(18), [0, 1], cap, Vector((0, side * (h0 - h1), y1 - y0)))
            pickup_step(self, side)
            self.patch(
                "Trim",
                steps(22),
                steps(8),
                lambda u, v: (
                    self.axles[1] + (0.49 + 0.10 * math.cos(v * math.pi / 2)) * math.cos(math.pi * u),
                    side * (width - 0.21 * math.sin(v * math.pi / 2)),
                    floor + 0.005 + (0.21 + 0.05 * math.cos(v * math.pi / 2)) * math.sin(math.pi * u),
                ),
                Vector((0, -side, 0.5)),
            )
        for x in [front - 0.03, rear]:
            super().block((x, 0, (z + floor - 0.02) / 2), (0.055, 2 * width, z - floor + 0.02), "Trim")
        for i in range(-4, 5):
            super().block(((front + rear) / 2, i * width / 5, floor + 0.045), (front - rear - 0.11, 0.037, 0.021), "Trim")
        # The tailgate carries its own wide top protector, separated from the side caps.
        self.patch("RubStrip", steps(20), [0, 0.12, 0.80, 1],
                   lambda u, v: (rear + 0.049 - 0.139 * v, lerp(-width + 0.018, width - 0.018, u),
                                 self.belt(rear) + 0.033 - 0.011 * v**3), Vector((0, 0, 1)))
        super().block((rear, 0, z - 0.007), (0.11, 2 * width + 0.03, 0.044), "RubStrip")

    def screen(self, shape, xa, xb, z0, top, e):
        pass  # The wipers follow the bowed glass in windscreen_fittings.

    def line(self, x0, x1, w, floor, belt, top, xb, xc, wr):
        # The floor reaches the sills between the wheels and stays inside the tyres
        # beside them, where it would show through the arches.
        cuts = sorted({x0, x1, *(min(x0, max(x1, e)) for e in self.arch_ends)}, reverse=True)
        for a, b in zip(cuts, cuts[1:]):
            beside = any(abs((a + b) / 2 - axle) < self.arch for axle in self.axles)
            if a - b > 0.001:
                super().block(((a + b) / 2, 0, floor), (a - b, 2 * w - (0.50 if beside else 0.06), 0.045), "Seat")
        # Fold the fixed rocker into the footwell. Without a return the street
        # was visible through the slot between the bottom of the door and floor.
        for k, profiles in self.door_profiles.items():
            side = 1 if k % 2 else -1
            left = None
            for profile in profiles:
                v = profile[0]
                if not self.axles[1] + self.arch - .0001 <= v.x <= self.axles[0] - self.arch + .0001:
                    continue
                right = [self.v(*v), self.v(v.x, side * (w - .042), v.z),
                         self.v(v.x, side * (w - .055), floor + .024)]
                if left is None:
                    left = right
                    continue
                for i, mat in enumerate(("Paint", "Trim")):
                    edge = [left[i], right[i], right[i+1], left[i+1]]
                    self.face(edge if side < 0 else edge[::-1], mat)
                left = right
        for x in [x0 - 0.06, x1 + 0.08]:
            beside = any(abs(x - axle) < self.arch + 0.03 for axle in self.axles)
            super().block((x, 0, (floor + belt) / 2), (0.055, 2 * w - (0.50 if beside else 0.075), belt - floor), "Seat")
        if self.kind == "smallvan":
            # A dark load floor is visible through the glazed cargo doors.
            rear = min(self.xs) + 0.09
            super().block(((rear + x1) / 2, 0, floor), (x1 - rear, 2 * w - 0.26, 0.055), "Seat")
        if self.style["box"]:
            # The cargo bulkhead fits inside the pressed sides and curves up
            # beneath the headlining. A rectangular top pokes through the
            # compact van behind the cab where its roof narrows.
            x = x1 + 0.06
            front, rear = self.roof_range
            station = (x - front) / (rear - front)

            def partition(u, v):
                q = 2 * u - 1
                _, roof_y, roof_z = self.roof_point(station, 0.94 * q)
                return (x, lerp(q * (w - 0.055), roof_y, v), lerp(floor, roof_z - 0.035, v))

            self.patch("Seat", steps(16), [0, 1], partition, Vector((1, 0, 0)))

    def block(self, c, size, mat):
        if mat.startswith("Simple") or mat in ("Lamp", "Tail", "Plate"):
            return
        super().block(c, size, mat)

    def roof_rails(self, xb, xc, wr, roof):
        # A low bar along each edge of the roof. It follows the roof a finger's width
        # above it and comes down onto a foot at each end and one in the middle.
        inset, clear = 0.80, 0.030

        def along(t, side):
            return Vector(self.roof_point(lerp(0.09, 0.90, t), side * inset))

        for side in (-1, 1):

            def cross(t, angle):
                p = along(t, side)
                stand = clear * smooth(t / 0.07) * smooth((1 - t) / 0.07)
                return (p.x, p.y + 0.017 * math.cos(angle), p.z + 0.010 + stand + 0.011 * math.sin(angle))

            for i in range(8):
                angle = math.tau * (i + 0.5) / 8
                self.patch(
                    "Trim",
                    steps(24),
                    [math.tau * i / 8, math.tau * (i + 1) / 8],
                    cross,
                    Vector((0, math.cos(angle), math.sin(angle))),
                )
            for t in (0.09, 0.5, 0.91):
                p = along(t, side)
                super().block((p.x, p.y, p.z + clear / 2), (0.10, 0.030, clear + 0.016), "Trim")

    def roof_pressings(self, xa, nb, wr, height):
        for y in [-0.66, -0.22, 0.22, 0.66]:
            self.patch(
                "Paint",
                steps(16),
                steps(6),
                lambda t, u: (
                    Vector(self.roof_point(lerp(0.12, 0.90, t), y + (u - 0.5) * 0.08))
                    + Vector((0, 0, 0.003 + 0.018 * math.sin(math.pi * u) * math.sin(math.pi * t)))
                ),
                Vector((0, 0, 1)),
            )

    def aerial(self, xc, roof):
        x, _, z = self.roof_point(0.86, 0)
        self.patch(
            "Trim",
            steps(8),
            steps(8),
            lambda t, u: (
                x + lerp(-0.082, 0.072, t),
                0.025 * (2 * u - 1) * math.sin(math.pi * t),
                z + 0.003 + 0.057 * math.sin(math.pi * t) ** 0.8 * (1 - u**4) * (1 - (1 - u) ** 4),
            ),
            Vector((0, 0, 1)),
        )

    def taxi_sign(self, mid, height):
        x, _, z = self.roof_point(0.48, 0)
        for y in [-0.21, 0.21]:
            super().block((x, y, z + 0.009), (0.22, 0.07, 0.04), "Trim")

        # Five rings form the low, tapered roof box with a rubber gasket.
        def at(t, a):
            w, h = [(0.30, 0.022), (0.315, 0.040), (0.297, 0.108), (0.252, 0.178), (0.225, 0.185)][int(t)]
            ca, sa = math.cos(a), math.sin(a)
            return (
                x + 0.122 * math.copysign(abs(ca) ** 0.52, ca) * (w / 0.3),
                w * math.copysign(abs(sa) ** 0.52, sa),
                z + h,
            )

        angles = [math.tau * i / 28 for i in range(29)]
        for i in range(28):
            a = (angles[i] + angles[i + 1]) / 2
            for k in range(4):
                self.patch(
                    "Trim" if k == 0 else "Sign",
                    [k, k + 1],
                    angles[i : i + 2],
                    at,
                    Vector((math.cos(a), math.sin(a), 0.15)),
                )
        self.face([self.v(*at(4, a)) for a in angles[:-1]], "Sign")

    def strip(self, x0, x1, ys, mat, z, lift=0.008):
        if mat == "Glass" and hasattr(self, "roof_range"):
            self.patch(
                "Glass",
                steps(12),
                steps(10),
                lambda t, u: (
                    Vector(self.roof_point(lerp(0.13, 0.61, t), lerp(-0.67, 0.67, u))) + Vector((0, 0, 0.003))
                ),
                Vector((0, 0, 1)),
            )
        else:
            super().strip(x0, x1, ys, mat, z, lift)

    def bumper(self, *args):
        pass  # Fitted bumper surfaces are exported by build_trim.

    def lamps(self, *args, **kwargs):
        pass

    def wheel(self, *args, **kwargs):
        pass  # Use the animated wheel mounts of the base car.


def steps(count):
    return [i / count for i in range(count + 1)]


class CompactCar(CompactBody, StreetCar):
    """Street-only pressings and glass for the family hatch, city car and period saloon."""


class FamilyCar(FamilyBody, StreetCar):
    """Estate, liftback, crossover and people-carrier sheet metal."""


def street_car(name):
    if name in ("estate", "police", "taxi", "police_city", "suv", "mpv"):
        return FamilyCar(name)
    return CompactCar(name) if name in ("hatch", "mini", "classic") else StreetCar(name)


def export():
    roots = build(factory=street_car)
    for root in roots:
        name = root.name
        if name not in FORMS or name in ("sedan", "estate", "hatch", "suv", "taxi", "mpv", "mini", "van", "smallvan", "police", "police_city", "pickup"):
            # Dedicated generators own these GLBs (see Cars in the handbook).
            continue
        trim = bpy.data.objects[name + "_street_trim"]
        bpy.ops.object.select_all(action="DESELECT")
        for obj in [root, *root.children_recursive, trim]:
            obj.select_set(True)
        file = HERE.parents[1] / "public" / f"{name}-street.glb"
        bpy.ops.export_scene.gltf(
            filepath=str(file),
            use_selection=True,
            export_format="GLB",
            export_texcoords=False,
            export_normals=True,
            export_extras=True,
            export_yup=True,
            export_meshopt_compression_enable=True,
            export_meshopt_extension="EXT_meshopt_compression",
            export_animations=False,
            export_cameras=False,
            export_lights=False,
        )
        print(f"Wrote {file.name}: {file.stat().st_size:,} bytes")


if __name__ == "__main__":
    export()
