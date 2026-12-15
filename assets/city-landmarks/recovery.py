"""Public entrances at the two release points and eight hospital campuses.

The model origin is the player's position on the pavement, set back
from the surveyed wall. Local -Y faces away from the door.
"""

import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely.geometry import Polygon

from andel_karlovo import ribbon
from craft import Atlas, COLORS, rod
from masonry import arch


@dataclass(frozen=True)
class Entrance:
    name: str
    label: str
    sheet: str
    buildings: tuple
    face: int
    door: tuple
    outward: float
    height: float
    colour: tuple
    pitch: float
    storey: float
    roof: str
    modern: bool = False
    setback: float = 2.4

    @property
    def site(self):
        angle = math.radians(self.outward)
        origin = (
            self.door[0] + self.setback * math.cos(angle),
            self.door[1] + self.setback * math.sin(angle),
        )
        return self.name, self.label, self.sheet, list(self.buildings), origin, self.outward + 90, self.height

    def textures(self):
        images = {}
        accent = (
            (32, 63, 105)
            if self.name == "bartolomejska"
            else (51, 61, 65)
            if self.name == "pankrac"
            else (16, 94, 116)
        )
        sign = Image.new("RGB", (480, 64), accent)
        font = ImageFont.truetype(
            str(Path(__file__).resolve().parents[2] / "trailer/media/DMSans-Medium.ttf"), 32
        )
        if font.getlength(self.label.upper()) > 460:
            font = font.font_variant(size=int(32 * 460 / font.getlength(self.label.upper())))
        d = ImageDraw.Draw(sign)
        d.text((240, 32), self.label.upper(), anchor="mm", font=font, fill=(251, 248, 227))
        images["entrance-sign"] = sign
        for i in range(4):
            im = Image.new("RGB", (84, 128))
            d = ImageDraw.Draw(im)
            for y in range(128):
                c = int(20 * (1 - y / 128) + 10 * math.cos(i * 1.9))
                d.line((0, y, 83, y), (57 + c, 77 + c, 86 + c))
            frame = (207, 207, 191) if self.name != "pankrac" else (94, 104, 104)
            d.rectangle((0, 0, 83, 127), outline=frame, width=4)
            d.rectangle((39, 1, 44, 126), fill=frame)
            d.rectangle((0, 36, 83, 41), fill=frame)
            if not self.modern:
                for y in (67, 97):
                    d.line((0, y, 83, y), frame, width=2)
            if self.name == "pankrac":
                for x in range(7, 84, 10):
                    d.line((x, 0, x, 127), (44, 48, 50), width=2)
            images[f"pane{i}"] = im
        im = Image.new("RGB", (96, 160), (42, 71, 79))
        d = ImageDraw.Draw(im)
        for y in range(0, 160, 20):
            d.rectangle((0, y, 95, y + 18), (58 + y // 6, 82 + y // 7, 91 + y // 7))
        d.rectangle((0, 90, 95, 96), (183, 204, 208))
        d.rectangle((0, 0, 95, 159), outline=(58, 65, 66), width=5)
        if self.name == "pankrac":
            d.rectangle((0, 0, 95, 159), fill=(59, 72, 72), outline=(35, 44, 47), width=5)
            for x in range(10, 95, 10):
                d.line((x, 4, x, 155), fill=(46, 51, 55), width=2)
            d.rectangle((10, 26, 85, 61), fill=(26, 33, 38), outline=(129, 133, 126), width=3)
            for x in range(17, 85, 10):
                d.line((x, 27, x, 60), fill=(105, 109, 102), width=3)
        if self.name == "bartolomejska":
            for y in (0, 82, 123):
                d.rectangle((0, y, 95, y + 37), fill=(70, 47, 37), outline=(103, 74, 51), width=4)
            d.rectangle((0, 0, 95, 159), outline=(73, 53, 43), width=7)
        images["entry-metal" if self.name == "pankrac" else "entry-glass"] = im
        return Atlas(
            1024,
            images,
            {
                **COLORS,
                "render": self.colour,
                "accent": accent,
                "fascia": (53, 67, 70),
                "aluminium": (181, 189, 193),
                "roof-green": (106, 132, 126),
                "roof-white": (176, 178, 171),
            },
        )

    def portal(self, f, x):
        # The return is behind the face. Keep the pavement clear of columns.
        w = 3.2 if self.name == "vinohrady-hospital" else 4.65
        opening = arch(x, 0.12, w, 2.77, "square")
        if not f.shape.covers(Polygon(opening)):
            raise ValueError(f"{self.name}: door does not fit its survey face")
        f.cuts.append(Polygon(opening))
        f.strip(opening, opening, 0, -0.56, "fascia")
        for side in (-1, 1):
            for cx, width in [(0.6, 1.2), ((w / 2 + 1.2) / 2, w / 2 - 1.2)]:
                f.mesh.face(
                    f.lift(arch(x + side * cx, 0.12, width, 2.77, "square"), -0.56),
                    "entry-metal" if self.name == "pankrac" else "entry-glass",
                )
            f.relief(arch(x + side * 1.2, 0.12, 0.1, 2.77, "square"), -0.36, "aluminium", -0.56)
            rod(
                f.mesh, *f.lift([[x + side * 0.17, 0.87], [x + side * 0.17, 1.91]], -0.42), 0.038, "aluminium"
            )
            f.ledge(
                x + side * (w / 2 + 0.18), 0.08, 0.36, 2.88, 0.21, "carving" if not self.modern else "fascia"
            )
        f.ledge(x, 0.016, w + 0.6, 0.10, 0.46, "granite")
        # Extend the stone landing where the mapped pavement pinches out.
        if self.name in ("bulovka", "pankrac", "motol", "uvn"):
            for i in range(-3, 4):
                f.ledge(x + i * 0.79, -0.23, 0.783, 0.32, self.setback + 0.45, "carving")
        civic = self.name in ("bartolomejska", "pankrac")
        if civic:
            for side in (-1, 1):
                for i in range(7):
                    f.ledge(x + side * (w / 2 + 0.24), 0.12 + i * 0.4, 0.56, 0.38, 0.32, "carving")
                f.ledge(x + side * (w / 2 + 0.24), 2.79, 0.74, 0.18, 0.44, "cream")
            if self.name == "bartolomejska":
                f.relief(np.array([[x - 3, 3.98], [x + 3, 3.98], [x, 4.97]]), 0.33, "carving")
                f.relief(np.array([[x - 2.25, 4.13], [x + 2.25, 4.13], [x, 4.84]]), 0.35, "accent")
        f.ledge(x, 2.92, w + 0.88, 0.18, 0.48 if civic else 1.6, "carving" if civic else "fascia")
        # Put the lettering on the leading edge so it stays visible under the canopy.
        sign_depth = 0.26 if civic else 1.6
        f.relief(arch(x, 3.10, w + 0.74, 0.65, "square"), sign_depth, "accent", sign_depth - 0.14)
        f.mesh.face(f.lift(arch(x, 3.10, w + 0.66, 0.65, "square"), sign_depth + 0.03), "entrance-sign")
        if not self.modern:
            f.ledge(x, 3.76, w + 1, 0.22, 0.46, "carving")
        for dx in () if civic else (-1, 1):
            rod(
                f.mesh,
                *f.lift([[x + dx * w * 0.44, 3.09]], 1.53),
                *f.lift([[x + dx * w * 0.44, 3.78]], 0.18),
                0.039,
                "iron",
            )
        if self.name not in ("pankrac", "bartolomejska", "vinohrady-hospital"):
            # A projecting hospital H, readable along the pavement.
            a = x + w / 2 + 0.86
            f.ledge(a, 2.14, 0.9, 0.95, 0.27, "accent")
            for dx in (-0.22, 0.22):
                f.ledge(a + dx, 2.30, 0.14, 0.64, 0.31, "cream")
            f.ledge(a, 2.56, 0.48, 0.12, 0.31, "cream")

    def decorate(self, f, index, kind, ring, ident):
        if kind == 1 or abs(f.normal[2]) > 0.06:
            f.finish(self.roof if f.normal[2] > 0.1 else "lead")
            return
        a, low, b, high = f.shape.bounds
        width = b - a
        entry = ident == self.buildings[0] and index == self.face
        x = f.flat(np.array([[0, self.setback, 0]]))[0, 0]
        if entry:
            self.portal(f, x)
        if width > 1.5 and high - low > 2.25:
            # One set of floor levels across the separate wings and sloping street.
            start = 1.04 + math.ceil((low + 0.13 - 1.04) / self.storey) * self.storey
            n = max(1, round(width / self.pitch))
            pitch = width / n
            for z in np.arange(start, high - 1.55, self.storey):
                h = min(self.storey * 0.56, high - z - 0.32)
                if self.modern and width > 6 and not (entry and z < 4):
                    ribbon(f, a + 0.46, b - 0.46, z, z + h, "pane", 1.94)
                    continue
                for j in range(n):
                    mid = a + (j + 0.5) * pitch
                    if entry and z < 4 and abs(mid - x) < 4.25:
                        continue
                    w = min(pitch * 0.52, 1.96)
                    if f.opening(mid, z, w, h, frame=0.11, depth=0.24, trim="cream", infill=f"pane{j % 4}"):
                        if z < 8:
                            f.ledge(mid, z - 0.1, w + 0.23, 0.12, 0.22, "carving")
            if not self.modern and width > 3:
                for z in (4.11, high - 0.6):
                    if z > low and f.shape.covers(
                        Polygon(arch((a + b) / 2, z, width - 0.03, 0.22, "square"))
                    ):
                        f.ledge((a + b) / 2, z, width, 0.22, 0.34, "cream")
                if entry and width > 10:
                    for side in (-1, 1):
                        f.ledge(x + side * 3.13, 4.35, 0.58, high - 5.3, 0.24, "cream")
        f.bands.append((low, 0.91, "granite"))
        f.finish("render")

    def finish(self, mesh):
        return None


ENTRANCES = [
    Entrance(
        "bartolomejska",
        "Policie ČR",
        "7-1",
        (87205,),
        158,
        (-3416, 2611.7),
        135,
        193.36,
        (214, 187, 154),
        3.24,
        4.22,
        "slate",
        setback=1.55,
    ),
    Entrance(
        "pankrac",
        "Vazební věznice Pankrác",
        "6-3",
        (136697,),
        26,
        (-2009.8, -194.8),
        -139,
        247.66,
        (208, 202, 182),
        3.34,
        4.1,
        "tile",
        setback=1.28,
    ),
    Entrance(
        "vfn",
        "Všeobecná fakultní nemocnice",
        "7-2",
        (105681,),
        51,
        (-3138, 1543),
        96,
        217.18,
        (209, 210, 195),
        3.44,
        4.21,
        "roof-green",
        setback=1.5,
    ),
    Entrance(
        "na-frantisku",
        "Nemocnice Na Františku",
        "7-1",
        (70545,),
        139,
        (-3163, 3687.5),
        100,
        189.64,
        (226, 204, 160),
        3.25,
        4.25,
        "tile",
    ),
    Entrance(
        "motol",
        "FN Motol",
        "9-1",
        (91822,),
        155,
        (-8998.3, 1574.04),
        112,
        303.55,
        (211, 221, 223),
        3.6,
        3.65,
        "roof-white",
        True,
        setback=1.85,
    ),
    Entrance(
        "vinohrady-hospital",
        "FN Královské Vinohrady",
        "5-2",
        (110503,),
        1,
        (708.4, 1846.05),
        95,
        248.04,
        (221, 218, 191),
        2.65,
        4.4,
        "lead",
        True,
    ),
    Entrance(
        "bulovka",
        "FN Bulovka",
        "5-0",
        (40149,),
        250,
        (-260.4, 6209.7),
        91,
        234.74,
        (216, 189, 164),
        3.38,
        4.15,
        "tile",
        setback=1.24,
    ),
    Entrance(
        "thomayerova",
        "Thomayerova nemocnice",
        "6-4",
        (178187, 178021, 178367),
        4,
        (-661.8, -3291.6),
        182,
        233.45,
        (222, 206, 171),
        3.17,
        4.04,
        "roof-green",
    ),
    Entrance(
        "na-homolce",
        "Nemocnice Na Homolce",
        "9-1",
        (90863,),
        183,
        (-7978, 1771.3),
        100,
        317.15,
        (202, 199, 179),
        3.3,
        3.67,
        "lead",
        True,
    ),
    Entrance(
        "uvn",
        "Ústřední vojenská nemocnice",
        "8-1",
        (67400,),
        110,
        (-7373, 3273.8),
        93,
        351.89,
        (220, 223, 221),
        3.65,
        3.74,
        "roof-white",
        True,
        setback=1.58,
    ),
]
