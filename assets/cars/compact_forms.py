"""Body stampings, glazing and cooling vents for the three smaller street cars."""
import math

from mathutils import Vector
from sedan_surfaces import lerp, smooth


def samples(count):
    return [i / count for i in range(count + 1)]


def period_bumper(face):
    """Steel beam clad in rubber, with a bright edge and a return underneath."""
    for side in (-1, 1):
        def beam(u, row):
            height, depth = ((0.21, 0.016), (0.245, 0.066), (0.42, 0.077), (0.475, 0.020))[row]
            return face.at(side * face.reach * u, height + 0.012*u*u, depth - 0.014*u**5)

        for row, mat in enumerate(("Trim", "RubStrip", "DarkChrome")):
            face.patch(mat, 32, 1, lambda u, v: beam(u, row + int(v)), side)
        face.line("DarkChrome", [(0, 0.389), (side*face.reach, 0.401)], 0.009, 0.075)
        # Close the exposed cap just in front of the wheel arch.
        face.patch("RubStrip", 1, 1, lambda u, v: face.at(side * face.reach, lerp(0.255, 0.43, v),
                                                            lerp(0.004, 0.057, u)), side)


class CompactBody:
    def body(self, stations, *args, **kwargs):
        length = max(p[0] for p in stations)
        formed = []
        for x, w, top, sill in stations:
            front = smooth((x - length + 0.88) / 0.88)
            rear = smooth((-x - length + 0.75) / 0.75)
            if self.kind == "mini":
                # The last part of the little bonnet tips down between the front wheels.
                # A deeper rear panel brings the waist of the tip-up glass above the lamps.
                top += -0.055 * front + 0.072 * rear
            elif self.kind == "hatch":
                top += 0.032 * rear - 0.020 * front
            else:
                # The rear engine cover rises towards its cooling slots behind the saloon.
                top += 0.045 * rear - 0.016 * front
            formed.append((x, w, top, sill))
        super().body(formed, *args, **kwargs)
        if self.kind == "classic":
            self.engine_cover()
            self.scuttle()

    def side_width(self, x, z):
        base = super().side_width(x, z)
        sill = self.station(x)[2]
        h = max(0, min(1, (z - sill) / (self.belt(x) - sill)))
        if self.kind == "mini":
            # A full, soft shoulder below the upright side glass and a quiet door skin.
            return base + 0.027 * smooth((h - 0.86) / 0.14)
        if self.kind == "classic":
            # A narrow, square fold under the window rubber, with flat wings below.
            return base + 0.047 * smooth((h - 0.86) / 0.14)
        # A family hatch has a crease at handle height. The plane under it falls
        # away towards the door hollow; both rear ends run out into the wheel arch.
        fold = 0.79 + 0.07 * smooth((0.55 - x) / 1.65)
        cut = smooth((self.end - abs(x) - 0.13) / 0.38)
        return base - 0.022 * cut * smooth((h - 0.47) / 0.18) * (1 - smooth((h - fold + 0.06) / 0.06))

    def deck_height(self, x, y):
        z = self.belt(x)
        q = min(1, abs(y) / self.side_width(x, z))
        hood = smooth((x - self.cowl) / 0.36)
        # Each bonnet is a distinct pressing. All of them meet the side at its waist.
        if self.kind == "mini":
            return z + (1 - q**3) * (0.023 + 0.053 * hood) - 0.019 * hood * math.exp(-((q - 0.72) / 0.12)**2)
        if self.kind == "hatch":
            centre = 0.023 * (1 - smooth((q - 0.40) / 0.13))
            ridge = 0.026 * math.exp(-((q - 0.70) / 0.09)**2)
            return z + (1 - q*q) * (0.022 + hood * (0.025 + centre + ridge))
        # The old steel lids have a nearly flat centre and a shallow crease
        # just inboard of the wings. Leave enough crown to reflect a sky line.
        return z + (1 - q**6) * (0.021 + hood * 0.012) + 0.006 * (1 - q*q)

    def fascia_pressing(self, x, z, q):
        """Signed depth of the pressed metal across a bumper, fading into the wings."""
        low = self.station(x)[2]
        h = (z - low) / (self.belt(x) - low)
        width = 1 - abs(q)**4
        if self.kind == "classic":
            # A continuous recess behind the grille, lamps and rear number plate.
            return -0.034 * width * smooth((h - 0.46) / 0.15) * (1 - smooth((h - 0.88) / 0.12))
        if self.kind == "mini":
            # A rolled edge to the short bonnet; a high, upright rear hatch over
            # a projecting bumper shelf. The panel carrying the number plate is hollow.
            if x > 0:
                return width * (0.026 * math.sin(math.pi*h) - 0.035 * smooth((h - 0.79) / 0.21))
            step = 0.052 * math.exp(-((h - 0.39) / 0.105)**2)
            return width * (step - 0.034 * smooth((h - 0.53) / 0.18))
        # A pinched upper grille above the broader impact beam. At the back the
        # gate is pressed in above its load sill and has a crisp brow below the glass.
        if x > 0:
            return width * (0.036 * math.exp(-((h - 0.43) / 0.14)**2) - 0.030 * smooth((h - 0.60) / 0.21))
        waist = smooth((h - 0.38) / 0.12) * (1 - smooth((h - 0.72) / 0.15))
        return width * (0.034 * math.exp(-((h - 0.31) / 0.12)**2) - 0.048 * waist)

    def cabin(self, belt, xa, xb, xm, xc, xd, wb, wr, top, **kwargs):
        # Each of these has a real fixed C-pillar. Do not assign its steel to the
        # rear door even when the overhead car omitted the little quarter panel.
        kwargs["xq"] = min(self.shut_lines)
        if self.kind == "classic":
            top += 0.053
        elif self.kind == "mini":
            top += 0.026
        super().cabin(belt, xa, xb, xm, xc, xd, wb, wr, top, **kwargs)

    def window(self, surf, normal, door, margins, cols, rows, frames=("Paint",) * 4):
        if normal.x < -0.5:
            if self.kind == "mini":
                # Edge-bonded safety glass nearly fills the top half of the city hatch.
                margins = (0.035, 0.032, 0.035)
                frames = ("GlassSeal",) * 4
            elif self.kind == "hatch":
                margins = (0.048, 0.085, 0.045)
                frames = ("Paint", "GlassSeal", "Paint", "Paint")
            else:
                margins = (0.035, 0.038, 0.040)
                frames = ("GlassSeal",) * 4
        elif self.kind == "classic" and door:
            frames = ("DarkChrome", "Paint", "Paint", "Paint")
            margins = (0.033, 0.040, 0.065)
        return super().window(surf, normal, door, margins, cols, rows, frames)

    def pillar_vent(self, panel, normal):
        """The saloon's small louvred cabin extractors, in its fixed C-pillars."""
        def surface(u, v, proud):
            return Vector(panel(0.17 + u * 0.59, 0.51 + v * 0.17)) + normal * proud

        self.patch("RubStrip", samples(5), [0, 1], lambda u, v: surface(u, v, 0.004), normal)
        for u in (0.16, 0.39, 0.62, 0.83):
            self.patch("DarkChrome", [0, 1], [0, 1],
                       lambda a, b: surface(u + 0.055*a + 0.045*b, 0.13 + 0.74*b, 0.006 + 0.003*a), normal)

    def engine_cover(self):
        """Stamped engine lid with a transverse cooling outlet at its trailing edge."""
        up = Vector((0, 0, 1))

        def lid(t, q, lift=0):
            x = -self.end + t
            y = 0.61 * q
            return (x, y, self.deck_height(x, y) + lift)

        # The engine lid shuts between the rear wings, behind the back glass.
        for side in (-1, 1):
            self.patch("PanelGap", samples(14), [0, 1],
                       lambda t, v: lid(lerp(0.105, 0.75, t), side * (0.93 + 0.055*t + 0.013*v), 0.004), up)
        self.patch("PanelGap", [0, 1], samples(14),
                   lambda t, q: lid(0.74 + t*0.010, lerp(-0.997, 0.997, q), 0.005), up)
        # A raised rear-facing outlet. Three rolled slats bridge a dark trough
        # between tapered end cheeks. The clearance under each slat is open.
        self.patch("Trim", samples(5), samples(20),
                   lambda t, q: lid(0.091 + 0.159*t, lerp(-0.94, 0.94, q), 0.005), up)
        for side in (-1, 1):
            self.patch("Paint", samples(7), samples(3),
                       lambda t, v: lid(0.083 + 0.176*t, side * (0.89 + 0.065*v),
                                         0.004 + (1-v) * (0.022 + 0.039 * (1-t))), up)
        for row in range(3):
            def fin(u, v, row=row):
                q = lerp(-0.92, 0.92, u)
                t = 0.085 + 0.054*row + 0.045*v
                lift = (0.056 - 0.010*row) * (1 - 0.20*q*q) - 0.018*v
                return lid(t, q, lift)

            self.patch("DarkChrome", samples(20), [0, 1], fin, up)
            self.patch("RubStrip", samples(20), [0, 1],
                       lambda u, v: Vector(fin(u, 0)) - Vector((0, 0, 0.010*v)), Vector((-1, 0, 0)))

    def scuttle(self):
        """A narrow black air intake stands just ahead of the old windscreen rubber."""
        up = Vector((0, 0, 1))

        def grille(u, v):
            q = 2*u - 1
            x = self.cowl + 0.041 + v*(0.14 - 0.027*q*q)
            y = 0.40 * q
            return Vector((x, y, self.deck_height(x, y) + 0.005 + 0.038*(1-v)*(1 - q**6)))

        self.patch("DarkChrome", samples(16), samples(3), grille, up)
        self.patch("Trim", samples(16), [0, 1],
                   lambda u, v: grille(u, 0) - Vector((0, 0, 0.031*v*(1-(2*u-1)**6))), Vector((-1, 0, 0)))
        for line in (0.32, 0.58, 0.84):
            self.patch("RubStrip", samples(12), [0, 1],
                       lambda u, v: grille(0.04 + u*0.92, line + 0.06*v) + Vector((0, 0, 0.002)), up)
