"""Original atlas samples and the mouldings shared by the two surveyed exteriors."""

import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter
from craft import rod, lathe
from masonry import SCALE, polygons

COLORS = {
    "stone": (201, 184, 151),
    "trim": (220, 205, 172),
    "dark-trim": (147, 131, 110),
    "sandstone": (157, 146, 128),
    "brass": (175, 144, 74),
    "bronze": (75, 78, 65),
    "steps": (172, 164, 148),
    "rail": (97, 96, 83),
    "copper-edge": (107, 136, 119),
    "deep": (57, 55, 50),
    "faculty-stone": (174, 167, 150),
    "limestone": (204, 200, 182),
    "faculty-trim": (181, 177, 160),
    "mullion": (223, 225, 211),
    "wood": (85, 62, 47),
    "roof-metal": (103, 119, 107),
    "flag-red": (176, 65, 57),
    "flag-white": (227, 223, 209),
    "flag-blue": (49, 83, 120),
}


def images():
    rng = np.random.default_rng(1885)
    y, x = np.mgrid[:144, :160]
    grain = rng.normal(size=x.shape)
    mott = gaussian_filter(grain, 4, mode="wrap") * 28

    def rgb(base, noise):
        return Image.fromarray(
            np.uint8(np.clip(np.array(base) + noise[..., None], 0, 255))
        )

    def blocks(col, dark):
        sy = (y // 36) % 2
        seam = (y % 36 < 2) | ((x + 40 * sy) % 80 < 2)
        return rgb(
            col,
            grain * 3
            + mott
            - seam * dark
            + ((y % 36 == 2) | ((x + 40 * sy) % 80 == 2)) * 6,
        )

    outs = {
        "rud-rustic": blocks((185, 166, 135), 31),
        "faculty-rustic": blocks((126, 123, 111), 35),
        "stucco": rgb((200, 184, 158), grain * 1.1 + mott * 0.9),
        "ochre": rgb((175, 158, 131), grain * 1.4 + mott),
        "urban-slate": rgb(
            (107, 112, 112),
            grain * 2
            + mott * 0.5
            - ((y % 24 == 0) | ((x + ((y // 24) % 2) * 10) % 20 == 0)) * 10,
        ),
        "patina": rgb(
            (130, 164, 146),
            grain * 2 + mott * 0.8 - ((x % 40) < 2) * 25 - ((y % 72) == 0) * 5,
        ),
        "terrace": blocks((159, 153, 140), 19),
        "gallery-glass": rgb((109, 133, 141), grain * 1.6 + mott * 0.9),
    }
    # Glass and the sashes belong to individual openings, behind the actual stone reveals.
    for name, pal, frame in [
        ("concert", (112, 123, 123), (57, 49, 43)),
        ("campus", (131, 151, 154), (228, 228, 215)),
    ]:
        for i in range(3):
            skyline = (
                78 + 7 * np.sin(x * 0.038 + i) + np.clip(np.sin(x / 27 + i) * 4, -2, 2)
            )
            folds = (
                (7 + 7 * np.cos(x * 0.17 + i)) * (0.4 + y / 144)
                if name == "concert"
                else 0
            )
            g = rgb(
                pal,
                (1 - y / 144) * 14
                - (0.5 + 0.5 * np.sin(x / 16 + i) + y / 144) * 14
                + mott * 0.6
                - np.clip((y - skyline) * 3, 0, 22)
                - folds,
            )
            d = ImageDraw.Draw(g)
            fw = 8 if name == "campus" else 6
            d.rectangle((0, 0, 159, 143), outline=frame, width=fw)
            for xx in [52, 107] if name == "campus" else [79]:
                d.rectangle((xx - 2, 0, xx + 2, 144), fill=frame)
            for yy in [41, 95] if name == "campus" else [38, 83]:
                d.rectangle((0, yy - 2, 160, yy + 2), fill=frame)
            outs[name + str(i)] = g
    door = rgb((88, 62, 45), mott + 2 * grain)
    d = ImageDraw.Draw(door)
    for a, b in [(4, 76), (83, 156)]:
        d.rectangle((a, 6, b, 76), fill=(65, 73, 71), outline=(63, 44, 31), width=5)
        for low, hi in [(81, 105), (110, 140)]:
            d.rectangle((a + 5, low, b - 5, hi), outline=(58, 42, 33), width=3)
    outs["timber"] = door
    font = ImageFont.truetype(
        Path(__file__).resolve().parents[2] / "trailer/media/DMSans-Medium.ttf", 24
    )
    plate = Image.new("RGB", (480, 50), (77, 77, 69))
    d = ImageDraw.Draw(plate)
    d.text(
        (240, 25),
        "FILOZOFICKÁ FAKULTA UK",
        font=font,
        anchor="mm",
        fill=(222, 216, 190),
    )
    outs["university-sign"] = plate
    SCALE.update(
        {
            "rud-rustic": (3.2, 2.4),
            "faculty-rustic": (2.7, 2.35),
            "stucco": (6, 5),
            "ochre": (6, 5),
            "urban-slate": (3.3, 2.8),
            "patina": (2.7, 3.8),
            "terrace": (3.2, 2.5),
        }
    )
    return outs


def full_band(f, z, h, d, mat):
    left, bottom, right, top = f.shape.bounds
    # Cut the strip to the outline of stepped or oblique survey faces.
    from shapely.geometry import box

    for part in polygons(f.shape.intersection(box(left, z, right, z + h))):
        if part.area > 0.025:
            f.relief(np.asarray(part.exterior.coords)[:-1], d, mat)


def sash(f, x, z, w, h, kind="concert", i=0, arched=False, depth=0.34, trim="trim"):
    if not f.opening(
        x,
        z,
        w,
        h,
        style="round" if arched else "square",
        infill=kind + str(i % 3),
        trim=trim,
        frame=0.14,
        depth=depth,
    ):
        return False
    f.ledge(x, z - 0.13, w + 0.40, 0.16, 0.22, trim)
    return True


def pediment(f, x, z, w, h, mat):
    f.relief([(x - w / 2, z), (x + w / 2, z), (x, z + h)], 0.23, mat)
    for a, b in [
        ((x - w / 2 - 0.10, z), (x, z + h + 0.08)),
        ((x, z + h + 0.08), (x + w / 2 + 0.1, z)),
    ]:
        p, q = f.lift([a, b], 0.31)
        rod(f.mesh, p, q, 0.068, mat, 6)


def column(m, x, y, z, h, r, mat="stone", capital="trim", fluted=False):
    prof = [
        (0, r * 1.36),
        (0.055 * h, r * 1.36),
        (0.065 * h, r * 1.22),
        (0.080 * h, r * 1.25),
        (0.095 * h, r),
        (0.82 * h, r * 0.87),
        (0.86 * h, r * 0.94),
        (0.88 * h, r * 1.05),
        (0.91 * h, r * 1.30),
        (0.94 * h, r * 1.18),
        (h, r * 1.36),
    ]
    lathe(m, x, y, [(z + q, d) for q, d in prof], mat, 12)
    m.box(
        x - r * 1.36,
        y - r * 1.36,
        x + r * 1.36,
        y + r * 1.36,
        z + h * 0.952,
        z + h,
        capital,
    )
    if fluted:
        for i in range(10):
            a = math.tau * i / 10
            c, s = math.cos(a), math.sin(a)
            rod(
                m,
                (x + r * c, y + r * s, z + h * 0.11),
                (x + r * 0.86 * c, y + r * 0.86 * s, z + h * 0.815),
                r * 0.043,
                capital,
                4,
            )
        for side in [-1, 1]:
            for face in [-1, 1]:
                loc = np.array(
                    [x + side * r * 0.93, y + face * r * 0.60, z + h * 0.904]
                )
                pts = [
                    loc + [r * 0.29 * math.cos(q), 0, r * 0.29 * math.sin(q)]
                    for q in np.linspace(0, math.tau, 10)
                ]
                for a, b in zip(pts, pts[1:]):
                    rod(m, a, b, r * 0.095, capital, 5)


def balustrade(m, a, b, z, h=1.0, spacing=0.48, mat="trim"):
    a, b = np.array(a), np.array(b)
    length = np.linalg.norm(b - a)
    if length < 0.30:
        return
    nx, ny = (b - a) / length

    def cap(low, high, depth):
        perp = np.array([-ny, nx]) * depth / 2
        ring = [a - perp, b - perp, b + perp, a + perp]
        for c, d in zip(ring, ring[1:] + ring[:1]):
            m.wall(c, d, low, high, mat)
        m.face([(*q, high) for q in ring], mat)

    cap(z, z + 0.17 * h, 0.48 * h)
    cap(z + 0.84 * h, z + h, 0.53 * h)
    n = max(1, int(length / spacing))
    for k in range(n):
        x, y = a + (b - a) * ((k + 0.5) / n)
        lathe(
            m,
            x,
            y,
            [
                (z + 0.16 * h, 0.125 * h),
                (z + 0.27 * h, 0.142 * h),
                (z + 0.52 * h, 0.078 * h),
                (z + 0.72 * h, 0.13 * h),
                (z + 0.85 * h, 0.104 * h),
            ],
            mat,
            7,
        )


def steps(m, x, y, width, run, rise, count, base):
    # y is the outermost nosing; back of the stair meets the recessed doors.
    for i in range(count):
        front = y + run * i / count
        back = y + run * (i + 1) / count
        m.box(
            x - width / 2,
            front,
            x + width / 2,
            back,
            base - 0.12,
            base + rise * (i + 1) / count,
            "steps",
        )
