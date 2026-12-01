"""Body pressings on the street-level estate, liftback, crossover and people carrier."""

import math

from sedan_surfaces import smooth


class FamilyBody:
    """Press the production family's sheet metal into the same hinged door meshes."""

    def side_width(self, x, z):
        half = super().side_width(x, z)
        sill = self.station(x)[2]
        h = max(0, min(1, (z - sill) / (self.belt(x) - sill)))
        return half + flank(self.style["face"], x, h, self.axles)

    def fascia_pressing(self, x, z, q):
        sill = self.station(x)[2]
        h = (z - sill) / (self.belt(x) - sill)
        return bumper(self.style["face"], x > 0, h, q)


def flank(family, x, height, axles):
    """The shoulder and lower door stamp, in metres relative to the plain side panel."""
    front, rear = axles
    along = smooth((front + 0.45 - x) / (front - rear + 0.70))
    between = smooth((x - rear - 0.16) / 0.55) * smooth((front - x - 0.18) / 0.55)
    if family == "mpv":
        # A tall flat door with a concave sill, and only a slight crown at the handles.
        return (0.008 * math.sin(math.pi * height)
                - 0.035 * between * smooth(height / 0.21) * (1 - smooth((height - 0.28) / 0.13)))
    suv = family == "suv"
    # A crisp, nearly horizontal shoulder tapers into each wing. Underneath the fold
    # the door draws in, then opens out again into the arch and the chamfer above the sill.
    shoulder = 0.73 + (0.07 if suv else 0.12) * along
    shoulder_width = 0.26 if suv else 0.21
    shoulder_roll = smooth((height - shoulder + shoulder_width) / shoulder_width)
    shoulder_roll *= 1 - smooth((height - shoulder) / 0.13)
    fillet = smooth((height - 0.10) / 0.16) * (1 - smooth((height - 0.34 - 0.09 * along) / 0.19))
    return (0.037 if suv else 0.024) * shoulder_roll - (0.047 if suv else 0.030) * between * fillet


def bumper(family, front, h, across):
    """Relative depth across a bumper section (positive projects out from the car).

    The plate recess, boot brow and bumper shelf are pressed into the body itself.
    At both side edges this surface rejoins the side panel without a step.
    """
    across = abs(across)
    fade = 1 - smooth((across - 0.83) / 0.17)
    if front:
        # The bumper beam bridges the two corner ducts. The intake sits below its lip.
        waist = {"liftback": 0.47, "estate": 0.43, "mpv": 0.48, "suv": 0.45}[family]
        beam = math.exp(-((h - waist - 0.08 * across**2) / 0.115) ** 2)
        lower = math.exp(-((h - 0.19) / 0.12) ** 2)
        return fade * (0.038 * beam - 0.038 * lower - 0.022 * math.exp(-((h - 0.76) / 0.12) ** 2))
    shelf, pocket, brow = {
        "estate": (0.30, 0.64, 0.86),
        "liftback": (0.35, 0.64, 0.88),
        "suv": (0.39, 0.67, 0.87),
        "mpv": (0.25, 0.55, 0.83),
    }[family]
    width = 0.50 + 0.15 * smooth((h - pocket + 0.15) / 0.26)
    well = (1 - smooth((across - width) / 0.23)) * smooth((h - shelf - 0.008) / 0.105)
    well *= 1 - smooth((h - brow + 0.13) / 0.12)
    edge = math.exp(-((h - shelf) / 0.078) ** 2)
    brow_ridge = math.exp(-((h - brow - 0.022 * across) / 0.085) ** 2)
    return fade * (0.032 * edge + 0.019 * brow_ridge - 0.056 * well)
